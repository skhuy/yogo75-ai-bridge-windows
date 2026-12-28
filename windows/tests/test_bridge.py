#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pure-logic tests for the YOGO AI Bridge Windows port.

Run with::

    py -3 windows\\tests\\test_bridge.py

No real keyboard hook is installed, no input is injected and no administrator
rights are needed.  The hook scripts are exercised end-to-end through a local
``http.server`` mock hub; the bridge's Win32 plumbing (hook, SendInput) is
covered only through its pure parts (hotkey parsing, INPUT struct layout and
the ``KeyRouter`` state machine) plus injected fake senders.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WINDOWS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = WINDOWS_DIR.parent
if str(WINDOWS_DIR) not in sys.path:
    sys.path.insert(0, str(WINDOWS_DIR))

from yogo_win import bridge, wininput  # noqa: E402

W = wininput


def _load_script(module_name: str, filename: str):
    path = WINDOWS_DIR / "hooks" / filename
    spec = importlib.util.spec_from_file_location(module_name, str(path))
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


CLAUDE = _load_script("yogo_claude_hook", "claude-led-hook.py")
ANTIGRAVITY = _load_script("yogo_antigravity_hook", "antigravity-led-hook.py")


# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------

class _HubHandler(BaseHTTPRequestHandler):
    server_version = "YogoMockHub/1.0"

    def log_message(self, fmt, *args):  # silence test output
        return

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length)
        try:
            decoded = json.loads(raw.decode("utf-8"))
        except Exception:
            decoded = None
        record = {"path": self.path, "headers": dict(self.headers), "raw": raw, "json": decoded}
        with self.server.record_lock:
            self.server.records.append(record)
        body = b'{"ok": true}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class MockHub:
    """Tiny HTTP server recording POST bodies (stand-in for the YOGO hub)."""

    def __enter__(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _HubHandler)
        self.server.daemon_threads = True
        self.server.records = []
        self.server.record_lock = threading.Lock()
        self.thread = threading.Thread(
            target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
        )
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        return self

    @property
    def records(self):
        with self.server.record_lock:
            return list(self.server.records)

    def wait_for(self, count: int = 1, timeout: float = 3.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if len(self.records) >= count:
                return True
            time.sleep(0.02)
        return False

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3.0)
        return False


def _unused_local_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _run_hook(filename: str, payload, env_extra=None, args=None, raw_stdin: bytes | None = None):
    """Run a hook script as the CLI would (stdin JSON, stdout decision)."""
    env = os.environ.copy()
    env.pop("YOGO_HUB_URL", None)
    env.pop("PYTHONUTF8", None)
    env.pop("PYTHONIOENCODING", None)
    if env_extra:
        env.update(env_extra)
    if raw_stdin is None:
        raw_stdin = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    command = [sys.executable, str(WINDOWS_DIR / "hooks" / filename)] + list(args or [])
    return subprocess.run(
        command, input=raw_stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20, env=env
    )


class FakeSender:
    """Records chord sequences instead of calling SendInput."""

    def __init__(self, ok: bool = True):
        self.calls: list[list[str]] = []
        self.ok = ok

    def send_sequence(self, sequence):
        self.calls.append(list(sequence))
        return (True, "") if self.ok else (False, "fake send failure")


# ---------------------------------------------------------------------------
# Paths, URLs, rules
# ---------------------------------------------------------------------------

class PathsAndUrlsTest(unittest.TestCase):
    def test_data_dir_override_and_default(self):
        self.assertEqual(
            bridge.resolve_data_dir({"YOGO_DATA_DIR": r"D:\yogo-data", "LOCALAPPDATA": r"C:\Users\x\AppData\Local"}),
            os.path.abspath(r"D:\yogo-data"),
        )
        self.assertEqual(
            bridge.resolve_data_dir({"LOCALAPPDATA": r"C:\Users\x\AppData\Local"}),
            os.path.join(r"C:\Users\x\AppData\Local", "YogoAIBridge"),
        )
        # No LOCALAPPDATA: the documented fallback is the home directory itself.
        self.assertEqual(
            bridge.resolve_data_dir({"HOME": r"C:\Users\x"}),
            os.path.join(os.path.expanduser("~"), "YogoAIBridge"),
        )

    def test_rules_path_override_and_default(self):
        env = {"RULES_PATH": r"D:\cfg\my-rules.json", "YOGO_DATA_DIR": r"D:\data"}
        self.assertEqual(bridge.resolve_rules_path(env=env), os.path.abspath(r"D:\cfg\my-rules.json"))
        self.assertEqual(
            bridge.resolve_rules_path(data_dir=r"D:\data", env={}), os.path.join(r"D:\data", "rules.json")
        )
        self.assertEqual(
            bridge.resolve_log_path(r"D:\data"), os.path.join(r"D:\data", "logs", "YogoAIBridge.log")
        )

    def test_hub_url_precedence(self):
        rules = bridge.load_rules_from_dict(
            {"webHubURL": "http://127.0.0.1:18000", "windows": {"hubURL": "http://127.0.0.1:19000"}}
        )
        self.assertEqual(
            bridge.resolve_hub_url(rules, {"YOGO_HUB_URL": "127.0.0.1:20000/"}),
            "http://127.0.0.1:20000",
        )
        self.assertEqual(bridge.resolve_hub_url(rules, {}), "http://127.0.0.1:19000")
        rules_without_windows_hub = bridge.load_rules_from_dict({"webHubURL": "http://127.0.0.1:18000"})
        self.assertEqual(bridge.resolve_hub_url(rules_without_windows_hub, {}), "http://127.0.0.1:18000")
        self.assertEqual(bridge.resolve_hub_url(bridge.default_rules(), {}), "http://127.0.0.1:17575")
        self.assertEqual(bridge.normalize_hub_url(""), "http://127.0.0.1:17575")


