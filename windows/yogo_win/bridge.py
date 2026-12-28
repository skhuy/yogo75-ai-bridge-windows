"""YOGO AI Bridge -- Windows port.

Ported from the MIT-licensed macOS project *yogo75-ai-bridge*
(``Sources/YogoAIBridge/main.swift``).  Only the Python 3.10+ standard library
and ``ctypes`` are used; the process does not require administrator rights.

What this module does
---------------------
* A resident process installs a low-level keyboard hook
  (``WH_KEYBOARD_LL``) with ``SetWindowsHookExW`` and pumps messages with
  ``GetMessageW`` (see :mod:`yogo_win.wininput`).  Injected shortcuts go
  through ``SendInput`` and are tagged with ``dwExtraInfo`` so the hook ignores
  its own events.
* Every key event is classified against the current foreground process.  Only
  when an AI target (Antigravity / Codex) is in the foreground -- or a browser
  with a fresh, active AI web tab is in the foreground -- are the configured
  side keys acted upon / swallowed.  In every other application all keys pass
  through unchanged.

Key map (defaults, all overridable in ``rules.json`` under ``"windows"``)
------------------------------------------------------------------------
* top side key   : ``F13`` single key or ``Win+D``   -> ``topAction`` (voice)
* bottom side key: ``F14`` or ``PRTSC``               -> ``bottomAction``
  (``smart_send_or_stop``)
* knob           : ``VOLUME_UP`` / ``VOLUME_DOWN`` / ``VOLUME_MUTE``.  By
  default the knob is **not** intercepted (Windows keeps its normal volume
  behaviour) because no reliable Windows "step reasoning level" shortcut could
  be verified.  ``windows.knobUpKey`` / ``knobDownKey`` / ``knobMuteKey`` select
  the physical keys emitted by the knob, while ``windows.knobUpKeys`` /
  ``knobDownKeys`` / ``knobMuteKeys`` are the *chord sequences* sent when that
  key is pressed.  The verified Windows shortcut is only the model-selector
  toggle ``Ctrl+/``; navigation inside that popover was not verified, so any
  stepping sequence (for example ``["Ctrl+/", "Down", "Enter"]``) is an
  unverified user configuration: set it only after checking it in your own
  Antigravity/Codex build.  Leave the sequences empty to leave the system
  volume alone.  While a browser AI tab is focused the knob is never
  intercepted.

Win+D notes
-----------
``Win+D`` is the Windows "Show Desktop" chord, and the ATK HUB top key may be
programmed to send it.  Swallowing only the ``D`` would still open the Start
menu when ``Win`` is released, so the hook treats the whole chord:

* ``Win`` key-down is swallowed **only** when the foreground context is an AI
  target / active AI web tab and ``Win+D`` is bound.  In every other
  application it passes through untouched (normal Show Desktop).
* If ``D`` follows, the ``D`` down/up and the ``Win`` up are swallowed too and
  the top action fires.  The OS never sees any part of the chord.
* If any other key follows while ``Win`` is held (``Win+E``, ``Win+L``,
  ``Win+Shift+S`` ...), the swallowed ``Win`` plus that key are replayed via
  tagged ``SendInput`` events and the real key is swallowed, so Windows still
  receives the original combination.  Releasing ``Win`` without pressing
  another key replays a plain ``Win`` tap so the Start menu still opens.
* ``Win+D`` is only recognised as the trigger when no other modifier is held.

Other limitations (documented, not hidden)
------------------------------------------
* Antigravity on Windows is the JetSki/Electron UI.  Its default shortcuts
  below were verified in the locally installed ``Antigravity IDE`` bundle
  (``out/jetskiAgent/main.js``): voice ``Ctrl+M``, model selector ``Ctrl+/``,
  new conversation ``Ctrl+N``, conversation picker ``Ctrl+K``, sidebar
  ``Ctrl+B``, accept step ``Alt+Enter``, reject step
  ``Alt+Shift+Backspace``, cancel invocation ``Ctrl+D``.  ``side_question``
  (macOS ``Cmd+E``) has no verified Windows equivalent and is disabled unless
  configured.  The standalone ``Antigravity.exe`` hub app could not be verified
  the same way; both executables map to the same target and the shortcuts can
  be overridden per target in ``rules.json``.
* Codex is not installed on this machine.  Voice/stop/send/new_chat/... use the
  macOS defaults ported from Cmd to Ctrl; the macOS approve/reject actions were
  Accessibility clicks and have no verified keyboard equivalent, so they are
  disabled by default (configure ``windows.targets.codex.shortcuts`` to enable).
* ``approve`` / ``reject`` / ``side_question`` and knob stepping on targets
  without a verified shortcut degrade gracefully: they are skipped and logged.
* ``SendInput`` cannot inject into an elevated window from a non-elevated
  process (UIPI).  Antigravity/Codex run unelevated in normal use.
* The browser side keys are forwarded through the hub's ``POST /web-action``
  to the Chromium extension.  The extension (``browser-extension/content.js``)
  supports exactly ``voice`` and ``smart_send_or_stop``; any other configured
  action is logged and skipped in web mode.

CLI
---
``py -3 -m yogo_win.bridge run`` (default), ``--status``, ``--dump``,
``--test-action ACTION``, ``--dry-run``.  Run from the ``windows`` directory
(or put it on ``PYTHONPATH``); ``py -3 windows\\yogo_win\\bridge.py run`` also
works from the repository root.  Logs go to
``%LOCALAPPDATA%\\YogoAIBridge\\logs\\YogoAIBridge.log``; set ``YOGO_DATA_DIR``
to relocate the data directory, ``RULES_PATH`` to override the rules path and
``YOGO_HUB_URL`` to override the hub URL.  Rules are hot-reloaded when their
mtime/size changes.
"""
from __future__ import annotations

import argparse
import ctypes
import datetime as _datetime
import hashlib
import json
import logging
import os
import queue
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from logging.handlers import RotatingFileHandler
from types import MappingProxyType
from typing import Any, Callable, Mapping, Sequence

if __package__:
    from . import wininput
else:  # direct script execution: py -3 windows\\yogo_win\\bridge.py
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import wininput  # type: ignore[no-redef]

APP_NAME = "YogoAIBridge"
DEFAULT_HUB_URL = "http://127.0.0.1:17575"
STATUS_FILE_NAME = "bridge-status.json"
LOG_DIR_NAME = "logs"
LOG_FILE_NAME = "YogoAIBridge.log"
TARGET_IDS = ("antigravity", "codex")
#: Actions the browser extension's performAction() understands.
EXTENSION_ACTIONS = frozenset({"voice", "smart_send_or_stop"})
#: Shortcut slots that may be configured per target.
SHORTCUT_ACTIONS = (
    "voice",
    "send",
    "stop",
    "approve",
    "reject",
    "cancel",
    "new_chat",
    "switch_chat",
    "toggle_sidebar",
    "side_question",
    "toggle_model",
)
#: Named desktop actions ported from the macOS ``runNamedAction`` plus the
#: Windows-only knob helpers.
DESKTOP_ACTIONS = (
    "voice",
    "smart_send_or_stop",
    "approve",
    "reject",
    "cancel",
    "new_chat",
    "switch_chat",
    "toggle_sidebar",
    "side_question",
    "toggle_model",
    "step_up",
    "step_down",
    "knob_mute",
)
#: Hub states that mean "the AI is busy" for smart send/stop.  This follows
#: the Windows port brief; ``error`` is deliberately not treated as busy.
BUSY_STATES_FOR_STOP = frozenset({"running", "thinking", "confirm"})
#: How long a hub /health snapshot is trusted for web-focus routing.
HUB_HEALTH_MAX_AGE_S = 5.0
#: How long a keyboard-hook context snapshot may be used before keys pass through.
CONTEXT_MAX_AGE_S = 1.0
INSTANCE_STALE_S = 5.0
WIN_HOLD_TIMEOUT_S = 6.0
SUPPRESS_TTL_S = 30.0
DOWN_TTL_S = 300.0

DEFAULT_TOP_KEYS = ("F13", "Win+D")
DEFAULT_BOTTOM_KEYS = ("F14", "PRTSC")
DEFAULT_KNOB_UP_KEY = "VOLUME_UP"
DEFAULT_KNOB_DOWN_KEY = "VOLUME_DOWN"
DEFAULT_KNOB_MUTE_KEY = "VOLUME_MUTE"
DEFAULT_BROWSER_EXES = (
    "chrome.exe",
    "msedge.exe",
    "brave.exe",
    "chromium.exe",
    "vivaldi.exe",
    "opera.exe",
    "arc.exe",
    "ego.exe",
    "ego lite.exe",
    "egolite.exe",
    "ego_lite.exe",
)
#: Confirmed on this machine: %LOCALAPPDATA%\\Programs\\Antigravity\\Antigravity.exe
#: and %LOCALAPPDATA%\\Programs\\Antigravity IDE\\Antigravity IDE.exe.
DEFAULT_TARGET_EXES = {
    "antigravity": ("Antigravity.exe", "Antigravity IDE.exe"),
    "codex": ("Codex.exe", "Codex App.exe"),
}
#: Verified from the installed Antigravity IDE JetSki bundle and ported from the
#: macOS Cmd+... defaults.  ``None`` means "no verified keyboard shortcut".
DEFAULT_SHORTCUTS: dict[str, dict[str, str | None]] = {
    "antigravity": {
        "voice": "Ctrl+M",
        "send": "Enter",
        "stop": "Esc",
        "approve": "Alt+Enter",
        "reject": "Alt+Shift+Backspace",
        "cancel": "Ctrl+D",
        "new_chat": "Ctrl+N",
        "switch_chat": "Ctrl+K",
        "toggle_sidebar": "Ctrl+B",
        "side_question": None,
        "toggle_model": "Ctrl+/",
    },
    "codex": {
        "voice": "Ctrl+M",
        "send": "Enter",
        "stop": "Esc",
        "approve": None,
        "reject": None,
        "cancel": "Esc",
        "new_chat": "Ctrl+N",
        "switch_chat": "Ctrl+K",
        "toggle_sidebar": "Ctrl+B",
        "side_question": "Ctrl+E",
        "toggle_model": "Ctrl+/",
    },
}
DEFAULT_ACTIONS = {"top": "voice", "bottom": "smart_send_or_stop"}
DEFAULT_BUNDLES = {
    "antigravity": ("com.google.antigravity", "com.electron.antigravity-manager"),
    "codex": ("com.openai.codex",),
}
DEFAULT_WEB_BUNDLES = ("com.google.Chrome", "com.citrolabs.ego.lite")


# ===========================================================================
# Small helpers
# ===========================================================================

