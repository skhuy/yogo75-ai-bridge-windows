# -*- coding: utf-8 -*-
"""Pure-logic tests for the Windows LED driver (no HID hardware required)."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
WINDOWS = os.path.dirname(HERE)
if WINDOWS not in sys.path:
    sys.path.insert(0, WINDOWS)

from yogo_win import led  # noqa: E402
from yogo_win import render  # noqa: E402


class FakeConnection:
    def __init__(self, live=None):
        self.calls = []
        self._live = live
        self.is_wireless = True
        self.transport_name = "mock"

    def unlock_session(self):
        self.calls.append(("unlock",))

    def read_live_config(self):
        self.calls.append(("read",))
        return self._live

    def set_preset_mode(self, **kwargs):
        self.calls.append(("preset", kwargs))

    def send_live_frame(self, pixels):
        self.calls.append(("frame", list(pixels)))


def healthy_live():
    buf = list(led.DEFAULT_CONFIG_56) + [0] * 8
    buf[30] = 0x06
    buf[31] = 0x5A
    buf[32] = 2
    buf[35:38] = [1, 2, 3]
    return buf, 64


class ApplyStyleTest(unittest.TestCase):
    def test_preset_passes_mode_and_color(self):
        conn = FakeConnection()
        led.apply_style(conn, {"kind": "preset", "presetMode": 1, "brightness": 80,
                               "speed": 3, "primaryHex": "#112233"})
        self.assertEqual(conn.calls[0][0], "preset")
        kw = conn.calls[0][1]
        self.assertEqual((kw["mode"], kw["brightness"], kw["speed"]), (1, 80, 3))
        self.assertEqual((kw["r"], kw["g"], kw["b"]), (0x11, 0x22, 0x33))
        self.assertFalse(kw["preserve_mode_colors"])

    def test_idle_preset_6_preserves_mode_colors(self):
        conn = FakeConnection()
        led.apply_style(conn, {"kind": "preset", "presetMode": 6, "brightness": 90,
                               "speed": 2, "primaryHex": "#000000"})
        self.assertTrue(conn.calls[0][1]["preserve_mode_colors"])

    def test_effect_unlocks_reads_and_pushes_frame(self):
        conn = FakeConnection(live=healthy_live())
        style = render.default_style("running")
        led.apply_style(conn, style)
        self.assertEqual([c[0] for c in conn.calls], ["unlock", "read", "frame"])
        self.assertEqual(len(conn.calls[2][1]), 36)

    def test_disabled_dot_matrix_is_revived_before_frame(self):
        buf, length = healthy_live()
        buf[30] = 0x00
        buf[31] = 0x00
        conn = FakeConnection(live=(buf, length))
        led.apply_style(conn, render.default_style("thinking"))
        kinds = [c[0] for c in conn.calls]
        self.assertEqual(kinds, ["unlock", "read", "preset", "frame"])
        kw = conn.calls[2][1]
        self.assertEqual(kw["mode"], 0x06)
        self.assertEqual(kw["brightness"], 0x5A)
        self.assertTrue(kw["preserve_mode_colors"])

    def test_read_back_failure_never_writes_preset(self):
        conn = FakeConnection(live=None)
        led.apply_style(conn, render.default_style("thinking"))
        kinds = [c[0] for c in conn.calls]
        self.assertNotIn("preset", kinds)
        self.assertEqual(kinds, ["unlock", "read", "frame"])


class StateFlagsTest(unittest.TestCase):
    def test_animated_and_live_flags(self):
        self.assertTrue(led.needs_live_daemon({"kind": "effect"}))
        self.assertFalse(led.needs_live_daemon({"kind": "preset"}))
        self.assertTrue(led.is_animated({"kind": "effect"}))
        self.assertFalse(led.is_animated({"kind": "static", "colorMode": "signature",
                                          "motionStyle": "normal"}))
        self.assertTrue(led.is_animated({"kind": "static", "colorMode": "neon",
                                         "motionStyle": "normal"}))
        self.assertTrue(led.is_animated({"kind": "custom", "customFrames": [["#000000"], ["#FFFFFF"]],
                                         "motionStyle": "normal"}))

    def test_hub_managed_has_no_idle_delay(self):
        cfg = render.default_led_config()
        self.assertIsNone(led.idle_delay("running", cfg, True))
        self.assertEqual(led.idle_delay("running", cfg, False), cfg["runningMaxSec"])
        self.assertIsNone(led.idle_delay("idle", cfg, False))

    def test_parse_hex(self):
        self.assertEqual(led.parse_hex("#FF8000"), (255, 128, 0))
        self.assertIsNone(led.parse_hex("#GGGGGG"))
        self.assertIsNone(led.parse_hex("blue"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