class RuleParsingTest(unittest.TestCase):
    def test_defaults(self):
        rules = bridge.default_rules()
        windows = rules.windows
        self.assertEqual(windows.top_key_labels, ("F13", "Win+D"))
        self.assertEqual(windows.top_single, frozenset({W.VK_F13}))
        self.assertEqual(windows.win_d_role, "top")
        self.assertEqual(windows.bottom_key_labels, ("F14", "PRTSC"))
        self.assertEqual(windows.bottom_single, frozenset({W.VK_F14, W.VK_SNAPSHOT}))
        self.assertEqual(windows.knob_up_triggers, frozenset({W.VK_VOLUME_UP}))
        self.assertEqual(windows.knob_down_triggers, frozenset({W.VK_VOLUME_DOWN}))
        self.assertEqual(windows.knob_mute_triggers, frozenset({W.VK_VOLUME_MUTE}))
        self.assertEqual(windows.knob_up_sequence, ())
        self.assertEqual(windows.knob_down_sequence, ())
        self.assertEqual(windows.knob_mute_sequence, ())
        self.assertEqual(rules.warnings, ())
        self.assertEqual(rules.top_action, "voice")
        self.assertEqual(rules.bottom_action, "smart_send_or_stop")
        self.assertEqual(windows.targets["antigravity"].exe_names, ("antigravity.exe", "antigravity ide.exe"))
        self.assertIn("codex.exe", windows.targets["codex"].exe_names)
        self.assertEqual(bridge.resolve_shortcut(rules, "antigravity", "voice"), ("Ctrl+M",))
        self.assertEqual(bridge.resolve_shortcut(rules, "antigravity", "stop"), ("Esc",))
        self.assertEqual(bridge.resolve_shortcut(rules, "antigravity", "send"), ("Enter",))
        self.assertEqual(bridge.resolve_shortcut(rules, "antigravity", "toggle_model"), ("Ctrl+/",))
        self.assertEqual(bridge.resolve_shortcut(rules, "antigravity", "approve"), ("Alt+Enter",))
        self.assertEqual(bridge.resolve_shortcut(rules, "antigravity", "reject"), ("Alt+Shift+Backspace",))
        self.assertEqual(bridge.resolve_shortcut(rules, "antigravity", "cancel"), ("Ctrl+D",))
        self.assertIsNone(bridge.resolve_shortcut(rules, "antigravity", "side_question"))
        self.assertIsNone(bridge.resolve_shortcut(rules, "codex", "approve"))
        self.assertIsNone(bridge.resolve_shortcut(rules, "codex", "reject"))
        self.assertEqual(bridge.resolve_shortcut(rules, "codex", "side_question"), ("Ctrl+E",))

    def test_example_file_keeps_macos_fields_and_loads_cleanly(self):
        windows_example_path = WINDOWS_DIR / "config" / "rules.example.json"
        root_example_path = REPO_ROOT / "config" / "rules.example.json"
        example = json.loads(windows_example_path.read_text(encoding="utf-8-sig"))
        rules = bridge.load_rules_from_dict(example)
        self.assertEqual(rules.warnings, ())
        self.assertEqual(rules.windows.top_key_labels, ("F13", "Win+D"))
        self.assertEqual(rules.windows.bottom_key_labels, ("F14", "PRTSC"))
        self.assertEqual(rules.windows.knob_up_sequence, ())
        self.assertIsInstance(example["windows"]["_readme"], str)
        if root_example_path.exists():
            root_example = json.loads(root_example_path.read_text(encoding="utf-8-sig"))
            for key in (
                "topAction",
                "bottomAction",
                "topKeyCode",
                "bottomKeyCode",
                "antigravityBundleIDs",
                "codexBundleIDs",
                "webBrowserBundleIDs",
                "nonTargetSideKeyRestore",
                "approveExact",
                "approveExclude",
                "rejectExact",
                "tierPatterns",
                "allowModelPrefixInTierItems",
                "closeMenuAfterSelect",
            ):
                self.assertEqual(example[key], root_example[key], f"macOS field {key} must be preserved")
        # The example should be usable as-is as rules.json.
        self.assertTrue(wininput.parse_chord(rules.windows.targets["antigravity"].shortcuts["voice"][0]))

    def test_windows_overrides(self):
        data = {
            "topAction": "approve",
            "bottomAction": "cancel",
            "windows": {
                "topKeys": ["F14", "F13"],
                "bottomKeys": "PRTSC",
                "knobUpKey": "F15",
                "knobDownKey": ["VOLUME_DOWN"],
                "knobUpKeys": ["Ctrl+/", "Down", "Enter"],
                "knobDownKeys": ["Ctrl+/", "Up", "Enter"],
                "knobMuteKeys": ["Ctrl+/"],
                "aliases": {"MyCodex.exe": "codex"},
                "targets": {
                    "codex": {
                        "exeNames": ["CodexBeta.exe"],
                        "shortcuts": {
                            "approve": "Ctrl+Enter",
                            "voice": ["Ctrl+M", "Ctrl+M"],
                            "side_question": None,
                        },
                    },
                    "bogus": {"exeNames": ["x.exe"]},
                },
                "browserExeNames": ["chrome.exe"],
            },
        }
        rules = bridge.load_rules_from_dict(data)
        windows = rules.windows
        self.assertEqual(windows.top_key_labels, ("F14", "F13"))
        self.assertEqual(windows.top_single, frozenset({W.VK_F14, W.VK_F13}))
        self.assertIsNone(windows.win_d_role)
        self.assertEqual(windows.bottom_single, frozenset({W.VK_SNAPSHOT}))
        self.assertEqual(windows.knob_up_triggers, frozenset({0x7E}))  # F15
        self.assertEqual(windows.knob_up_sequence, ("Ctrl+/", "Down", "Enter"))
        self.assertEqual(windows.knob_down_sequence, ("Ctrl+/", "Up", "Enter"))
        self.assertEqual(windows.knob_mute_sequence, ("Ctrl+/",))
        self.assertEqual(rules.top_action, "approve")
        self.assertEqual(rules.bottom_action, "cancel")
        self.assertEqual(bridge.resolve_shortcut(rules, "codex", "approve"), ("Ctrl+Enter",))
        self.assertEqual(bridge.resolve_shortcut(rules, "codex", "voice"), ("Ctrl+M", "Ctrl+M"))
        self.assertIsNone(bridge.resolve_shortcut(rules, "codex", "side_question"))
        self.assertEqual(bridge.resolve_shortcut(rules, "codex", "voice"), ("Ctrl+M", "Ctrl+M"))
        # Other defaults for codex survive the partial override.
        self.assertEqual(bridge.resolve_shortcut(rules, "codex", "stop"), ("Esc",))
        self.assertEqual(bridge.resolve_shortcut(rules, "antigravity", "voice"), ("Ctrl+M",))
        self.assertEqual(bridge.match_target(rules, "MyCodex.exe"), "codex")
        self.assertEqual(bridge.match_target(rules, "CodexBeta.exe"), "codex")
        self.assertIsNone(bridge.match_target(rules, "Codex.exe"))  # exeNames replaced, not extended
        self.assertEqual(windows.browser_exes, frozenset({"chrome.exe"}))
        self.assertTrue(any("bogus" in warning for warning in rules.warnings))
        bindings = bridge.build_key_bindings(rules)
        self.assertEqual(bindings.top_action, "approve")
        self.assertIsNone(bindings.web_top_action)  # extension only supports voice/smart_send_or_stop
        self.assertTrue(bindings.knob_up_enabled)

    def test_invalid_entries_warn_and_do_not_crash(self):
        data = {
            "windows": {
                "enabled": "yes",
                "topKeys": ["F13", "NotAKey", "Ctrl+D"],
                "bottomKeys": [],
                "knobUpKeys": ["Ctrl+/", "BadKey"],
                "aliases": {"x.exe": "nope"},
                "targets": {
                    "codex": {
                        "shortcuts": {
                            "approve": "NotAModifier+Key",
                            "volume": "Ctrl+M",
                        }
                    }
                },
            }
        }
        rules = bridge.load_rules_from_dict(data)
        windows = rules.windows
        self.assertTrue(windows.enabled)  # "yes" rejected -> default True
        self.assertEqual(windows.top_single, frozenset({W.VK_F13}))
        self.assertEqual(windows.top_key_labels, ("F13",))
        self.assertIsNone(windows.win_d_role)
        self.assertEqual(windows.bottom_single, frozenset())
        self.assertEqual(windows.bottom_key_labels, ())
        self.assertEqual(windows.knob_up_sequence, ())  # bad sequence entry disables the action
        self.assertIsNone(bridge.resolve_shortcut(rules, "codex", "approve"))
        self.assertEqual(bridge.resolve_shortcut(rules, "codex", "side_question"), ("Ctrl+E",))
        self.assertIsNone(bridge.match_target(rules, "x.exe"))
        self.assertGreaterEqual(len(rules.warnings), 6)
        # A file that is not an object is the only hard error.
        with self.assertRaises(ValueError):
            bridge.load_rules_from_dict([])

    def test_missing_windows_section_uses_defaults(self):
        rules = bridge.load_rules_from_dict(json.loads((REPO_ROOT / "config" / "rules.example.json").read_text(encoding="utf-8-sig")))
        self.assertEqual(rules.warnings, ())
        self.assertEqual(rules.windows.top_key_labels, ("F13", "Win+D"))
        self.assertEqual(rules.windows.bottom_single, frozenset({W.VK_F14, W.VK_SNAPSHOT}))
        self.assertEqual(rules.top_action, "voice")
        self.assertEqual(rules.bottom_action, "smart_send_or_stop")

    def test_disabled_rules_route_nothing(self):
        rules = bridge.load_rules_from_dict({"windows": {"enabled": False}})
        bindings = bridge.build_key_bindings(rules)
        router = bridge.KeyRouter(bindings)
        result = router.handle(W.VK_F13, True, 1.0, bridge.HookContext(ai_kind="antigravity"))
        self.assertFalse(result.swallow)
        self.assertEqual(result.events, [])
        result = router.handle(W.VK_LWIN, True, 1.1, bridge.HookContext(ai_kind="antigravity"))
        self.assertFalse(result.swallow)

    def test_rules_manager_hot_reload(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "rules.json")

            def write(obj, bump=5_000_000):
                with open(path, "w", encoding="utf-8") as handle:
                    if isinstance(obj, str):
                        handle.write(obj)
                    else:
                        json.dump(obj, handle)
                stat = os.stat(path)
                os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + bump))

            write({"windows": {"topKeys": ["F13"]}})
            manager = bridge.RulesManager(path)
            self.assertTrue(manager.info()["loadedFromFile"])
            self.assertEqual(manager.current().windows.top_key_labels, ("F13",))
            self.assertFalse(manager.refresh())  # unchanged signature

            write({"windows": {"topKeys": ["F14"]}})
            self.assertTrue(manager.refresh())
            self.assertEqual(manager.current().windows.top_key_labels, ("F14",))

            write("{ not valid json")
            self.assertFalse(manager.refresh())
            self.assertIsNotNone(manager.info()["error"])
            self.assertEqual(manager.current().windows.top_key_labels, ("F14",))  # last good kept

            write({"windows": {"topKeys": ["F13", "Win+D"]}})
            self.assertTrue(manager.refresh())
            self.assertEqual(manager.current().windows.top_key_labels, ("F13", "Win+D"))
            self.assertIsNone(manager.info()["error"])

            os.remove(path)
            self.assertFalse(manager.refresh())
            self.assertEqual(manager.current().windows.top_key_labels, ("F13", "Win+D"))