def utc_iso(epoch: float) -> str:
    """Format a POSIX timestamp as ISO-8601 UTC (used in logs/status)."""
    return _datetime.datetime.fromtimestamp(epoch, tz=_datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def normalize_hub_url(value: str | None) -> str:
    """Normalise a hub URL, tolerating ``127.0.0.1:17575`` style input."""
    text = (value or "").strip()
    if not text:
        return DEFAULT_HUB_URL
    if "://" not in text:
        text = "http://" + text
    return text.rstrip("/")


def resolve_data_dir(env: Mapping[str, str] | None = None) -> str:
    """Return the data directory: ``YOGO_DATA_DIR`` or ``%LOCALAPPDATA%\\YogoAIBridge``."""
    env = os.environ if env is None else env
    override = (env.get("YOGO_DATA_DIR") or "").strip()
    if override:
        return os.path.abspath(os.path.expanduser(override))
    base = env.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, APP_NAME)


def resolve_rules_path(data_dir: str | None = None, env: Mapping[str, str] | None = None) -> str:
    """Return the rules path: ``RULES_PATH`` or ``<data dir>\\rules.json``."""
    env = os.environ if env is None else env
    override = (env.get("RULES_PATH") or "").strip()
    if override:
        return os.path.abspath(os.path.expanduser(override))
    if data_dir is None:
        data_dir = resolve_data_dir(env)
    return os.path.join(data_dir, "rules.json")


def resolve_log_path(data_dir: str) -> str:
    """Return ``<data dir>\\logs\\YogoAIBridge.log``."""
    return os.path.join(data_dir, LOG_DIR_NAME, LOG_FILE_NAME)


def resolve_status_path(data_dir: str) -> str:
    """Return ``<data dir>\\bridge-status.json`` (heartbeat for --status)."""
    return os.path.join(data_dir, STATUS_FILE_NAME)


def resolve_hub_url(rules: "Rules | None" = None, env: Mapping[str, str] | None = None) -> str:
    """Hub URL precedence: ``YOGO_HUB_URL`` > ``windows.hubURL`` > ``webHubURL`` > default."""
    env = os.environ if env is None else env
    override = (env.get("YOGO_HUB_URL") or "").strip()
    if override:
        return normalize_hub_url(override)
    if rules is not None:
        if rules.windows.hub_url:
            return normalize_hub_url(rules.windows.hub_url)
        if rules.web_hub_url:
            return normalize_hub_url(rules.web_hub_url)
    return DEFAULT_HUB_URL


