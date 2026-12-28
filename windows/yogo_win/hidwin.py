# -*- coding: utf-8 -*-
"""Windows raw HID transport for the ATK YOGO 75 PRO dot-matrix screen.

Ported from ``Sources/yogo-led/main.swift`` (MIT).  The macOS build uses IOKit;
this module talks to the same USB / 2.4G vendor HID collection (usage page
0xFF60, usage 0x0061, VID 0x373B) through the Windows HID class driver with
ctypes only (no third-party packages).

Windows notes
-------------
* ``HidP_GetCaps`` reports InputReportByteLength / OutputReportByteLength that
  include the one-byte Report ID prefix.  For the 2.4G dongle that is 33 bytes
  (Report ID 0 + 32 bytes of protocol data), wired is 65 (0 + 64).
* ``ReadFile``/``WriteFile`` buffers therefore carry a leading Report ID byte.
  Incoming buffers are normalised so callers see the same packet layout as the
  Swift implementation (packet[0] == 0xAA).
"""
from __future__ import annotations

import ctypes
import os
import threading
import time
from ctypes import wintypes

from .protocol import (
    DEFAULT_CONFIG_56,
    TARGET_USAGE,
    TARGET_USAGE_PAGE,
    TARGET_VID,
    WIRED_PID,
    WIRELESS_24G_PID,
    make_live_frame_packets,
    make_read_config_packets,
    make_write_config_packets,
)

# ---------------------------------------------------------------------------
# Win32 constants / structures
# ---------------------------------------------------------------------------
DIGCF_PRESENT = 0x02
DIGCF_DEVICEINTERFACE = 0x10
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x01
FILE_SHARE_WRITE = 0x02
OPEN_EXISTING = 3
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
FILE_FLAG_OVERLAPPED = 0x40000000
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 258
ERROR_IO_PENDING = 997
ERROR_OPERATION_ABORTED = 995
ERROR_ACCESS_DENIED = 5
ERROR_FILE_NOT_FOUND = 2
ERROR_GEN_FAILURE = 31

_hid = ctypes.WinDLL("hid.dll", use_last_error=True)
_setupapi = ctypes.WinDLL("setupapi.dll", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_ = [
        ("Size", wintypes.ULONG),
        ("VendorID", wintypes.USHORT),
        ("ProductID", wintypes.USHORT),
        ("VersionNumber", wintypes.USHORT),
    ]


class HIDP_CAPS(ctypes.Structure):
    _fields_ = [
        ("Usage", wintypes.USHORT),
        ("UsagePage", wintypes.USHORT),
        ("InputReportByteLength", wintypes.USHORT),
        ("OutputReportByteLength", wintypes.USHORT),
        ("FeatureReportByteLength", wintypes.USHORT),
        ("Reserved", wintypes.USHORT * 17),
        ("NumberLinkCollectionNodes", wintypes.ULONG),
        ("NumberInputButtonCaps", wintypes.USHORT),
        ("NumberInputValueCaps", wintypes.USHORT),
        ("NumberInputDataIndices", wintypes.USHORT),
        ("NumberOutputButtonCaps", wintypes.USHORT),
        ("NumberOutputValueCaps", wintypes.USHORT),
        ("NumberOutputDataIndices", wintypes.USHORT),
        ("NumberFeatureButtonCaps", wintypes.USHORT),
        ("NumberFeatureValueCaps", wintypes.USHORT),
        ("NumberFeatureDataIndices", wintypes.USHORT),
    ]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("InterfaceClassGuid", GUID),
        ("Flags", wintypes.DWORD),
        ("Reserved", ctypes.c_void_p),
    ]


class SP_DEVICE_INTERFACE_DETAIL_DATA_W(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("DevicePath", wintypes.WCHAR * 1),
    ]


class OVERLAPPED(ctypes.Structure):
    _fields_ = [
        ("Internal", ctypes.c_void_p),
        ("InternalHigh", ctypes.c_void_p),
        ("Offset", wintypes.DWORD),
        ("OffsetHigh", wintypes.DWORD),
        ("hEvent", wintypes.HANDLE),
    ]


