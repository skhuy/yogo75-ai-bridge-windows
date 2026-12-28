#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Report Claude Code hook events to the YOGO hub without changing hook decisions.

Windows port of ``hooks/claude-led-hook.py`` from the MIT-licensed project
yogo75-ai-bridge.  The CLI's hook contract is unchanged: the hook JSON arrives
on stdin, the script always prints ``{}`` on stdout and exits 0, and it never
blocks the user's CLI for more than about one second.

State mapping (identical to the macOS original, applied per event):

=====================  ======================================================
Event                  State
=====================  ======================================================
UserPromptSubmit       thinking
PreToolUse             running
Notification           confirm, only when the notification mentions permission,
                       approval, 权限, 授权, 批准 or 审批
PostToolUseFailure     error
PostToolUse            error when the tool result looks failed, otherwise none
Stop / SubagentStop    confirm when the last assistant message ends with
                       ``?`` / ``？``; otherwise success
StopFailure            error  (added for the newer Claude Code event; the macOS
                       original simply ignored it)
anything else          no report
=====================  ======================================================

Windows-specific changes:

* stdin is read as bytes and decoded as UTF-8 first (then the console locale),
  so UTF-8 JSON from the CLI is not mangled by a legacy code page.
* Only the hub HTTP call is used (timeout clamped to at most 1 s).  The macOS
  ``yogo-led`` binary fallback does not exist on Windows and is intentionally
  absent, so a stopped hub cannot slow the CLI down.
* ``--hub-url`` / ``--timeout`` are optional manual-debug flags; unknown
  arguments are ignored.  ``YOGO_HUB_URL`` overrides the hub address, default
  ``http://127.0.0.1:17575``.

