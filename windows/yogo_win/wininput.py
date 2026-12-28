"""Windows keyboard/input helpers for the YOGO AI Bridge Windows port.

Ported from the MIT-licensed project yogo75-ai-bridge.  The macOS original
(``Sources/YogoAIBridge/main.swift``) used ``CGEventTap`` for listening and
``CGEventCreateKeyboardEvent`` for injecting shortcuts.  This module provides
the Windows equivalents using only the Python standard library and ``ctypes``:

* ``SetWindowsHookExW(WH_KEYBOARD_LL)`` installation plus a ``GetMessageW``
  message pump helper (used by :mod:`yogo_win.bridge`).
* ``SendInput`` keyboard injection.  Every injected event carries
  ``dwExtraInfo = INJECT_TAG`` so the hook can ignore our own synthetic input
  and never recurse.
* Foreground window / process image lookup for target detection.
* A tolerant hotkey parser (``"Ctrl+Shift+K"``, ``"Alt+Enter"``, ``"Ctrl+/"``,
  ``"F13"`` ...) and single-key / ``Win+D`` binding parser.

Nothing in this module is imported or called at build time; importing it on a
non-Windows host is safe and only the functions that need Win32 raise.
"""
from __future__ import annotations

import ctypes
import os
import time
from dataclasses import dataclass

IS_WINDOWS = os.name == "nt"

# The hook only sees / injects keyboard input.
WH_KEYBOARD_LL = 13
HC_ACTION = 0
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_QUIT = 0x0012
LLKHF_INJECTED = 0x10

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_EXTENDEDKEY = 0x0001
MAPVK_VK_TO_VSC = 0

#: Marker stored in ``dwExtraInfo`` of every event we inject.  Same value as
#: the macOS build's ``kSyntheticTag`` (0x593735 == "Y75").
INJECT_TAG = 0x593735

# --- virtual-key codes (subset used by the bridge) --------------------------
VK_BACK = 0x08
VK_TAB = 0x09
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_PAUSE = 0x13
VK_CAPITAL = 0x14
VK_ESCAPE = 0x1B
VK_RETURN = 0x0D
VK_SPACE = 0x20
VK_PRIOR = 0x21
VK_NEXT = 0x22
VK_END = 0x23
VK_HOME = 0x24
VK_LEFT = 0x25
VK_UP = 0x26
VK_RIGHT = 0x27
VK_DOWN = 0x28
VK_SNAPSHOT = 0x2C
VK_INSERT = 0x2D
VK_DELETE = 0x2E
VK_LWIN = 0x5B
VK_RWIN = 0x5C
VK_APPS = 0x5D
VK_NUMPAD0 = 0x60
VK_NUMPAD9 = 0x69
VK_MULTIPLY = 0x6A
VK_ADD = 0x6B
VK_SUBTRACT = 0x6D
VK_DECIMAL = 0x6E
VK_DIVIDE = 0x6F
VK_F1 = 0x70
VK_F13 = 0x7C
VK_F14 = 0x7D
VK_F24 = 0x87
VK_NUMLOCK = 0x90
VK_SCROLL = 0x91
VK_LSHIFT = 0xA0
VK_RSHIFT = 0xA1
VK_LCONTROL = 0xA2
VK_RCONTROL = 0xA3
VK_LMENU = 0xA4
VK_RMENU = 0xA5
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
VK_MEDIA_STOP = 0xB2
VK_MEDIA_PLAY_PAUSE = 0xB3
VK_OEM_1 = 0xBA
VK_OEM_PLUS = 0xBB
VK_OEM_COMMA = 0xBC
VK_OEM_MINUS = 0xBD
VK_OEM_PERIOD = 0xBE
VK_OEM_2 = 0xBF
VK_OEM_3 = 0xC0
VK_OEM_4 = 0xDB
VK_OEM_5 = 0xDC
VK_OEM_6 = 0xDD
VK_OEM_7 = 0xDE

#: Virtual key of the ``D`` key (used for the Win+D top-key combination).
WIN_D_VK = 0x44