_hid.HidD_GetHidGuid.argtypes = [ctypes.POINTER(GUID)]
_hid.HidD_GetAttributes.argtypes = [wintypes.HANDLE, ctypes.POINTER(HIDD_ATTRIBUTES)]
_hid.HidD_GetAttributes.restype = wintypes.BOOLEAN
_hid.HidD_GetPreparsedData.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
_hid.HidD_GetPreparsedData.restype = wintypes.BOOLEAN
_hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
_hid.HidD_FreePreparsedData.restype = wintypes.BOOLEAN
_hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]
_hid.HidP_GetCaps.restype = wintypes.ULONG
_hid.HidD_GetProductString.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.ULONG]
_hid.HidD_GetProductString.restype = wintypes.BOOLEAN

_setupapi.SetupDiGetClassDevsW.argtypes = [
    ctypes.POINTER(GUID), wintypes.LPCWSTR, wintypes.HWND, wintypes.DWORD,
]
_setupapi.SetupDiGetClassDevsW.restype = wintypes.HANDLE
_setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    wintypes.HANDLE, ctypes.c_void_p, ctypes.POINTER(GUID), wintypes.DWORD,
    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
]
_setupapi.SetupDiEnumDeviceInterfaces.restype = wintypes.BOOL
_setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
    wintypes.HANDLE, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA), ctypes.c_void_p,
    wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
]
_setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wintypes.BOOL
_setupapi.SetupDiDestroyDeviceInfoList.argtypes = [wintypes.HANDLE]

_kernel32.CreateFileW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
    wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
]
_kernel32.CreateFileW.restype = wintypes.HANDLE
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.ReadFile.argtypes = [
    wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
]
_kernel32.ReadFile.restype = wintypes.BOOL
_kernel32.WriteFile.argtypes = [
    wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
]
_kernel32.WriteFile.restype = wintypes.BOOL
_kernel32.CancelIoEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
_kernel32.CancelIoEx.restype = wintypes.BOOL
_kernel32.CancelSynchronousIo.argtypes = [wintypes.HANDLE]
_kernel32.CancelSynchronousIo.restype = wintypes.BOOL
_kernel32.CreateEventW.argtypes = [
    ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR,
]
_kernel32.CreateEventW.restype = wintypes.HANDLE
_kernel32.ResetEvent.argtypes = [wintypes.HANDLE]
_kernel32.ResetEvent.restype = wintypes.BOOL
_kernel32.GetOverlappedResult.argtypes = [
    wintypes.HANDLE, ctypes.POINTER(OVERLAPPED), ctypes.POINTER(wintypes.DWORD), wintypes.BOOL,
]
_kernel32.GetOverlappedResult.restype = wintypes.BOOL
_kernel32.GetCurrentProcess.argtypes = []
_kernel32.GetCurrentProcess.restype = wintypes.HANDLE
_kernel32.GetCurrentThread.argtypes = []
_kernel32.GetCurrentThread.restype = wintypes.HANDLE
_kernel32.DuplicateHandle.argtypes = [
    wintypes.HANDLE, wintypes.HANDLE, wintypes.HANDLE,
    ctypes.POINTER(wintypes.HANDLE), wintypes.DWORD, wintypes.BOOL, wintypes.DWORD,
]
_kernel32.DuplicateHandle.restype = wintypes.BOOL
DUPLICATE_SAME_ACCESS = 0x00000002
_kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_kernel32.WaitForSingleObject.restype = wintypes.DWORD


class HIDError(Exception):
    """Raised when the HID device cannot be opened or a command fails."""


class DeviceInfo:
    def __init__(self, path, pid, is_wireless, report_size, report_id,
                 input_len, output_len, product):
        self.path = path
        self.pid = pid
        self.is_wireless = is_wireless
        self.transport = "2.4g" if is_wireless else "wired"
        self.report_size = report_size      # protocol data bytes (32 / 64)
        self.max_data_len = report_size - 8
        self.report_id = report_id
        self.input_len = input_len          # including Report ID byte
        self.output_len = output_len        # including Report ID byte
        self.product = product

    def as_status(self):
        return {"pid": self.pid, "transport": self.transport,
                "reportSize": self.report_size}

    def __repr__(self):
        return (f"DeviceInfo(pid=0x{self.pid:04x}, transport={self.transport}, "
                f"reportSize={self.report_size}, reportId={self.report_id})")


