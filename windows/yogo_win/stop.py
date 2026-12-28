# -*- coding: utf-8 -*-
"""Stop the Windows YOGO AI Bridge background processes (hub, bridge, LED daemon).

Only processes recorded in the per-user pid files whose image is a Python
executable are terminated, so a stale pid file can never kill an unrelated app.
"""
from __future__ import annotations

import json
import os
import signal
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_PKG_PARENT = os.path.dirname(_HERE)
if _PKG_PARENT not in sys.path:
    sys.path.insert(0, _PKG_PARENT)

from yogo_win import paths  # noqa: E402
from yogo_win import led as led_driver  # noqa: E402


def _read_pid(pid_file, json_key=None):
    try:
        with open(pid_file, "r", encoding="utf-8-sig") as fh:
            text = fh.read().strip()
        if json_key:
            data = json.loads(text)
            value = data.get(json_key)
            return int(value) if isinstance(value, int) and value > 1 else None
        return int(text)
    except (OSError, ValueError, TypeError):
        return None


def _stop(pid_file, label, json_key=None):
    if not os.path.exists(pid_file):
        return False
    pid = _read_pid(pid_file, json_key)
    if not pid:
        return False
    if pid <= 1 or pid == os.getpid():
        return False
    image = led_driver._process_image_name(pid)
    if not image.startswith("python"):
        print(f"[skip] {label}: pid {pid} is not Python ({image or 'gone'})")
        return False
    if not led_driver._process_is_alive(pid):
        try:
            os.unlink(pid_file)
        except OSError:
            pass
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        pass
    deadline = time.time() + 3
    while time.time() < deadline and led_driver._process_is_alive(pid):
        time.sleep(0.05)
    print(f"[stopped] {label} pid={pid}")
    try:
        if os.path.exists(pid_file) and open(pid_file, encoding="utf-8").read().strip() == str(pid):
            os.unlink(pid_file)
    except OSError:
        pass
    return True


def main():
    stopped = 0
    for pid_file, label, key in ((paths.hub_pid_path(), "hub", None),
                                 (paths.bridge_status_path(), "bridge", "pid"),
                                 (paths.pid_path(), "led-daemon", None)):
        if _stop(pid_file, label, key):
            stopped += 1
    if stopped == 0:
        print("no running YOGO AI Bridge processes found")
    return 0


if __name__ == "__main__":
    sys.exit(main())
