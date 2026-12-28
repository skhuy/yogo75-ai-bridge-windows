# -*- coding: utf-8 -*-
"""Real-hardware smoke test: hub -> led.py -> YOGO 75 PRO HID (no mocks).

Starts the hub on a temporary port and data dir, forces the running state,
checks that the animation daemon is alive, then returns to idle and cleans up.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

WINDOWS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HUB = os.path.join(WINDOWS, "yogo_win", "hub.py")
LED = os.path.join(WINDOWS, "yogo_win", "led.py")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def call(base, method, path, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    status = json.loads(subprocess.check_output([sys.executable, LED, "--status"], text=True, encoding="utf-8"))
    print("status:", status)
    if not status.get("connected"):
        print("SMOKE_SKIP: keyboard not present")
        return 0
    tmp = tempfile.mkdtemp(prefix="yogo-smoke-")
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    env = dict(os.environ, YOGO_DATA_DIR=tmp, YOGO_HUB_PORT=str(port), PYTHONUTF8="1")
    for key in ("HUB_CONFIG_PATH", "LED_CONFIG_PATH", "RULES_PATH", "YOGO_LED_CONFIG",
                "YOGO_LED_BIN", "YOGO_WEB_FOCUS_FILE"):
        env.pop(key, None)
    hub = subprocess.Popen([sys.executable, HUB], env=env, cwd=WINDOWS,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ok = False
    try:
        for _ in range(80):
            try:
                h = call(base, "GET", "/health")
                if h.get("ok"):
                    break
            except Exception:
                time.sleep(0.15)
        else:
            print("SMOKE_FAIL: hub not ready")
            return 1
        print("health hardware:", h["hardware"])
        res = call(base, "POST", "/force-state", {"state": "running"})
        print("force running -> resolved:", res["resolved"], "led:", res["led"].get("rc"), res["led"].get("out", "")[:80])
        time.sleep(0.8)
        h = call(base, "GET", "/health")
        print("health: resolved=", h["resolved"], "lastEmitted=", h["lastEmitted"],
              "daemonAlive=", h["daemonAlive"], "output=", h["output"])
        if not (h["resolved"] == "running" and h["lastEmitted"] == "running" and h["daemonAlive"]):
            print("SMOKE_FAIL: running state was not applied")
            return 1
        res = call(base, "POST", "/force-state", {"state": "idle"})
        print("force idle -> resolved:", res["resolved"], "led:", res["led"].get("rc"), res["led"].get("out", "")[:80])
        time.sleep(0.8)
        h = call(base, "GET", "/health")
        print("health: resolved=", h["resolved"], "lastEmitted=", h["lastEmitted"],
              "daemonAlive=", h["daemonAlive"])
        if h["resolved"] != "idle" or h["lastEmitted"] != "idle" or h["daemonAlive"]:
            print("SMOKE_FAIL: idle state was not restored")
            return 1
        call(base, "POST", "/release", {})
        print("release -> onboard ok")
        ok = True
        print("SMOKE_OK: real keyboard state pipeline works")
        return 0
    finally:
        hub.terminate()
        try:
            hub.wait(timeout=5)
        except Exception:
            hub.kill()
        subprocess.run([sys.executable, LED, "idle"], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.3)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