# ---------------------------------------------------------------------------
# Key parsing and Win32 layout
# ---------------------------------------------------------------------------

class KeyParsingTest(unittest.TestCase):
    def test_key_names(self):
        self.assertEqual(W.parse_key_name("F13"), 0x7C)
        self.assertEqual(W.parse_key_name("f14"), 0x7D)
        self.assertEqual(W.parse_key_name("PRTSC"), 0x2C)
        self.assertEqual(W.parse_key_name("PrintScreen"), 0x2C)
        self.assertEqual(W.parse_key_name("VOLUME_UP"), 0xAF)
        self.assertEqual(W.parse_key_name("VOLUME_DOWN"), 0xAE)
        self.assertEqual(W.parse_key_name("VOLUME_MUTE"), 0xAD)
        self.assertEqual(W.parse_key_name("VK_VOLUME_UP"), 0xAF)
        self.assertEqual(W.parse_key_name("Esc"), 0x1B)
        self.assertEqual(W.parse_key_name("Enter"), 0x0D)
        self.assertEqual(W.parse_key_name("Slash"), 0xBF)
        with self.assertRaises(ValueError):
            W.parse_key_name("DefinitelyNotAKey")

    def test_chords(self):
        chord = W.parse_chord("Ctrl+M")
        self.assertEqual(chord.vk, ord("M"))
        self.assertEqual(chord.mods, (W.VK_LCONTROL,))
        chord = W.parse_chord("Alt+Shift+Backspace")
        self.assertEqual(chord.vk, W.VK_BACK)
        self.assertEqual(set(chord.mods), {W.VK_LMENU, W.VK_LSHIFT})
        chord = W.parse_chord("Ctrl+/")
        self.assertEqual(chord.vk, W.VK_OEM_2)
        self.assertEqual(chord.mods, (W.VK_LCONTROL,))
        self.assertEqual(W.parse_chord("Esc").mods, ())
        self.assertEqual(W.parse_chord("Ctrl+Alt+Delete").vk, W.VK_DELETE)
        for bad in ("", "Ctrl+", "Ctrl+NotAKey", "Hyper+M", "Ctrl+M+Extra", "Ctrl++"):
            with self.subTest(chord=bad):
                with self.assertRaises(ValueError):
                    W.parse_chord(bad)

    def test_sequence_normalisation(self):
        self.assertEqual(W.parse_sequence(None), ())
        self.assertEqual(W.parse_sequence("Ctrl+M"), ("Ctrl+M",))
        self.assertEqual(W.parse_sequence(["Ctrl+/", "Down"]), ("Ctrl+/", "Down"))
        with self.assertRaises(ValueError):
            W.parse_sequence(["Ctrl+M", ""])
        with self.assertRaises(ValueError):
            W.parse_sequence(123)

    def test_side_key_bindings(self):
        self.assertEqual(W.parse_binding("F13"), ("single", W.VK_F13))
        self.assertEqual(W.parse_binding("PRTSC"), ("single", W.VK_SNAPSHOT))
        self.assertEqual(W.parse_binding("Win+D"), ("win", W.WIN_D_VK))
        self.assertEqual(W.parse_binding("win+d"), ("win", W.WIN_D_VK))
        self.assertEqual(W.parse_binding("Windows + D"), ("win", W.WIN_D_VK))
        for bad in ("Ctrl+D", "Win+E", "Win+Shift+D", "", "Ctrl+Shift+F13"):
            with self.subTest(binding=bad):
                with self.assertRaises(ValueError):
                    W.parse_binding(bad)

    def test_struct_sizes_match_windows_abi(self):
        pointer = W.ctypes.sizeof(W.ULONG_PTR)
        if pointer == 8:
            self.assertEqual(W.ctypes.sizeof(W.KEYBDINPUT), 24)
            self.assertEqual(W.ctypes.sizeof(W.INPUT), 40)
            self.assertEqual(W.ctypes.sizeof(W.KBDLLHOOKSTRUCT), 24)
        else:
            self.assertEqual(W.ctypes.sizeof(W.KEYBDINPUT), 16)
            self.assertEqual(W.ctypes.sizeof(W.INPUT), 28)


# ---------------------------------------------------------------------------
# Pure routing state machine
# ---------------------------------------------------------------------------

AI = bridge.HookContext(ai_kind="antigravity", updated=0.0)
AI_CODEX = bridge.HookContext(ai_kind="codex", updated=0.0)
NONE = bridge.HookContext()
WEB = bridge.HookContext(web_active=True, exe="chrome.exe", updated=0.0)


def _router(rules=None) -> bridge.KeyRouter:
    return bridge.KeyRouter(bridge.build_key_bindings(rules or bridge.default_rules()))


