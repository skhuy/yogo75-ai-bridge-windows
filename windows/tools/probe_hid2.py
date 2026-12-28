# -*- coding: utf-8 -*-
"""Low-level live probe of the YOGO raw HID link (unlock + read live config)."""
import faulthandler
import sys
import types
import os

faulthandler.dump_traceback_later(6, exit=True)

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Minimal stand-in for yogo_win.protocol until the renderer port lands.
proto = types.ModuleType("yogo_win.protocol")
proto.TARGET_VID = 0x373B
proto.WIRED_PID = 0x119B
proto.WIRELESS_24G_PID = 0x11FF
proto.TARGET_USAGE_PAGE = 0xFF60
proto.TARGET_USAGE = 0x0061
proto.DEFAULT_CONFIG_56 = bytes(56)


def make_read_config_packets(max_data_len, report_size, next_seq):
    specs = [(0, 24), (24, 24), (48, 16)] if max_data_len <= 24 else [(0, 56)]
    out = []
    for offset, length in specs:
        pkt = [0] * report_size
        pkt[0] = 0xAA
        pkt[1] = 0x14
        pkt[2] = offset & 0xFF
        pkt[3] = (offset >> 8) & 0xFF
        pkt[4] = length & 0xFF
        pkt[5] = next_seq() & 0xFF
        out.append((offset, length, pkt))
    return out


def make_write_config_packets(buf64, max_data_len, report_size, next_seq):
    step = max(8, max_data_len)
    total, offset, out = 64, 0, []
    while offset < total:
        chunk = min(step, total - offset)
        pkt = [0] * report_size
        pkt[0], pkt[1] = 0xAA, 0x15
        pkt[2], pkt[3], pkt[4], pkt[5] = offset & 0xFF, (offset >> 8) & 0xFF, chunk & 0xFF, next_seq() & 0xFF
        pkt[8:8 + chunk] = buf64[offset:offset + chunk]
        out.append(pkt)
        offset += chunk
    return out


def make_live_frame_packets(pixels, max_data_len, report_size, next_seq):
    payload = []
    for i in range(36):
        r, g, b = pixels[i] if i < len(pixels) else (0, 0, 0)
        v = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
        payload += [v & 0xFF, (v >> 8) & 0xFF]
    step = max(8, max_data_len)
    offset, out = 0, []
    while offset < 72:
        chunk = min(step, 72 - offset)
        pkt = [0] * report_size
        pkt[0], pkt[1] = 0xAA, 0x3C
        pkt[2], pkt[3], pkt[4], pkt[5] = offset & 0xFF, (offset >> 8) & 0xFF, chunk & 0xFF, next_seq() & 0xFF
        pkt[8:8 + chunk] = payload[offset:offset + chunk]
        out.append(pkt)
        offset += chunk
    return out


proto.make_read_config_packets = make_read_config_packets
proto.make_write_config_packets = make_write_config_packets
proto.make_live_frame_packets = make_live_frame_packets
sys.modules["yogo_win.protocol"] = proto

import yogo_win.hidwin as h  # noqa: E402

print("devices:", h.enumerate_devices())
info = h.find_device()
print("selected:", info)
if info is None:
    sys.exit(1)

if os.environ.get("YOGO_HID_NO_PREFIX"):
    info.report_id = None
conn = h.Connection()
try:
    conn.open(info)
    print("opened", conn.transport_name)
    # unlock
    pkt = [0] * info.report_size
    pkt[0], pkt[1] = 0xAA, 0x10
    pkt[5] = conn._next_seq()
    reply = conn.send_and_wait_ack(pkt, timeout_sec=2.0)
    print("unlock reply:", bytes(reply).hex(" "))
    live = conn.read_live_config()
    if live is None:
        print("read_live_config FAILED")
    else:
        buf, length = live
        print(f"live config len={length}")
        print(bytes(buf[:length]).hex(" "))
        print("dot-matrix block [30..37]:", bytes(buf[30:38]).hex(" "))
finally:
    conn.close()
