# -*- coding: utf-8 -*-
"""Windows port of the ``yogo-led`` driver (port of Sources/yogo-led/main.swift).

The macOS build speaks IOKit HID and uses flock()/posix_spawn() for its daemon
hand-off.  On Windows the same command surface is implemented with the vendor
HID transport in :mod:`yogo_win.hidwin`, a named mutex for the writer hand-off
and detached Python child processes for the animation loops.

Usage: yogo-led [thinking|running|confirm|error|success|idle|off|onboard]
       yogo-led --status | --list-effects | --list-statics | --list-motions | --self-test
       yogo-led --preview-json <path> [durationSec [candidateId]] [--no-restore]
       yogo-led --daemon <state> [candidateId]
       yogo-led --preview-daemon <path> <durationSec> [candidateId] [--no-restore]
       yogo-led --wait-idle <seconds>
"""
from __future__ import annotations

import ctypes
import json
import math
import os
import signal
import subprocess
import sys
import time
from ctypes import wintypes

_HERE = os.path.dirname(os.path.abspath(__file__))
_PKG_PARENT = os.path.dirname(_HERE)
if _PKG_PARENT not in sys.path:
    sys.path.insert(0, _PKG_PARENT)

from yogo_win import paths  # noqa: E402
from yogo_win.protocol import (  # noqa: E402
    DEFAULT_CONFIG_56,
    make_live_frame_packets,
    make_read_config_packets,
    make_write_config_packets,
)
from yogo_win.render import (  # noqa: E402
    EFFECT_IDS,
    STATIC_IDS,
    MOTION_IDS,
    FramePlayback,
    FrameRenderer,
    default_led_config,
    default_style,
    load_led_config,
    normalize_style,
    style_for_state,
)
from yogo_win import hidwin  # noqa: E402

LED_STATES = ("thinking", "running", "confirm", "error", "success", "idle", "off")
LINKABLE_STATES = ("thinking", "running", "confirm", "error", "success", "idle", "off", "onboard", "release")
CREATE_NEW_PROCESS_GROUP = 0x00000200
DETACHED_PROCESS = 0x00000008
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
STILL_ACTIVE = 259
WAIT_OBJECT_0 = 0
WAIT_ABANDONED = 0x80
WAIT_TIMEOUT = 0x102

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.CreateMutexW.restype = wintypes.HANDLE
_kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_kernel32.WaitForSingleObject.restype = wintypes.DWORD
_kernel32.ReleaseMutex.argtypes = [wintypes.HANDLE]
_kernel32.ReleaseMutex.restype = wintypes.BOOL
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL
_kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_kernel32.OpenProcess.restype = wintypes.HANDLE
_kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
_kernel32.GetExitCodeProcess.restype = wintypes.BOOL
_kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
_kernel32.TerminateProcess.restype = wintypes.BOOL
_kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
_kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
_kernel32.CreateFileW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
    wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
