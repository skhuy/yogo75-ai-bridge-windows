#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Antigravity hook handler syncing YOGO 75 PRO LED state via the hub (Windows port).

Windows port of ``hooks/antigravity-led-hook.py`` from the MIT-licensed project
yogo75-ai-bridge.  The hook JSON is read from stdin, the same ``decision`` JSON
is printed on stdout as before, and the hub ``POST /state`` call is bounded to
at most one second.  Nothing here blocks or breaks the user's CLI: every error
is swallowed, the script always exits 0 and always prints a JSON object.

Event mapping (identical to the macOS original)
===============================================
* ``SessionStart`` / ``PreInvocation`` -> ``thinking``
* ``PreToolUse``   -> ``running``   + stdout ``{"decision": "allow"}``
* ``PostToolUse``  -> only when ``error`` is non-empty:
    - error contains "The user now controls this task space" or
      "Wait for the user to handle" -> ``confirm`` with detail
      ``PostToolUse:<tool>:user_prompt``
    - otherwise -> ``error`` with detail ``PostToolUse:<tool>``
* ``Stop``         -> stdout ``{"decision": "stop"}`` and:
    - ``error`` set or ``terminationReason`` in ERROR_REASONS -> ``error``
      (detail ``Stop:<reason or error>``)
    - ``fullyIdle`` is False -> ``running`` (detail
      ``Stop:<reason or bg_running>``)
    - the latest MODEL reply in ``transcriptPath`` asks for confirmation ->
      ``confirm`` (detail ``Stop:<reason or confirm>``)
    - otherwise -> ``success`` (detail ``Stop:<reason or ok>``)
* any other event -> no report, stdout ``{}``

