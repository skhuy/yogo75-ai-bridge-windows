# -*- coding: utf-8 -*-
"""Mock ``yogo-led`` used by the hub tests (no HID access needed).

Every invocation is appended to ``$MOCK_LED_LOG`` as one JSON line so tests
can assert what the hub asked the driver to do.
"""
import json
import os
import sys
import time


def main():
    args = sys.argv[1:]
    log_path = os.environ.get("MOCK_LED_LOG")
    if log_path:
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"args": args, "ts": time.time()}) + "\n")
    if args and args[0] == "--status":
        print(json.dumps({"connected": True, "transport": "mock", "pid": 0}))
        return 0
    if args and args[0] in ("--list-effects", "--list-statics", "--list-motions"):
        print(json.dumps([]))
        return 0
    if args and args[0] == "--self-test":
        print("SELF_TEST_OK mock")
        return 0
    if args and args[0] == "--preview-json":
        print("OK ack=0x55 transport=mock preview=1")
        return 0
    if args and args[0] == "--wait-idle":
        return 0
    if args and args[0] in ("--daemon", "--preview-daemon"):
        return 0
    if args:
        print(f"OK ack=0x55 transport=mock state={args[0]}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