class KeyRouterTest(unittest.TestCase):
    def test_ai_target_side_keys_fire_once_per_press(self):
        router = _router()
        first = router.handle(W.VK_F13, True, 1.0, AI)
        self.assertTrue(first.swallow)
        self.assertEqual(first.events, [("desktop_action", "voice")])
        repeat = router.handle(W.VK_F13, True, 1.05, AI)
        self.assertTrue(repeat.swallow)
        self.assertEqual(repeat.events, [])
        self.assertTrue(router.handle(W.VK_F13, False, 1.1, AI).swallow)
        second = router.handle(W.VK_F13, True, 2.0, AI)
        self.assertEqual(second.events, [("desktop_action", "voice")])
        router.handle(W.VK_F13, False, 2.1, AI)

        for key in (W.VK_F14, W.VK_SNAPSHOT):
            down = router.handle(key, True, 3.0, AI)
            self.assertTrue(down.swallow)
            self.assertEqual(down.events, [("desktop_action", "smart_send_or_stop")])
            self.assertTrue(router.handle(key, True, 3.05, AI).events == [])
            self.assertTrue(router.handle(key, False, 3.1, AI).swallow)

    def test_codex_target_uses_same_bindings(self):
        router = _router()
        self.assertEqual(router.handle(W.VK_F13, True, 1.0, AI_CODEX).events, [("desktop_action", "voice")])
        router.handle(W.VK_F13, False, 1.1, AI_CODEX)

    def test_non_target_keys_pass_through_untouched(self):
        router = _router()
        for index, key in enumerate(
            (W.VK_F13, W.VK_F14, W.VK_SNAPSHOT, W.VK_VOLUME_UP, W.VK_VOLUME_DOWN, W.VK_VOLUME_MUTE, ord("A"))
        ):
            down = router.handle(key, True, 1.0 + index * 0.01, NONE)
            self.assertFalse(down.swallow, f"vk={key} must pass through outside AI targets")
            self.assertEqual(down.events, [])
            up = router.handle(key, False, 1.1 + index * 0.01, NONE)
            self.assertFalse(up.swallow)

    def test_knob_is_not_intercepted_by_default(self):
        router = _router()
        for key in (W.VK_VOLUME_UP, W.VK_VOLUME_DOWN, W.VK_VOLUME_MUTE):
            result = router.handle(key, True, 1.0, AI)
            self.assertFalse(result.swallow)
            self.assertEqual(result.events, [])

    def test_configured_knob_sequence_intercepts_only_in_desktop_ai(self):
        rules = bridge.load_rules_from_dict(
            {
                "windows": {
                    "knobUpKeys": ["Ctrl+/", "Down", "Enter"],
                    "knobDownKeys": ["Ctrl+/", "Up", "Enter"],
                    "knobMuteKeys": ["Ctrl+/"],
                }
            }
        )
        router = _router(rules)
        for key, action in (
            (W.VK_VOLUME_UP, "step_up"),
            (W.VK_VOLUME_DOWN, "step_down"),
            (W.VK_VOLUME_MUTE, "knob_mute"),
        ):
            down = router.handle(key, True, 1.0, AI)
            self.assertTrue(down.swallow)
            self.assertEqual(down.events, [("desktop_action", action)])
            self.assertEqual(router.handle(key, True, 1.05, AI).events, [])
            self.assertTrue(router.handle(key, False, 1.1, AI).swallow)
            # Web focus and normal apps keep system volume.
            self.assertFalse(router.handle(key, True, 2.0, WEB).swallow)
            self.assertFalse(router.handle(key, True, 3.0, NONE).swallow)

    def test_web_focus_routes_side_keys_to_extension_actions(self):
        router = _router()
        for key, action in ((W.VK_F13, "voice"), (W.VK_F14, "smart_send_or_stop"), (W.VK_SNAPSHOT, "smart_send_or_stop")):
            down = router.handle(key, True, 1.0, WEB)
            self.assertTrue(down.swallow)
            self.assertEqual(down.events, [("web_action", action)])
            router.handle(key, False, 1.1, WEB)

    def test_web_focus_rejects_actions_the_extension_does_not_support(self):
        rules = bridge.load_rules_from_dict({"topAction": "approve", "bottomAction": "reject"})
        router = _router(rules)
        result = router.handle(W.VK_F13, True, 1.0, WEB)
        self.assertTrue(result.swallow)
        self.assertEqual([event[0] for event in result.events], ["log"])
        self.assertFalse(any(event[0] == "web_action" for event in result.events))
        router.handle(W.VK_F13, False, 1.1, WEB)
        # Desktop actions may still use the configured names.
        self.assertEqual(router.handle(W.VK_F13, True, 2.0, AI).events, [("desktop_action", "approve")])

    # -- Win+D -------------------------------------------------------------
    def test_win_d_passes_through_outside_ai_contexts(self):
        for context in (NONE, bridge.HookContext(web_active=False, exe="chrome.exe")):
            router = _router()
            self.assertFalse(router.handle(W.VK_LWIN, True, 1.0, context).swallow)
            self.assertFalse(router.handle(W.WIN_D_VK, True, 1.1, context).swallow)
            self.assertFalse(router.handle(W.WIN_D_VK, False, 1.2, context).swallow)
            self.assertFalse(router.handle(W.VK_LWIN, False, 1.3, context).swallow)

    def test_win_d_in_ai_context_fires_top_action_and_swallows_whole_chord(self):
        router = _router()
        self.assertTrue(router.handle(W.VK_LWIN, True, 1.0, AI).swallow)
        down = router.handle(W.WIN_D_VK, True, 1.1, AI)
        self.assertTrue(down.swallow)
        self.assertEqual(down.events, [("desktop_action", "voice")])
        repeat = router.handle(W.WIN_D_VK, True, 1.15, AI)
        self.assertTrue(repeat.swallow)
        self.assertEqual(repeat.events, [])
        self.assertTrue(router.handle(W.VK_LWIN, False, 1.2, AI).swallow)
        self.assertTrue(router.handle(W.WIN_D_VK, False, 1.25, AI).swallow)
        # State is clean afterwards.
        following = router.handle(W.VK_F13, True, 2.0, AI)
        self.assertEqual(following.events, [("desktop_action", "voice")])

    def test_win_d_in_web_context_routes_web_action(self):
        router = _router()
        self.assertTrue(router.handle(W.VK_LWIN, True, 1.0, WEB).swallow)
        down = router.handle(W.WIN_D_VK, True, 1.1, WEB)
        self.assertTrue(down.swallow)
        self.assertEqual(down.events, [("web_action", "voice")])
        self.assertTrue(router.handle(W.VK_LWIN, False, 1.2, WEB).swallow)
        self.assertTrue(router.handle(W.WIN_D_VK, False, 1.25, WEB).swallow)

    def test_win_alone_replays_a_tap_so_start_menu_still_opens(self):
        router = _router()
        self.assertTrue(router.handle(W.VK_LWIN, True, 1.0, AI).swallow)
        up = router.handle(W.VK_LWIN, False, 1.1, AI)
        self.assertTrue(up.swallow)
        self.assertEqual(up.events, [("tap_key", W.VK_LWIN)])

    def test_win_plus_other_key_is_replayed_to_windows(self):
        router = _router()
        self.assertTrue(router.handle(W.VK_LWIN, True, 1.0, AI).swallow)
        other = router.handle(ord("E"), True, 1.1, AI)
        self.assertTrue(other.swallow)
        self.assertEqual(
            other.events,
            [("inject_key", W.VK_LWIN, True), ("inject_key", ord("E"), True)],
        )
        repeat = router.handle(ord("E"), True, 1.15, AI)
        self.assertTrue(repeat.swallow)
        self.assertEqual(repeat.events, [])
        # OS now holds Win (injected) and E (injected); remaining events pass through.
        self.assertFalse(router.handle(ord("E"), False, 1.2, AI).swallow)
        self.assertFalse(router.handle(W.VK_LWIN, False, 1.3, AI).swallow)
        self.assertEqual(router.handle(W.VK_F13, True, 2.0, AI).events, [("desktop_action", "voice")])

    def test_win_d_with_other_modifier_is_replayed_not_intercepted(self):
        router = _router()
        self.assertFalse(router.handle(W.VK_LCONTROL, True, 0.9, AI).swallow)
        self.assertTrue(router.handle(W.VK_LWIN, True, 1.0, AI).swallow)
        down = router.handle(W.WIN_D_VK, True, 1.1, AI)
        self.assertTrue(down.swallow)
        self.assertEqual(
            down.events,
            [("inject_key", W.VK_LWIN, True), ("inject_key", W.WIN_D_VK, True)],
        )
        self.assertFalse(router.handle(W.WIN_D_VK, False, 1.2, AI).swallow)
        self.assertFalse(router.handle(W.VK_LWIN, False, 1.3, AI).swallow)
        self.assertFalse(router.handle(W.VK_LCONTROL, False, 1.4, AI).swallow)

    def test_win_d_context_change_replays_instead_of_firing(self):
        router = _router()
        self.assertTrue(router.handle(W.VK_LWIN, True, 1.0, AI).swallow)
        down = router.handle(W.WIN_D_VK, True, 1.1, NONE)
        self.assertTrue(down.swallow)
        self.assertEqual(
            down.events,
            [("inject_key", W.VK_LWIN, True), ("inject_key", W.WIN_D_VK, True)],
        )
        self.assertFalse(any(event[0] == "desktop_action" for event in down.events))
        self.assertFalse(router.handle(W.VK_LWIN, False, 1.2, NONE).swallow)
        self.assertFalse(router.handle(W.WIN_D_VK, False, 1.25, NONE).swallow)

    def test_win_d_not_first_when_other_key_already_held(self):
        router = _router()
        self.assertTrue(router.handle(W.VK_LWIN, True, 1.0, AI).swallow)
        router.handle(ord("E"), True, 1.1, AI)  # Win+E replayed
        swallowed = router.handle(W.WIN_D_VK, True, 1.2, AI)
        self.assertFalse(swallowed.swallow)
        self.assertEqual(swallowed.events, [])

    def test_disabling_win_d_binding_stops_swallowing_win(self):
        rules = bridge.load_rules_from_dict({"windows": {"topKeys": ["F13"]}})
        router = _router(rules)
        self.assertFalse(router.handle(W.VK_LWIN, True, 1.0, AI).swallow)
        self.assertFalse(router.handle(W.WIN_D_VK, True, 1.1, AI).swallow)

    def test_hot_reload_binding_swap_keeps_state_machine_consistent(self):
        router = _router()
        self.assertEqual(router.handle(W.VK_F14, True, 1.0, AI).events, [("desktop_action", "smart_send_or_stop")])
        self.assertTrue(router.handle(W.VK_F14, False, 1.1, AI).swallow)
        router.update_bindings(
            bridge.build_key_bindings(bridge.load_rules_from_dict({"windows": {"bottomKeys": ["F14"]}}))
        )
        self.assertEqual(router.handle(W.VK_SNAPSHOT, True, 2.0, AI).events, [])  # PRTSC removed
        self.assertFalse(router.handle(W.VK_SNAPSHOT, False, 2.1, AI).swallow)
        self.assertEqual(router.handle(W.VK_F14, True, 3.0, AI).events, [("desktop_action", "smart_send_or_stop")])