_kernel32.CreateFileW.restype = wintypes.HANDLE
_kernel32.WriteFile.argtypes = [
    wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
_kernel32.WriteFile.restype = wintypes.BOOL
_kernel32.SetFilePointer.argtypes = [wintypes.HANDLE, wintypes.LONG, ctypes.POINTER(wintypes.LONG), wintypes.DWORD]
_kernel32.SetFilePointer.restype = wintypes.DWORD

MUTEX_NAME = "Local\\Yogo75LedWriter"

SHOULD_STOP = False


def _on_signal(signum, frame):  # noqa: ARG001
    global SHOULD_STOP
    SHOULD_STOP = True


def install_signal_handlers():
    for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        sig = getattr(signal, name, None)
        if sig is not None:
            try:
                signal.signal(sig, _on_signal)
            except (OSError, ValueError):
                pass


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def parse_hex(value):
    """'#RRGGBB' -> (r, g, b) or None."""
    if not isinstance(value, str) or len(value) != 7 or not value.startswith("#"):
        return None
    try:
        n = int(value[1:], 16)
    except ValueError:
        return None
    return ((n >> 16) & 0xFF, (n >> 8) & 0xFF, n & 0xFF)


def log_led(message):
    try:
        paths.ensure_logs_dir()
        stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        with open(paths.led_log_path(), "a", encoding="utf-8") as fh:
            fh.write(f"[{stamp}] [{os.getpid()}] {message}\n")
    except OSError:
        pass


def write_text_atomic(path, text):
    directory = os.path.dirname(os.path.abspath(path))
    paths.ensure_dir(directory)
    tmp = f"{path}.{os.getpid()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        os.replace(tmp, path)
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def write_state_file(state):
    try:
        paths.ensure_logs_dir()
        write_text_atomic(paths.state_path(), state)
    except OSError:
        pass


def write_pid_file(pid):
    paths.ensure_logs_dir()
    write_text_atomic(paths.pid_path(), f"{int(pid)}\n")


def registered_pid():
    try:
        with open(paths.pid_path(), "r", encoding="utf-8") as fh:
            pid = int(fh.read().strip())
        return pid if pid > 1 else None
    except (OSError, ValueError):
        return None


def _process_image_name(pid):
    handle = _kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(1024)
        buf = ctypes.create_unicode_buffer(1024)
        if not _kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return ""
        return os.path.basename(buf.value).lower()
    finally:
        _kernel32.CloseHandle(handle)


def _process_is_alive(pid):
    handle = _kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        return False
    try:
        code = wintypes.DWORD(0)
        if not _kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return False
        return code.value == STILL_ACTIVE
    finally:
        _kernel32.CloseHandle(handle)


def is_led_daemon_alive():
    pid = registered_pid()
    if not pid:
        return False
    return _process_is_alive(pid)


def _wait_until_dead(pid, timeout_s):
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if not _process_is_alive(pid):
            return True
        time.sleep(0.02)
    return not _process_is_alive(pid)


def stop_existing_daemon():
    """Terminate the animation daemon recorded in the pid file (if any)."""
    pid = registered_pid()
    if pid and pid != os.getpid():
        image = _process_image_name(pid)
        if image in ("python.exe", "pythonw.exe", "python3.exe", "python3.12.exe") or image.startswith("python"):
            if _process_is_alive(pid):
                try:
                    os.kill(pid, signal.SIGTERM)
                except OSError:
                    handle = _kernel32.OpenProcess(0x0001, False, pid)
                    if handle:
                        _kernel32.TerminateProcess(handle, 1)
                        _kernel32.CloseHandle(handle)
                _wait_until_dead(pid, 2.0)
        try:
            current = registered_pid()
            if current == pid:
                os.unlink(paths.pid_path())
        except OSError:
            pass
    time.sleep(0.05)


class WriterMutex:
    """Named mutex serialising LED writers across processes."""

    def __init__(self, name=MUTEX_NAME):
        self.name = name
        self.handle = None

    def acquire(self, timeout_s=10.0):
        if self.handle:
            return True
        handle = _kernel32.CreateMutexW(None, False, self.name)
        if not handle:
            raise OSError(f"CreateMutexW failed: {ctypes.get_last_error()}")
        result = _kernel32.WaitForSingleObject(handle, int(max(0.0, timeout_s) * 1000))
        if result not in (WAIT_OBJECT_0, WAIT_ABANDONED):
            _kernel32.CloseHandle(handle)
            return False
        self.handle = handle
        return True

    def release(self):
        handle, self.handle = self.handle, None
        if handle:
            try:
                _kernel32.ReleaseMutex(handle)
            finally:
                _kernel32.CloseHandle(handle)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.release()


def acquire_writer(stop_running=True, attempts=4):
    """Stop the previous daemon and acquire the writer mutex.

    A daemon child may win the mutex right after its parent releases it; retry
    by stopping that daemon and acquiring again.
    """
    for _ in range(attempts):
        if stop_running:
            stop_existing_daemon()
        mutex = WriterMutex()
        if mutex.acquire(timeout_s=2.5):
            return mutex
        time.sleep(0.05)
    raise RuntimeError("timed out waiting for the YOGO LED writer lock")


def wait_seconds(seconds):
    deadline = time.monotonic() + max(0.0, float(seconds))
    while not SHOULD_STOP:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return
        time.sleep(min(remaining, 0.05))


def wait_until(deadline):
    while not SHOULD_STOP:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return
        time.sleep(min(remaining, 0.05))


# ---------------------------------------------------------------------------
# Style helpers (StateLedStyle.isAnimated / needsLiveDaemon)
# ---------------------------------------------------------------------------
def needs_live_daemon(style):
    return style.get("kind") != "preset"


def is_animated(style):
    kind = style.get("kind")
    if kind in ("effect", "random"):
        return True
    if kind == "static":
        return (style.get("colorMode") in ("rainbow", "neon")
                or style.get("motionStyle") != "normal")
    if kind == "custom":
        frames = style.get("customFrames") or []
        return len(frames) > 1 or style.get("motionStyle") != "normal"
    return False


def idle_delay(state, config, hub_managed):
    if hub_managed:
        return None
    if state in ("thinking", "running"):
        return int(config.get("runningMaxSec", 1800))
    if state in ("confirm", "error"):
        return int(config.get("alertIdleSec", 600))
    if state == "success":
        sec = int(config.get("successIdleSec", 180))
        return sec if sec > 0 else None
    return None


def apply_style(conn, style):
    """Apply one style immediately (mirrors YogoHIDConnection.apply)."""
    if style.get("kind") == "preset":
        r, g, b = parse_hex(style.get("primaryHex")) or (0, 0, 0)
        conn.set_preset_mode(
            mode=int(style.get("presetMode", 1)) & 0xFF,
            brightness=int(style.get("brightness", 95)),
            speed=int(style.get("speed", 2)),
            r=r, g=g, b=b,
            preserve_mode_colors=(int(style.get("presetMode", 1)) == 6),
        )
        return
    conn.unlock_session()
    live = conn.read_live_config()
    if live is not None:
        buf = live[0]
        if buf[30] == 0x00 or buf[31] == 0x00:
            conn.set_preset_mode(
                mode=0x06 if buf[30] == 0x00 else buf[30],
                brightness=max(buf[31], 0x5A),
                speed=buf[32], r=buf[35], g=buf[36], b=buf[37],
                preserve_mode_colors=True,
            )
    conn.send_live_frame(FrameRenderer(style).frame(0))


# ---------------------------------------------------------------------------
# Rendering loop (port of renderFrames)
# ---------------------------------------------------------------------------
def render_frames(style, conn, fps, duration=None, initial_id=None, preview=False,
                  already_applied=False):
    playback = FramePlayback(style, initial_id=initial_id, preview=preview)
    start = time.monotonic()
    deadline = start + duration if duration is not None else math.inf
    last_sent = list(playback.renderer.frame(0)) if already_applied else None
    next_unlock = (start + 3.0) if is_animated(playback.active_style) else math.inf
    next_frame = math.inf if (already_applied and not is_animated(playback.active_style)) else start

    if not already_applied:
        conn.unlock_session()

    while not SHOULD_STOP:
        now = time.monotonic()
        if now >= deadline:
            return
        elapsed = now - start
        rotated = playback.rotate_if_due(elapsed)
        if rotated:
            last_sent = None
            next_frame = now
            next_unlock = (now + 3.0) if is_animated(playback.active_style) else math.inf
            try:
                conn.unlock_session()
            except hidwin.HIDError as exc:
                log_led(f"unlock error: {exc}")
        elif is_animated(playback.active_style) and now >= next_unlock:
            try:
                conn.unlock_session()
            except hidwin.HIDError as exc:
                log_led(f"unlock error: {exc}")
            next_unlock = now + 3.0
        if SHOULD_STOP:
            return
        if rotated or now >= next_frame:
            pixels = playback.renderer.frame(elapsed - playback.candidate_start)
            sent_ok = True
            if last_sent is None or pixels != last_sent:
                try:
                    conn.send_live_frame(pixels)
                    last_sent = pixels
                except hidwin.HIDError as exc:
                    log_led(f"live frame error: {exc}")
                    sent_ok = False
                    try:
                        conn.unlock_session()
                    except hidwin.HIDError:
                        pass
            if not sent_ok:
                next_frame = now + 0.5
            elif is_animated(playback.active_style):
                effective_fps = min(fps, 6) if conn.is_wireless else fps
                next_frame = now + 1.0 / float(max(1, effective_fps))
            else:
                next_frame = math.inf
        wait_until(min(next_frame, next_unlock, deadline, start + playback.next_switch_elapsed))


# ---------------------------------------------------------------------------
# Daemon modes
# ---------------------------------------------------------------------------
def _config_path():
    return paths.led_config_path()


def _apply_and_print(style, initial_id=None):
    conn = hidwin.Connection()
    conn.open()
    try:
        first = FramePlayback(style, initial_id=initial_id)
        apply_style(conn, first.active_style)
        return conn.transport_name, first.candidate
    finally:
        conn.close()


def spawn_daemon(args, env_extra=None):
    env = dict(os.environ)
    env["YOGO_LED_CHILD"] = "1"
    env["YOGO_LED_CONFIG"] = _config_path()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if env_extra:
        env.update(env_extra)
    script = os.path.abspath(__file__)
    creationflags = CREATE_NEW_PROCESS_GROUP | DETACHED_PROCESS
    proc = subprocess.Popen(
        [sys.executable, script] + list(args), env=env,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=creationflags, close_fds=True)
    write_pid_file(proc.pid)
    return proc.pid


def _open_hid_with_retry(attempts=3):
    last = None
    for _ in range(attempts):
        conn = hidwin.Connection()
        try:
            conn.open()
            return conn
        except hidwin.HIDError as exc:
            last = exc
            time.sleep(0.25)
    raise last


def run_daemon(mode, state=None, initial_id=None, preview_style=None,
               duration=None, restore=False, seconds=None):
    """Daemon child entry.  ``mode`` is 'state' | 'preview' | 'wait-idle'."""
    global SHOULD_STOP
    install_signal_handlers()
    child = os.environ.get("YOGO_LED_CHILD") == "1"
    mutex = WriterMutex()
    if child:
        if not mutex.acquire(timeout_s=10.0):
            log_led("daemon could not acquire writer mutex")
            return
        if registered_pid() != os.getpid():
            mutex.release()
            return
    else:
        mutex = acquire_writer(stop_running=True)
        write_pid_file(os.getpid())
    try:
        log_led(f"daemon start mode={mode} state={state} initial={initial_id}")
        cfg = load_led_config(_config_path())
        conn = _open_hid_with_retry()

        def finish_to_idle():
            conn.close()
            new_conn = _open_hid_with_retry()
            idle_cfg = load_led_config(_config_path())
            idle_style = style_for_state(idle_cfg, "idle")
            first = FramePlayback(idle_style)
            apply_style(new_conn, first.active_style)
            if SHOULD_STOP:
                new_conn.close()
                return
            write_state_file("idle")
            if needs_live_daemon(idle_style):
                render_frames(idle_style, new_conn, int(idle_cfg.get("fps", 8)),
                              duration=None, initial_id=first.candidate,
                              already_applied=True)
            new_conn.close()

        if mode == "state":
            st = state
            style = style_for_state(cfg, st)
            delay = idle_delay(st, cfg, os.environ.get("YOGO_HUB_MANAGED") == "1")
            if needs_live_daemon(style):
                render_frames(style, conn, int(cfg.get("fps", 8)),
                              duration=delay, initial_id=initial_id,
                              already_applied=True)
            else:
                if delay is not None:
                    wait_seconds(delay)
                else:
                    conn.close()
                    return
            conn.close()
            if SHOULD_STOP or registered_pid() != os.getpid():
                return
            finish_to_idle()
        elif mode == "preview":
            style = normalize_style(preview_style or {})
            start = time.monotonic()
            if needs_live_daemon(style):
                try:
                    render_frames(style, conn, int(cfg.get("fps", 8)),
                                  duration=duration, initial_id=initial_id,
                                  preview=True, already_applied=True)
                except hidwin.HIDError as exc:
                    if not restore:
                        raise
                    log_led(f"preview error (restore pending): {exc}")
                wait_until(start + float(duration))
            else:
                wait_until(start + float(duration))
            if restore:
                prev_state = None
                try:
                    with open(paths.prev_state_path(), "r", encoding="utf-8") as fh:
                        prev_state = fh.read().strip()
                except OSError:
                    pass
                if prev_state in LED_STATES or prev_state == "onboard":
                    prev_cfg = load_led_config(_config_path())
                    prev_style = style_for_state(prev_cfg, "idle" if prev_state == "onboard" else prev_state)
                    try:
                        apply_style(conn, prev_style)
                        write_state_file("idle" if prev_state == "onboard" else prev_state)
                        if needs_live_daemon(prev_style):
                            first = FramePlayback(prev_style)
                            render_frames(prev_style, conn, int(prev_cfg.get("fps", 8)),
                                          duration=None, initial_id=first.candidate,
                                          already_applied=True)
                    except hidwin.HIDError as exc:
                        log_led(f"restore error: {exc}")
            conn.close()
        elif mode == "wait-idle":
            wait_seconds(min(86400, max(0, int(seconds or 0))))
            conn.close()
            if SHOULD_STOP or registered_pid() != os.getpid():
                return
            finish_to_idle()
        conn.close()
    except hidwin.HIDError as exc:
        log_led(f"daemon HID error: {exc}")
        raise
    finally:
        try:
            if registered_pid() == os.getpid():
                os.unlink(paths.pid_path())
        except OSError:
            pass
        mutex.release()
        log_led("daemon exit")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _print_json(value):
    sys.stdout.write(json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n")
    sys.stdout.flush()


def usage():
    sys.stderr.write(
        "Usage: yogo-led [thinking|running|confirm|error|success|idle|off|onboard]\n"
        "       yogo-led --status | --list-effects | --list-statics | --list-motions | --self-test\n"
        "       yogo-led --preview-json <path> [durationSec [candidateId]] [--no-restore]\n"
        "       yogo-led --daemon <state> | --preview-daemon <path> <durationSec> | --wait-idle <seconds>\n"
    )
    return 2


def _read_style_file(path):
    with open(path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def run_self_test():
    assert len(EFFECT_IDS) == 20 and len(STATIC_IDS) == 40 and len(MOTION_IDS) == 20
    seq = iter(range(0x10, 0xFF))
    write_pkts = make_write_config_packets(bytes(DEFAULT_CONFIG_56) + bytes(8), 24, 32, lambda: next(seq))
    assert len(write_pkts) == 3 and all(len(p) == 32 for p in write_pkts)
    seq = iter(range(0x10, 0xFF))
    read_pkts = make_read_config_packets(24, 32, lambda: next(seq))
    assert len(read_pkts) == 3
    seq = iter(range(0x10, 0xFF))
    frame_pkts = make_live_frame_packets([(255, 0, 0)] * 36, 24, 32, lambda: next(seq))
    assert len(frame_pkts) == 3
    style = default_style("running")
    pixels = FrameRenderer(style).frame(0.5)
    assert len(pixels) == 36
    print("SELF_TEST_OK effects=20 statics=40 motions=20 packets=ok render=ok")


def run_command(args):
    command = (args[1] if len(args) > 1 else "running").lower()
    if command == "--self-test":
        run_self_test()
        return 0
    if command == "--status":
        _print_json(hidwin.device_status())
        return 0
    if command == "--list-effects":
        _print_json(list(EFFECT_IDS))
        return 0
    if command == "--list-statics":
        _print_json(list(STATIC_IDS))
        return 0
    if command == "--list-motions":
        _print_json(list(MOTION_IDS))
        return 0
    if command in ("onboard", "release"):
        mutex = acquire_writer()
        try:
            onboard = {"kind": "preset", "effect": "solid_breath", "brightness": 90, "presetMode": 6}
            transport, _ = _apply_and_print(onboard)
            write_state_file("idle")
            print(f"OK ack=0x55 transport={transport} state=onboard mode=0x6")
            return 0
        finally:
            mutex.release()
    if command == "--daemon":
        if len(args) not in (3, 4) or args[2].lower() not in LED_STATES:
            return usage()
        run_daemon("state", state=args[2].lower(), initial_id=args[3] if len(args) > 3 else None)
        return 0
    if command == "--wait-idle":
        if len(args) != 3:
            return usage()
        run_daemon("wait-idle", seconds=int(args[2]))
        return 0
    if command in ("--preview-json", "--preview-daemon"):
        is_daemon = command == "--preview-daemon"
        if len(args) < (4 if is_daemon else 3):
            return usage()
        path = args[2]
        options = args[3:]
        nopos = [o for o in options if o != "--no-restore"]
        if len(nopos) > 2:
            return usage()
        try:
            duration = float(nopos[0]) if nopos else 5.0
        except ValueError:
            return usage()
        if not math.isfinite(duration):
            return usage()
        duration = max(1.0, min(15.0, duration))
        candidate_id = nopos[1] if len(nopos) > 1 else None
        hub_managed = os.environ.get("YOGO_HUB_MANAGED") == "1"
        restore = (not hub_managed) and ("--no-restore" not in options)
        if is_daemon:
            env_style = os.environ.get("YOGO_LED_PREVIEW_STYLE")
            style = json.loads(env_style) if env_style else _read_style_file(path)
            run_daemon("preview", preview_style=style, duration=duration,
                       initial_id=candidate_id, restore=restore)
            return 0
        mutex = acquire_writer()
        try:
            style = normalize_style(_read_style_file(path))
            # remember the previous state for optional restore
            try:
                with open(paths.state_path(), "r", encoding="utf-8") as fh:
                    write_text_atomic(paths.prev_state_path(), fh.read().strip())
            except OSError:
                pass
            first = FramePlayback(style, initial_id=candidate_id)
            conn = hidwin.Connection()
            conn.open()
            try:
                apply_style(conn, first.active_style)
                transport = conn.transport_name
            finally:
                conn.close()
            if needs_live_daemon(style) or restore:
                child_args = ["--preview-daemon", path, f"{duration:g}"]
                if first.candidate:
                    child_args.append(str(first.candidate))
                if not restore:
                    child_args.append("--no-restore")
                spawn_daemon(child_args)
            print(f"OK ack=0x55 transport={transport} preview=1")
            return 0
        finally:
            mutex.release()
    if command in LED_STATES:
        st = command
        mutex = acquire_writer()
        try:
            cfg = load_led_config(_config_path())
            style = style_for_state(cfg, st)
            first = FramePlayback(style)
            conn = hidwin.Connection()
            conn.open()
            try:
                apply_style(conn, first.active_style)
                transport = conn.transport_name
            finally:
                conn.close()
            write_state_file(st)
            if needs_live_daemon(style):
                child_args = ["--daemon", st] + ([str(first.candidate)] if first.candidate else [])
                spawn_daemon(child_args)
                print(f"OK ack=0x55 transport={transport} state={st} live=6x6 daemon=spawned")
            elif idle_delay(st, cfg, os.environ.get("YOGO_HUB_MANAGED") == "1") is not None:
                delay = idle_delay(st, cfg, os.environ.get("YOGO_HUB_MANAGED") == "1")
                spawn_daemon(["--wait-idle", str(delay)])
                print(f"OK ack=0x55 transport={transport} state={st} "
                      f"mode=0x{int(style.get('presetMode', 1)):x} bright={style.get('brightness')} idleIn={delay}s")
            else:
                print(f"OK ack=0x55 transport={transport} state={st} kind={style.get('kind')}")
            return 0
        finally:
            mutex.release()
    return usage()


def main(argv=None):
    install_signal_handlers()
    args = list(sys.argv if argv is None else argv)
    try:
        rc = run_command(args)
    except hidwin.HIDError as exc:
        sys.stderr.write(f"ERR: {exc}\n")
        rc = 1
    except Exception as exc:  # keep CLI errors readable for the hub
        sys.stderr.write(f"ERR: {type(exc).__name__}: {exc}\n")
        rc = 1
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except Exception:
        pass
    return rc


if __name__ == "__main__":
    sys.exit(main())