#: Keys that must be injected with KEYEVENTF_EXTENDEDKEY on Windows.
_EXTENDED_VKS = frozenset(
    {
        VK_RMENU,
        VK_RCONTROL,
        VK_INSERT,
        VK_DELETE,
        VK_HOME,
        VK_END,
        VK_PRIOR,
        VK_NEXT,
        VK_LEFT,
        VK_RIGHT,
        VK_UP,
        VK_DOWN,
        VK_NUMLOCK,
        VK_DIVIDE,
        VK_LWIN,
        VK_RWIN,
        VK_APPS,
    }
)


# ---------------------------------------------------------------------------
# Key names and hotkey parsing
# ---------------------------------------------------------------------------

KEY_NAMES: dict[str, int] = {}
for _letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
    KEY_NAMES[_letter] = ord(_letter)
for _n in range(1, 25):
    KEY_NAMES[f"F{_n}"] = VK_F1 - 1 + _n
for _n in range(10):
    KEY_NAMES[f"NUMPAD{_n}"] = VK_NUMPAD0 + _n
KEY_NAMES.update(
    {
        "ESC": VK_ESCAPE,
        "ESCAPE": VK_ESCAPE,
        "ENTER": 0x0D,
        "RETURN": 0x0D,
        "TAB": VK_TAB,
        "SPACE": VK_SPACE,
        "SPACEBAR": VK_SPACE,
        "BACKSPACE": VK_BACK,
        "BACK": VK_BACK,
        "DELETE": VK_DELETE,
        "DEL": VK_DELETE,
        "INSERT": VK_INSERT,
        "INS": VK_INSERT,
        "HOME": VK_HOME,
        "END": VK_END,
        "PAGEUP": VK_PRIOR,
        "PGUP": VK_PRIOR,
        "PRIOR": VK_PRIOR,
        "PAGEDOWN": VK_NEXT,
        "PGDN": VK_NEXT,
        "NEXT": VK_NEXT,
        "UP": VK_UP,
        "ARROWUP": VK_UP,
        "DOWN": VK_DOWN,
        "ARROWDOWN": VK_DOWN,
        "LEFT": VK_LEFT,
        "ARROWLEFT": VK_LEFT,
        "RIGHT": VK_RIGHT,
        "ARROWRIGHT": VK_RIGHT,
        "PRTSC": VK_SNAPSHOT,
        "PRTSCR": VK_SNAPSHOT,
        "PRINTSCREEN": VK_SNAPSHOT,
        "PRINT_SCREEN": VK_SNAPSHOT,
        "SNAPSHOT": VK_SNAPSHOT,
        "PAUSE": VK_PAUSE,
        "BREAK": VK_PAUSE,
        "CAPSLOCK": VK_CAPITAL,
        "CAPS": VK_CAPITAL,
        "NUMLOCK": VK_NUMLOCK,
        "SCROLLLOCK": VK_SCROLL,
        "SCROLL": VK_SCROLL,
        "APPS": VK_APPS,
        "CONTEXTMENU": VK_APPS,
        "BACKQUOTE": VK_OEM_3,
        "`": VK_OEM_3,
        "MINUS": VK_OEM_MINUS,
        "-": VK_OEM_MINUS,
        "EQUALS": VK_OEM_PLUS,
        "PLUS": VK_OEM_PLUS,
        "=": VK_OEM_PLUS,
        "LBRACKET": VK_OEM_4,
        "LEFTBRACKET": VK_OEM_4,
        "[": VK_OEM_4,
        "RBRACKET": VK_OEM_6,
        "RIGHTBRACKET": VK_OEM_6,
        "]": VK_OEM_6,
        "BACKSLASH": VK_OEM_5,
        "\\": VK_OEM_5,
        "SEMICOLON": VK_OEM_1,
        ";": VK_OEM_1,
        "QUOTE": VK_OEM_7,
        "APOSTROPHE": VK_OEM_7,
        "'": VK_OEM_7,
        "COMMA": VK_OEM_COMMA,
        ",": VK_OEM_COMMA,
        "PERIOD": VK_OEM_PERIOD,
        "DOT": VK_OEM_PERIOD,
        ".": VK_OEM_PERIOD,
        "SLASH": VK_OEM_2,
        "/": VK_OEM_2,
        "VOLUME_UP": VK_VOLUME_UP,
        "VOLUP": VK_VOLUME_UP,
        "VOLUMEUP": VK_VOLUME_UP,
        "VOLUME_DOWN": VK_VOLUME_DOWN,
        "VOLDOWN": VK_VOLUME_DOWN,
        "VOLUMEDOWN": VK_VOLUME_DOWN,
        "VOLUME_MUTE": VK_VOLUME_MUTE,
        "VOLUMEMUTE": VK_VOLUME_MUTE,
        "MUTE": VK_VOLUME_MUTE,
        "MEDIA_NEXT": VK_MEDIA_NEXT_TRACK,
        "MEDIA_PREV": VK_MEDIA_PREV_TRACK,
        "MEDIA_STOP": VK_MEDIA_STOP,
        "MEDIA_PLAY_PAUSE": VK_MEDIA_PLAY_PAUSE,
        "NUMPAD_MULTIPLY": VK_MULTIPLY,
        "NUMPAD_ADD": VK_ADD,
        "NUMPAD_SUBTRACT": VK_SUBTRACT,
        "NUMPAD_DECIMAL": VK_DECIMAL,
        "NUMPAD_DIVIDE": VK_DIVIDE,
    }
)