# ---------------------------------------------------------------------------
# Decision helpers, target matching and action execution
# ---------------------------------------------------------------------------

class DecisionsTest(unittest.TestCase):
    def test_smart_send_or_stop_busy_states(self):
        for state in ("running", "thinking", "confirm", "RUNNING"):
            self.assertEqual(bridge.decide_smart_action({"resolved": state}, "antigravity"), "stop")
        for state in ("idle", "success", "error", "", None):
            self.assertEqual(bridge.decide_smart_action({"resolved": state}, "antigravity"), "send")
        self.assertEqual(bridge.decide_smart_action(None, "antigravity"), "send")
        self.assertEqual(bridge.decide_smart_action({}, "antigravity"), "send")
        # The foreground target's own source wins over arbitration by another source.
        health = {"resolved": "success", "sources": {"antigravity": {"state": "running"}}}
        self.assertEqual(bridge.decide_smart_action(health, "antigravity"), "stop")
        self.assertEqual(bridge.decide_smart_action(health, "codex"), "send")

    def test_extension_actions(self):
        self.assertTrue(bridge.extension_supports_action("voice"))
        self.assertTrue(bridge.extension_supports_action("smart_send_or_stop"))
        for action in ("approve", "reject", "send", "stop", "toggle_model", ""):
            self.assertFalse(bridge.extension_supports_action(action))

    def test_target_and_browser_matching(self):
        rules = bridge.default_rules()
        self.assertEqual(bridge.match_target(rules, "Antigravity.exe"), "antigravity")
        self.assertEqual(bridge.match_target(rules, r"C:\Apps\Antigravity IDE\Antigravity IDE.exe"), "antigravity")
        self.assertEqual(bridge.match_target(rules, "ANTIGRAVITY.EXE"), "antigravity")
        self.assertEqual(bridge.match_target(rules, "Codex.exe"), "codex")
        self.assertEqual(bridge.match_target(rules, "codex app.exe"), "codex")
        self.assertIsNone(bridge.match_target(rules, "chrome.exe"))
        self.assertIsNone(bridge.match_target(rules, "notepad.exe"))
        self.assertIsNone(bridge.match_target(rules, ""))
        self.assertTrue(bridge.is_browser_exe(rules, "chrome.exe"))
        self.assertTrue(bridge.is_browser_exe(rules, r"C:\x\EGO LITE.EXE"))
        self.assertFalse(bridge.is_browser_exe(rules, "Antigravity.exe"))
        aliased = bridge.load_rules_from_dict({"windows": {"aliases": {"Antigravity.exe": "codex"}}})
        self.assertEqual(bridge.match_target(aliased, "Antigravity.exe"), "codex")  # alias precedence

    def test_web_focus_freshness(self):
        now = 1_700_000_000.0
        health = {
            "webFocus": {"active": True, "site": "gemini", "ts": now - 5.0, "browser": "chromium"},
            "hubConfig": {"linkageMode": "smart"},
        }
        state = bridge.evaluate_web_focus(health, now, 0.5, 30.0)
        self.assertTrue(state.active)
        self.assertEqual(state.site, "gemini")
        self.assertFalse(bridge.evaluate_web_focus(health, now, 10.0, 30.0).active)  # hub snapshot stale
        self.assertFalse(bridge.evaluate_web_focus(health, now, None, 30.0).active)  # never polled
        self.assertFalse(bridge.evaluate_web_focus(None, now, 0.0, 30.0).active)
        self.assertFalse(bridge.evaluate_web_focus({}, now, 0.0, 30.0).active)
        inactive = {"webFocus": {"active": False, "site": "gemini", "ts": now}, "hubConfig": {"linkageMode": "smart"}}
        self.assertFalse(bridge.evaluate_web_focus(inactive, now, 0.5, 30.0).active)
        old = {"webFocus": {"active": True, "site": "gemini", "ts": now - 31.0}, "hubConfig": {"linkageMode": "smart"}}
        self.assertFalse(bridge.evaluate_web_focus(old, now, 0.5, 30.0).active)
        future = {"webFocus": {"active": True, "site": "gemini", "ts": now + 60.0}, "hubConfig": {"linkageMode": "smart"}}
        self.assertFalse(bridge.evaluate_web_focus(future, now, 0.5, 30.0).active)
        for mode in ("paused", "desktop_only"):
            paused = {
                "webFocus": {"active": True, "site": "gemini", "ts": now},
                "hubConfig": {"linkageMode": mode},
            }
            self.assertFalse(bridge.evaluate_web_focus(paused, now, 0.5, 30.0).active)
        self.assertFalse(bridge.evaluate_web_focus(health, now, 0.5, 30.0, mode="paused").active)

    def test_runtime_state_combines_foreground_and_web_focus(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = bridge.RulesManager(os.path.join(directory, "rules.json"))
            state = bridge.RuntimeState(manager)
            state.update_foreground(W.ForegroundInfo(hwnd=1, pid=10, exe="Antigravity.exe"), 100.0)
            context = state.context_for_hook()
            self.assertEqual(context.ai_kind, "antigravity")
            self.assertFalse(context.web_active)
            self.assertTrue(context.actionable)

            health = {
                "webFocus": {"active": True, "site": "chatgpt", "ts": time.time()},
                "hubConfig": {"linkageMode": "smart"},
                "resolved": "running",
            }
            state.update_health(health, "", "http://127.0.0.1:17575", 100.0)
            state.update_foreground(W.ForegroundInfo(hwnd=2, pid=20, exe="chrome.exe"), 100.1)
            context = state.context_for_hook()
            self.assertIsNone(context.ai_kind)
            self.assertTrue(context.web_active)
            self.assertTrue(state.health_snapshot()["webFocus"]["active"])

            state.update_foreground(W.ForegroundInfo(hwnd=3, pid=30, exe="notepad.exe"), 100.2)
            self.assertFalse(state.context_for_hook().web_active)

            # Poller silent for too long -> web routing turns off even in a browser.
            state.update_foreground(W.ForegroundInfo(hwnd=2, pid=20, exe="chrome.exe"), 106.0)
            self.assertFalse(state.context_for_hook().web_active)

            state.update_foreground(W.ForegroundInfo(hwnd=4, pid=40, exe="Codex.exe"), 107.0)
            self.assertEqual(state.context_for_hook().ai_kind, "codex")

    def test_status_file_heartbeat_detection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "bridge-status.json")
            self.assertFalse(bridge.read_instance_status(path)["running"])
            bridge.write_status_file(
                path, {"pid": os.getpid(), "updatedAt": time.time(), "app": "YogoAIBridge", "dryRun": False}
            )
            status = bridge.read_instance_status(path)
            self.assertTrue(status["running"])
            self.assertTrue(status["processAlive"])
            self.assertIsNotNone(status["status"])
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"pid": os.getpid(), "updatedAt": time.time() - 60}, handle)
            self.assertFalse(bridge.read_instance_status(path)["running"])


