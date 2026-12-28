# -*- coding: utf-8 -*-
"""Filesystem layout of the Windows port of YOGO 75 PRO AI Bridge.

Original macOS locations (``~/Library/Application Support`` / ``~/Library/Logs``
/ ``/tmp`` / LaunchAgents) are mapped onto per-user Windows locations:

    data dir    %LOCALAPPDATA%\\YogoAIBridge
      hub-config.json, led-config.json, rules.json
      yogo-web-active.json, preview-style.json
      logs\\YogoAIHub.log, logs\\YogoLED.pid, logs\\YogoLED.state, ...
    install dir %LOCALAPPDATA%\\Programs\\Yogo75AIBridge
      app\\yogo_win\\...  hooks\\...  browser-extension\\...

Every location can be redirected with an environment variable, mirroring the
macOS build (YOGO_DATA_DIR, HUB_CONFIG_PATH, LED_CONFIG_PATH, RULES_PATH,
YOGO_LED_CONFIG, YOGO_WEB_FOCUS_FILE, ...).
"""
from __future__ import annotations

import os

APP_NAME = "Yogo75AIBridge"
VERSION = "2.0.0-win.1"


def _local_app_data() -> str:
    base = os.environ.get("LOCALAPPDATA")
    if base:
        return base
    return os.path.join(os.path.expanduser("~"), "AppData", "Local")


def data_dir() -> str:
    override = os.environ.get("YOGO_DATA_DIR", "").strip()
    if override:
        return os.path.abspath(os.path.expanduser(override))
    return os.path.join(_local_app_data(), "YogoAIBridge")


def logs_dir() -> str:
    return os.path.join(data_dir(), "logs")


def install_dir() -> str:
    """Directory that holds ``yogo_win/``, ``hooks/`` and ``browser-extension/``.

    In a source checkout this is the ``windows`` folder inside the repository;
    after ``install.ps1`` it is ``%LOCALAPPDATA%\\Programs\\Yogo75AIBridge\\app``.
    """
    override = os.environ.get("YOGO_INSTALL_DIR", "").strip()
    if override:
        return os.path.abspath(os.path.expanduser(override))
    pkg_parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return pkg_parent


def package_dir() -> str:
    return os.path.dirname(os.path.abspath(__file__))


def hooks_dir() -> str:
    return os.path.join(install_dir(), "hooks")


def extension_dir() -> str:
    return os.path.join(install_dir(), "browser-extension")


def web_dir() -> str:
    return os.path.join(package_dir(), "web")


def hub_config_path() -> str:
    return os.environ.get("HUB_CONFIG_PATH") or os.path.join(data_dir(), "hub-config.json")


def led_config_path() -> str:
    return os.path.abspath(os.path.expanduser(
        os.environ.get("LED_CONFIG_PATH") or os.environ.get("YOGO_LED_CONFIG")
        or os.path.join(data_dir(), "led-config.json")))


def rules_path() -> str:
    return os.environ.get("RULES_PATH") or os.path.join(data_dir(), "rules.json")


def preview_path() -> str:
    return os.path.join(data_dir(), "preview-style.json")


def prev_state_path() -> str:
    return os.path.join(logs_dir(), "YogoLED.prevstate")


def web_focus_path() -> str:
    return os.environ.get("YOGO_WEB_FOCUS_FILE") or os.path.join(data_dir(), "yogo-web-active.json")


def pid_path() -> str:
    return os.path.join(logs_dir(), "YogoLED.pid")


def state_path() -> str:
    return os.path.join(logs_dir(), "YogoLED.state")


def hub_log_path() -> str:
    return os.path.join(logs_dir(), "YogoAIHub.log")


def led_log_path() -> str:
    return os.path.join(logs_dir(), "YogoLED.log")


def bridge_log_path() -> str:
    return os.path.join(logs_dir(), "YogoAIBridge.log")


def hub_pid_path() -> str:
    return os.path.join(logs_dir(), "YogoAIHub.pid")


def bridge_pid_path() -> str:
    return os.path.join(logs_dir(), "YogoAIBridge.pid")


def bridge_status_path() -> str:
    """Heartbeat file written by bridge.py (contains the running pid)."""
    return os.path.join(data_dir(), "bridge-status.json")


def lock_path() -> str:
    return os.path.join(logs_dir(), "YogoLED.lock")


def ensure_dir(path: str) -> None:
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        pass


def ensure_logs_dir() -> None:
    ensure_dir(logs_dir())


def python_exe() -> str:
    import sys
    return sys.executable