#: Modifier tokens used at the start of a chord.  Generic names map to the
#: left-hand key so we never accidentally hold both sides.
MODIFIER_KEYS: dict[str, int] = {
    "CTRL": VK_LCONTROL,
    "CONTROL": VK_LCONTROL,
    "LCTRL": VK_LCONTROL,
    "LEFTCTRL": VK_LCONTROL,
    "RCTRL": VK_RCONTROL,
    "RIGHTCTRL": VK_RCONTROL,
    "SHIFT": VK_LSHIFT,
    "LSHIFT": VK_LSHIFT,
    "RSHIFT": VK_RSHIFT,
    "ALT": VK_LMENU,
    "OPTION": VK_LMENU,
    "LMENU": VK_LMENU,
    "LALT": VK_LMENU,
    "MENU": VK_LMENU,
    "RALT": VK_RMENU,
    "ALTGR": VK_RMENU,
    "RMENU": VK_RMENU,
    "WIN": VK_LWIN,
    "WINDOWS": VK_LWIN,
    "META": VK_LWIN,
    "CMD": VK_LWIN,
    "COMMAND": VK_LWIN,
    "SUPER": VK_LWIN,
    "LWIN": VK_LWIN,
    "RWIN": VK_RWIN,
}

#: Tokens that make a topKeys/bottomKeys entry a "Win + key" combination.
WIN_MODIFIER_TOKENS = frozenset({"WIN", "WINDOWS", "LWIN", "RWIN", "META", "CMD", "COMMAND", "SUPER"})


def _normalise_token(token: str) -> str:
    """Upper-case a key token and drop an optional ``VK_`` prefix."""
    name = token.strip().upper()
    if name.startswith("VK_"):
        name = name[3:]
    return name


def parse_key_name(text: str) -> int:
    """Return the virtual-key code for a single key name (``"F13"``, ``"PRTSC"``)."""
    if not isinstance(text, str):
        raise ValueError(f"key name must be a string, got {type(text).__name__}")
    name = _normalise_token(text)
    if not name:
        raise ValueError("empty key name")
    vk = KEY_NAMES.get(name)
    if vk is None:
        vk = MODIFIER_KEYS.get(name)
    if vk is None:
        raise ValueError(f"unknown key name: {text!r}")
    return vk


@dataclass(frozen=True)
class KeyChord:
    """A parsed hotkey such as ``Ctrl+Shift+K``."""

    vk: int
    mods: tuple[int, ...]
    text: str


