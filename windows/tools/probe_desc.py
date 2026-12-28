# -*- coding: utf-8 -*-
"""Dump the HID report descriptor of the YOGO vendor interface."""
import ctypes
import os
import sys
from ctypes import wintypes

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Import hidwin with a stub protocol (descriptor query does not touch protocol).
import types
proto = types.ModuleType("yogo_win.protocol")
proto.TARGET_VID = 0x373B
proto.WIRED_PID = 0x119B
proto.WIRELESS_24G_PID = 0x11FF
proto.TARGET_USAGE_PAGE = 0xFF60
proto.TARGET_USAGE = 0x0061
proto.DEFAULT_CONFIG_56 = bytes(56)
proto.make_live_frame_packets = proto.make_write_config_packets = proto.make_read_config_packets = lambda *a, **k: []
sys.modules["yogo_win.protocol"] = proto

import yogo_win.hidwin as h

k = h._kernel32
k.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                              ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
k.DeviceIoControl.restype = wintypes.BOOL

info = h.find_device()
print("info:", info, "input_len", info.input_len, "output_len", info.output_len)
handle = k.CreateFileW(info.path, 0xC0000000, 3, None, 3, 0, None)
if handle == h.INVALID_HANDLE_VALUE:
    print("open failed", ctypes.get_last_error()); sys.exit(1)
buf = ctypes.create_string_buffer(4096)
returned = wintypes.DWORD(0)
IOCTL_HID_GET_REPORT_DESCRIPTOR = 0x000B0004
ok = k.DeviceIoControl(handle, IOCTL_HID_GET_REPORT_DESCRIPTOR, None, 0, buf, 4096, ctypes.byref(returned), None)
print("ioctl ok:", ok, "err", ctypes.get_last_error(), "returned", returned.value)
k.CloseHandle(handle)
if not ok:
    sys.exit(1)
desc = buf.raw[:returned.value]
print("descriptor:", desc.hex(" "))

# Parse HID items (short items only; enough for report id/size/count)
i = 0
report_size = 0
report_count = 0
report_id = 0
usage_page = 0
size_map = {0: 0, 1: 1, 2: 2, 3: 4}
while i < len(desc):
    b = desc[i]; i += 1
    if b == 0xFE:  # long item
        dlen = desc[i]; i += 2 + dlen
        continue
    size = size_map[b & 3]
    typ = (b >> 2) & 3
    tag = (b >> 4) & 0xF
    val = int.from_bytes(desc[i:i + size], "little", signed=False)
    i += size
    if typ == 1 and tag == 0:  # Usage Page
        usage_page = val
    elif typ == 1 and tag == 7:  # Report Size
        report_size = val
    elif typ == 1 and tag == 8:  # Report ID
        report_id = val
    elif typ == 1 and tag == 9:  # Report Count
        report_count = val
    elif typ == 1 and tag == 6:  # Report Type: 1=Input 2=Output 3=Feature
        print(f"MAIN report type={val} id={report_id} size={report_size} count={report_count} bits={report_size*report_count} page=0x{usage_page:04x}")
    elif typ == 0 and tag == 0xA:  # Collection
        print(f"COLLECTION page=0x{usage_page:04x} val=0x{val:x}")
    elif typ == 0 and tag == 0xC:  # End Collection
        print("END COLLECTION")
    elif typ == 1 and tag == 0 and usage_page == 0xFF60:
        pass