def _enumerate_paths():
    guid = GUID()
    _hid.HidD_GetHidGuid(ctypes.byref(guid))
    devs = _setupapi.SetupDiGetClassDevsW(
        ctypes.byref(guid), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE)
    if devs == INVALID_HANDLE_VALUE:
        raise HIDError(f"SetupDiGetClassDevsW failed: winerror {ctypes.get_last_error()}")
    try:
        index = 0
        while True:
            iface = SP_DEVICE_INTERFACE_DATA()
            iface.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DATA)
            if not _setupapi.SetupDiEnumDeviceInterfaces(
                    devs, None, ctypes.byref(guid), index, ctypes.byref(iface)):
                break
            index += 1
            required = wintypes.DWORD()
            _setupapi.SetupDiGetDeviceInterfaceDetailW(
                devs, ctypes.byref(iface), None, 0, ctypes.byref(required), None)
            if required.value <= 0:
                continue
            buf = ctypes.create_string_buffer(required.value)
            detail = ctypes.cast(buf, ctypes.POINTER(SP_DEVICE_INTERFACE_DETAIL_DATA_W))
            detail.contents.cbSize = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            if not _setupapi.SetupDiGetDeviceInterfaceDetailW(
                    devs, ctypes.byref(iface), buf, required.value, None, None):
                continue
            offset = SP_DEVICE_INTERFACE_DETAIL_DATA_W.DevicePath.offset
            yield ctypes.cast(ctypes.addressof(buf) + offset, ctypes.c_wchar_p).value
    finally:
        _setupapi.SetupDiDestroyDeviceInfoList(devs)


def _query_path(path):
    handle = _kernel32.CreateFileW(
        path, 0, FILE_SHARE_READ | FILE_SHARE_WRITE, None, OPEN_EXISTING, 0, None)
    if handle == INVALID_HANDLE_VALUE:
        return None
    try:
        attr = HIDD_ATTRIBUTES()
        attr.Size = ctypes.sizeof(HIDD_ATTRIBUTES)
        if not _hid.HidD_GetAttributes(handle, ctypes.byref(attr)):
            return None
        if attr.VendorID != TARGET_VID or attr.ProductID not in (WIRED_PID, WIRELESS_24G_PID):
            return None
        preparsed = ctypes.c_void_p()
        if not _hid.HidD_GetPreparsedData(handle, ctypes.byref(preparsed)):
            return None
        try:
            caps = HIDP_CAPS()
            _hid.HidP_GetCaps(preparsed, ctypes.byref(caps))
        finally:
            _hid.HidD_FreePreparsedData(preparsed)
        if caps.UsagePage != TARGET_USAGE_PAGE or caps.Usage != TARGET_USAGE:
            return None
        name = ctypes.create_unicode_buffer(256)
        _hid.HidD_GetProductString(handle, name, ctypes.sizeof(name))
        is_wireless = attr.ProductID == WIRELESS_24G_PID
        # Output length includes the Report ID prefix on Windows.  The macOS
        # implementation picks 32 for the 2.4G dongle and 64 for wired USB.
        data_len = int(caps.OutputReportByteLength)
        if data_len in (33, 65):
            report_size = data_len - 1
        elif data_len in (32, 64):
            report_size = data_len
        else:
            report_size = 32 if is_wireless else 64
        report_id = 0
        return DeviceInfo(
            path=path, pid=attr.ProductID, is_wireless=is_wireless,
            report_size=report_size, report_id=report_id,
            input_len=int(caps.InputReportByteLength),
            output_len=int(caps.OutputReportByteLength),
            product=name.value,
        )
    finally:
        _kernel32.CloseHandle(handle)


def enumerate_devices():
    """Return every matching ATK YOGO 75 PRO vendor HID interface."""
    devices = []
    for path in _enumerate_paths():
        try:
            info = _query_path(path)
        except OSError:
            info = None
        if info is not None:
            devices.append(info)
    return devices


def find_device(prefer_wired=True):
    """Pick the raw HID interface (wired preferred when both are present)."""
    devices = enumerate_devices()
    wired = [d for d in devices if not d.is_wireless]
    wireless = [d for d in devices if d.is_wireless]
    if prefer_wired:
        if wired:
            return wired[0]
        if wireless:
            return wireless[0]
    return None


def device_status():
    """Equivalent of ``yogo-led --status``."""
    try:
        info = find_device()
    except HIDError as exc:
        return {"connected": False, "transport": "disconnected", "pid": 0,
                "error": str(exc)}
    if info is None:
        return {"connected": False, "transport": "disconnected", "pid": 0}
    return {"connected": True, "transport": info.transport, "pid": info.pid}