def parse_chord(text: str) -> KeyChord:
    """Parse ``"Ctrl+M"`` / ``"Alt+Shift+Backspace"`` / ``"Esc"`` into a chord.

    The last ``+``-separated token is the key, all preceding tokens must be
    modifier names (Ctrl, Shift, Alt, Win and their aliases).  Raises
    ``ValueError`` with a readable message on bad input.
    """
    if not isinstance(text, str):
        raise ValueError(f"chord must be a string, got {type(text).__name__}")
    raw = text.strip()
    if not raw:
        raise ValueError("empty chord")
    parts = [part.strip() for part in raw.split("+")]
    if any(not part for part in parts):
        raise ValueError(f"invalid chord {text!r}: use names like 'Ctrl+M', 'Alt+Enter' or 'Ctrl+/'")
    mods: list[int] = []
    for token in parts[:-1]:
        name = _normalise_token(token)
        vk = MODIFIER_KEYS.get(name)
        if vk is None:
            raise ValueError(
                f"unknown modifier {token!r} in chord {text!r}; modifiers must come before the key"
            )
        if vk not in mods:
            mods.append(vk)
    key_vk = parse_key_name(parts[-1])
    return KeyChord(vk=key_vk, mods=tuple(mods), text=raw)


def parse_sequence(value) -> tuple[str, ...]:
    """Normalise a shortcut value (string, list of strings or ``None``) to a tuple."""
    if value is None:
        return ()
    if isinstance(value, str):
        items = [value]
    elif isinstance(value, (list, tuple)):
        items = list(value)
    else:
        raise ValueError("shortcut must be a string, a list of strings or null")
    out: list[str] = []
    for item in items:
        if not isinstance(item, str) or not item.strip():
            raise ValueError("shortcut entries must be non-empty strings")
        out.append(item.strip())
    return tuple(out)