class ActionExecutorTest(unittest.TestCase):
    def _executor(self, rules=None, sender=None, health=None, web_post=None, dry_run=False):
        holder = {"health": health}
        executor = bridge.ActionExecutor(
            lambda: rules or bridge.default_rules(),
            lambda: holder["health"],
            sender if sender is not None else FakeSender(),
            web_post,
            None,
            dry_run=dry_run,
        )
        executor.holder = holder  # type: ignore[attr-defined]
        return executor

    def test_voice_and_named_actions_use_configured_shortcuts(self):
        sender = FakeSender()
        executor = self._executor(sender=sender)
        result = executor.run_desktop("voice", "antigravity")
        self.assertTrue(result["ok"])
        self.assertTrue(result["sent"])
        self.assertEqual(result["shortcut"], ["Ctrl+M"])
        self.assertEqual(sender.calls, [["Ctrl+M"]])

        expected = {
            "approve": ["Alt+Enter"],
            "reject": ["Alt+Shift+Backspace"],
            "cancel": ["Ctrl+D"],
            "new_chat": ["Ctrl+N"],
            "switch_chat": ["Ctrl+K"],
            "toggle_sidebar": ["Ctrl+B"],
            "toggle_model": ["Ctrl+/"],
        }
        for action, shortcut in expected.items():
            result = executor.run_desktop(action, "antigravity")
            self.assertTrue(result["ok"], action)
            self.assertEqual(result["shortcut"], shortcut, action)
        self.assertEqual(sender.calls, [["Ctrl+M"]] + list(expected.values()))

    def test_smart_send_or_stop_uses_hub_state(self):
        sender = FakeSender()
        executor = self._executor(sender=sender, health={"resolved": "thinking"})
        result = executor.run_desktop("smart_send_or_stop", "antigravity")
        self.assertTrue(result["ok"])
        self.assertEqual(result["decision"], "stop")
        self.assertEqual(result["shortcut"], ["Esc"])

        executor.holder["health"] = {"resolved": "success"}  # type: ignore[attr-defined]
        result = executor.run_desktop("smart_send_or_stop", "antigravity")
        self.assertEqual(result["decision"], "send")
        self.assertEqual(result["shortcut"], ["Enter"])

        executor.holder["health"] = None  # type: ignore[attr-defined]
        result = executor.run_desktop("smart_send_or_stop", "codex")
        self.assertEqual(result["decision"], "send")
        self.assertEqual(result["shortcut"], ["Enter"])
        self.assertEqual(sender.calls, [["Esc"], ["Enter"], ["Enter"]])

    def test_smart_send_or_stop_prefers_foreground_target_source(self):
        sender = FakeSender()
        executor = self._executor(
            sender=sender, health={"resolved": "success", "sources": {"antigravity": {"state": "running"}}}
        )
        result = executor.run_desktop("smart_send_or_stop", "antigravity")
        self.assertEqual(result["decision"], "stop")

    def test_ax_only_actions_degrade_gracefully(self):
        sender = FakeSender()
        executor = self._executor(sender=sender)
        for action in ("approve", "reject"):
            result = executor.run_desktop(action, "codex")
            self.assertFalse(result["ok"])
            self.assertEqual(result["error"], "not_configured")
            self.assertFalse(result["sent"])
        result = executor.run_desktop("side_question", "antigravity")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "not_configured")
        self.assertEqual(sender.calls, [])
        result = executor.run_desktop("does_not_exist", "antigravity")
        self.assertEqual(result["error"], "unknown_action")
        result = executor.run_desktop("voice", "unknown-target")
        self.assertEqual(result["error"], "unknown_target")

    def test_configured_override_enables_ax_only_action(self):
        rules = bridge.load_rules_from_dict({"windows": {"targets": {"codex": {"shortcuts": {"approve": "Ctrl+Enter"}}}}})
        sender = FakeSender()
        executor = self._executor(rules=rules, sender=sender)
        result = executor.run_desktop("approve", "codex")
        self.assertTrue(result["ok"])
        self.assertEqual(sender.calls, [["Ctrl+Enter"]])

    def test_knob_stepping_disabled_by_default_and_sequence_when_configured(self):
        sender = FakeSender()
        executor = self._executor(sender=sender)
        for action in ("step_up", "step_down", "knob_mute"):
            result = executor.run_desktop(action, "antigravity")
            self.assertFalse(result["ok"])
            self.assertEqual(result["error"], "not_configured")
        self.assertEqual(sender.calls, [])

        rules = bridge.load_rules_from_dict(
            {
                "windows": {
                    "knobUpKeys": ["Ctrl+/", "Down", "Enter"],
                    "knobDownKeys": ["Ctrl+/", "Up", "Enter"],
                    "knobMuteKeys": ["Ctrl+/"],
                }
            }
        )
        executor = self._executor(rules=rules, sender=sender)
        self.assertTrue(executor.run_desktop("step_up", "antigravity")["ok"])
        self.assertTrue(executor.run_desktop("step_down", "antigravity")["ok"])
        self.assertTrue(executor.run_desktop("knob_mute", "antigravity")["ok"])
        self.assertEqual(
            sender.calls,
            [["Ctrl+/", "Down", "Enter"], ["Ctrl+/", "Up", "Enter"], ["Ctrl+/"]],
        )

    def test_dry_run_never_sends_and_sender_failure_is_reported(self):
        sender = FakeSender()
        executor = self._executor(sender=sender, dry_run=True)
        result = executor.run_desktop("voice", "antigravity")
        self.assertTrue(result["ok"])
        self.assertFalse(result["sent"])
        self.assertEqual(sender.calls, [])
        self.assertIn("dry-run", result["message"])
        result = executor.run_desktop("step_up", "antigravity")
        self.assertEqual(result["error"], "not_configured")  # configuration problem still reported

        failing = self._executor(sender=FakeSender(ok=False))
        result = failing.run_desktop("voice", "antigravity")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "send_failed")

    def test_web_actions_forward_only_extension_actions(self):
        posts: list[tuple] = []

        def fake_post(url, action, timeout):
            posts.append((url, action, timeout))
            return {"ok": True, "item": {"id": 1, "action": action}}, ""

        rules = bridge.load_rules_from_dict({"windows": {"hubURL": "http://127.0.0.1:19999", "hubTimeoutMs": 400}})
        executor = self._executor(rules=rules, web_post=fake_post)
        result = executor.run_web("voice")
        self.assertTrue(result["ok"])
        self.assertTrue(result["sent"])
        self.assertEqual(posts, [("http://127.0.0.1:19999", "voice", 0.4)])
        result = executor.run_web("smart_send_or_stop")
        self.assertTrue(result["ok"])
        result = executor.run_web("approve")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "unsupported_action")
        self.assertEqual(len(posts), 2)

        result = self._executor(web_post=fake_post, dry_run=True).run_web("voice")
        self.assertTrue(result["ok"])
        self.assertFalse(result["sent"])
        self.assertEqual(len(posts), 2)

        result = self._executor(web_post=lambda url, action, timeout: (None, "URLError: refused")).run_web("voice")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "hub_unreachable")
        result = self._executor(web_post=lambda url, action, timeout: ({"ok": False, "error": "paused"}, "")).run_web("voice")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "hub_rejected")

    def test_extension_actions_match_content_js(self):
        content_path = REPO_ROOT / "browser-extension" / "content.js"
        if not content_path.exists():
            self.skipTest("browser-extension/content.js is not present in this checkout")
        source = content_path.read_text(encoding="utf-8")
        parsed = set(re.findall(r'action === "([^"]+)"', source)) | set(
            re.findall(r'action !== "([^"]+)"', source)
        )
        self.assertEqual(parsed, set(bridge.EXTENSION_ACTIONS))
        self.assertEqual(parsed, {"voice", "smart_send_or_stop"})


# ---------------------------------------------------------------------------
# Hook scripts: pure mappings
# ---------------------------------------------------------------------------