Windows changes are limited to plumbing: ``hookEventName`` is also accepted as
``hook_event_name``, stdin is decoded as UTF-8 before falling back to the
console locale, transcript paths work with Windows paths and ``~``, and the
macOS-only local ``yogo-led`` binary fallback is removed (LED control lives in
the hub).  ``YOGO_HUB_URL`` overrides the hub address (default
``http://127.0.0.1:17575``).

Importable helpers for tests: ``handle(event, payload) -> (source, state,
detail) | None``, ``decision_for(event, payload) -> dict`` and
``detect_waiting_confirmation(transcript_path) -> bool``.
"""
from __future__ import annotations

import argparse
import json
import locale
import os
import sys
import urllib.error
import urllib.request

SOURCE = "antigravity"
DEFAULT_HUB_URL = "http://127.0.0.1:17575"
DEFAULT_TIMEOUT = 0.8  # seconds; hard-clamped to <= 1.0
MAX_TIMEOUT = 1.0

ERROR_REASONS = {"ERROR", "MAX_INVOCATIONS", "MAX_TOKEN_BUDGET_EXCEEDED"}

CONFIRM_PHRASES = (
    "请确认",
    "确认一下",
    "确认是否",
    "确认下面",
    "回我",
    "是否同意",
    "是否需要",
    "要不要",
    "可以吗",
    "好吗",
    "合适吗",
    "对上了吗",
    "请选择",
    "权限弹窗",
    "创建频道",
    "please confirm",
    "reply 'continue'",
    "would you like",
    "do you want",
    "should i",
    "awaiting your",
)

# Local hub: bypass any system proxy so 127.0.0.1 always talks to the hub directly.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def detect_waiting_confirmation(transcript_path: str) -> bool:
    """Return True if the latest model reply is asking/waiting for user confirmation.

    Reads at most the last 40 KiB of the transcript (JSON lines) and is a
    faithful port of the macOS original, including the markdown-table/list
    exclusions and the ``？``/``?`` final-line rule.
    """
    if not transcript_path or not isinstance(transcript_path, str):
        return False
    path = os.path.expanduser(transcript_path)
    if not os.path.isfile(path):
        return False
    try:
        size = os.path.getsize(path)
        read_bytes = min(size, 40960)
        with open(path, "rb") as handle:
            if size > read_bytes:
                handle.seek(size - read_bytes)
            chunk = handle.read().decode("utf-8", errors="ignore")
    except OSError:
        return False

    latest_model_text = ""
    for line in reversed(chunk.splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        if not isinstance(obj, dict):
            continue
        if obj.get("source") == "MODEL" and obj.get("type") != "GENERIC":
            content = (obj.get("content") or "").strip()
            if content:
                latest_model_text = content
                break

    if not latest_model_text:
        return False

    tail = latest_model_text[-280:]
    non_empty_lines = [line.strip() for line in tail.splitlines() if line.strip()]
    if non_empty_lines and non_empty_lines[-1].endswith(("？", "?")):
        return True

    prose_lines = [
        line for line in non_empty_lines
        if not line.startswith(("|", "- ", "* "))
    ]
    prose_tail = "\n".join(prose_lines[-2:]).lower()
    if any(phrase in prose_tail for phrase in CONFIRM_PHRASES):
        return True
    return False


def _error_text(payload: dict) -> str:
    value = payload.get("error") or ""
    return value.strip() if isinstance(value, str) else str(value).strip()


def _tool_name(payload: dict) -> str:
    tool_call = payload.get("toolCall")
    if isinstance(tool_call, dict):
        name = tool_call.get("name", "")
        if isinstance(name, str):
            return name
    return ""


def handle(event_name: str, payload: object) -> tuple[str, str, str] | None:
    """Pure mapping helper: return ``("antigravity", state, detail)`` or ``None``."""
    if not isinstance(payload, dict):
        return None
    event = str(event_name or "")
    if event in ("SessionStart", "PreInvocation"):
        return (SOURCE, "thinking", event)
    if event == "PreToolUse":
        return (SOURCE, "running", event)
    if event == "PostToolUse":
        error = _error_text(payload)
        if error:
            tool_name = _tool_name(payload)
            if "The user now controls this task space" in error or "Wait for the user to handle" in error:
                return (SOURCE, "confirm", f"PostToolUse:{tool_name}:user_prompt")
            return (SOURCE, "error", f"PostToolUse:{tool_name}")
        return None
    if event == "Stop":
        error = _error_text(payload)
        reason_value = payload.get("terminationReason") or ""
        reason = reason_value.strip() if isinstance(reason_value, str) else str(reason_value).strip()
        fully_idle = payload.get("fullyIdle", True)
        transcript_path = payload.get("transcriptPath", "")
        if error or reason in ERROR_REASONS:
            return (SOURCE, "error", f"Stop:{reason or 'error'}")
        if fully_idle is False:
            return (SOURCE, "running", f"Stop:{reason or 'bg_running'}")
        if detect_waiting_confirmation(transcript_path if isinstance(transcript_path, str) else ""):
            return (SOURCE, "confirm", f"Stop:{reason or 'confirm'}")
        return (SOURCE, "success", f"Stop:{reason or 'ok'}")
    return None


def decision_for(event_name: str, payload: object) -> dict:
    """Return the hook stdout decision object for an event (unchanged from macOS)."""
    event = str(event_name or "")
    if event == "PreToolUse":
        return {"decision": "allow"}
    if event == "Stop":
        return {"decision": "stop"}
    return {}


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
        return False  # hub answered but rejected; nothing else to do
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
    """Hook entry point: prints the decision JSON (always at least ``{}``) and returns 0."""
    args = _parse_args(argv)
    payload: dict = {}
    try:
        raw = _read_stdin()
        if raw.strip():
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                payload = parsed
    except Exception:
        payload = {}
    out: dict = {}
    try:
        event = payload.get("hookEventName") or payload.get("hook_event_name") or ""
        report = handle(event, payload)
        if report is not None:
            emit_led(report[1], report[2], hub_url=args.hub_url, timeout=args.timeout)
        out = decision_for(event, payload)
    except Exception:
        out = decision_for(str(payload.get("hookEventName") or payload.get("hook_event_name") or ""), payload)
        if not isinstance(out, dict):
            out = {}
    try:
        sys.stdout.write(json.dumps(out) + "\n")
        sys.stdout.flush()
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
