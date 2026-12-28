# -*- coding: utf-8 -*-
"""Query HID output/input value caps for report IDs."""
import ctypes
import os
import sys
import types
from ctypes import wintypes

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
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


class VP_Range(ctypes.Structure):
    _fields_ = [("UsageMin", wintypes.USHORT), ("UsageMax", wintypes.USHORT),
                ("StringMin", wintypes.USHORT), ("StringMax", wintypes.USHORT),
                ("DesignatorMin", wintypes.USHORT), ("DesignatorMax", wintypes.USHORT),
                ("DataIndexMin", wintypes.USHORT), ("DataIndexMax", wintypes.USHORT)]


class VP_NotRange(ctypes.Structure):
    _fields_ = [("Usage", wintypes.USHORT), ("Reserved1", wintypes.USHORT),
                ("StringIndex", wintypes.USHORT), ("Reserved2", wintypes.USHORT),
                ("DesignatorIndex", wintypes.USHORT), ("Reserved3", wintypes.USHORT),
                ("DataIndex", wintypes.USHORT), ("Reserved4", wintypes.USHORT)]


class VP_Union(ctypes.Union):
    _fields_ = [("Range", VP_Range), ("NotRange", VP_NotRange)]


class HIDP_VALUE_CAPS(ctypes.Structure):
    _fields_ = [
        ("UsagePage", wintypes.USHORT), ("ReportID", ctypes.c_ubyte),
        ("IsAlias", ctypes.c_ubyte), ("BitField", wintypes.USHORT),
        ("LinkCollection", wintypes.USHORT), ("LinkUsage", wintypes.USHORT),
        ("LinkUsagePage", wintypes.USHORT), ("IsRange", ctypes.c_ubyte),
        ("IsStringRange", ctypes.c_ubyte), ("IsDesignatorRange", ctypes.c_ubyte),
        ("IsAbsolute", ctypes.c_ubyte), ("Reserved", wintypes.ULONG * 10),
        ("u", VP_Union),
    ]


h._hid.HidP_GetValueCaps.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(wintypes.ULONG), ctypes.c_void_p]
h._hid.HidP_GetValueCaps.restype = wintypes.ULONG

info = h.find_device()
handle = h._kernel32.CreateFileW(info.path, 0, 3, None, 3, 0, None)
pre = ctypes.c_void_p()
print("preparsed:", h._hid.HidD_GetPreparsedData(handle, ctypes.byref(pre)))
for rtype, name in ((0, "input"), (1, "output"), (2, "feature")):
    cnt = wintypes.ULONG(64)
    arr = (HIDP_VALUE_CAPS * 64)()
    status = h._hid.HidP_GetValueCaps(rtype, arr, ctypes.byref(cnt), pre)
    print(f"{name}: status=0x{status:x} count={cnt.value}")
    for j in range(min(cnt.value, 64)):
        c = arr[j]
        print(f"  page=0x{c.UsagePage:04x} reportID={c.ReportID} bitfield=0x{c.BitField:x} link Collection={c.LinkCollection} isRange={c.IsRange}")
h._hid.HidD_FreePreparsedData(pre)
h._kernel32.CloseHandle(handle)