class ClaudeHookMappingTest(unittest.TestCase):
    def test_event_mapping_table(self):
        cases = [
            ("UserPromptSubmit", {}, "thinking"),
            ("PreToolUse", {}, "running"),
            ("PostToolUse", {"tool_response": "Error: boom"}, "error"),
            ("PostToolUse", {"tool_response": "tool error: nope"}, "error"),
            ("PostToolUse", {"tool_response": {"is_error": True}}, "error"),
            ("PostToolUse", {"toolResponse": {"success": False}}, "error"),
            ("PostToolUse", {"tool_response": {"exit_code": 2}}, "error"),
            ("PostToolUse", {"tool_response": {"exitCode": "1"}}, "error"),
            ("PostToolUseFailure", {}, "error"),
            ("PostToolUse", {"tool_response": "ok"}, None),
            ("PostToolUse", {"tool_response": {"is_error": False, "exit_code": 0}}, None),
            ("Notification", {"notification_type": "permission_prompt", "message": "Claude needs permission"}, "confirm"),
            ("Notification", {"title": "需要权限", "message": "请批准 Bash 调用"}, "confirm"),
            ("Notification", {"notificationType": "approval_required"}, "confirm"),
            ("Notification", {"title": "Notice", "message": "build finished"}, None),
            ("Stop", {"last_assistant_message": "Done."}, "success"),
            ("Stop", {"last_assistant_message": "继续吗？"}, "confirm"),
            ("Stop", {"lastAssistantMessage": 'Should I proceed?"*'}, "confirm"),
            ("SubagentStop", {"message": "全部完成"}, "success"),
            ("StopFailure", {"error": "API failure"}, "error"),  # Windows-port addition
            ("UnknownEvent", {}, None),
        ]
        for event, payload, expected in cases:
            with self.subTest(event=event, payload=payload):
                report = CLAUDE.handle(event, payload)
                if expected is None:
                    self.assertIsNone(report)
                else:
                    self.assertEqual(report, ("claude-code", expected, event))
        self.assertIsNone(CLAUDE.handle("PreToolUse", None))
        self.assertIsNone(CLAUDE.handle("PreToolUse", []))

    def test_tool_failed_helper_matches_original_semantics(self):
        self.assertTrue(CLAUDE.tool_failed({"tool_response": "  Error: x"}))
        self.assertTrue(CLAUDE.tool_failed({"tool_response": {"status": "failed"}}))
        self.assertTrue(CLAUDE.tool_failed({"error": "something"}))
        self.assertFalse(CLAUDE.tool_failed({"tool_response": "fine"}))
        self.assertFalse(CLAUDE.tool_failed({"tool_response": {"exit_code": 0}}))
        self.assertFalse(CLAUDE.tool_failed({"tool_response": {"exit_code": None}}))

    def test_hook_timeouts_are_bounded(self):
        self.assertLessEqual(CLAUDE.DEFAULT_TIMEOUT, CLAUDE.MAX_TIMEOUT)
        self.assertLessEqual(CLAUDE.MAX_TIMEOUT, 1.0)
        self.assertLessEqual(ANTIGRAVITY.DEFAULT_TIMEOUT, ANTIGRAVITY.MAX_TIMEOUT)
        self.assertLessEqual(ANTIGRAVITY.MAX_TIMEOUT, 1.0)


class AntigravityHookMappingTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)

    def _transcript(self, lines) -> str:
        path = os.path.join(self.tempdir.name, "transcript.jsonl")
        with open(path, "w", encoding="utf-8") as handle:
            for line in lines:
                handle.write((line if isinstance(line, str) else json.dumps(line, ensure_ascii=False)) + "\n")
        return path

    def test_event_mapping_table(self):
        cases = [
            ("SessionStart", {}, "thinking", "SessionStart"),
            ("PreInvocation", {"error": "ignored"}, "thinking", "PreInvocation"),
            ("PreToolUse", {}, "running", "PreToolUse"),
            ("PostToolUse", {}, None, None),
            ("PostToolUse", {"error": "  "}, None, None),
            ("PostToolUse", {"error": "boom", "toolCall": {"name": "run_command"}}, "error", "PostToolUse:run_command"),
            ("PostToolUse", {"error": "no tool call"}, "error", "PostToolUse:"),
            (
                "PostToolUse",
                {"error": "Wait for the user to handle this", "toolCall": {"name": "ask_user"}},
                "confirm",
                "PostToolUse:ask_user:user_prompt",
            ),
            (
                "PostToolUse",
                {"error": "The user now controls this task space now", "toolCall": {"name": "browser"}},
                "confirm",
                "PostToolUse:browser:user_prompt",
            ),
            ("Stop", {"error": "boom"}, "error", "Stop:error"),
            ("Stop", {"error": "boom", "terminationReason": "ERROR"}, "error", "Stop:ERROR"),
            ("Stop", {"terminationReason": "MAX_INVOCATIONS"}, "error", "Stop:MAX_INVOCATIONS"),
            ("Stop", {"terminationReason": "MAX_TOKEN_BUDGET_EXCEEDED"}, "error", "Stop:MAX_TOKEN_BUDGET_EXCEEDED"),
            ("Stop", {"fullyIdle": False}, "running", "Stop:bg_running"),
            ("Stop", {"fullyIdle": False, "terminationReason": "BACKGROUND_TASK"}, "running", "Stop:BACKGROUND_TASK"),
            ("Stop", {"terminationReason": "OK"}, "success", "Stop:OK"),
            ("Stop", {}, "success", "Stop:ok"),
            ("UnknownEven", {}, None, None),
        ]
        for event, payload, state, detail in cases:
            with self.subTest(event=event, payload=payload):
                report = ANTIGRAVITY.handle(event, payload)
                if state is None:
                    self.assertIsNone(report)
                else:
                    self.assertEqual(report, ("antigravity", state, detail))
        self.assertIsNone(ANTIGRAVITY.handle("Stop", None))
        self.assertIsNone(ANTIGRAVITY.handle("Stop", []))

    def test_stop_reads_transcript_for_confirmation(self):
        asked = self._transcript([{"source": "MODEL", "type": "PLANNER", "content": "Would you like me to continue?"}])
        self.assertEqual(
            ANTIGRAVITY.handle("Stop", {"transcriptPath": asked}), ("antigravity", "confirm", "Stop:confirm")
        )
        self.assertEqual(
            ANTIGRAVITY.handle("Stop", {"transcriptPath": asked, "terminationReason": "TURN_END"}),
            ("antigravity", "confirm", "Stop:TURN_END"),
        )
        done = self._transcript([{"source": "MODEL", "type": "PLANNER", "content": "All done."}])
        self.assertEqual(ANTIGRAVITY.handle("Stop", {"transcriptPath": done}), ("antigravity", "success", "Stop:ok"))
        # Error / background-running take precedence over the transcript.
        self.assertEqual(
            ANTIGRAVITY.handle("Stop", {"transcriptPath": asked, "error": "x"})[1], "error"
        )
        self.assertEqual(
            ANTIGRAVITY.handle("Stop", {"transcriptPath": asked, "fullyIdle": False})[1], "running"
        )

    def test_detect_waiting_confirmation_heuristics(self):
        def detect(lines):
            return ANTIGRAVITY.detect_waiting_confirmation(self._transcript(lines))

        # Question mark at the end of the latest non-GENERIC MODEL reply.
        self.assertTrue(detect([{"source": "MODEL", "type": "PLANNER", "content": "Shall I continue?"}]))
        self.assertTrue(detect([{"source": "MODEL", "type": "PLANNER", "content": "继续执行吗？"}]))
        # GENERIC and non-MODEL records are ignored.
        self.assertFalse(
            detect(
                [
                    {"source": "MODEL", "type": "GENERIC", "content": "Shall I?"},
                    {"source": "USER", "type": "PLANNER", "content": "Please confirm"},
                ]
            )
        )
        # Only the latest qualifying MODEL message counts.
        self.assertFalse(
            detect(
                [
                    {"source": "MODEL", "type": "PLANNER", "content": "Shall I continue?"},
                    {"source": "MODEL", "type": "PLANNER", "content": "Done."},
                ]
            )
        )
        # Confirmation phrases in the last two prose lines.
        self.assertTrue(
            detect([{"source": "MODEL", "type": "PLANNER", "content": "I found the file.\nPlease confirm before I delete it."}])
        )
        self.assertTrue(detect([{"source": "MODEL", "type": "PLANNER", "content": "Do you want me to run the tests?"}]))
        self.assertFalse(detect([{"source": "MODEL", "type": "PLANNER", "content": "I finished the refactor."}]))
        # Markdown list/table lines are not prose.
        self.assertFalse(
            detect([{"source": "MODEL", "type": "PLANNER", "content": "- please confirm\n- would you like"}])
        )
        # Invalid JSON lines and non-object JSON lines are skipped.
        path = self._transcript(
            ["not json", "[1, 2, 3]", json.dumps({"source": "MODEL", "type": "PLANNER", "content": "Ready?"})]
        )
        self.assertTrue(ANTIGRAVITY.detect_waiting_confirmation(path))
        # Missing / empty files.
        self.assertFalse(ANTIGRAVITY.detect_waiting_confirmation(""))
        self.assertFalse(ANTIGRAVITY.detect_waiting_confirmation(os.path.join(self.tempdir.name, "missing.jsonl")))
        empty = self._transcript([])
        self.assertFalse(ANTIGRAVITY.detect_waiting_confirmation(empty))
        # Only the last 40 KiB are read: the final question is still found in a large file.
        big = [{"source": "MODEL", "type": "PLANNER", "content": "x" * 1000} for _ in range(60)]
        big.append({"source": "MODEL", "type": "PLANNER", "content": "Continue?"})
        self.assertTrue(ANTIGRAVITY.detect_waiting_confirmation(self._transcript(big)))

    def test_decisions(self):
        self.assertEqual(ANTIGRAVITY.decision_for("PreToolUse", {}), {"decision": "allow"})
        self.assertEqual(ANTIGRAVITY.decision_for("Stop", {}), {"decision": "stop"})
        for event in ("SessionStart", "PostToolUse", "PreInvocation", "Unknown", ""):
            self.assertEqual(ANTIGRAVITY.decision_for(event, {}), {})