def setup_logging(log_path: str) -> logging.Logger:
    """Attach a rotating UTF-8 file handler to the bridge logger (stderr fallback)."""
    logger = logging.getLogger("yogo_win.bridge")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        try:
            handler.close()
        except Exception:
            pass
    formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s", "%Y-%m-%dT%H:%M:%S")
    file_handler: logging.Handler | None = None
    try:
        directory = os.path.dirname(log_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        file_handler = RotatingFileHandler(log_path, maxBytes=2_000_000, backupCount=3, encoding="utf-8")
    except Exception:
        file_handler = None
    if file_handler is None:
        file_handler = logging.StreamHandler(sys.stderr)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    return logger


# ===========================================================================
# Rules
# ===========================================================================

@dataclass(frozen=True)
class TargetRules:
    """One AI target: executable names (lower-case) and shortcut sequences."""

    target_id: str
    exe_names: tuple[str, ...]
    shortcuts: Mapping[str, tuple[str, ...] | None]


@dataclass(frozen=True)
class WindowsRules:
    """The parsed ``windows`` section of rules.json plus its defaults."""

    enabled: bool
    hub_url: str | None
    poll_interval_s: float
    hub_timeout_s: float
    web_focus_ttl_s: float
    targets: Mapping[str, TargetRules]
    aliases: Mapping[str, str]
    top_key_labels: tuple[str, ...]
    bottom_key_labels: tuple[str, ...]
    top_single: frozenset[int]
    bottom_single: frozenset[int]
    win_d_role: str | None
    knob_up_key_labels: tuple[str, ...]
    knob_down_key_labels: tuple[str, ...]
    knob_mute_key_labels: tuple[str, ...]
    knob_up_triggers: frozenset[int]
    knob_down_triggers: frozenset[int]
    knob_mute_triggers: frozenset[int]
    knob_up_sequence: tuple[str, ...]
    knob_down_sequence: tuple[str, ...]
    knob_mute_sequence: tuple[str, ...]
    browser_exes: frozenset[str]


@dataclass(frozen=True)
class Rules:
    """Effective bridge rules (macOS-compatible fields + parsed Windows overrides)."""

    raw: Mapping[str, Any]
    antigravity_bundle_ids: tuple[str, ...]
    codex_bundle_ids: tuple[str, ...]
    top_action: str
    bottom_action: str
    web_browser_bundle_ids: tuple[str, ...]
    web_hub_url: str | None
    windows: WindowsRules
    warnings: tuple[str, ...] = ()


def _warn(warnings: list[str], field_name: str, message: str) -> None:
    warnings.append(f"{field_name}: {message}")


def _str_tuple(value: Any, field_name: str, warnings: list[str], default: Sequence[str]) -> tuple[str, ...]:
    if value is None:
        return tuple(default)
    if isinstance(value, str):
        items: list[Any] = [value]
    elif isinstance(value, (list, tuple)):
        items = list(value)
    else:
        _warn(warnings, field_name, "expected a string or list of strings; using default")
        return tuple(default)
    out: list[str] = []
    for item in items:
        if isinstance(item, str) and item.strip():
            out.append(item.strip())
        else:
            _warn(warnings, field_name, f"ignoring entry {item!r}")
    return tuple(out)


def _exe_tuple(value: Any, field_name: str, warnings: list[str], default: Sequence[str]) -> tuple[str, ...]:
    names = _str_tuple(value, field_name, warnings, default)
    return tuple(os.path.basename(name).lower() for name in names if name.strip())


def _bool_value(value: Any, default: bool, field_name: str, warnings: list[str]) -> bool:
    if isinstance(value, bool):
        return value
    if value is not None:
        _warn(warnings, field_name, "expected true/false; using default")
    return default


def _number_value(
    value: Any, default: float, minimum: float, maximum: float, field_name: str, warnings: list[str]
) -> float:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _warn(warnings, field_name, "expected a number; using default")
        return default
    number = float(value)
    if number < minimum or number > maximum:
        clamped = min(max(number, minimum), maximum)
        _warn(warnings, field_name, f"value {number} is outside [{minimum}, {maximum}]; clamped to {clamped}")
        return clamped
    return number


def _text_value(value: Any, default: str, field_name: str, warnings: list[str]) -> str:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if value is not None:
        _warn(warnings, field_name, "expected a non-empty string; using default")
    return default


def _shortcut_sequence(value: Any, field_name: str, warnings: list[str]) -> tuple[str, ...] | None:
    """Validate one shortcut value; returns None for null/disabled, raises nothing."""
    if value is None:
        return None
    if isinstance(value, str):
        items: list[Any] = [value]
    elif isinstance(value, (list, tuple)):
        items = list(value)
    else:
        _warn(warnings, field_name, "expected a string, a list of strings or null; disabling the shortcut")
        return None
    if not items:
        _warn(warnings, field_name, "empty list disables the shortcut")
        return None
    out: list[str] = []
    for item in items:
        if not isinstance(item, str) or not item.strip():
            _warn(warnings, field_name, "shortcut entries must be non-empty strings; disabling the shortcut")
            return None
        try:
            wininput.parse_chord(item)
        except ValueError as exc:
            _warn(warnings, field_name, f"{exc}; disabling the shortcut")
            return None
        out.append(item.strip())
    return tuple(out)


def _chord_sequence(value: Any, field_name: str, warnings: list[str]) -> tuple[str, ...]:
    """Validate a knob chord sequence; any bad entry disables the whole sequence."""
    if value is None:
        return ()
    if isinstance(value, str):
        items: list[Any] = [value]
    elif isinstance(value, (list, tuple)):
        items = list(value)
    else:
        _warn(warnings, field_name, "expected a chord string or list of chord strings; knob action disabled")
        return ()
    out: list[str] = []
    for item in items:
        if not isinstance(item, str) or not item.strip():
            _warn(warnings, field_name, "entries must be non-empty strings; knob action disabled")
            return ()
        try:
            wininput.parse_chord(item)
        except ValueError as exc:
            _warn(warnings, field_name, f"{exc}; knob action disabled")
            return ()
        out.append(item.strip())
    return tuple(out)


def _binding_keys(
    cfg: Mapping[str, Any],
    field_name: str,
    defaults: Sequence[str],
    warnings: list[str],
) -> tuple[frozenset[int], tuple[str, ...], bool]:
    """Parse ``topKeys``/``bottomKeys`` -> (single VKs, labels, has Win+D)."""
    value = cfg.get(field_name)
    if value is None:
        entries: list[Any] = list(defaults)
    elif isinstance(value, str):
        entries = [value]
    elif isinstance(value, (list, tuple)):
        entries = list(value)
    else:
        _warn(warnings, field_name, "expected a string or list of strings; using default")
        entries = list(defaults)
    singles: set[int] = set()
    labels: list[str] = []
    has_win_d = False
    for entry in entries:
        if not isinstance(entry, str) or not entry.strip():
            _warn(warnings, field_name, f"ignoring entry {entry!r}")
            continue
        try:
            kind, vk = wininput.parse_binding(entry)
        except ValueError as exc:
            _warn(warnings, field_name, str(exc))
            continue
        if kind == "single":
            singles.add(vk)
            labels.append(entry.strip())
        else:
            if has_win_d:
                _warn(warnings, field_name, f"duplicate Win+D entry {entry!r} ignored")
                continue
            has_win_d = True
            labels.append(entry.strip())
    return frozenset(singles), tuple(labels), has_win_d


def _knob_trigger_keys(
    cfg: Mapping[str, Any], field_name: str, default_name: str, warnings: list[str]
) -> tuple[frozenset[int], tuple[str, ...]]:
    """Parse a physical knob key field (``knobUpKey`` etc.)."""
    value = cfg.get(field_name)
    if value is None:
        entries: list[Any] = [default_name]
    elif isinstance(value, str):
        entries = [value]
    elif isinstance(value, (list, tuple)):
        entries = list(value)
    else:
        _warn(warnings, field_name, "expected a string or list of strings; using default")
        entries = [default_name]
    keys: set[int] = set()
    labels: list[str] = []
    for entry in entries:
        if not isinstance(entry, str) or not entry.strip():
            _warn(warnings, field_name, f"ignoring entry {entry!r}")
            continue
        try:
            keys.add(wininput.parse_key_name(entry))
            labels.append(entry.strip())
        except ValueError as exc:
            _warn(warnings, field_name, str(exc))
    if not keys:
        _warn(warnings, field_name, f"no valid key; falling back to {default_name}")
        keys.add(wininput.parse_key_name(default_name))
        labels.append(default_name)
    return frozenset(keys), tuple(labels)


def _parse_windows_rules(cfg: Mapping[str, Any], warnings: list[str]) -> WindowsRules:
    enabled = _bool_value(cfg.get("enabled"), True, "windows.enabled", warnings)

    hub_url: str | None = None
    raw_hub = cfg.get("hubURL")
    if isinstance(raw_hub, str) and raw_hub.strip():
        hub_url = normalize_hub_url(raw_hub)
    elif raw_hub is not None:
        _warn(warnings, "windows.hubURL", "expected a non-empty string; ignoring")

    poll_interval_s = (
        _number_value(cfg.get("pollIntervalMs"), 1500.0, 300.0, 60000.0, "windows.pollIntervalMs", warnings) / 1000.0
    )
    hub_timeout_s = (
        _number_value(cfg.get("hubTimeoutMs"), 500.0, 50.0, 1000.0, "windows.hubTimeoutMs", warnings) / 1000.0
    )
    web_focus_ttl_s = _number_value(
        cfg.get("webFocusTtlSec"), 30.0, 1.0, 600.0, "windows.webFocusTtlSec", warnings
    )

    targets_cfg = cfg.get("targets")
    if targets_cfg is not None and not isinstance(targets_cfg, dict):
        _warn(warnings, "windows.targets", "expected an object; using defaults")
        targets_cfg = {}

    exe_lists: dict[str, list[str]] = {
        tid: [os.path.basename(name).lower() for name in DEFAULT_TARGET_EXES[tid]] for tid in TARGET_IDS
    }
    # Convenience top-level fields: windows.antigravityExeNames / codexExeNames.
    for tid, field_name in (("antigravity", "antigravityExeNames"), ("codex", "codexExeNames")):
        if field_name in cfg and cfg[field_name] is not None:
            exe_lists[tid] = list(
                _exe_tuple(cfg[field_name], f"windows.{field_name}", warnings, tuple(exe_lists[tid]))
            )

    shortcuts: dict[str, dict[str, tuple[str, ...] | None]] = {}
    for tid in TARGET_IDS:
        shortcuts[tid] = {}
        for name in SHORTCUT_ACTIONS:
            value = DEFAULT_SHORTCUTS[tid].get(name)
            shortcuts[tid][name] = (value,) if isinstance(value, str) else None

    for tid, tcfg in (targets_cfg or {}).items():
        if tid not in TARGET_IDS:
            _warn(warnings, f"windows.targets.{tid}", f"unknown target id (known: {', '.join(TARGET_IDS)})")
            continue
        if not isinstance(tcfg, dict):
            _warn(warnings, f"windows.targets.{tid}", "expected an object; ignored")
            continue
        if "exeNames" in tcfg and tcfg["exeNames"] is not None:
            exe_lists[tid] = list(
                _exe_tuple(tcfg["exeNames"], f"windows.targets.{tid}.exeNames", warnings, tuple(exe_lists[tid]))
            )
        raw_shortcuts = tcfg.get("shortcuts")
        if raw_shortcuts is None:
            continue
        if not isinstance(raw_shortcuts, dict):
            _warn(warnings, f"windows.targets.{tid}.shortcuts", "expected an object; ignored")
            continue
        for name, value in raw_shortcuts.items():
            if name not in SHORTCUT_ACTIONS:
                _warn(
                    warnings,
                    f"windows.targets.{tid}.shortcuts.{name}",
                    f"unknown shortcut (known: {', '.join(SHORTCUT_ACTIONS)})",
                )
                continue
            shortcuts[tid][name] = _shortcut_sequence(
                value, f"windows.targets.{tid}.shortcuts.{name}", warnings
            )

    target_rules = {
        tid: TargetRules(
            target_id=tid,
            exe_names=tuple(name for name in exe_lists[tid] if name.strip()),
            shortcuts=MappingProxyType(dict(shortcuts[tid])),
        )
        for tid in TARGET_IDS
    }

    aliases: dict[str, str] = {}
    raw_aliases = cfg.get("aliases")
    if raw_aliases is not None:
        if not isinstance(raw_aliases, dict):
            _warn(warnings, "windows.aliases", "expected an object mapping exe names to target ids; ignored")
        else:
            for exe, tid in raw_aliases.items():
                if not isinstance(exe, str) or not exe.strip() or not isinstance(tid, str):
                    _warn(warnings, "windows.aliases", f"ignoring entry {exe!r}: {tid!r}")
                    continue
                tid_norm = tid.strip().lower()
                if tid_norm not in TARGET_IDS:
                    _warn(warnings, "windows.aliases", f"ignoring {exe!r}: unknown target id {tid!r}")
                    continue
                aliases[os.path.basename(exe.strip()).lower()] = tid_norm

    top_single, top_labels, top_win = _binding_keys(cfg, "topKeys", DEFAULT_TOP_KEYS, warnings)
    bottom_single, bottom_labels, bottom_win = _binding_keys(cfg, "bottomKeys", DEFAULT_BOTTOM_KEYS, warnings)
    win_d_role: str | None = None
    if top_win:
        win_d_role = "top"
    if bottom_win:
        if win_d_role is None:
            win_d_role = "bottom"
        else:
            _warn(warnings, "windows.bottomKeys", "Win+D is already bound in topKeys; the duplicate is ignored")

    knob_up_triggers, knob_up_labels = _knob_trigger_keys(cfg, "knobUpKey", DEFAULT_KNOB_UP_KEY, warnings)
    knob_down_triggers, knob_down_labels = _knob_trigger_keys(
        cfg, "knobDownKey", DEFAULT_KNOB_DOWN_KEY, warnings
    )
    knob_mute_triggers, knob_mute_labels = _knob_trigger_keys(
        cfg, "knobMuteKey", DEFAULT_KNOB_MUTE_KEY, warnings
    )
    knob_up_sequence = _chord_sequence(cfg.get("knobUpKeys"), "windows.knobUpKeys", warnings)
    knob_down_sequence = _chord_sequence(cfg.get("knobDownKeys"), "windows.knobDownKeys", warnings)
    knob_mute_sequence = _chord_sequence(cfg.get("knobMuteKeys"), "windows.knobMuteKeys", warnings)

    browser_exes = frozenset(
        _exe_tuple(cfg.get("browserExeNames"), "windows.browserExeNames", warnings, DEFAULT_BROWSER_EXES)
    ) or frozenset(name.lower() for name in DEFAULT_BROWSER_EXES)

    return WindowsRules(
        enabled=enabled,
        hub_url=hub_url,
        poll_interval_s=poll_interval_s,
        hub_timeout_s=hub_timeout_s,
        web_focus_ttl_s=web_focus_ttl_s,
        targets=MappingProxyType(target_rules),
        aliases=MappingProxyType(aliases),
        top_key_labels=top_labels,
        bottom_key_labels=bottom_labels,
        top_single=top_single,
        bottom_single=bottom_single,
        win_d_role=win_d_role,
        knob_up_key_labels=knob_up_labels,
        knob_down_key_labels=knob_down_labels,
        knob_mute_key_labels=knob_mute_labels,
        knob_up_triggers=knob_up_triggers,
        knob_down_triggers=knob_down_triggers,
        knob_mute_triggers=knob_mute_triggers,
        knob_up_sequence=knob_up_sequence,
        knob_down_sequence=knob_down_sequence,
        knob_mute_sequence=knob_mute_sequence,
        browser_exes=browser_exes,
    )


def load_rules_from_dict(data: Any) -> Rules:
    """Build :class:`Rules` from a decoded rules.json object.

    macOS fields are preserved (and used where the original used them, e.g.
    ``topAction``/``bottomAction``/``webBrowserBundleIDs``/``webHubURL``).
    Windows overrides live under ``"windows"``.  Bad individual entries are
    ignored with a warning; only a non-object root raises ``ValueError``.
    """
    if not isinstance(data, dict):
        raise ValueError("rules file must contain a JSON object")
    warnings: list[str] = []
    raw = dict(data)

    antigravity_bundles = _str_tuple(
        data.get("antigravityBundleIDs"), "antigravityBundleIDs", warnings, DEFAULT_BUNDLES["antigravity"]
    )
    codex_bundles = _str_tuple(
        data.get("codexBundleIDs"), "codexBundleIDs", warnings, DEFAULT_BUNDLES["codex"]
    )
    top_action = _text_value(data.get("topAction"), DEFAULT_ACTIONS["top"], "topAction", warnings).lower()
    bottom_action = _text_value(
        data.get("bottomAction"), DEFAULT_ACTIONS["bottom"], "bottomAction", warnings
    ).lower()
    web_bundles = _str_tuple(
        data.get("webBrowserBundleIDs"), "webBrowserBundleIDs", warnings, DEFAULT_WEB_BUNDLES
    )
    web_hub_url: str | None = None
    raw_web_hub = data.get("webHubURL")
    if isinstance(raw_web_hub, str) and raw_web_hub.strip():
        web_hub_url = normalize_hub_url(raw_web_hub)
    elif raw_web_hub is not None:
        _warn(warnings, "webHubURL", "expected a non-empty string; ignoring")

    windows_cfg = data.get("windows")
    if windows_cfg is None:
        windows_cfg = {}
    elif not isinstance(windows_cfg, dict):
        _warn(warnings, "windows", "expected an object; using Windows defaults")
        windows_cfg = {}
    windows = _parse_windows_rules(windows_cfg, warnings)

    return Rules(
        raw=MappingProxyType(raw),
        antigravity_bundle_ids=antigravity_bundles,
        codex_bundle_ids=codex_bundles,
        top_action=top_action,
        bottom_action=bottom_action,
        web_browser_bundle_ids=web_bundles,
        web_hub_url=web_hub_url,
        windows=windows,
        warnings=tuple(warnings),
    )


def default_rules() -> Rules:
    """Rules used when no rules.json exists (macOS defaults + Windows overrides)."""
    return load_rules_from_dict({})


class RulesManager:
    """Loads rules.json, keeps the last good rules and hot-reloads on mtime/size change."""

    def __init__(self, path: str, log: logging.Logger | None = None):
        self.path = path
        self._log = log
        self._lock = threading.Lock()
        self._rules = default_rules()
        self._sig: tuple[int, int, bytes] | None = None
        self._mtime_ns: int | None = None
        self._loaded_from_file = False
        self._error: str | None = None
        self._last_logged_error: str | None = None
        self.refresh(force=True)

    # -- logging helpers ---------------------------------------------------
    def _info(self, message: str, *args: Any) -> None:
        if self._log is not None:
            self._log.info(message, *args)

    def _warning(self, message: str, *args: Any) -> None:
        if self._log is not None:
            self._log.warning(message, *args)

    # -- public API --------------------------------------------------------
    def current(self) -> Rules:
        """Return the last successfully loaded rules (defaults before first load)."""
        with self._lock:
            return self._rules

    def refresh(self, force: bool = False) -> bool:
        """Re-read the rules file if its signature changed; returns True when reloaded."""
        try:
            stat = os.stat(self.path)
        except FileNotFoundError:
            with self._lock:
                if self._sig is not None:
                    self._sig = None
                    self._error = "rules file not found; keeping last loaded rules"
            return False
        except OSError as exc:
            with self._lock:
                self._error = f"{type(exc).__name__}: {exc}"
                previous = self._last_logged_error
                self._last_logged_error = self._error
            if previous != self._error:
                self._warning("Cannot stat rules file %s: %s", self.path, exc)
            return False

        try:
            with open(self.path, "rb") as handle:
                raw = handle.read()
        except FileNotFoundError:
            with self._lock:
                if self._sig is not None:
                    self._sig = None
                    self._error = "rules file not found; keeping last loaded rules"
            return False
        except OSError as exc:
            with self._lock:
                self._error = f"{type(exc).__name__}: {exc}"
                previous = self._last_logged_error
                self._last_logged_error = self._error
            if previous != self._error:
                self._warning("Cannot read rules file %s: %s", self.path, exc)
            return False

        # Include a content digest: on Windows the filesystem timestamp
        # granularity can be coarse enough that two same-size edits within one
        # tick share the same (mtime, size) signature, so mtime/size alone can
        # miss a rapid hot-reload.
        signature = (int(stat.st_mtime_ns), int(stat.st_size), hashlib.sha256(raw).digest())
        with self._lock:
            if not force and signature == self._sig:
                return False
        try:
            data = json.loads(raw.decode("utf-8-sig"))
            rules = load_rules_from_dict(data)
        except Exception as exc:  # invalid JSON, decoding problems, non-object root
            message = f"{type(exc).__name__}: {exc}"
            with self._lock:
                self._error = message
                self._sig = signature  # retry only after the file changes again
                should_log = self._last_logged_error != message
                self._last_logged_error = message
            if should_log:
                self._warning("Failed to load rules %s (%s); keeping previous rules", self.path, message)
            return False

        with self._lock:
            self._rules = rules
            self._sig = signature
            self._mtime_ns = int(stat.st_mtime_ns)
            self._loaded_from_file = True
            self._error = None
            self._last_logged_error = None
        self._info(
            "Reloaded rules from %s (mtime=%s, warnings=%d)",
            self.path,
            utc_iso(stat.st_mtime),
            len(rules.warnings),
        )
        for warning in rules.warnings:
            self._warning("rules warning: %s", warning)
        return True

    def info(self) -> dict:
        """Describe the currently loaded rules for --status/--dump/status file."""
        with self._lock:
            settings = {
                "path": self.path,
                "loadedFromFile": self._loaded_from_file,
                "mtime": utc_iso(self._mtime_ns / 1_000_000_000) if self._mtime_ns else None,
                "error": self._error,
                "warnings": list(self._rules.warnings),
            }
        return settings


# ===========================================================================
# Context, bindings and the pure key-routing state machine
# ===========================================================================

@dataclass(frozen=True)
class HookContext:
    """Immutable foreground context snapshot read by the hook (no I/O in the callback)."""

    ai_kind: str | None = None
    web_active: bool = False
    exe: str = ""
    pid: int = 0
    title: str = ""
    updated: float = 0.0

    @property
    def actionable(self) -> bool:
        """True when the bridge is allowed to intercept keys in this context."""
        return bool(self.ai_kind or self.web_active)


@dataclass(frozen=True)
class KeyBindings:
    """Key routing table derived from :class:`Rules`."""

    top_single: frozenset[int] = frozenset()
    bottom_single: frozenset[int] = frozenset()
    knob_up_triggers: frozenset[int] = frozenset()
    knob_down_triggers: frozenset[int] = frozenset()
    knob_mute_triggers: frozenset[int] = frozenset()
    knob_up_enabled: bool = False
    knob_down_enabled: bool = False
    knob_mute_enabled: bool = False
    win_d_role: str | None = None
    top_action: str = "voice"
    bottom_action: str = "smart_send_or_stop"
    web_top_action: str | None = "voice"
    web_bottom_action: str | None = "smart_send_or_stop"


@dataclass
class RouteResult:
    """What the Win32 hook should do with one event.

    ``events`` entries are tuples interpreted by the hook adapter:

    * ``("desktop_action", action)``  -- enqueue a desktop action for the worker
    * ``("web_action", action)``      -- enqueue a hub /web-action POST
    * ``("inject_key", vk, is_down)`` -- tagged SendInput replay (Win+D handling)
    * ``("tap_key", vk)``             -- tagged win down+up (Win-alone emulation)
    * ``("log", message)``            -- informational log line
    """

    swallow: bool = False
    events: list[tuple] = field(default_factory=list)


def build_key_bindings(rules: Rules) -> KeyBindings:
    """Translate effective rules into the router's immutable lookup tables."""
    windows = rules.windows
    if not windows.enabled:
        return KeyBindings()
    top_action = rules.top_action.strip().lower() or DEFAULT_ACTIONS["top"]
    bottom_action = rules.bottom_action.strip().lower() or DEFAULT_ACTIONS["bottom"]
    return KeyBindings(
        top_single=windows.top_single,
        bottom_single=windows.bottom_single,
        knob_up_triggers=windows.knob_up_triggers,
        knob_down_triggers=windows.knob_down_triggers,
        knob_mute_triggers=windows.knob_mute_triggers,
        knob_up_enabled=bool(windows.knob_up_sequence),
        knob_down_enabled=bool(windows.knob_down_sequence),
        knob_mute_enabled=bool(windows.knob_mute_sequence),
        win_d_role=windows.win_d_role,
        top_action=top_action,
        bottom_action=bottom_action,
        web_top_action=top_action if top_action in EXTENSION_ACTIONS else None,
        web_bottom_action=bottom_action if bottom_action in EXTENSION_ACTIONS else None,
    )


def match_target(rules: Rules, exe_name: str) -> str | None:
    """Map an executable basename to ``"antigravity"`` / ``"codex"`` / ``None``.

    ``windows.aliases`` takes precedence over the per-target ``exeNames``.
    Matching is case-insensitive and only uses the basename.
    """
    if not isinstance(exe_name, str) or not exe_name.strip():
        return None
    name = os.path.basename(exe_name.strip()).lower()
    if not name:
        return None
    alias = rules.windows.aliases.get(name)
    if alias in TARGET_IDS:
        return alias
    for target_id in TARGET_IDS:
        if name in rules.windows.targets[target_id].exe_names:
            return target_id
    return None


def is_browser_exe(rules: Rules, exe_name: str) -> bool:
    """True when the exe is one of the configured browser executables."""
    if not isinstance(exe_name, str) or not exe_name.strip():
        return False
    return os.path.basename(exe_name.strip()).lower() in rules.windows.browser_exes


def resolve_shortcut(rules: Rules, target: str, shortcut_key: str) -> tuple[str, ...] | None:
    """Return the chord sequence for a target shortcut slot, or None if disabled."""
    target_rules = rules.windows.targets.get(target)
    if target_rules is None:
        return None
    sequence = target_rules.shortcuts.get(shortcut_key)
    return tuple(sequence) if sequence else None


def decide_smart_action(health: Any, target: str) -> str:
    """Return ``"stop"`` when busy, otherwise ``"send"``.

    Busy follows the port brief: hub ``resolved`` in running/thinking/confirm,
    or the foreground target's own source in one of those states (guards against
    arbitration by another source hiding the desktop app's busy state).
    """
    if not isinstance(health, dict):
        return "send"
    resolved = str(health.get("resolved") or "").strip().lower()
    if resolved in BUSY_STATES_FOR_STOP:
        return "stop"
    sources = health.get("sources")
    if isinstance(sources, dict) and isinstance(target, str):
        info = sources.get(target)
        if isinstance(info, dict) and str(info.get("state") or "").strip().lower() in BUSY_STATES_FOR_STOP:
            return "stop"
    return "send"


class KeyRouter:
    """Pure state machine deciding whether a keyboard event is swallowed.

    It performs no I/O and never calls Win32, which keeps the low-level hook
    callback fast and makes the whole Win+D / repeat / modifier behaviour unit
    testable without installing a hook.  One instance is used from the hook
    thread only (non-reentrant).

    Swallow rules:

    * AI target foreground: configured top/bottom single keys and enabled knob
      keys are swallowed; repeats are swallowed without re-firing.
    * Browser foreground with a fresh active AI web tab: only top/bottom keys
      are swallowed (knob always passes through).
    * Everything else: every key passes through untouched.
    * Win+D is handled as a chord as documented in the module docstring.
    """

    def __init__(self, bindings: KeyBindings | None = None):
        self.bindings = bindings or KeyBindings()
        self._win_vk = 0
        self._win_mode = ""  # "" | "swallowed" | "replayed"
        self._win_started = 0.0
        self._win_consumed = False
        self._trigger_down = False
        self._replayed: set[int] = set()
        self._down: dict[int, float] = {}
        self._suppress: dict[int, float] = {}
        self._suppress_win_trigger: dict[int, float] = {}
        self._last_cleanup = 0.0

    # -- housekeeping ------------------------------------------------------
    def update_bindings(self, bindings: KeyBindings) -> None:
        """Swap the routing table (hot reload); in-flight key state is kept."""
        self.bindings = bindings

    def reset(self) -> None:
        """Forget all held-key/Win state (used on shutdown or in tests)."""
        self._reset_win()
        self._down.clear()
        self._suppress.clear()
        self._suppress_win_trigger.clear()

    def _reset_win(self) -> None:
        self._win_vk = 0
        self._win_mode = ""
        self._win_started = 0.0
        self._win_consumed = False
        self._trigger_down = False
        self._replayed.clear()

    def _cleanup(self, now: float) -> None:
        if now - self._last_cleanup < 5.0:
            return
        self._last_cleanup = now
        if self._win_vk and now - self._win_started > WIN_HOLD_TIMEOUT_S:
            self._reset_win()
        for table in (self._suppress, self._suppress_win_trigger):
            for vk in [key for key, ts in table.items() if now - ts > SUPPRESS_TTL_S]:
                table.pop(vk, None)
        for vk in [key for key, ts in self._down.items() if now - ts > DOWN_TTL_S]:
            self._down.pop(vk, None)

    # -- predicates --------------------------------------------------------
    def _modifiers_down(self) -> bool:
        modifiers = (
            wininput.VK_LCONTROL,
            wininput.VK_RCONTROL,
            wininput.VK_LMENU,
            wininput.VK_RMENU,
            wininput.VK_LSHIFT,
            wininput.VK_RSHIFT,
            wininput.VK_CONTROL,
            wininput.VK_MENU,
            wininput.VK_SHIFT,
        )
        return any(vk in self._down for vk in modifiers)

    def _replay_key(self, vk: int, now: float, result: RouteResult) -> None:
        """Pass the held Win and ``vk`` to Windows via tagged events; swallow the real key."""
        if self._win_mode != "swallowed":
            return
        self._win_mode = "replayed"
        self._replayed.add(vk)
        self._down[vk] = now
        result.events.append(("inject_key", self._win_vk, True))
        result.events.append(("inject_key", vk, True))
        result.swallow = True

    # -- public entry point ------------------------------------------------
    def handle(self, vk: int, is_down: bool, now: float, ctx: HookContext) -> RouteResult:
        """Classify one physical keyboard event (injected events are filtered by the caller)."""
        result = RouteResult()
        self._cleanup(now)
        if is_down:
            self._on_key_down(int(vk), now, ctx, result)
        else:
            self._on_key_up(int(vk), now, result)
        return result

    # -- key down ----------------------------------------------------------
    def _on_key_down(self, vk: int, now: float, ctx: HookContext, result: RouteResult) -> None:
        bindings = self.bindings

        if vk in (wininput.VK_LWIN, wininput.VK_RWIN):
            if self._win_vk:
                if vk == self._win_vk:
                    result.swallow = True  # autorepeat of the Win key we hold
                else:
                    self._replay_key(vk, now, result)
                return
            if bindings.win_d_role is not None and ctx.actionable:
                # Only arm Win capturing when the foreground is actionable.
                self._win_vk = vk
                self._win_mode = "swallowed"
                self._win_started = now
                self._win_consumed = False
                self._trigger_down = False
                self._replayed.clear()
                result.swallow = True
                return
            self._down[vk] = now
            return

        if vk in self._suppress_win_trigger:
            # Autorepeat of D while it is still held from a consumed Win+D.
            self._down[vk] = now
            result.swallow = True
            return

        if self._win_vk:
            if self._win_mode == "swallowed":
                if (
                    vk == wininput.WIN_D_VK
                    and not self._win_consumed
                    and vk not in self._down
                    and not self._modifiers_down()
                    and ctx.actionable
                ):
                    self._win_consumed = True
                    self._trigger_down = True
                    self._suppress_win_trigger[vk] = now
                    self._down[vk] = now
                    result.swallow = True
                    self._emit_role(bindings.win_d_role or "top", ctx, result)
                    return
                self._replay_key(vk, now, result)
                return
            # Win was already replayed to Windows; it knows Win is held.
            if vk in self._replayed:
                result.swallow = True
                return
            self._down[vk] = now
            return

        first_press = vk not in self._down
        self._down[vk] = now
        role: str | None = None
        if ctx.ai_kind:
            if vk in bindings.top_single:
                role = "top"
            elif vk in bindings.bottom_single:
                role = "bottom"
            elif bindings.knob_up_enabled and vk in bindings.knob_up_triggers:
                role = "knob_up"
            elif bindings.knob_down_enabled and vk in bindings.knob_down_triggers:
                role = "knob_down"
            elif bindings.knob_mute_enabled and vk in bindings.knob_mute_triggers:
                role = "knob_mute"
        elif ctx.web_active:
            if vk in bindings.top_single:
                role = "top"
            elif vk in bindings.bottom_single:
                role = "bottom"
        if role is None:
            return
        result.swallow = True
        self._suppress[vk] = now
        if first_press:
            self._emit_role(role, ctx, result)

    def _emit_role(self, role: str, ctx: HookContext, result: RouteResult) -> None:
        bindings = self.bindings
        if role in ("top", "bottom"):
            if ctx.ai_kind:
                action = bindings.top_action if role == "top" else bindings.bottom_action
                result.events.append(("desktop_action", action))
                return
            if ctx.web_active:
                action = bindings.web_top_action if role == "top" else bindings.web_bottom_action
                if action:
                    result.events.append(("web_action", action))
                else:
                    result.events.append(
                        ("log", f"web {role} action is not supported by the browser extension; ignored")
                    )
            return
        if role == "knob_up":
            result.events.append(("desktop_action", "step_up"))
        elif role == "knob_down":
            result.events.append(("desktop_action", "step_down"))
        elif role == "knob_mute":
            result.events.append(("desktop_action", "knob_mute"))

    # -- key up ------------------------------------------------------------
    def _on_key_up(self, vk: int, now: float, result: RouteResult) -> None:
        self._down.pop(vk, None)
        if vk in (wininput.VK_LWIN, wininput.VK_RWIN):
            if self._win_vk == vk:
                if self._win_mode == "swallowed":
                    result.swallow = True
                    if not self._win_consumed:
                        # Win was tapped alone: replay a tagged Win tap (Start menu).
                        result.events.append(("tap_key", vk))
                    # When consumed, the Win up is swallowed as part of Win+D.
                # When replayed, the real Win up must pass through to release the
                # injected Win down that Windows is holding.
                self._reset_win()
            return
        if vk in self._suppress_win_trigger:
            # D released while/after the consumed Win+D chord.
            result.swallow = True
            self._suppress_win_trigger.pop(vk, None)
            self._trigger_down = False
            return
        if vk in self._suppress:
            result.swallow = True
            self._suppress.pop(vk, None)
            return
        self._replayed.discard(vk)


# ===========================================================================
# Hub client & pure decision helpers
# ===========================================================================

_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _http_json(
    request: urllib.request.Request, timeout: float, limit: int
) -> tuple[dict | None, str]:
    """Open a request (no proxy) and decode a JSON object; returns (data, error)."""
    try:
        with _NO_PROXY.open(request, timeout=max(0.05, float(timeout))) as response:
            raw = response.read(limit)
        data = json.loads(raw.decode("utf-8", "replace")) if raw.strip() else {}
        if not isinstance(data, dict):
            return None, "response is not a JSON object"
        return data, ""
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read(300).decode("utf-8", "replace")
        except Exception:
            pass
        return None, f"HTTP {exc.code}" + (f": {detail}" if detail else "")
    except Exception as exc:  # URLError, timeout, bad JSON, connection reset ...
        return None, f"{type(exc).__name__}: {exc}"


def fetch_health(hub_url: str, timeout: float = 0.5) -> tuple[dict | None, str]:
    """GET ``<hub>/health`` with a short timeout; returns (snapshot, error)."""
    request = urllib.request.Request(
        normalize_hub_url(hub_url) + "/health",
        headers={"Accept": "application/json", "Cache-Control": "no-store"},
        method="GET",
    )
    return _http_json(request, timeout, 1_048_576)


def post_web_action(hub_url: str, action: str, timeout: float = 0.5) -> tuple[dict | None, str]:
    """POST ``<hub>/web-action`` ``{"action": action}`` (same wire format as the macOS app)."""
    body = json.dumps({"action": action}).encode("utf-8")
    request = urllib.request.Request(
        normalize_hub_url(hub_url) + "/web-action",
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    return _http_json(request, timeout, 262_144)


@dataclass(frozen=True)
class WebFocusState:
    """Result of evaluating the hub's ``webFocus`` against the foreground browser."""

    active: bool
    site: str = ""
    ts: float = 0.0
    reason: str = ""


def evaluate_web_focus(
    health: Any,
    now_epoch: float,
    hub_age_s: float | None,
    ttl_s: float = 30.0,
    mode: str | None = None,
) -> WebFocusState:
    """Decide whether an AI browser tab is focused, mirroring the macOS 30 s freshness check.

    ``hub_age_s`` is the age (monotonic) of the last successful /health poll, or
    ``None`` when there has been no successful poll.  A stale hub snapshot, a
    paused/desktop-only linkage mode or a stale/inactive ``webFocus`` all disable
    web routing.
    """
    if not isinstance(health, dict):
        return WebFocusState(False, reason="no_health")
    if hub_age_s is None or hub_age_s > HUB_HEALTH_MAX_AGE_S:
        return WebFocusState(False, reason="hub_poll_stale")
    if mode is None:
        hub_config = health.get("hubConfig")
        mode = hub_config.get("linkageMode") if isinstance(hub_config, dict) else None
    if mode in ("paused", "desktop_only"):
        return WebFocusState(False, reason="linkage_mode")
    focus = health.get("webFocus")
    if not isinstance(focus, dict) or not focus.get("active"):
        return WebFocusState(False, reason="inactive")
    site = str(focus.get("site") or "")
    try:
        ts = float(focus.get("ts") or 0.0)
    except (TypeError, ValueError):
        ts = 0.0
    age = now_epoch - ts
    if ts <= 0.0 or age < -5.0 or age > ttl_s:
        return WebFocusState(False, site=site, ts=ts, reason="stale")
    return WebFocusState(True, site=site, ts=ts, reason="ok")


def extension_supports_action(action: str) -> bool:
    """True for the two actions implemented by ``browser-extension/content.js``."""
    return isinstance(action, str) and action.strip().lower() in EXTENSION_ACTIONS


# ===========================================================================
# Action execution
# ===========================================================================

class ActionExecutor:
    """Executes desktop actions via an injected sender and web actions via the hub.

    All dependencies are injected so tests can use a fake sender and hub client.
    Named actions ported from macOS ``runNamedAction`` send configurable
    keyboard shortcuts; AX-click-only actions without a verified shortcut return
    ``ok=False, error="not_configured"`` instead of guessing.
    """

    def __init__(
        self,
        rules_provider: Callable[[], Rules],
        health_provider: Callable[[], dict | None],
        sender,
        web_post: Callable[[str, str, float], tuple[dict | None, str]] | None,
        logger: logging.Logger | None,
        dry_run: bool = False,
    ):
        self._rules_provider = rules_provider
        self._health_provider = health_provider
        self._sender = sender
        self._web_post = web_post
        self._log = logger
        self.dry_run = bool(dry_run)

    # -- shared helpers ----------------------------------------------------
    def _release_plan(
        self, rules: Rules, target: str, action: str
    ) -> tuple[tuple[str, ...] | None, str, str, dict]:
        """Return (sequence, error, message, extra) for a desktop action."""
        windows = rules.windows
        if action == "step_up":
            sequence = windows.knob_up_sequence
            if not sequence:
                return (
                    None,
                    "not_configured",
                    "knob stepping is disabled by default on Windows (system volume is kept); "
                    "set windows.knobUpKeys to a chord sequence such as [\"Ctrl+/\", \"Down\", \"Enter\"] "
                    "after verifying it in your Antigravity/Codex build",
                    {},
                )
            return tuple(sequence), "", "", {}
        if action == "step_down":
            sequence = windows.knob_down_sequence
            if not sequence:
                return (
                    None,
                    "not_configured",
                    "knob stepping is disabled by default on Windows (system volume is kept); "
                    "set windows.knobDownKeys to a chord sequence such as [\"Ctrl+/\", \"Up\", \"Enter\"] "
                    "after verifying it in your Antigravity/Codex build",
                    {},
                )
            return tuple(sequence), "", "", {}
        if action == "knob_mute":
            sequence = windows.knob_mute_sequence
            if not sequence:
                return (
                    None,
                    "not_configured",
                    "knob mute interception is disabled by default; set windows.knobMuteKeys to a chord "
                    "sequence (for example [\"Ctrl+/\"] to toggle the model selector) to enable it",
                    {},
                )
            return tuple(sequence), "", "", {}
        if action == "smart_send_or_stop":
            health = self._health_provider() if self._health_provider else None
            decision = decide_smart_action(health, target)
            key_name = "stop" if decision == "stop" else "send"
            resolved = health.get("resolved") if isinstance(health, dict) else None
            extra = {"decision": decision, "resolved": resolved}
            sequence = resolve_shortcut(rules, target, key_name)
            if not sequence:
                return None, "not_configured", f"no '{key_name}' shortcut is configured for {target}", extra
            return sequence, "", "", extra
        if action in SHORTCUT_ACTIONS:
            sequence = resolve_shortcut(rules, target, action)
            if not sequence:
                return (
                    None,
                    "not_configured",
                    f"'{action}' has no verified keyboard shortcut for {target} on Windows; "
                    f"configure windows.targets.{target}.shortcuts.{action} if you know one",
                    {},
                )
            return sequence, "", "", {}
        return None, "unknown_action", f"unknown desktop action: {action!r}", {}

    # -- public API --------------------------------------------------------
    def run_desktop(self, action: str, target: str) -> dict:
        """Execute a desktop action against the foreground AI target and report the result."""
        action = str(action or "").strip().lower()
        result: dict[str, Any] = {
            "ok": False,
            "action": action,
            "target": target,
            "via": "desktop",
            "dryRun": self.dry_run,
            "sent": False,
        }
        rules = self._rules_provider()
        if target not in TARGET_IDS:
            result.update(error="unknown_target", message=f"unknown or missing target: {target!r}")
            return result
        sequence, error, message, extra = self._release_plan(rules, target, action)
        result.update(extra)
        if sequence is None:
            result.update(error=error, message=message)
            return result
        result["shortcut"] = list(sequence)
        joined = " then ".join(sequence)
        if self.dry_run:
            result.update(ok=True, message=f"dry-run: would send {joined} to {target}")
            return result
        if self._sender is None:
            result.update(error="sender_unavailable", message="keyboard injection is unavailable")
            return result
        try:
            ok, send_message = self._sender.send_sequence(list(sequence))
        except Exception as exc:
            ok, send_message = False, f"{type(exc).__name__}: {exc}"
        result.update(ok=bool(ok), sent=bool(ok), message=send_message or f"sent {joined}")
        if not ok:
            result["error"] = "send_failed"
        return result

    def run_web(self, action: str) -> dict:
        """Forward an extension action to the hub (``POST /web-action``)."""
        action = str(action or "").strip().lower()
        result: dict[str, Any] = {
            "ok": False,
            "action": action,
            "via": "web",
            "dryRun": self.dry_run,
            "sent": False,
        }
        if action not in EXTENSION_ACTIONS:
            result.update(
                error="unsupported_action",
                message=f"the browser extension supports only: {', '.join(sorted(EXTENSION_ACTIONS))}",
            )
            return result
        if self.dry_run:
            result.update(ok=True, message=f"dry-run: would POST /web-action action={action}")
            return result
        if self._web_post is None:
            result.update(error="hub_client_unavailable", message="no hub client is configured")
            return result
        rules = self._rules_provider()
        hub_url = resolve_hub_url(rules)
        data, error = self._web_post(hub_url, action, rules.windows.hub_timeout_s)
        if data is None:
            result.update(error="hub_unreachable", message=error or "no response from hub")
            return result
        ok = bool(data.get("ok"))
        result.update(
            ok=ok,
            sent=ok,
            response=data,
            message="queued for the browser extension" if ok else str(data.get("error") or "hub rejected the action"),
        )
        if not ok:
            result["error"] = "hub_rejected"
        return result


# ===========================================================================
# Runtime state, worker and monitor threads
# ===========================================================================

def foreground_dict(fg: wininput.ForegroundInfo) -> dict:
    """JSON-friendly foreground window snapshot."""
    return {"hwnd": int(fg.hwnd), "pid": int(fg.pid), "exe": fg.exe, "path": fg.path, "title": fg.title}


class RuntimeState:
    """Thread-safe runtime information shared by the hook thread and workers."""

    def __init__(self, rules_manager: RulesManager, dry_run: bool = False):
        self._lock = threading.RLock()
        self.rules_manager = rules_manager
        self.dry_run = bool(dry_run)
        self.pid = os.getpid()
        self.started_at_epoch = time.time()
        self.rules: Rules = rules_manager.current()
        self.foreground = wininput.ForegroundInfo()
        self.target: str | None = None
        self.is_browser = False
        self.health: dict | None = None
        self.health_error = ""
        self.hub_url = resolve_hub_url(self.rules)
        self.last_hub_ok_mono = 0.0
        self.last_hub_poll_mono = 0.0
        self.web = WebFocusState(False)
        self._context: HookContext | None = None
        self.action_counts: dict[str, int] = {}
        self._rebuild_context_locked()

    # -- updates -----------------------------------------------------------
    def apply_rules(self, rules: Rules) -> None:
        with self._lock:
            self.rules = rules
            self._rebuild_context_locked()

    def update_foreground(self, fg: wininput.ForegroundInfo | None, now_mono: float) -> None:
        with self._lock:
            self.foreground = fg or wininput.ForegroundInfo()
            self.target = match_target(self.rules, self.foreground.exe)
            self.is_browser = is_browser_exe(self.rules, self.foreground.exe)
            self._rebuild_context_locked(now_mono)

    def update_health(self, health: dict | None, error: str, hub_url: str, now_mono: float) -> None:
        with self._lock:
            self.health = health
            self.health_error = error or ""
            self.hub_url = hub_url
            self.last_hub_poll_mono = now_mono
            if health is not None:
                self.last_hub_ok_mono = now_mono
            self._rebuild_context_locked(now_mono)

    def _rebuild_context_locked(self, now_mono: float | None = None) -> None:
        now_mono = time.monotonic() if now_mono is None else now_mono
        health = self.health
        hub_age = (now_mono - self.last_hub_ok_mono) if (health is not None and self.last_hub_ok_mono > 0) else None
        self.web = evaluate_web_focus(
            health, time.time(), hub_age, self.rules.windows.web_focus_ttl_s
        ) if health is not None else WebFocusState(False, reason="no_health")
        ai_kind = self.target if self.target in TARGET_IDS else None
        web_active = bool(ai_kind is None and self.is_browser and self.web.active)
        fg = self.foreground
        self._context = HookContext(
            ai_kind=ai_kind,
            web_active=web_active,
            exe=fg.exe,
            pid=fg.pid,
            title=fg.title,
            updated=now_mono,
        )

    # -- reads used by hook/worker -----------------------------------------
    def context_for_hook(self) -> HookContext | None:
        return self._context

    def rules_snapshot(self) -> Rules:
        with self._lock:
            return self.rules

    def health_snapshot(self) -> dict | None:
        with self._lock:
            return self.health

    def current_target(self) -> str | None:
        with self._lock:
            return self.target

    def count(self, key: str) -> None:
        with self._lock:
            self.action_counts[key] = self.action_counts.get(key, 0) + 1

    def web_focus_snapshot(self) -> WebFocusState:
        with self._lock:
            return self.web

    # -- serialisation -----------------------------------------------------
    def snapshot_dict(self) -> dict:
        """Heartbeat/status payload written to ``bridge-status.json``."""
        with self._lock:
            health = self.health
            resolved = health.get("resolved") if isinstance(health, dict) else None
            return {
                "app": APP_NAME,
                "source": "windows-bridge",
                "pid": self.pid,
                "startedAt": utc_iso(self.started_at_epoch),
                "updatedAt": time.time(),
                "dryRun": self.dry_run,
                "rules": self.rules_manager.info(),
                "foreground": foreground_dict(self.foreground),
                "target": self.target,
                "isBrowser": self.is_browser,
                "webFocus": {"active": self.web.active, "site": self.web.site, "reason": self.web.reason},
                "hub": {
                    "url": self.hub_url,
                    "ok": health is not None,
                    "error": self.health_error,
                    "resolved": resolved,
                },
                "actions": dict(self.action_counts),
            }


def write_status_file(path: str, payload: Mapping[str, Any]) -> None:
    """Atomically write the status JSON (temp file + os.replace)."""
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    temporary = f"{path}.{os.getpid()}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    os.replace(temporary, path)


def read_instance_status(status_path: str) -> dict:
    """Read the heartbeat file and decide whether a bridge instance is running."""
    result: dict[str, Any] = {
        "running": False,
        "statusPath": status_path,
        "heartbeatAgeSec": None,
        "processAlive": None,
        "status": None,
    }
    try:
        with open(status_path, "r", encoding="utf-8-sig") as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            raise ValueError("status file is not a JSON object")
    except FileNotFoundError:
        return result
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        return result
    result["status"] = data
    try:
        updated = float(data.get("updatedAt") or 0.0)
    except (TypeError, ValueError):
        updated = 0.0
    age = max(0.0, time.time() - updated)
    pid = data.get("pid")
    alive = wininput.is_pid_alive(pid) if isinstance(pid, int) else False
    result["heartbeatAgeSec"] = round(age, 3)
    result["processAlive"] = alive
    result["running"] = bool(alive and age <= INSTANCE_STALE_S)
    return result


class ForegroundMonitor(threading.Thread):
    """Polls the foreground process (~80 ms), hot-reloads rules and writes heartbeats."""

    def __init__(
        self,
        stop_event: threading.Event,
        state: RuntimeState,
        rules_manager: RulesManager,
        router: KeyRouter,
        logger: logging.Logger,
        status_path: str,
        rules_check_interval_s: float = 0.4,
        status_interval_s: float = 1.0,
    ):
        super().__init__(name="yogo-fg-monitor", daemon=True)
        self._stop = stop_event
        self._state = state
        self._rules_manager = rules_manager
        self._router = router
        self._log = logger
        self._status_path = status_path
        self._rules_check_interval_s = rules_check_interval_s
        self._status_interval_s = status_interval_s

    def run(self) -> None:
        last_rules_check = 0.0
        last_status = 0.0
        last_error_log = 0.0
        while not self._stop.is_set():
            now = time.monotonic()
            if now - last_rules_check >= self._rules_check_interval_s:
                last_rules_check = now
                try:
                    if self._rules_manager.refresh():
                        rules = self._rules_manager.current()
                        self._state.apply_rules(rules)
                        self._router.update_bindings(build_key_bindings(rules))
                        self._log.info("Applied reloaded rules (warnings=%d)", len(rules.warnings))
                        for warning in rules.warnings:
                            self._log.warning("rules warning: %s", warning)
                except Exception as exc:
                    self._log.error("Rules refresh failed: %r", exc)
            try:
                fg = wininput.get_foreground_info()
            except Exception as exc:
                if now - last_error_log >= 10.0:
                    last_error_log = now
                    self._log.error("Foreground detection failed: %r", exc)
                fg = wininput.ForegroundInfo()
            try:
                self._state.update_foreground(fg, time.monotonic())
            except Exception as exc:
                self._log.error("Foreground state update failed: %r", exc)
            if now - last_status >= self._status_interval_s:
                last_status = now
                try:
                    write_status_file(self._status_path, self._state.snapshot_dict())
                except Exception as exc:
                    self._log.error("Status write failed: %r", exc)
            self._stop.wait(0.08)


class HubPoller(threading.Thread):
    """Polls ``GET /health`` every ~1.5 s (short timeout) and updates RuntimeState."""

    def __init__(self, stop_event: threading.Event, state: RuntimeState, logger: logging.Logger):
        super().__init__(name="yogo-hub-poller", daemon=True)
        self._stop = stop_event
        self._state = state
        self._log = logger
        self._last_ok: bool | None = None
        self._last_error = ""
        self._last_url = ""

    def run(self) -> None:
        while not self._stop.is_set():
            rules = self._state.rules_snapshot()
            hub_url = resolve_hub_url(rules)
            timeout = rules.windows.hub_timeout_s
            health, error = fetch_health(hub_url, timeout)
            now = time.monotonic()
            previous_ok = self._last_ok
            try:
                self._state.update_health(health, error, hub_url, now)
            except Exception as exc:
                self._log.error("Hub state update failed: %r", exc)
            ok = health is not None
            if ok:
                resolved = health.get("resolved")
                if previous_ok is not True or hub_url != self._last_url:
                    self._log.info("Hub reachable at %s (resolved=%s)", hub_url, resolved)
            elif previous_ok is not False or error != self._last_error:
                self._log.warning("Hub unreachable at %s: %s", hub_url, error or "no response")
            self._last_ok = ok
            self._last_error = error if not ok else ""
            self._last_url = hub_url
            self._stop.wait(max(0.1, rules.windows.poll_interval_s))


@dataclass
class PendingAction:
    """One queued action produced by the hook thread."""

    kind: str  # "desktop" | "web"
    action: str
    target: str | None = None


class ActionWorker(threading.Thread):
    """Serializes actions and keyboard injection off the hook thread."""

    def __init__(
        self,
        work_queue: "queue.Queue[PendingAction | None]",
        executor: ActionExecutor,
        state: RuntimeState,
        logger: logging.Logger,
    ):
        super().__init__(name="yogo-action-worker", daemon=True)
        self._queue = work_queue
        self._executor = executor
        self._state = state
        self._log = logger

    def run(self) -> None:
        while True:
            item = self._queue.get()
            try:
                if item is None:
                    return
                result: dict | None = None
                if item.kind == "desktop":
                    if not self._state.dry_run and item.target is not None:
                        current = self._state.current_target()
                        if current != item.target:
                            self._log.info(
                                "Skipping %s for %s: foreground target is now %s",
                                item.action,
                                item.target,
                                current or "none",
                            )
                            self._state.count("skipped_foreground_changed")
                            continue
                    result = self._executor.run_desktop(item.action, item.target or "")
                elif item.kind == "web":
                    ctx = self._state.context_for_hook()
                    if not self._state.dry_run and (ctx is None or not ctx.web_active):
                        self._log.info("Skipping web action %s: AI browser tab is no longer focused", item.action)
                        self._state.count("skipped_web_focus_changed")
                        continue
                    result = self._executor.run_web(item.action)
                if result is None:
                    continue
                self._log.info(
                    "Action %s via %s target=%s ok=%s shortcut=%s message=%s",
                    result.get("action"),
                    result.get("via"),
                    result.get("target", "web" if item.kind == "web" else ""),
                    result.get("ok"),
                    ",".join(result.get("shortcut") or []) or "-",
                    result.get("message", ""),
                )
                self._state.count(
                    f"{item.kind}:{item.action}:{'ok' if result.get('ok') else 'failed'}"
                )
            except Exception:
                self._log.exception("Action worker error")
            finally:
                self._queue.task_done()


# ===========================================================================
# Resident bridge process
# ===========================================================================

def run_bridge(dry_run: bool = False) -> int:
    """Run the resident keyboard bridge until Ctrl+C / console close.  Returns an exit code."""
    if not wininput.IS_WINDOWS:
        print("yogo bridge: the Win32 keyboard hook is only available on Windows", file=sys.stderr)
        return 2

    # Keep GIL hand-offs short so the low-level hook callback stays responsive
    # while the hub poller / action worker run in other Python threads.
    try:
        sys.setswitchinterval(0.001)
    except Exception:
        pass
    data_dir = resolve_data_dir()
    rules_path = resolve_rules_path(data_dir=data_dir)
    log_path = resolve_log_path(data_dir)
    status_path = resolve_status_path(data_dir)
    logger = setup_logging(log_path)
    rules_manager = RulesManager(rules_path, log=logger)
    rules = rules_manager.current()
    info = rules_manager.info()
    logger.info(
        "YOGO AI Bridge (Windows port) starting pid=%s python=%s dryRun=%s",
        os.getpid(),
        sys.version.split()[0],
        dry_run,
    )
    logger.info("Data dir: %s", data_dir)
    logger.info("Rules: %s (%s)", rules_path, "loaded from file" if info["loadedFromFile"] else "defaults")
    if info.get("error"):
        logger.warning("Rules error: %s", info["error"])
    for warning in rules.warnings:
        logger.warning("rules warning: %s", warning)

    router = KeyRouter(build_key_bindings(rules))
    state = RuntimeState(rules_manager, dry_run=dry_run)
    try:
        state.update_foreground(wininput.get_foreground_info(), time.monotonic())
    except Exception as exc:
        logger.warning("Initial foreground detection failed: %r", exc)

    stop_event = threading.Event()
    monitor = ForegroundMonitor(stop_event, state, rules_manager, router, logger, status_path)
    poller = HubPoller(stop_event, state, logger)
    work: "queue.Queue[PendingAction | None]" = queue.Queue()

    sender = None if dry_run else wininput.InputSender()

    def rules_provider() -> Rules:
        rules_manager.refresh()
        return rules_manager.current()

    executor = ActionExecutor(
        rules_provider,
        state.health_snapshot,
        sender,
        post_web_action,
        logger,
        dry_run=dry_run,
    )
    worker = ActionWorker(work, executor, state, logger)
    monitor.start()
    poller.start()
    worker.start()

    main_thread = wininput.current_thread_id()
    hook_holder: dict[str, Any] = {"handle": 0, "keepalive": None, "last_error_log": 0.0}

    def hook_proc(n_code: int, w_param: int, l_param: int):
        if n_code != wininput.HC_ACTION:
            return wininput.call_next_hook(hook_holder["handle"], n_code, w_param, l_param)
        try:
            kb = ctypes.cast(l_param, ctypes.POINTER(wininput.KBDLLHOOKSTRUCT)).contents
            if int(kb.dwExtraInfo) == wininput.INJECT_TAG:
                return wininput.call_next_hook(hook_holder["handle"], n_code, w_param, l_param)
            is_down = int(w_param) in (wininput.WM_KEYDOWN, wininput.WM_SYSKEYDOWN)
            ctx = state.context_for_hook()
            now = time.monotonic()
            if ctx is None or now - ctx.updated > CONTEXT_MAX_AGE_S:
                return wininput.call_next_hook(hook_holder["handle"], n_code, w_param, l_param)
            route = router.handle(int(kb.vkCode), is_down, now, ctx)
            if route.events or route.swallow:
                if dry_run:
                    # Dry-run observes only: never swallow, never inject, never POST.
                    for event in route.events:
                        if event[0] == "desktop_action":
                            work.put_nowait(PendingAction("desktop", event[1], ctx.ai_kind))
                        elif event[0] == "web_action":
                            work.put_nowait(PendingAction("web", event[1], None))
                        elif event[0] == "log":
                            logger.info("hook: %s", event[1])
                    return wininput.call_next_hook(hook_holder["handle"], n_code, w_param, l_param)
                for event in route.events:
                    if event[0] == "inject_key":
                        if not sender.send_key_event(int(event[1]), bool(event[2])):
                            raise OSError(f"SendInput replay failed (GetLastError={sender.last_error})")
                    elif event[0] == "tap_key":
                        if not sender.tap(int(event[1])):
                            raise OSError(f"SendInput tap failed (GetLastError={sender.last_error})")
                    elif event[0] == "desktop_action":
                        work.put_nowait(PendingAction("desktop", event[1], ctx.ai_kind))
                    elif event[0] == "web_action":
                        work.put_nowait(PendingAction("web", event[1], None))
                    elif event[0] == "log":
                        logger.info("hook: %s", event[1])
                if route.swallow:
                    return 1
            return wininput.call_next_hook(hook_holder["handle"], n_code, w_param, l_param)
        except BaseException as exc:  # never let an exception escape into ctypes
            if isinstance(exc, KeyboardInterrupt):
                stop_event.set()
                try:
                    wininput.post_quit(main_thread)
                except Exception:
                    pass
            now = time.monotonic()
            if now - hook_holder["last_error_log"] >= 1.0:
                hook_holder["last_error_log"] = now
                try:
                    logger.error("Hook error (further errors within 1s suppressed): %r", exc)
                except Exception:
                    pass
            return wininput.call_next_hook(hook_holder["handle"], n_code, w_param, l_param)

    try:
        handle, keepalive = wininput.set_keyboard_hook(hook_proc)
    except Exception as exc:
        logger.error("Failed to install WH_KEYBOARD_LL hook: %s", exc)
        print(f"yogo bridge: failed to install keyboard hook: {exc}", file=sys.stderr)
        stop_event.set()
        try:
            work.put_nowait(None)
        except Exception:
            pass
        for thread in (monitor, poller, worker):
            thread.join(timeout=2.0)
        return 1
    hook_holder["handle"] = handle
    hook_holder["keepalive"] = keepalive

    console_handler = None

    def on_console_ctrl(ctrl_type: int) -> int:
        # CTRL_C_EVENT=0, CTRL_BREAK_EVENT=1 -> clean shutdown; let close/logoff terminate normally.
        if ctrl_type in (0, 1):
            stop_event.set()
            try:
                wininput.post_quit(main_thread)
            except Exception:
                pass
            return 1
        return 0

    try:
        console_handler = wininput.set_console_ctrl_handler(on_console_ctrl)
    except Exception:
        console_handler = None

    logger.info(
        "Keyboard hook installed; top=%s bottom=%s winD=%s knobUp=%s knobDown=%s knobMute=%s",
        list(rules.windows.top_key_labels),
        list(rules.windows.bottom_key_labels),
        rules.windows.win_d_role or "disabled",
        list(rules.windows.knob_up_sequence) or "system volume",
        list(rules.windows.knob_down_sequence) or "system volume",
        list(rules.windows.knob_mute_sequence) or "system volume",
    )
    print(
        "YOGO AI Bridge (Windows port) running" + (" [dry-run]" if dry_run else "")
        + f", pid={os.getpid()}; press Ctrl+C to stop.",
        flush=True,
    )
    try:
        wininput.pump_messages()
    except KeyboardInterrupt:
        pass
    finally:
        try:
            wininput.unhook_keyboard(handle)
        except Exception:
            pass
        stop_event.set()
        try:
            work.put_nowait(None)
        except Exception:
            pass
        for thread in (monitor, poller, worker):
            try:
                thread.join(timeout=2.0)
            except Exception:
                pass
        logger.info("YOGO AI Bridge stopped")
    return 0


# ===========================================================================
# CLI reports
# ===========================================================================

def build_environment_report(include_instance: bool = False) -> dict:
    """Gather the --dump/--status report (foreground, rules, hub, keys)."""
    data_dir = resolve_data_dir()
    rules_path = resolve_rules_path(data_dir=data_dir)
    rules_manager = RulesManager(rules_path)
    rules = rules_manager.current()
    info = rules_manager.info()
    hub_url = resolve_hub_url(rules)

    if wininput.IS_WINDOWS:
        try:
            fg = wininput.get_foreground_info()
        except Exception:
            fg = wininput.ForegroundInfo()
        health, health_error = fetch_health(hub_url, rules.windows.hub_timeout_s)
    else:
        fg = wininput.ForegroundInfo()
        health, health_error = None, "not running on Windows"
    target = match_target(rules, fg.exe)
    browser = is_browser_exe(rules, fg.exe)
    web = evaluate_web_focus(
        health,
        time.time(),
        0.0 if health is not None else None,
        rules.windows.web_focus_ttl_s,
    )
    windows = rules.windows
    shortcuts = None
    if target is not None:
        shortcuts = {
            name: (list(sequence) if sequence else None)
            for name, sequence in windows.targets[target].shortcuts.items()
        }
    report = {
        "platform": "windows" if wininput.IS_WINDOWS else os.name,
        "foreground": foreground_dict(fg),
        "target": target,
        "isBrowser": browser,
        "webFocus": {"active": web.active, "site": web.site, "reason": web.reason},
        "webKeysActive": bool(target is None and browser and web.active),
        "hub": {
            "url": hub_url,
            "ok": health is not None,
            "error": health_error,
            "resolved": health.get("resolved") if isinstance(health, dict) else None,
        },
        "keys": {
            "topKeys": list(windows.top_key_labels),
            "bottomKeys": list(windows.bottom_key_labels),
            "winD": windows.win_d_role,
            "knobUp": {"key": list(windows.knob_up_key_labels), "sequence": list(windows.knob_up_sequence)},
            "knobDown": {
                "key": list(windows.knob_down_key_labels),
                "sequence": list(windows.knob_down_sequence),
            },
            "knobMute": {
                "key": list(windows.knob_mute_key_labels),
                "sequence": list(windows.knob_mute_sequence),
            },
        },
        "effectiveShortcuts": shortcuts,
        "targetExeNames": {tid: list(windows.targets[tid].exe_names) for tid in TARGET_IDS},
        "browserExeNames": sorted(windows.browser_exes),
        "rules": {
            "path": rules_path,
            "loadedFromFile": info["loadedFromFile"],
            "mtime": info["mtime"],
            "error": info["error"],
            "warnings": list(rules.warnings),
            "topAction": rules.top_action,
            "bottomAction": rules.bottom_action,
        },
        "paths": {
            "dataDir": data_dir,
            "logFile": resolve_log_path(data_dir),
            "statusFile": resolve_status_path(data_dir),
        },
    }
    if include_instance:
        report["instance"] = read_instance_status(resolve_status_path(data_dir))
    return report


def cmd_dump() -> int:
    """Print the foreground window, matched target and effective key map."""
    print(json.dumps(build_environment_report(include_instance=False), ensure_ascii=True, indent=2))
    return 0


def cmd_status() -> int:
    """Print whether a bridge instance is running plus rules/foreground/hub status."""
    report = build_environment_report(include_instance=True)
    instance = report.get("instance") or {}
    report["running"] = bool(instance.get("running"))
    report["pid"] = (instance.get("status") or {}).get("pid") if report["running"] else None
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0


def test_action(action: str, dry_run: bool = False) -> int:
    """Execute one action against the current foreground target and print a JSON result."""
    if not wininput.IS_WINDOWS:
        print(json.dumps({"ok": False, "error": "unsupported_platform", "action": action}))
        return 2
    data_dir = resolve_data_dir()
    log_path = resolve_log_path(data_dir)
    logger = setup_logging(log_path)
    rules_manager = RulesManager(resolve_rules_path(data_dir=data_dir), log=logger)
    rules = rules_manager.current()
    fg = wininput.get_foreground_info()
    target = match_target(rules, fg.exe)
    action_norm = str(action or "").strip().lower()
    result: dict[str, Any] = {
        "ok": False,
        "action": action_norm,
        "dryRun": bool(dry_run),
        "foreground": foreground_dict(fg),
        "target": target,
        "rulesPath": rules_manager.path,
    }
    if target is None:
        hub_url = resolve_hub_url(rules)
        health, health_error = fetch_health(hub_url, rules.windows.hub_timeout_s)
        web = evaluate_web_focus(health, time.time(), 0.0 if health is not None else None, rules.windows.web_focus_ttl_s)
        if is_browser_exe(rules, fg.exe) and web.active and action_norm in EXTENSION_ACTIONS:
            executor = ActionExecutor(
                lambda: rules, lambda: health, None, post_web_action, logger, dry_run=dry_run
            )
            result = executor.run_web(action_norm)
            result.update(
                {
                    "dryRun": bool(dry_run),
                    "foreground": foreground_dict(fg),
                    "target": None,
                    "rulesPath": rules_manager.path,
                    "webFocus": {"active": web.active, "site": web.site, "reason": web.reason},
                }
            )
            logger.info("test-action(web) %s -> %s", action_norm, json.dumps(result, ensure_ascii=True))
            print(json.dumps(result, ensure_ascii=True, indent=2))
            return 0 if result.get("ok") else 1
        result.update(
            error="no_target",
            message="the foreground window is not a configured AI target"
            + (" (browser is focused but no fresh active AI web tab was reported by the hub)" if is_browser_exe(rules, fg.exe) else ""),
        )
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 1

    hub_url = resolve_hub_url(rules)

    def health_provider() -> dict | None:
        health, _error = fetch_health(hub_url, rules.windows.hub_timeout_s)
        return health

    sender = None if dry_run else wininput.InputSender()
    executor = ActionExecutor(lambda: rules, health_provider, sender, post_web_action, logger, dry_run=dry_run)
    logger.info("test-action %s target=%s exe=%s dryRun=%s", action_norm, target, fg.exe, dry_run)
    result = executor.run_desktop(action_norm, target)
    result.update(
        {
            "dryRun": bool(dry_run),
            "foreground": foreground_dict(fg),
            "target": target,
            "rulesPath": rules_manager.path,
        }
    )
    logger.info("test-action %s -> %s", action_norm, json.dumps(result, ensure_ascii=True))
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0 if result.get("ok") else 1


def build_arg_parser() -> argparse.ArgumentParser:
    """CLI parser for ``py -3 -m yogo_win.bridge``."""
    parser = argparse.ArgumentParser(
        prog="python -m yogo_win.bridge",
        description="YOGO AI Bridge Windows port: route the ATK HUB side keys / knob to Antigravity and Codex.",
        epilog=(
            "Examples: 'run' (default, resident), '--status', '--dump', "
            "'--test-action voice', '--dry-run'. Run from the windows directory or set PYTHONPATH."
        ),
    )
    parser.add_argument("command", nargs="?", choices=("run", "status", "dump"), default=None,
                        help="run (default), status or dump")
    parser.add_argument("--status", action="store_true", help="print running/rules/foreground/hub status as JSON")
    parser.add_argument("--dump", action="store_true", help="print the foreground window, matched target and key map")
    parser.add_argument("--test-action", metavar="ACTION", default=None,
                        help="execute one action against the current foreground target: " + ", ".join(DESKTOP_ACTIONS))
    parser.add_argument("--dry-run", action="store_true",
                        help="log/print what would happen; never swallow keys, inject input or POST actions")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point; returns the process exit code."""
    parser = build_arg_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    command = args.command
    if command == "status" and not args.status:
        args.status = True
    elif command == "dump" and not args.dump:
        args.dump = True
    mode_flags = [bool(args.status), bool(args.dump), args.test_action is not None]
    if sum(1 for flag in mode_flags if flag) > 1:
        parser.error("choose exactly one of run/status/dump/--test-action")
    if args.test_action is not None:
        return test_action(args.test_action, dry_run=args.dry_run)
    if args.status:
        return cmd_status()
    if args.dump:
        return cmd_dump()
    return run_bridge(dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
