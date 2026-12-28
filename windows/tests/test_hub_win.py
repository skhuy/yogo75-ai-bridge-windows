# -*- coding: utf-8 -*-
"""End-to-end tests of the Windows hub against a mock LED driver.

Starts the real hub process on a free localhost port with a temporary data
directory and ``YOGO_LED_BIN`` pointing at ``windows/tools/mock_led.py``.
No HID hardware and no third-party packages are required.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
WINDOWS = os.path.dirname(HERE)
REPO = os.path.dirname(WINDOWS)
HUB = os.path.join(WINDOWS, "yogo_win", "hub.py")
MOCK_LED = os.path.join(WINDOWS, "tools", "mock_led.py")


def free_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


class HubClient:
    def __init__(self, base):
        self.base = base

    def request(self, method, path, body=None, timeout=10):
        data = None
        headers = {}
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                return resp.status, json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            try:
                obj = json.loads(raw.decode("utf-8"))
            except Exception:
                obj = {"raw": raw.decode("utf-8", "replace")}
            return exc.code, obj

    def get(self, path, timeout=10):
        return self.request("GET", path, timeout=timeout)

    def post(self, path, body, timeout=10):
        return self.request("POST", path, body, timeout=timeout)


class HubTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="yogo-hub-test-")
        cls.data_dir = os.path.join(cls.tmp, "data")
        cls.log_path = os.path.join(cls.tmp, "mock-led.jsonl")
        port = free_port()
        env = dict(os.environ)
        env.update({
            "YOGO_DATA_DIR": cls.data_dir,
            "YOGO_HUB_PORT": str(port),
            "YOGO_HUB_HOST": "127.0.0.1",
            "YOGO_LED_BIN": MOCK_LED,
            "MOCK_LED_LOG": cls.log_path,
            "PYTHONUTF8": "1",
            "PYTHONIOENCODING": "utf-8",
        })
        for key in ("HUB_CONFIG_PATH", "LED_CONFIG_PATH", "RULES_PATH", "YOGO_LED_CONFIG",
                    "YOGO_WEB_FOCUS_FILE"):
            env.pop(key, None)
        cls.proc = subprocess.Popen(
            [sys.executable, HUB], env=env, cwd=WINDOWS,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.client = HubClient(f"http://127.0.0.1:{port}")
        deadline = time.time() + 15
        last_err = None
        while time.time() < deadline:
            if cls.proc.poll() is not None:
                raise RuntimeError(f"hub exited early rc={cls.proc.returncode}")
            try:
                status, obj = cls.client.get("/health", timeout=1)
                if status == 200 and obj.get("ok"):
                    break
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                time.sleep(0.15)
        else:
            raise RuntimeError(f"hub did not become ready: {last_err}")

    @classmethod
    def tearDownClass(cls):
        try:
            cls.proc.terminate()
            cls.proc.wait(timeout=5)
        except Exception:
            try:
                cls.proc.kill()
            except Exception:
                pass
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def read_led_calls(self):
        if not os.path.exists(self.log_path):
            return []
        with open(self.log_path, encoding="utf-8") as fh:
            return [json.loads(line)["args"] for line in fh if line.strip()]

    def test_01_health_defaults(self):
        status, obj = self.client.get("/health")
        self.assertEqual(status, 200)
        self.assertTrue(obj["ok"])
        self.assertEqual(obj["resolved"], "idle")
        self.assertEqual(obj["hubConfig"]["linkageMode"], "smart")
        self.assertEqual(obj["hardware"]["transport"], "mock")
        self.assertTrue(obj["hardware"]["connected"])

    def test_02_catalog_and_setup_info(self):
        status, cat = self.client.get("/catalog")
        self.assertEqual(status, 200)
        self.assertEqual(len(cat["effects"]), 20)
        self.assertEqual(len(cat["statics"]), 40)
        self.assertEqual(len(cat["motions"]), 20)
        self.assertIn("running", cat["defaultStyles"])
        status, info = self.client.get("/setup-info")
        self.assertEqual(status, 200)
        self.assertEqual(info["platform"], "win32")
        self.assertTrue(info["claudeHook"].endswith("claude-led-hook.py"))

    def test_03_state_machine_and_led_emission(self):
        status, obj = self.client.post("/state", {"source": "claude-code", "state": "running", "detail": "t"})
        self.assertEqual(status, 200)
        self.assertEqual(obj["resolved"], "running")
        self.assertEqual(obj["winner"], "claude-code")
        self.assertTrue(any(call and call[0] == "running" for call in self.read_led_calls()))
        # error outranks running
        status, obj = self.client.post("/state", {"source": "codex", "state": "error", "detail": "boom"})
        self.assertEqual(obj["resolved"], "error")
        # idle removes only that source
        self.client.post("/state", {"source": "codex", "state": "idle"})
        _, health = self.client.get("/health")
        self.assertEqual(health["resolved"], "running")
        self.assertNotIn("codex", health["sources"])
        self.client.post("/state", {"source": "claude-code", "state": "idle"})
        # force-state success
        status, obj = self.client.post("/force-state", {"state": "success"})
        self.assertEqual(status, 200)
        self.assertEqual(obj["resolved"], "success")
        # invalid state -> 400
        status, obj = self.client.post("/force-state", {"state": "nope"})
        self.assertEqual(status, 400)
        # clear via manual idle
        self.client.post("/force-state", {"state": "idle"})
        self.client.post("/state", {"source": "claude-code", "state": "idle"})
        _, health = self.client.get("/health")
        self.assertEqual(health["resolved"], "idle")

    def test_04_linkage_modes(self):
        self.client.post("/state", {"source": "web-gemini", "state": "thinking", "active": True,
                                   "site": "gemini", "browser": "chrome"})
        _, health = self.client.get("/health")
        self.assertEqual(health["webFocus"]["active"], True)
        status, cfg = self.client.post("/hub-config", {"linkageMode": "web_only"})
        self.assertEqual(status, 200)
        self.assertEqual(cfg["linkageMode"], "web_only")
        self.client.post("/state", {"source": "claude-code", "state": "running"})
        _, health = self.client.get("/health")
        self.assertEqual(health["resolved"], "thinking")
        # paused releases the keyboard to onboard
        status, cfg = self.client.post("/hub-config", {"linkageMode": "paused"})
        self.assertEqual(status, 200)
        _, health = self.client.get("/health")
        self.assertEqual(health["resolved"], "idle")
        self.assertTrue(any(call and call[0] == "onboard" for call in self.read_led_calls()))
        # web-action is ignored while paused
        status, res = self.client.post("/web-action", {"action": "voice"})
        self.assertEqual(status, 200)
        self.assertTrue(res.get("ignored"))
        self.client.post("/hub-config", {"linkageMode": "smart"})
        self.client.post("/force-state", {"state": "idle"})

    def test_05_led_config_revision_and_patch(self):
        status, cfg = self.client.get("/led-config")
        self.assertEqual(status, 200)
        rev = cfg["_revision"]
        style = {"kind": "effect", "effect": "matrix_rain", "colorMode": "rainbow",
                 "brightness": 80, "motionStyle": "wave"}
        status, saved = self.client.post("/led-config", {"patch": {"states": {"thinking": style}},
                                                        "baseRevision": rev})
        self.assertEqual(status, 200, saved)
        self.assertEqual(saved["_revision"], rev + 1)
        self.assertEqual(saved["states"]["thinking"]["effect"], "matrix_rain")
        # stale base editing the same key -> 409 with current config
        status, conflict = self.client.post("/led-config", {"patch": {"states": {"thinking": style}},
                                                           "baseRevision": rev})
        self.assertEqual(status, 409)
        self.assertIn("_conflicts", conflict)
        # invalid style -> 400
        status, _ = self.client.post("/led-config", {"patch": {"states": {"thinking": {"brightness": 1000}}},
                                                    "baseRevision": saved["_revision"]})
        self.assertEqual(status, 400)

    def test_06_preview(self):
        status, res = self.client.post("/preview", {"style": {"kind": "effect", "effect": "ai_gemini_star"},
                                                   "durationSec": 2})
        self.assertEqual(status, 200, res)
        self.assertTrue(res["ok"])
        calls = self.read_led_calls()
        self.assertTrue(any(len(c) >= 2 and c[0] == "--preview-json" for c in calls))
        # invalid duration type
        status, _ = self.client.post("/preview", {"style": {}, "durationSec": "x"})
        self.assertEqual(status, 400)

    def test_07_actions_and_poll(self):
        self.client.post("/hub-config", {"webSideKeysEnabled": True, "linkageMode": "smart"})
        status, res = self.client.post("/web-action", {"action": "voice"})
        self.assertEqual(status, 200)
        self.assertTrue(res["ok"])
        item_id = res["item"]["id"]
        status, polled = self.client.get(f"/poll?since={item_id - 1}&timeout=1")
        self.assertEqual(status, 200)
        self.assertTrue(any(a["action"] == "voice" for a in polled["actions"]))
        status, res = self.client.post("/web-action", {"action": ""})
        self.assertEqual(status, 400)

    def test_08_rules_roundtrip(self):
        rules = {"targets": {}, "windows": {"topKeys": ["F13"]}}
        status, saved = self.client.post("/rules", rules)
        self.assertEqual(status, 200)
        status, loaded = self.client.get("/rules")
        self.assertEqual(status, 200)
        self.assertEqual(loaded, rules)

    def test_09_static_console_files(self):
        req = urllib.request.Request(self.client.base + "/")
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            html = resp.read()
        self.assertIn(b"<html", html.lower())

    def test_10_unknown_endpoint(self):
        status, _ = self.client.get("/does-not-exist")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