# ---------------------------------------------------------------------------
# Hook scripts: local mock hub end-to-end
# ---------------------------------------------------------------------------

class HookEndToEndTest(unittest.TestCase):
    def test_claude_hook_posts_state_and_prints_empty_object(self):
        with MockHub() as hub:
            payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "session_id": "abc", "cwd": r"C:\work"}
            proc = _run_hook("claude-led-hook.py", payload, {"YOGO_HUB_URL": hub.url})
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
            self.assertEqual(proc.stdout.strip(), b"{}")
            self.assertTrue(hub.wait_for(1))
            record = hub.records[0]
            self.assertEqual(record["path"], "/state")
            self.assertEqual(record["json"], {"source": "claude-code", "state": "running", "detail": "PreToolUse"})
            self.assertIn("application/json", record["headers"].get("Content-Type", ""))

    def test_claude_hook_ignores_unmapped_event(self):
        with MockHub() as hub:
            proc = _run_hook("claude-led-hook.py", {"hook_event_name": "PostToolUse", "tool_response": "ok"},
                             {"YOGO_HUB_URL": hub.url})
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout.strip(), b"{}")
            time.sleep(0.15)
            self.assertEqual(hub.records, [])

    def test_claude_hook_reads_utf8_stdin_on_a_legacy_windows_code_page(self):
        with MockHub() as hub:
            payload = {
                "hook_event_name": "Notification",
                "notification_type": "permission_request",
                "title": "需要权限",
                "message": "请批准 Bash 执行命令",
            }
            proc = _run_hook("claude-led-hook.py", payload, {"YOGO_HUB_URL": hub.url})
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
            self.assertEqual(proc.stdout.strip(), b"{}")
            self.assertTrue(hub.wait_for(1))
            self.assertEqual(
                hub.records[0]["json"], {"source": "claude-code", "state": "confirm", "detail": "Notification"}
            )

    def test_claude_hook_with_invalid_stdin_still_exits_cleanly(self):
        with MockHub() as hub:
            proc = _run_hook("claude-led-hook.py", None, {"YOGO_HUB_URL": hub.url}, raw_stdin=b"{not json")
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout.strip(), b"{}")
            proc = _run_hook("claude-led-hook.py", None, {"YOGO_HUB_URL": hub.url}, raw_stdin=b"")
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout.strip(), b"{}")
            time.sleep(0.15)
            self.assertEqual(hub.records, [])

    def test_claude_hook_hub_unreachable_returns_fast(self):
        port = _unused_local_port()
        started = time.monotonic()
        proc = _run_hook(
            "claude-led-hook.py",
            {"hook_event_name": "UserPromptSubmit"},
            {"YOGO_HUB_URL": f"http://127.0.0.1:{port}"},
            args=["--timeout", "0.2"],
        )
        elapsed = time.monotonic() - started
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        self.assertEqual(proc.stdout.strip(), b"{}")
        self.assertLess(elapsed, 10.0)

    def test_claude_hook_hub_url_flag(self):
        with MockHub() as hub:
            proc = _run_hook("claude-led-hook.py", {"hook_event_name": "UserPromptSubmit"}, {}, args=["--hub-url", hub.url])
            self.assertEqual(proc.returncode, 0)
            self.assertTrue(hub.wait_for(1))
            self.assertEqual(hub.records[0]["json"]["state"], "thinking")

    def test_antigravity_hook_pretooluse_posts_and_allows(self):
        with MockHub() as hub:
            payload = {"hookEventName": "PreToolUse", "toolCall": {"name": "run_command", "arguments": {}}}
            proc = _run_hook("antigravity-led-hook.py", payload, {"YOGO_HUB_URL": hub.url})
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
            self.assertEqual(json.loads(proc.stdout.decode("utf-8")), {"decision": "allow"})
            self.assertTrue(hub.wait_for(1))
            record = hub.records[0]
            self.assertEqual(record["path"], "/state")
            self.assertEqual(
                record["json"], {"source": "antigravity", "state": "running", "detail": "PreToolUse"}
            )

    def test_antigravity_hook_stop_reads_transcript_and_posts_confirm(self):
        with tempfile.TemporaryDirectory() as directory:
            transcript = os.path.join(directory, "transcript.jsonl")
            with open(transcript, "w", encoding="utf-8") as handle:
                handle.write(json.dumps({"source": "MODEL", "type": "PLANNER", "content": "需要继续吗？"}, ensure_ascii=False) + "\n")
            with MockHub() as hub:
                payload = {"hookEventName": "Stop", "transcriptPath": transcript, "fullyIdle": True}
                proc = _run_hook("antigravity-led-hook.py", payload, {"YOGO_HUB_URL": hub.url})
                self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
                self.assertEqual(json.loads(proc.stdout.decode("utf-8")), {"decision": "stop"})
                self.assertTrue(hub.wait_for(1))
                self.assertEqual(
                    hub.records[0]["json"], {"source": "antigravity", "state": "confirm", "detail": "Stop:confirm"}
                )

    def test_antigravity_hook_error_and_idle_stop(self):
        with MockHub() as hub:
            proc = _run_hook(
                "antigravity-led-hook.py",
                {"hookEventName": "Stop", "terminationReason": "ERROR"},
                {"YOGO_HUB_URL": hub.url},
            )
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(json.loads(proc.stdout.decode("utf-8")), {"decision": "stop"})
            self.assertTrue(hub.wait_for(1))
            self.assertEqual(hub.records[0]["json"]["state"], "error")
            self.assertEqual(hub.records[0]["json"]["detail"], "Stop:ERROR")

    def test_antigravity_hook_invalid_or_unmapped_input(self):
        with MockHub() as hub:
            for raw, expected in ((b"{not json", b"{}"), (b"", b"{}"), (b"[1,2,3]", b"{}"), (b'{"hookEventName":"Nope"}', b"{}")):
                with self.subTest(raw=raw):
                    proc = _run_hook("antigravity-led-hook.py", None, {"YOGO_HUB_URL": hub.url}, raw_stdin=raw)
                    self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
                    self.assertEqual(proc.stdout.strip(), expected)
            time.sleep(0.15)
            self.assertEqual(hub.records, [])

    def test_antigravity_hook_accepts_snake_case_event_name(self):
        with MockHub() as hub:
            proc = _run_hook(
                "antigravity-led-hook.py", {"hook_event_name": "SessionStart"}, {"YOGO_HUB_URL": hub.url}
            )
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(json.loads(proc.stdout.decode("utf-8")), {})
            self.assertTrue(hub.wait_for(1))
            self.assertEqual(hub.records[0]["json"]["state"], "thinking")

    def test_direct_emit_helpers(self):
        with MockHub() as hub:
            self.assertTrue(CLAUDE.emit_led("thinking", "UserPromptSubmit", hub_url=hub.url, timeout=0.5))
            self.assertTrue(ANTIGRAVITY.emit_led("error", "Stop:error", hub_url=hub.url + "/", timeout=0.5))
            self.assertTrue(hub.wait_for(2))
            states = [(record["json"]["source"], record["json"]["state"], record["json"]["detail"]) for record in hub.records]
            self.assertEqual(
                states,
                [("claude-code", "thinking", "UserPromptSubmit"), ("antigravity", "error", "Stop:error")],
            )
        self.assertFalse(CLAUDE.emit_led("thinking", "x", hub_url="http://127.0.0.1:1", timeout=0.1))
        self.assertFalse(ANTIGRAVITY.emit_led("thinking", "x", hub_url="http://127.0.0.1:1", timeout=0.1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