def parse_binding(text: str) -> tuple[str, int]:
    """Parse an entry of ``topKeys`` / ``bottomKeys``.

    Returns ``("single", vk)`` for a plain key (``F13``, ``F14``, ``PRTSC``,
    ``VOLUME_UP`` ...) and ``("win", vk)`` for the ``Win+D`` combination.
    Only ``Win+D`` is supported as a modifier combination because the hook has
    dedicated, carefully balanced handling for it (see ``bridge.KeyRouter``).
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("key binding must be a non-empty string")
    parts = [part.strip() for part in text.strip().split("+")]
    if any(not part for part in parts):
        raise ValueError(f"invalid key binding {text!r}")
    if len(parts) == 1:
        return ("single", parse_key_name(parts[0]))
    if len(parts) == 2 and _normalise_token(parts[0]) in WIN_MODIFIER_TOKENS:
        trigger = parse_key_name(parts[1])
        if trigger == WIN_D_VK:
            return ("win", trigger)
        raise ValueError(f"unsupported key binding {text!r}: only Win+D is supported as a Win combination")
    raise ValueError(f"unsupported key binding {text!r}: use a single key or Win+D")


# ---------------------------------------------------------------------------
# Win32 structures and function prototypes
# ---------------------------------------------------------------------------

WORD = ctypes.c_uint16
DWORD = ctypes.c_uint32
LONG = ctypes.c_int32
ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", WORD),
        ("wScan", WORD),
        ("dwFlags", DWORD),
        ("time", DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", LONG),
        ("dy", LONG),
        ("mouseData", DWORD),
        ("dwFlags", DWORD),
        ("time", DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", DWORD), ("wParamL", WORD), ("wParamH", WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", DWORD), ("u", _INPUTUNION)]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", DWORD),
        ("scanCode", DWORD),
        ("flags", DWORD),
        ("time", DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class POINT(ctypes.Structure):
    _fields_ = [("x", LONG), ("y", LONG)]


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", ctypes.c_void_p),
        ("message", DWORD),
        ("wParam", ctypes.c_size_t),
        ("lParam", ctypes.c_ssize_t),
        ("time", DWORD),
        ("pt", POINT),
    ]


_user32 = None
_kernel32 = None
if IS_WINDOWS:  # pragma: no cover - only exercised on Windows
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    _user32.SendInput.argtypes = [DWORD, ctypes.POINTER(INPUT), ctypes.c_int]
    _user32.SendInput.restype = DWORD
    _user32.MapVirtualKeyW.argtypes = [DWORD, DWORD]
    _user32.MapVirtualKeyW.restype = DWORD

    _user32.GetForegroundWindow.argtypes = []
    _user32.GetForegroundWindow.restype = ctypes.c_void_p
    _user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(DWORD)]
    _user32.GetWindowThreadProcessId.restype = DWORD
    _user32.GetWindowTextLengthW.argtypes = [ctypes.c_void_p]
    _user32.GetWindowTextLengthW.restype = ctypes.c_int
    _user32.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
    _user32.GetWindowTextW.restype = ctypes.c_int
    _user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_size_t, ctypes.c_ssize_t]
    _user32.CallNextHookEx.restype = ctypes.c_ssize_t
    _user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
    _user32.UnhookWindowsHookEx.restype = ctypes.c_int
    _user32.GetMessageW.argtypes = [ctypes.POINTER(MSG), ctypes.c_void_p, DWORD, DWORD]
    _user32.GetMessageW.restype = ctypes.c_int
    _user32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
    _user32.TranslateMessage.restype = ctypes.c_int
    _user32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
    _user32.DispatchMessageW.restype = ctypes.c_ssize_t
    _user32.PostThreadMessageW.argtypes = [DWORD, DWORD, ctypes.c_size_t, ctypes.c_ssize_t]
    _user32.PostThreadMessageW.restype = ctypes.c_int

    _kernel32.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]
    _kernel32.GetModuleHandleW.restype = ctypes.c_void_p
    _kernel32.OpenProcess.argtypes = [DWORD, ctypes.c_int, DWORD]
    _kernel32.OpenProcess.restype = ctypes.c_void_p
    _kernel32.QueryFullProcessImageNameW.argtypes = [
        ctypes.c_void_p,
        DWORD,
        ctypes.c_wchar_p,
        ctypes.POINTER(DWORD),
    ]
    _kernel32.QueryFullProcessImageNameW.restype = ctypes.c_int
    _kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    _kernel32.CloseHandle.restype = ctypes.c_int
    _kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, DWORD]
    _kernel32.WaitForSingleObject.restype = DWORD
    _kernel32.GetCurrentThreadId.argtypes = []
    _kernel32.GetCurrentThreadId.restype = DWORD
    _kernel32.SetConsoleCtrlHandler.argtypes = [ctypes.c_void_p, ctypes.c_int]
    _kernel32.SetConsoleCtrlHandler.restype = ctypes.c_int


def _require_windows() -> None:
    if not IS_WINDOWS:
        raise RuntimeError("this helper is only available on Windows")


# ---------------------------------------------------------------------------
# SendInput wrapper
# ---------------------------------------------------------------------------

class InputSender:
    """Inject keyboard chords with ``SendInput`` (all events tagged).

    Instances are meant to be used from one worker thread at a time; the
    ``time.sleep`` calls between key stages keep applications that poll the
    keyboard state (Chromium/Electron included) from missing a modifier.
    """

    def __init__(self, tag: int = INJECT_TAG, stage_delay_s: float = 0.012, hold_s: float = 0.012):
        _require_windows()
        self.tag = int(tag)
        self.stage_delay_s = max(0.0, float(stage_delay_s))
        self.hold_s = max(0.0, float(hold_s))
        self.last_error = 0

    def send_key_event(self, vk: int, is_up: bool) -> bool:
        """Send one key-up/down event.  Returns True when SendInput accepted it."""
        vk = int(vk) & 0xFFFF
        scan = int(_user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC)) & 0xFFFF
        flags = (KEYEVENTF_KEYUP if is_up else 0) | (KEYEVENTF_EXTENDEDKEY if vk in _EXTENDED_VKS else 0)
        event = INPUT()
        event.type = INPUT_KEYBOARD
        event.u.ki = KEYBDINPUT(vk, scan, flags, 0, self.tag)
        sent = _user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(INPUT))
        self.last_error = 0 if sent == 1 else ctypes.get_last_error()
        return sent == 1

    def tap(self, vk: int) -> bool:
        """Press and release a single key."""
        down_ok = self.send_key_event(vk, False)
        time.sleep(self.hold_s)
        up_ok = self.send_key_event(vk, True)
        return down_ok and up_ok

    def _error_text(self) -> str:
        if self.last_error:
            return f"SendInput failed (GetLastError={self.last_error})"
        return "SendInput failed"

    def send_parsed_chord(self, chord: KeyChord) -> tuple[bool, str]:
        """Inject a parsed chord; modifier keys are always released afterwards."""
        pressed: list[int] = []
        error = ""
        try:
            for mod in chord.mods:
                if not self.send_key_event(mod, False):
                    raise _SendFailed(self._error_text())
                pressed.append(mod)
                time.sleep(self.stage_delay_s)
            if not self.send_key_event(chord.vk, False):
                raise _SendFailed(self._error_text())
            time.sleep(self.hold_s)
            if not self.send_key_event(chord.vk, True):
                raise _SendFailed(self._error_text())
            time.sleep(self.stage_delay_s)
        except _SendFailed as exc:
            error = str(exc)
        finally:
            for mod in reversed(pressed):
                self.send_key_event(mod, True)
                time.sleep(min(self.stage_delay_s, 0.006))
        if error:
            return False, error
        return True, ""

    def send_chord(self, text: str) -> tuple[bool, str]:
        """Parse and inject one chord such as ``"Ctrl+M"``."""
        try:
            chord = parse_chord(text)
        except ValueError as exc:
            return False, str(exc)
        return self.send_parsed_chord(chord)

    def send_sequence(self, items) -> tuple[bool, str]:
        """Inject a sequence of chords in order; stops at the first failure."""
        for index, item in enumerate(list(items or [])):
            ok, message = self.send_chord(item)
            if not ok:
                return False, f"chord {index + 1} ({item!r}): {message}"
            time.sleep(max(self.stage_delay_s, 0.02))
        return True, ""


class _SendFailed(Exception):
    pass


# ---------------------------------------------------------------------------
# Foreground window / process helpers
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ForegroundInfo:
    """Snapshot of the current foreground window."""

    hwnd: int = 0
    pid: int = 0
    exe: str = ""
    path: str = ""
    title: str = ""


def get_foreground_info() -> ForegroundInfo:
    """Return hwnd / pid / exe basename / full image path / title of the foreground window."""
    _require_windows()
    hwnd = _user32.GetForegroundWindow()
    if not hwnd:
        return ForegroundInfo()
    pid = DWORD(0)
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    title = _window_title(hwnd)
    exe, path = _process_image(pid.value)
    return ForegroundInfo(hwnd=int(hwnd), pid=int(pid.value), exe=exe, path=path, title=title)


def _window_title(hwnd) -> str:
    try:
        length = int(_user32.GetWindowTextLengthW(hwnd))
        if length <= 0:
            return ""
        buffer = ctypes.create_unicode_buffer(length + 1)
        _user32.GetWindowTextW(hwnd, buffer, length + 1)
        return buffer.value
    except Exception:
        return ""


def _process_image(pid: int) -> tuple[str, str]:
    if pid <= 0:
        return "", ""
    process_query_limited_information = 0x1000
    handle = _kernel32.OpenProcess(process_query_limited_information, False, int(pid))
    if not handle:
        return "", ""
    try:
        size = DWORD(32768)
        buffer = ctypes.create_unicode_buffer(size.value)
        if _kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            path = buffer.value
            return os.path.basename(path), path
        return "", ""
    finally:
        _kernel32.CloseHandle(handle)


def is_pid_alive(pid: int) -> bool:
    """Return True if a process with ``pid`` is still running (non-admin friendly)."""
    if not IS_WINDOWS:
        return False
    if not isinstance(pid, int) or pid <= 0:
        return False
    synchronize = 0x00100000
    process_query_limited_information = 0x1000
    handle = _kernel32.OpenProcess(synchronize | process_query_limited_information, False, pid)
    if not handle:
        # Access denied usually means the process exists but is protected.
        return ctypes.get_last_error() == 5
    try:
        return int(_kernel32.WaitForSingleObject(handle, 0)) == 0x102  # WAIT_TIMEOUT
    finally:
        _kernel32.CloseHandle(handle)


# ---------------------------------------------------------------------------
# Low-level keyboard hook + message loop
# ---------------------------------------------------------------------------

def set_keyboard_hook(callback):
    """Install a ``WH_KEYBOARD_LL`` hook on the calling thread.

    ``callback(n_code, w_param, l_param)`` must return an ``int``.  Returns
    ``(handle, keepalive)``; keep ``keepalive`` referenced while the hook is
    installed.  The calling thread must pump messages with :func:`pump_messages`.
    """
    _require_windows()
    hook_proc_type = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, ctypes.c_size_t, ctypes.c_ssize_t)
    _user32.SetWindowsHookExW.argtypes = [ctypes.c_int, hook_proc_type, ctypes.c_void_p, DWORD]
    _user32.SetWindowsHookExW.restype = ctypes.c_void_p
    keepalive = hook_proc_type(callback)
    module = _kernel32.GetModuleHandleW(None)
    handle = _user32.SetWindowsHookExW(WH_KEYBOARD_LL, keepalive, module, 0)
    if not handle:
        raise OSError(ctypes.get_last_error(), "SetWindowsHookExW(WH_KEYBOARD_LL) failed")
    return int(handle), keepalive


def call_next_hook(hook_handle: int, n_code: int, w_param: int, l_param: int) -> int:
    """Chain to the next hook; the normal return value for unhandled events."""
    _require_windows()
    return int(_user32.CallNextHookEx(ctypes.c_void_p(hook_handle) if hook_handle else None, n_code, w_param, l_param))


def unhook_keyboard(hook_handle: int) -> bool:
    """Remove a hook previously installed with :func:`set_keyboard_hook`."""
    _require_windows()
    if not hook_handle:
        return False
    return bool(_user32.UnhookWindowsHookEx(ctypes.c_void_p(hook_handle)))


def pump_messages() -> int:
    """Run the ``GetMessageW`` loop until ``WM_QUIT``.  Returns 0 on a clean exit."""
    _require_windows()
    message = MSG()
    while True:
        result = int(_user32.GetMessageW(ctypes.byref(message), None, 0, 0))
        if result == 0:
            return 0
        if result == -1:
            return -1
        _user32.TranslateMessage(ctypes.byref(message))
        _user32.DispatchMessageW(ctypes.byref(message))


def current_thread_id() -> int:
    """Return the Win32 thread id of the calling thread."""
    _require_windows()
    return int(_kernel32.GetCurrentThreadId())


def post_quit(thread_id: int) -> bool:
    """Post ``WM_QUIT`` to a thread so its :func:`pump_messages` loop exits."""
    _require_windows()
    return bool(_user32.PostThreadMessageW(int(thread_id), WM_QUIT, 0, 0))


def set_console_ctrl_handler(callback):
    """Register a ``SetConsoleCtrlHandler`` callback; returns the keepalive object or None."""
    _require_windows()
    handler_type = ctypes.WINFUNCTYPE(ctypes.c_int, DWORD)
    keepalive = handler_type(callback)
    # The kernel32 prototype above uses c_void_p so we can pass the proc here.
    if not _kernel32.SetConsoleCtrlHandler(ctypes.cast(keepalive, ctypes.c_void_p), 1):
        return None
    return keepalive