Importable helper for tests: ``handle(event_name, payload)`` returns
``(source, state, detail)`` or ``None``; ``state_for_event`` and
``tool_failed`` keep their original names and behaviour.  ``emit_led`` returns
True when the hub accepted the POST.
"""
from __future__ import annotations

import argparse
import json
import locale
import os
import sys
import urllib.error
import urllib.request

SOURCE = "claude-code"
DEFAULT_HUB_URL = "http://127.0.0.1:17575"
DEFAULT_TIMEOUT = 0.8  # seconds; hard-clamped to <= 1.0
MAX_TIMEOUT = 1.0

# Local hub: bypass any system proxy so 127.0.0.1 always talks to the hub directly.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def tool_failed(payload: dict) -> bool:
    """Original tool-failure heuristic (string prefix, error flags, exit codes)."""
    result = payload.get("tool_response", payload.get("toolResponse"))
    if isinstance(result, str) and result.lstrip().lower().startswith(("error:", "tool error:")):
        return True
    for obj in (payload, result):
        if isinstance(obj, dict):
            if obj.get("error") or obj.get("is_error") or obj.get("isError") or obj.get("success") is False:
                return True
            if obj.get("status") in ("error", "failed") or obj.get("exit_code", obj.get("exitCode", 0)) not in (0, "0", None):
                return True
    return False


def state_for_event(event: str, payload: dict) -> str | None:
    """Map a Claude Code hook event to an LED state (None means "do not report")."""
    if event == "UserPromptSubmit":
        return "thinking"
    if event == "PreToolUse":
        return "running"
    if event == "Notification":
        kind = payload.get("notification_type") or payload.get("notificationType") or ""
        notice = f"{kind} {payload.get('title', '')} {payload.get('message', '')}".lower()
        if any(word in notice for word in ("permission", "approval", "approve", "权限", "授权", "批准", "审批")):
            return "confirm"
    if event == "PostToolUseFailure" or (event == "PostToolUse" and tool_failed(payload)):
        return "error"
    if event == "StopFailure":
        # Not present in the macOS original; Claude Code reports failed turns
        # with this event, so surface it as an error instead of leaving the LED stale.
        return "error"
    if event in ("Stop", "SubagentStop"):
        text = (payload.get("last_assistant_message") or payload.get("lastAssistantMessage")
                or payload.get("message") or payload.get("prompt") or "")
        if isinstance(text, str) and text.rstrip().rstrip("*_\"'”’").rstrip().endswith(("?", "？")):
            return "confirm"
        return "success"
    return None


def handle(event_name: str, payload: object) -> tuple[str, str, str] | None:
    """Pure mapping helper: return ``("claude-code", state, event)`` or ``None``."""
    if not isinstance(payload, dict):
        return None
    state = state_for_event(str(event_name or ""), payload)
    if not state:
        return None
    return (SOURCE, state, str(event_name or ""))


def _normalise_hub_url(value: str | None) -> str:
    text = (value or "").strip()
    if not text:
        text = DEFAULT_HUB_URL
    if "://" not in text:
        text = "http://" + text
    return text.rstrip("/")


def _clamp_timeout(value: float | None) -> float:
    try:
        number = float(value) if value is not None else DEFAULT_TIMEOUT
    except (TypeError, ValueError):
        number = DEFAULT_TIMEOUT
    if number != number:  # NaN
        number = DEFAULT_TIMEOUT
    return max(0.05, min(MAX_TIMEOUT, number))


def emit_led(state: str, event: str, hub_url: str | None = None, timeout: float = DEFAULT_TIMEOUT) -> bool:
    """POST ``/state`` to the hub; silent on every failure, never raises."""
    try:
        base = _normalise_hub_url(hub_url if hub_url is not None else os.environ.get("YOGO_HUB_URL"))
        body = json.dumps({"source": SOURCE, "state": state, "detail": event}).encode("utf-8")
        request = urllib.request.Request(
            base + "/state",
            data=body,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        with _OPENER.open(request, timeout=_clamp_timeout(timeout)) as response:
            response.read(4096)
            return 200 <= int(getattr(response, "status", 200)) < 300
    except urllib.error.HTTPError:
        return False  # hub answered but rejected; there is nothing else to do
    except Exception:
        return False


def _decode_stdin(raw: bytes) -> str:
    """Decode hook JSON bytes: UTF-8 first, then the Windows console locale."""
    encodings = ["utf-8-sig"]
    try:
        preferred = locale.getpreferredencoding(False)
        if preferred and preferred.lower() not in ("utf-8", "utf8", "utf-8-sig"):
            encodings.append(preferred)
    except Exception:
        pass
    for encoding in encodings:
        try:
            return raw.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", errors="replace")


def _read_stdin() -> str:
    """Read all of stdin as text without depending on the console code page."""
    stream = sys.stdin
    if stream is None:
        return ""
    try:
        # Manual double-click / console run: never block waiting for a JSON payload.
        if stream.isatty():
            return ""
    except Exception:
        pass
    buffer = getattr(stream, "buffer", None)
    if buffer is not None:
        data = buffer.read()
        if isinstance(data, (bytes, bytearray)):
            return _decode_stdin(bytes(data))
        if isinstance(data, str):
            return data
    text = stream.read()
    return text if isinstance(text, str) else ""


def _parse_args(argv=None) -> argparse.Namespace:
    """Tolerant optional flags; hooks are normally invoked with no arguments."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--hub-url", default=None)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    try:
        args, _unknown = parser.parse_known_args(argv)
    except SystemExit:
        return argparse.Namespace(hub_url=None, timeout=DEFAULT_TIMEOUT)
    return args


def main(argv=None) -> int:
    """Hook entry point: always prints ``{}`` and returns 0, whatever happens."""
    args = _parse_args(argv)
    payload = None
    try:
        raw = _read_stdin()
        payload = json.loads(raw) if raw.strip() else None
    except Exception:
        payload = None
    try:
        if isinstance(payload, dict):
            event = payload.get("hook_event_name") or payload.get("hookEventName") or ""
            report = handle(event, payload)
            if report is not None:
                emit_led(report[1], report[2], hub_url=args.hub_url, timeout=args.timeout)
    except Exception:
        pass
    try:
        sys.stdout.write("{}\n")
        sys.stdout.flush()
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