class Connection:
    """Serialised command channel to the keyboard's vendor HID interface."""

    def __init__(self):
        self._info = None
        self._handle = None
        self._reader = None
        self._reader_handle = None
        self._write_event = None
        self._stop = threading.Event()
        self._cond = threading.Condition()
        self._write_lock = threading.Lock()
        self._expected_cmd = None
        self._expected_seq = None
        self._matched = None
        self._seq = int(time.time() * 100) & 0xFF

    # -- lifecycle ---------------------------------------------------------
    @property
    def is_wireless(self):
        return bool(self._info and self._info.is_wireless)

    @property
    def transport_name(self):
        return self._info.transport if self._info else "unknown"

    @property
    def product_id(self):
        return self._info.pid if self._info else 0

    def open(self, info=None):
        if self._handle is not None:
            return self
        if info is None:
            info = find_device()
            if info is None:
                raise HIDError(
                    "ATK Yogo75 PRO raw HID interface (0xFF60/0x0061, wired 0x119B "
                    "or 2.4G 0x11FF) not found")
        handle = _kernel32.CreateFileW(
            info.path, GENERIC_READ | GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE, None, OPEN_EXISTING,
            FILE_FLAG_OVERLAPPED, None)
        if handle == INVALID_HANDLE_VALUE:
            err = ctypes.get_last_error()
            hint = " (try running as administrator?)" if err == ERROR_ACCESS_DENIED else ""
            raise HIDError(f"CreateFileW YOGO HID interface failed: winerror {err}{hint}")
        write_event = _kernel32.CreateEventW(None, True, False, None)
        if not write_event or write_event == INVALID_HANDLE_VALUE:
            err = ctypes.get_last_error()
            _kernel32.CloseHandle(handle)
            raise HIDError(f"CreateEventW failed: winerror {err}")
        self._info = info
        self._handle = handle
        self._write_event = write_event
        self._stop.clear()
        self._matched = None
        self._reader_handle = None
        self._reader = threading.Thread(target=self._read_loop, daemon=True, name="yogo-hid-reader")
        self._reader.start()
        return self

    def close(self):
        self._stop.set()
        handle, self._handle = self._handle, None
        # A synchronous ReadFile in the reader thread cannot be cancelled by
        # CancelIoEx on an asynchronous-only path; CancelSynchronousIo targets
        # that thread so CloseHandle does not block waiting for pending I/O.
        reader_handle, self._reader_handle = self._reader_handle, None
        if handle is not None:
            try:
                _kernel32.CancelIoEx(handle, None)
            except Exception:
                pass
            _kernel32.CloseHandle(handle)
        reader, self._reader = self._reader, None
        if reader is not None and reader is not threading.current_thread():
            reader.join(timeout=1.0)
        if reader_handle:
            _kernel32.CloseHandle(wintypes.HANDLE(reader_handle))
        write_event, self._write_event = self._write_event, None
        if write_event:
            _kernel32.CloseHandle(write_event)
        self._info = None

    def __enter__(self):
        return self.open()

    def __exit__(self, *exc):
        self.close()

    # -- receive path --------------------------------------------------------
    def _read_loop(self):
        info = self._info
        handle = self._handle
        if info is None or handle is None:
            return
        dup = wintypes.HANDLE()
        if _kernel32.DuplicateHandle(
                _kernel32.GetCurrentProcess(), _kernel32.GetCurrentThread(),
                _kernel32.GetCurrentProcess(), ctypes.byref(dup), 0, False,
                DUPLICATE_SAME_ACCESS):
            self._reader_handle = dup.value
        buf = ctypes.create_string_buffer(max(info.input_len, info.report_size + 1))
        event = _kernel32.CreateEventW(None, True, False, None)
        if not event or event == INVALID_HANDLE_VALUE:
            return
        try:
            while not self._stop.is_set():
                _kernel32.ResetEvent(event)
                ov = OVERLAPPED()
                ov.hEvent = event
                got = wintypes.DWORD(0)
                ok = _kernel32.ReadFile(handle, buf, len(buf), ctypes.byref(got), ctypes.byref(ov))
                if not ok:
                    err = ctypes.get_last_error()
                    if err != ERROR_IO_PENDING:
                        if os.environ.get("YOGO_HID_DEBUG"):
                            print(f"[hid] read error={err}", flush=True)
                        if err in (ERROR_OPERATION_ABORTED, ERROR_GEN_FAILURE, ERROR_FILE_NOT_FOUND):
                            break
                        time.sleep(0.01)
                        continue
                    signaled = False
                    while not self._stop.is_set():
                        wr = _kernel32.WaitForSingleObject(event, 100)
                        if wr == WAIT_OBJECT_0:
                            signaled = True
                            break
                    if not signaled:
                        _kernel32.CancelIoEx(handle, ctypes.byref(ov))
                        _kernel32.WaitForSingleObject(event, 1000)
                        break
                    if not _kernel32.GetOverlappedResult(
                            handle, ctypes.byref(ov), ctypes.byref(got), False):
                        err = ctypes.get_last_error()
                        if os.environ.get("YOGO_HID_DEBUG"):
                            print(f"[hid] overlapped read result error={err}", flush=True)
                        if err in (ERROR_OPERATION_ABORTED, ERROR_GEN_FAILURE, ERROR_FILE_NOT_FOUND):
                            break
                        continue
                if got.value > 0:
                    self._on_report(bytes(buf.raw[:got.value]))
        finally:
            _kernel32.CloseHandle(event)

    def _on_report(self, data):
        info = self._info
        if not data:
            return
        if os.environ.get("YOGO_HID_DEBUG"):
            print(f"[hid] IN raw={data.hex(' ')}", flush=True)
        # Strip the Windows Report ID prefix.  Report ID 0 is still transmitted
        # as the leading byte for this collection (input length 33 / 65).
        if info is not None and len(data) >= 2:
            if data[0] == info.report_id and data[1] == 0xAA:
                data = data[1:]
            elif data[0] != 0xAA and data[1] == 0xAA:
                data = data[1:]
        with self._cond:
            if (len(data) >= 8 and self._expected_cmd is not None
                    and data[0] == 0xAA and data[1] == self._expected_cmd
                    and data[5] == self._expected_seq):
                self._matched = data
                self._cond.notify_all()

    # -- send path -----------------------------------------------------------
    def _next_seq(self):
        s = self._seq
        self._seq = (self._seq + 1) & 0xFF
        return s

    def send_and_wait_ack(self, packet, timeout_sec=None):
        if self._info is None or self._handle is None:
            raise HIDError("HID device not opened")
        info = self._info
        wait_sec = timeout_sec if timeout_sec is not None else (0.60 if info.is_wireless else 0.20)
        max_attempts = 2 if info.is_wireless else 1
        pkt = list(packet)
        if len(pkt) < info.report_size:
            pkt += [0] * (info.report_size - len(pkt))
        elif len(pkt) > info.report_size:
            pkt = pkt[:info.report_size]

        for attempt in range(max_attempts):
            with self._cond:
                self._expected_cmd = pkt[1]
                self._expected_seq = pkt[5]
                self._matched = None
            # Windows requires the Report ID as the first byte of the buffer
            # when the collection uses it.  report_id None means unnumbered.
            if info.report_id is None:
                out = bytes(pkt)
            else:
                out = bytes([info.report_id]) + bytes(pkt)
            if len(out) < info.output_len:
                out = out + b"\x00" * (info.output_len - len(out))
            out = out[:info.output_len]
            written = wintypes.DWORD(0)
            event = self._write_event
            with self._write_lock:
                _kernel32.ResetEvent(event)
                ov = OVERLAPPED()
                ov.hEvent = event
                ok = _kernel32.WriteFile(
                    self._handle, out, len(out), ctypes.byref(written), ctypes.byref(ov))
                err = ctypes.get_last_error() if not ok else 0
                if not ok and err == ERROR_IO_PENDING:
                    wr = _kernel32.WaitForSingleObject(event, 1000)
                    if wr == WAIT_OBJECT_0:
                        ok = _kernel32.GetOverlappedResult(
                            self._handle, ctypes.byref(ov), ctypes.byref(written), False)
                        err = ctypes.get_last_error() if not ok else 0
                    else:
                        _kernel32.CancelIoEx(self._handle, ctypes.byref(ov))
                        _kernel32.WaitForSingleObject(event, 1000)
                        ok = False
                        err = WAIT_TIMEOUT
            if not ok:
                if attempt + 1 < max_attempts:
                    time.sleep(0.015)
                    continue
                raise HIDError(
                    f"WriteFile({info.transport}) cmd=0x{pkt[1]:02x} failed: winerror {err}")
            if os.environ.get("YOGO_HID_DEBUG"):
                print(f"[hid] OUT try={attempt} written={written.value} data={out.hex(' ')}", flush=True)

            deadline = time.monotonic() + wait_sec
            with self._cond:
                while self._matched is None:
                    rem = deadline - time.monotonic()
                    if rem <= 0:
                        break
                    self._cond.wait(timeout=rem)
                reply = self._matched
            if reply is None:
                if attempt + 1 < max_attempts:
                    with self._cond:
                        pkt[5] = self._next_seq()
                    continue
                raise HIDError(
                    f"Timeout({info.transport}) waiting ACK for cmd=0x{pkt[1]:02x} "
                    f"seq=0x{pkt[5]:02x}")
            if len(reply) < 8 or reply[7] != 0x55:
                status = f"0x{reply[7]:02x}" if len(reply) >= 8 else f"short({len(reply)})"
                raise HIDError(
                    f"HID NAK({info.transport}) for cmd=0x{pkt[1]:02x} "
                    f"seq=0x{pkt[5]:02x} status={status}")
            return reply
        raise HIDError("Unexpected retry fallthrough")

    # -- protocol commands ----------------------------------------------------
    def unlock_session(self):
        pkt = [0] * self._info.report_size
        pkt[0] = 0xAA
        pkt[1] = 0x10
        pkt[5] = self._next_seq()
        self.send_and_wait_ack(pkt)

    def read_live_config(self):
        """Read the live lighting config block; None if any chunk fails.

        Returns ``(buf64, length)``.  Bytes beyond ``length`` were not read
        back and must never be written to the device.
        """
        info = self._info
        if info is None:
            return None
        buf = [0] * 64
        length = 0
        reqs = make_read_config_packets(
            max_data_len=info.max_data_len, report_size=info.report_size,
            next_seq=self._next_seq)
        for offset, req_len, packet in reqs:
            try:
                reply = self.send_and_wait_ack(packet)
            except HIDError:
                return None
            if len(reply) < 8 + req_len:
                return None
            for i in range(req_len):
                if offset + i < 64:
                    buf[offset + i] = reply[8 + i]
            length = max(length, min(64, offset + req_len))
        if length <= 0:
            return None
        return buf, length

    def read_live_config64(self):
        live = self.read_live_config()
        if live is None:
            return list(DEFAULT_CONFIG_56) + [0] * 8
        return live[0]

    def set_preset_mode(self, mode, brightness, speed, r, g, b, preserve_mode_colors=False):
        """Apply a firmware preset while preserving the rest of the backlight config."""
        info = self._info
        if info is None:
            raise HIDError("HID device not opened")
        self.unlock_session()
        live = self.read_live_config()
        if live is None:
            raise HIDError("0x14 config read failed; refusing to overwrite keyboard backlight config")
        buf = list(live[0])

        pkt = [0] * info.report_size
        pkt[0] = 0xAA
        pkt[1] = 0x3D
        pkt[5] = self._next_seq()
        self.send_and_wait_ack(pkt)

        if preserve_mode_colors:
            buf[30] = mode & 0xFF
            buf[31] = max(10, min(100, brightness))
        else:
            buf[30] = mode & 0xFF
            buf[31] = min(brightness, 100)
            buf[32] = speed & 0xFF
            buf[33] = 0x00
            buf[34] = 0x01  # custom RGB enabled
            buf[35] = r & 0xFF
            buf[36] = g & 0xFF
            buf[37] = b & 0xFF

        packets = make_write_config_packets(
            buf64=buf, max_data_len=info.max_data_len, report_size=info.report_size,
            next_seq=self._next_seq)
        for pkt in packets:
            offset = (pkt[2] | (pkt[3] << 8)) & 0xFFFF
            if offset < live[1]:
                self.send_and_wait_ack(pkt)

    def send_live_frame(self, pixels):
        info = self._info
        if info is None:
            raise HIDError("HID device not opened")
        packets = make_live_frame_packets(
            pixels=pixels, max_data_len=info.max_data_len,
            report_size=info.report_size, next_seq=self._next_seq)
        for pkt in packets:
            self.send_and_wait_ack(pkt)
