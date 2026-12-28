"""Tests for the Windows LED render/protocol port.

Ported from the pure-logic assertions in ``runSelfTest()`` of
``Sources/yogo-led/main.swift`` (MIT License).  The Swift self-test also checks
file locking, HID I/O, config-file presence and daemon TTL/idle-delay behavior;
those are intentionally not covered here because they are not part of
``yogo_win.render`` / ``yogo_win.protocol`` (and HID/file-lock behavior belongs
to the platform layer).  ``PreviewOptions`` parsing is CLI code and is skipped
as well; the style flags it exercises are covered through
``needs_live_daemon`` / ``is_animated``.

Run from any working directory::

    py -3 windows\\tests\\test_render.py
"""

from __future__ import annotations

import copy
import importlib.util
import json
import math
import random
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_YOGO_WIN_DIR = _HERE.parent / "yogo_win"


def _load_module(name: str):
    """Load ``yogo_win/<name>.py`` by file path.

    This avoids depending on the package ``__init__`` (other port modules live
    alongside these files) and works regardless of the current directory.
    """
    module_path = _YOGO_WIN_DIR / (name + ".py")
    spec = importlib.util.spec_from_file_location("_yogo_win_" + name, module_path)
    if spec is None or spec.loader is None:
        raise ImportError("cannot load module from " + str(module_path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


render = _load_module("render")
protocol = _load_module("protocol")

BLACK = (0, 0, 0)


def make_style(**overrides):
    """Swift ``StateLedStyle(...)`` memberwise-style helper with running defaults."""
    style = render.default_style("running")
    style.update(overrides)
    return style


def distinct_colors(pixels):
    """Swift ``distinctColors`` from runSelfTest."""
    return len({pixel for pixel in pixels if pixel != BLACK})


def fnv1a64(text: str) -> int:
    """Independent FNV-1a 64-bit implementation for checking preview order."""
    value = 0xCBF29CE484222325
    for byte in text.encode("utf-8"):
        value ^= byte
        value = (value * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return value


def expected_live_payload(pixels) -> bytes:
    """Independent RGB565 little-endian encoder used to check packet payloads."""
    payload = bytearray()
    for index in range(36):
        r, g, b = pixels[index] if index < len(pixels) else (0, 0, 0)
        value = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
        payload.append(value & 0xFF)
        payload.append((value >> 8) & 0xFF)
    return bytes(payload)


def packets_payload(packets) -> bytes:
    """Reassemble chunked payload bytes from reports using each packet's len byte."""
    return b"".join(bytes(packet[8:8 + packet[4]]) for packet in packets)


class _Sequence:
    """Stateful nextSeq closure like the one in runSelfTest (starts at 0x10)."""

    def __init__(self, start: int = 0x10):
        self.value = start

    def __call__(self) -> int:
        result = self.value
        self.value = (self.value + 1) & 0xFF
        return result


class TestCatalogs(unittest.TestCase):
    def test_effect_ids(self):
        expected = [
            "ai_gemini_star", "ai_openai_knot", "ai_claude_sun", "ai_deepseek_whale",
            "ai_codex_code", "ai_antigravity_a", "ai_kimi_moon", "ai_grok_slash",
            "ai_perplexity_prism", "ai_doubao_pulse", "thinking_wave", "orbit_dots",
            "spinner_ring", "question_pulse", "cross_flash", "check_pulse",
            "solid_breath", "matrix_rain", "audio_eq", "radar_sweep",
        ]
        self.assertEqual(render.EFFECT_IDS, expected)
        self.assertEqual(len(render.EFFECT_IDS), 20)
        self.assertEqual(len(set(render.EFFECT_IDS)), 20)

    def test_static_ids_and_rows(self):
        expected = [
            "logo_gemini", "logo_openai", "logo_claude", "logo_deepseek", "logo_codex",
            "logo_antigravity", "logo_kimi", "logo_grok", "logo_perplexity", "logo_ai_chip",
            "icon_doubao", "icon_qwen", "icon_terminal", "icon_robot", "icon_rocket",
            "icon_bolt", "icon_wifi", "icon_bug", "icon_shield", "icon_hourglass",
            "pixel_heart", "pixel_smile", "pixel_cat", "pixel_ghost", "pixel_invader",
            "pixel_crown", "pixel_diamond", "pixel_music", "pixel_sword", "pixel_gamepad",
            "mood_coffee", "mood_fire", "mood_sun", "mood_cloud", "mood_rain", "mood_snow",
            "mood_leaf", "mood_flower", "mood_paw", "mood_star",
        ]
        self.assertEqual(render.STATIC_IDS, expected)
        self.assertEqual(len(render.STATIC_IDS), 40)
        self.assertEqual(len(set(render.STATIC_IDS)), 40)
        self.assertEqual(list(render.STATIC_ROWS.keys()), expected)
        for pattern in expected:
            rows = render.STATIC_ROWS[pattern]
            with self.subTest(pattern=pattern):
                self.assertEqual(len(rows), 6)
                for row in rows:
                    self.assertIsInstance(row, str)
                    self.assertEqual(len(row), 6)
                    self.assertTrue(all(ch in "#+W." for ch in row), row)
        # staticGridRows(for:) falls back to gemini for unknown ids
        self.assertEqual(render.static_grid_rows("logo_gemini"), render.STATIC_ROWS["logo_gemini"])
        self.assertEqual(render.static_grid_rows("missing"), render.STATIC_ROWS["logo_gemini"])
        # spot checks against the Swift table
        self.assertEqual(
            render.STATIC_ROWS["logo_gemini"],
            ["..+...", "..##..", ".#WW#+", "+#WW#.", "..##..", "...+.."],
        )
        self.assertEqual(render.STATIC_ROWS["mood_star"][0], "..W...")

    def test_motion_ids(self):
        expected = [
            "normal", "breathe", "pulse", "sparkle", "wave", "strobe", "ripple_out",
            "ripple_in", "sweep_h", "sweep_v", "radar", "checker", "scroll_left",
            "scroll_up", "bounce_v", "shake", "flicker", "aurora_tint", "curtain_open",
            "glitch",
        ]
        self.assertEqual(render.MOTION_IDS, expected)
        self.assertEqual(len(render.MOTION_IDS), 20)
        self.assertEqual(len(set(render.MOTION_IDS)), 20)

    def test_led_states(self):
        self.assertEqual(
            render.LED_STATES,
            ("thinking", "running", "confirm", "error", "success", "idle", "off"),
        )

    def test_static_palettes_are_four_stops_and_unique(self):
        palettes = []
        for pattern in render.STATIC_IDS:
            with self.subTest(pattern=pattern):
                stops = render.signature_stops(pattern)
                self.assertEqual(len(stops), 4)
                for color in stops:
                    self.assertEqual(len(color), 3)
                    self.assertTrue(all(isinstance(channel, int) and 0 <= channel <= 255 for channel in color))
                palettes.append(tuple(stops))
        self.assertEqual(len(set(palettes)), 40)

    def test_effect_palettes_and_unknown_fallback(self):
        for effect in render.EFFECT_IDS:
            with self.subTest(effect=effect):
                stops = render.signature_stops(effect)
                self.assertEqual(len(stops), 6 if effect == "audio_eq" else 4)
        self.assertEqual(render.signature_stops("does_not_exist"), render.signature_stops("ai_gemini_star"))
        self.assertEqual(render.signature_stops("logo_gemini"), render.signature_stops("ai_gemini_star"))
        self.assertEqual(render.signature_stops("ai_gemini_star")[0], (0x42, 0x85, 0xF4))
        self.assertEqual(render.signature_stops("audio_eq")[-1], (0xEC, 0x48, 0x99))
        self.assertEqual(
            render.signature_stops("radar_sweep"),
            [(0x0D, 0x94, 0x88), (0x2D, 0xD4, 0xBF), (0xFA, 0xCC, 0x15), (255, 255, 255)],
        )
        self.assertEqual(
            render.NEON_STOPS,
            [
                (0xFF, 0x1C, 0xF7), (0x00, 0xF5, 0xFF), (0x8A, 0x2B, 0xE2),
                (0x39, 0xFF, 0x14), (0xFF, 0x1C, 0xF7),
            ],
        )


class TestStyleDecoding(unittest.TestCase):
    def test_running_defaults(self):
        self.assertEqual(
            render.default_style("running"),
            {
                "kind": "effect",
                "effect": "ai_gemini_star",
                "staticPattern": "logo_gemini",
                "randomPool": "all30",
                "randomSwitchSec": 12,
                "colorMode": "signature",
                "primaryHex": "#0078FF",
                "secondaryHex": "#5AD2FF",
                "brightness": 95,
                "periodSec": 2.0,
                "motionStyle": "normal",
                "direction": "forward",
                "speedScale": 1.0,
                "rotation": 0,
                "presetMode": 1,
                "speed": 2,
                "customFrames": [["#000000"]],
            },
        )

    def test_state_defaults_match_swift(self):
        base = render.default_style("running")

        thinking = dict(base)
        thinking.update(
            effect="thinking_wave", primaryHex="#8A5CFF", secondaryHex="#38BDF8",
            brightness=90,
        )
        self.assertEqual(render.default_style("thinking"), thinking)

        confirm = dict(base)
        confirm.update(effect="question_pulse", primaryHex="#FFC800", secondaryHex="#FF8C00")
        self.assertEqual(render.default_style("confirm"), confirm)

        error = dict(base)
        error.update(
            effect="cross_flash", primaryHex="#FF1E1E", secondaryHex="#FF6B6B",
            brightness=100,
        )
        self.assertEqual(render.default_style("error"), error)

        success = dict(base)
        success.update(
            kind="preset", effect="check_pulse", primaryHex="#00E65A",
            secondaryHex="#89FFAF", brightness=90, presetMode=10,
        )
        self.assertEqual(render.default_style("success"), success)

        idle = dict(base)
        idle.update(kind="preset", effect="solid_breath", brightness=90, presetMode=6)
        self.assertEqual(render.default_style("idle"), idle)

        off = dict(base)
        off.update(kind="preset", primaryHex="#000000", brightness=0, presetMode=0)
        self.assertEqual(render.default_style("off"), off)

        # Unknown / missing state behaves like running (Swift decoder fallback).
        self.assertEqual(render.default_style("unknown"), base)
        self.assertEqual(render.default_style(""), base)
        self.assertEqual(render.default_style(None), base)  # type: ignore[arg-type]

    def test_default_style_returns_fresh_objects(self):
        first = render.default_style("idle")
        first["brightness"] = 1
        first["customFrames"][0][0] = "#FFFFFF"
        second = render.default_style("idle")
        self.assertEqual(second["brightness"], 90)
        self.assertEqual(second["customFrames"], [["#000000"]])
        self.assertIsNot(first["customFrames"], second["customFrames"])

    def test_color_mode_missing_or_invalid_becomes_custom(self):
        for raw in (
            {}, {"colorMode": "bogus"}, {"colorMode": None}, {"colorMode": 5},
            {"colorMode": ["signature"]}, {"colorMode": True}, {"colorMode": ""},
        ):
            with self.subTest(raw=raw):
                self.assertEqual(render.normalize_style(raw)["colorMode"], "custom")
        for mode in ("signature", "rainbow", "neon", "custom"):
            with self.subTest(mode=mode):
                self.assertEqual(render.normalize_style({"colorMode": mode})["colorMode"], mode)
        # A state's default signature mode does not survive a missing key.
        self.assertEqual(render.normalize_style({}, state="idle")["colorMode"], "custom")
        # A non-mapping value cannot be decoded; it falls back to the untouched default.
        self.assertEqual(render.normalize_style(None, state="idle"), render.default_style("idle"))  # type: ignore[arg-type]

    def test_kind_and_effect_rules(self):
        for kind in ("effect", "static", "random", "preset", "custom"):
            self.assertEqual(render.normalize_style({"kind": kind})["kind"], kind)
        self.assertEqual(render.normalize_style({"kind": "preset"})["kind"], "preset")
        self.assertEqual(render.normalize_style({"kind": "bogus"})["kind"], "effect")
        self.assertEqual(render.normalize_style({"kind": "bogus"}, state="idle")["kind"], "preset")
        self.assertEqual(render.normalize_style({"kind": 3})["kind"], "effect")
        self.assertEqual(render.normalize_style({"kind": None}, state="success")["kind"], "preset")

        self.assertEqual(render.normalize_style({"effect": "star_breath"})["effect"], "ai_gemini_star")
        self.assertEqual(render.normalize_style({"effect": "audio_eq"})["effect"], "audio_eq")
        self.assertEqual(render.normalize_style({"effect": "nope"})["effect"], "ai_gemini_star")
        self.assertEqual(render.normalize_style({"effect": 5})["effect"], "ai_gemini_star")
        # Invalid effect keeps the state default; the alias always maps to gemini.
        self.assertEqual(render.normalize_style({"effect": "nope"}, state="error")["effect"], "cross_flash")
        self.assertEqual(render.normalize_style({"effect": "star_breath"}, state="error")["effect"], "ai_gemini_star")

    def test_id_fields_validation(self):
        self.assertEqual(render.normalize_style({"staticPattern": "mood_star"})["staticPattern"], "mood_star")
        self.assertEqual(render.normalize_style({"staticPattern": "bad"})["staticPattern"], "logo_gemini")
        self.assertEqual(render.normalize_style({"staticPattern": 9})["staticPattern"], "logo_gemini")
        self.assertEqual(render.normalize_style({"randomPool": "static10"})["randomPool"], "static10")
        self.assertEqual(render.normalize_style({"randomPool": "bad"})["randomPool"], "all30")
        self.assertEqual(render.normalize_style({"motionStyle": "glitch"})["motionStyle"], "glitch")
        self.assertEqual(render.normalize_style({"motionStyle": "bad"})["motionStyle"], "normal")
        self.assertEqual(render.normalize_style({"direction": "pingpong"})["direction"], "pingpong")
        self.assertEqual(render.normalize_style({"direction": "bad"})["direction"], "forward")

    def test_hex_color_validation(self):
        style = render.normalize_style({"primaryHex": "#abcdef", "secondaryHex": "#123456"})
        self.assertEqual(style["primaryHex"], "#abcdef")
        self.assertEqual(style["secondaryHex"], "#123456")
        for bad in ("#GGGGGG", "#12345", "1234567", "#1234567", "", 123, None):
            with self.subTest(bad=bad):
                style = render.normalize_style({"primaryHex": bad, "secondaryHex": bad})
                self.assertEqual(style["primaryHex"], "#0078FF")
                self.assertEqual(style["secondaryHex"], "#5AD2FF")

    def test_numeric_clamps(self):
        style = render.normalize_style({
            "randomSwitchSec": -5,
            "brightness": 150,
            "periodSec": 0.1,
            "speedScale": 40,
            "presetMode": 999,
            "speed": 9,
        })
        self.assertEqual(style["randomSwitchSec"], 0)
        self.assertEqual(style["brightness"], 100)
        self.assertEqual(style["periodSec"], 0.5)
        self.assertEqual(style["speedScale"], 3.5)
        self.assertEqual(style["presetMode"], 255)
        self.assertEqual(style["speed"], 5)

        style = render.normalize_style({
            "randomSwitchSec": 100,
            "brightness": -5,
            "periodSec": 99,
            "speedScale": 0.01,
            "presetMode": -3,
            "speed": 0,
        })
        self.assertEqual(style["randomSwitchSec"], 60)
        self.assertEqual(style["brightness"], 0)
        self.assertEqual(style["periodSec"], 12.0)
        self.assertEqual(style["speedScale"], 0.15)
        self.assertEqual(style["presetMode"], 0)
        self.assertEqual(style["speed"], 1)

    def test_invalid_numeric_types_keep_starting_defaults(self):
        style = render.normalize_style({
            "colorMode": "signature",
            "randomSwitchSec": "12",
            "brightness": "90",
            "periodSec": "2",
            "speedScale": None,
            "presetMode": True,
            "speed": 2.5,
            "rotation": 45.5,
        })
        self.assertEqual(style["randomSwitchSec"], 12)
        self.assertEqual(style["brightness"], 95)
        self.assertEqual(style["periodSec"], 2.0)
        self.assertEqual(style["speedScale"], 1.0)
        self.assertEqual(style["presetMode"], 1)
        self.assertEqual(style["speed"], 2)
        self.assertEqual(style["rotation"], 0)
        # The starting default comes from the state.
        idle = render.normalize_style({"brightness": "90"}, state="idle")
        self.assertEqual(idle["brightness"], 90)  # idle's own default, not running's 95

    def test_integral_decimal_literals_are_accepted_for_int_fields(self):
        # Swift JSONDecoder accepts integral decimal literals (e.g. 42.0) as Int.
        style = render.normalize_style({
            "colorMode": "signature",
            "brightness": 42.0,
            "periodSec": 3,
            "speedScale": 2,
            "rotation": 90.0,
            "randomSwitchSec": 7.0,
            "presetMode": 6.0,
            "speed": 4.0,
        })
        self.assertEqual(style["brightness"], 42)
        self.assertEqual(style["periodSec"], 3.0)
        self.assertEqual(style["speedScale"], 2.0)
        self.assertEqual(style["rotation"], 90)
        self.assertEqual(style["randomSwitchSec"], 7)
        self.assertEqual(style["presetMode"], 6)
        self.assertEqual(style["speed"], 4)

    def test_rotation_rounding(self):
        cases = {
            0: 0, 44: 0, 45: 90, 90: 90, 134: 90, 135: 180, 180: 180,
            224: 180, 225: 270, 270: 270, 314: 270, 315: 0, 360: 0,
            450: 90, -45: 0, -46: 270, -90: 270, -180: 180, -360: 0, 719: 0,
        }
        for raw_angle, expected in cases.items():
            with self.subTest(raw_angle=raw_angle):
                self.assertEqual(render.normalize_style({"rotation": raw_angle})["rotation"], expected)

    def test_custom_frames_cleaning(self):
        valid_colors = ["#ff0000", "#00FF00", "#0000ff", "#AbCdEf"]
        bad_colors = ["#GGGGGG", "red", "", "#12345", "#", "0000000", "#1234567", "#12345G"]
        long_frame = valid_colors + bad_colors + ["#FFFFFF"] * 40
        raw_frames = [long_frame, ["#010203"], ["#040506"], ["#070809"], ["#0A0B0C"]]
        style = render.normalize_style({"kind": "custom", "customFrames": raw_frames})
        frames = style["customFrames"]
        self.assertEqual(len(frames), 4)
        self.assertEqual([len(frame) for frame in frames], [36, 1, 1, 1])
        self.assertEqual(frames[0][:4], valid_colors)
        self.assertEqual(frames[0][4:12], ["#000000"] * len(bad_colors))
        self.assertEqual(frames[0][12], "#FFFFFF")
        self.assertEqual(frames[1], ["#010203"])
        self.assertEqual(frames[2], ["#040506"])
        self.assertEqual(frames[3], ["#070809"])

        # Empty inner frames are legal and stay empty.
        style = render.normalize_style({"kind": "custom", "customFrames": [["#FF0000"], []]})
        self.assertEqual(style["customFrames"], [["#FF0000"], []])

    def test_custom_frames_invalid_structure_reverts_to_default(self):
        default_frames = [["#000000"]]
        invalid_values = [
            None,
            "x",
            [],
            {},
            [["#FF0000"], "bad"],
            [["#FF0000", 5]],
            [[["#FF0000"]]],
            [["#FF0000"], ["#00FF00"], ["#0000FF"], ["#111111"], [1]],
        ]
        for bad in invalid_values:
            with self.subTest(bad=repr(bad)):
                style = render.normalize_style({
                    "colorMode": "signature", "kind": "custom", "customFrames": bad,
                })
                self.assertEqual(style["customFrames"], default_frames)

    def test_normalize_style_does_not_mutate_input(self):
        raw = {
            "colorMode": "bogus",
            "effect": "star_breath",
            "kind": "custom",
            "rotation": -450,
            "brightness": 500,
            "customFrames": [["#FF0000", "bad"], ["#00FF00"]],
            "extra": [1, 2],
        }
        snapshot = copy.deepcopy(raw)
        style = render.normalize_style(raw, state="error")
        self.assertEqual(raw, snapshot)
        self.assertIsNot(style, raw)
        self.assertIsNot(style["customFrames"], raw["customFrames"])
        self.assertIsNot(style["customFrames"][0], raw["customFrames"][0])
        self.assertEqual(style["customFrames"], [["#FF0000", "#000000"], ["#00FF00"]])
        self.assertEqual(style["brightness"], 100)
        self.assertEqual(style["rotation"], 270)
        self.assertEqual(style["effect"], "ai_gemini_star")
        self.assertEqual(style["colorMode"], "custom")

    def test_normalize_style_is_idempotent(self):
        raw = {
            "kind": "static", "staticPattern": "mood_fire", "colorMode": "neon",
            "brightness": 70, "periodSec": 3.5, "speedScale": 0.5, "rotation": 135,
            "motionStyle": "glitch", "direction": "pingpong",
            "customFrames": [["#112233", "bogus"]], "randomSwitchSec": 20,
            "randomPool": "dynamic20", "presetMode": 7, "speed": 4,
            "primaryHex": "#010203", "secondaryHex": "#A0B0C0",
        }
        once = render.normalize_style(raw, state="confirm")
        twice = render.normalize_style(once, state="confirm")
        self.assertEqual(once, twice)

    def test_state_parameter_selects_starting_defaults(self):
        style = render.normalize_style({"brightness": 42}, state="idle")
        expected = render.default_style("idle")
        expected["brightness"] = 42
        expected["colorMode"] = "custom"
        self.assertEqual(style, expected)

        style = render.normalize_style({"brightness": 42}, state="off")
        expected = render.default_style("off")
        expected["brightness"] = 42
        expected["colorMode"] = "custom"
        self.assertEqual(style, expected)

        for bad_state in ("does_not_exist", None, ""):
            with self.subTest(bad_state=bad_state):
                style = render.normalize_style({"brightness": 42}, state=bad_state)
                expected = render.default_style("running")
                expected["brightness"] = 42
                expected["colorMode"] = "custom"
                self.assertEqual(style, expected)

    def test_color_mode_json_roundtrip(self):
        for mode in ("signature", "rainbow", "neon", "custom"):
            with self.subTest(mode=mode):
                original = make_style(colorMode=mode)
                encoded = json.dumps(original)
                decoded = render.normalize_style(json.loads(encoded))
                self.assertEqual(decoded, original)

    def test_legacy_star_breath_effect_alias(self):
        config = render.normalize_led_config({
            "states": {"error": {"kind": "effect", "effect": "star_breath"}},
        })
        old_style = config["states"]["error"]
        self.assertEqual(old_style["effect"], "ai_gemini_star")
        self.assertEqual(old_style["staticPattern"], "logo_gemini")
        self.assertEqual(old_style["randomPool"], "all30")
        self.assertEqual(old_style["randomSwitchSec"], 12)
        self.assertEqual(old_style["motionStyle"], "normal")
        self.assertEqual(old_style["direction"], "forward")
        self.assertEqual(old_style["rotation"], 0)
        self.assertEqual(old_style["speedScale"], 1.0)
        self.assertEqual(old_style["colorMode"], "custom")
        self.assertEqual(old_style["kind"], "effect")
        # The error state's other defaults survive the decode.
        self.assertEqual(old_style["primaryHex"], "#FF1E1E")
        self.assertEqual(old_style["secondaryHex"], "#FF6B6B")
        self.assertEqual(old_style["brightness"], 100)
        self.assertEqual(old_style["periodSec"], 2.0)
        self.assertEqual(old_style["presetMode"], 1)
        self.assertEqual(old_style["speed"], 2)
        self.assertEqual(old_style["customFrames"], [["#000000"]])

    def test_limits_decode(self):
        limits = render.normalize_style({
            "speedScale": 40,
            "periodSec": 0.1,
            "rotation": -90,
            "motionStyle": "unknown",
            "direction": "other",
        })
        self.assertEqual(limits["speedScale"], 3.5)
        self.assertEqual(limits["periodSec"], 0.5)
        self.assertEqual(render.effective_period(limits), 0.30)
        self.assertEqual(limits["rotation"], 270)
        self.assertEqual(limits["motionStyle"], "normal")
        self.assertEqual(limits["direction"], "forward")
        self.assertEqual(limits["colorMode"], "custom")

    def test_random_style_flags_and_color_mode(self):
        random_style = make_style(kind="random")
        old_style = render.normalize_style({"kind": "effect", "effect": "star_breath"}, state="error")
        self.assertEqual(old_style["colorMode"], "custom")
        self.assertEqual(random_style["colorMode"], "signature")
        self.assertTrue(render.needs_live_daemon(random_style))
        self.assertTrue(render.is_animated(random_style))

    def test_style_flags(self):
        custom_two = make_style(kind="custom", customFrames=[["#FF0000"], ["#00FF00"]])
        self.assertTrue(render.needs_live_daemon(custom_two))
        self.assertTrue(render.is_animated(custom_two))

        still = make_style(kind="custom")
        self.assertTrue(render.needs_live_daemon(still))
        self.assertFalse(render.is_animated(still))

        self.assertFalse(render.needs_live_daemon(render.default_style("off")))
        self.assertFalse(render.needs_live_daemon(render.default_style("success")))
        self.assertFalse(render.needs_live_daemon(render.default_style("idle")))

        static = make_style(kind="static", staticPattern="logo_gemini")
        self.assertFalse(render.is_animated(static))
        static["motionStyle"] = "breathe"
        self.assertTrue(render.is_animated(static))
        static["motionStyle"] = "normal"
        static["colorMode"] = "rainbow"
        self.assertTrue(render.is_animated(static))
        static["colorMode"] = "custom"
        self.assertFalse(render.is_animated(static))


class TestConfigDecoding(unittest.TestCase):
    def test_default_led_config_shape(self):
        config = render.default_led_config()
        self.assertEqual(config["successIdleSec"], 180)
        self.assertEqual(config["alertIdleSec"], 600)
        self.assertEqual(config["runningMaxSec"], 1800)
        self.assertEqual(config["fps"], 8)
        self.assertEqual(
            list(config["states"].keys()),
            ["thinking", "running", "confirm", "error", "success", "idle"],
        )
        self.assertNotIn("off", config["states"])
        self.assertEqual(len(config["states"]), 6)
        for state, style in config["states"].items():
            self.assertEqual(style, render.default_style(state), state)
        self.assertEqual(
            set(config.keys()),
            {"successIdleSec", "alertIdleSec", "runningMaxSec", "fps", "states"},
        )

    def test_default_led_config_returns_fresh_objects(self):
        first = render.default_led_config()
        first["states"]["idle"]["brightness"] = 1
        first["states"]["idle"]["customFrames"][0][0] = "#FFFFFF"
        second = render.default_led_config()
        self.assertEqual(second["states"]["idle"]["brightness"], 90)
        self.assertEqual(second["states"]["idle"]["customFrames"], [["#000000"]])

    def test_bounds_from_swift_selftest(self):
        bounded = render.normalize_led_config({
            "successIdleSec": 9223372036854775807,
            "alertIdleSec": -1,
            "runningMaxSec": 1e30,
            "fps": "8",
        })
        self.assertEqual(bounded["successIdleSec"], 86400)
        self.assertEqual(bounded["alertIdleSec"], 1)
        self.assertEqual(bounded["runningMaxSec"], 86400)
        self.assertEqual(bounded["fps"], 8)
        self.assertIsNone(bounded["states"])

    def test_extra_clamps_and_fallbacks(self):
        config = render.normalize_led_config({
            "successIdleSec": -5, "alertIdleSec": 0, "runningMaxSec": 100000, "fps": 21,
        })
        self.assertEqual(config["successIdleSec"], 0)
        self.assertEqual(config["alertIdleSec"], 1)
        self.assertEqual(config["runningMaxSec"], 86400)
        self.assertEqual(config["fps"], 20)

        # Integral Doubles are accepted via the Double fallback; non-integral
        # values, booleans and strings fall back to the defaults.
        config = render.normalize_led_config({
            "successIdleSec": 8.0, "alertIdleSec": 11.5,
            "runningMaxSec": True, "fps": 8.0,
        })
        self.assertEqual(config["successIdleSec"], 8)
        self.assertEqual(config["alertIdleSec"], 600)
        self.assertEqual(config["runningMaxSec"], 1800)
        self.assertEqual(config["fps"], 8)

        # One past Int64.max: Int decode fails, integral-Double path clamps.
        config = render.normalize_led_config({
            "successIdleSec": 9223372036854775808, "alertIdleSec": 1e300,
            "runningMaxSec": -1e300, "fps": 0,
        })
        self.assertEqual(config["successIdleSec"], 86400)
        self.assertEqual(config["alertIdleSec"], 86400)
        self.assertEqual(config["runningMaxSec"], 1)
        self.assertEqual(config["fps"], 1)

        config = render.normalize_led_config({
            "successIdleSec": None, "alertIdleSec": "600", "runningMaxSec": False,
            "fps": float("nan"),
        })
        self.assertEqual(config["successIdleSec"], 180)
        self.assertEqual(config["alertIdleSec"], 600)
        self.assertEqual(config["runningMaxSec"], 1800)
        self.assertEqual(config["fps"], 8)

        # {} decodes successfully in Swift with states == nil.
        config = render.normalize_led_config({})
        self.assertEqual(config["successIdleSec"], 180)
        self.assertEqual(config["alertIdleSec"], 600)
        self.assertEqual(config["runningMaxSec"], 1800)
        self.assertEqual(config["fps"], 8)
        self.assertIsNone(config["states"])

    def test_legacy_config_without_states(self):
        config = render.normalize_led_config({
            "successIdleSec": 7, "alertIdleSec": 11, "runningMaxSec": 17, "fps": 9,
        })
        self.assertEqual(config["successIdleSec"], 7)
        self.assertEqual(config["alertIdleSec"], 11)
        self.assertEqual(config["runningMaxSec"], 17)
        self.assertEqual(config["fps"], 9)
        self.assertIsNone(config["states"])
        self.assertEqual(render.style_for_state(config, "success"), render.default_style("success"))
        self.assertEqual(render.style_for_state(config, "idle"), render.default_style("idle"))

    def test_partial_idle_state(self):
        config = render.normalize_led_config({"states": {"idle": {"brightness": 42}}})
        expected = render.default_style("idle")
        expected["brightness"] = 42
        expected["colorMode"] = "custom"
        self.assertEqual(config["states"], {"idle": expected})
        self.assertEqual(render.style_for_state(config, "idle"), expected)

    def test_off_state_and_invalid_entries(self):
        config = render.normalize_led_config({
            "states": {
                "off": {"brightness": 11},
                "success": {"brightness": 77},
                "bogus": {"brightness": 5},
                "error": "not-an-object",
                "idle": None,
                "thinking": {},
            },
        })
        self.assertEqual(set(config["states"].keys()), {"success", "thinking"})
        self.assertEqual(config["states"]["success"]["brightness"], 77)
        self.assertEqual(config["states"]["thinking"]["colorMode"], "custom")
        self.assertEqual(config["states"]["thinking"]["effect"], "thinking_wave")
        # off is never stored; style lookup for off/removed states uses defaults.
        self.assertEqual(render.style_for_state(config, "off"), render.default_style("off"))
        self.assertEqual(render.style_for_state(config, "error"), render.default_style("error"))
        self.assertEqual(render.style_for_state(config, "idle"), render.default_style("idle"))
        self.assertEqual(render.style_for_state(config, "bogus"), render.default_style("running"))

    def test_empty_or_invalid_states_container(self):
        self.assertEqual(render.normalize_led_config({"states": {}})["states"], {})
        for bad_states in (None, "x", [], 5, True):
            with self.subTest(bad_states=bad_states):
                config = render.normalize_led_config({"states": bad_states})
                self.assertIsNone(config["states"])

    def test_normalize_led_config_does_not_mutate_input(self):
        raw = {
            "fps": 9,
            "unknownKey": 1,
            "states": {
                "idle": {"brightness": 42, "customFrames": [["bad"]]},
                "off": {"brightness": 1},
            },
        }
        snapshot = copy.deepcopy(raw)
        config = render.normalize_led_config(raw)
        self.assertEqual(raw, snapshot)
        self.assertNotIn("unknownKey", config)
        self.assertEqual(config["fps"], 9)
        self.assertEqual(config["states"]["idle"]["brightness"], 42)
        self.assertEqual(config["states"]["idle"]["customFrames"], [["#000000"]])

    def test_style_for_state_returns_fresh_copy(self):
        config = render.default_led_config()
        first = render.style_for_state(config, "idle")
        first["brightness"] = 1
        first["customFrames"][0][0] = "#FFFFFF"
        self.assertEqual(config["states"]["idle"]["brightness"], 90)
        self.assertEqual(config["states"]["idle"]["customFrames"], [["#000000"]])
        self.assertEqual(render.style_for_state(config, "idle"), render.default_style("idle"))

    def test_load_led_config_missing_corrupt_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            default_config = render.default_led_config()

            missing = root / "missing.json"
            self.assertEqual(render.load_led_config(missing), default_config)
            self.assertEqual(render.load_led_config(str(missing)), default_config)

            corrupt = root / "corrupt.json"
            corrupt.write_text("{not json", encoding="utf-8")
            self.assertEqual(render.load_led_config(corrupt), default_config)

            empty = root / "empty.json"
            empty.write_text("", encoding="utf-8")
            self.assertEqual(render.load_led_config(empty), default_config)

            array_root = root / "array.json"
            array_root.write_text("[]", encoding="utf-8")
            self.assertEqual(render.load_led_config(array_root), default_config)

            null_root = root / "null.json"
            null_root.write_text("null", encoding="utf-8")
            self.assertEqual(render.load_led_config(null_root), default_config)

            nan_file = root / "nan.json"
            nan_file.write_text('{"fps": NaN}', encoding="utf-8")
            self.assertEqual(render.load_led_config(nan_file), default_config)

            valid = root / "valid.json"
            valid.write_text(json.dumps({
                "successIdleSec": 7,
                "fps": 9,
                "states": {"idle": {"brightness": 42}},
            }), encoding="utf-8")
            loaded = render.load_led_config(valid)
            self.assertEqual(loaded["successIdleSec"], 7)
            self.assertEqual(loaded["alertIdleSec"], 600)
            self.assertEqual(loaded["runningMaxSec"], 1800)
            self.assertEqual(loaded["fps"], 9)
            self.assertEqual(set(loaded["states"].keys()), {"idle"})
            self.assertEqual(loaded["states"]["idle"]["brightness"], 42)
            self.assertEqual(loaded["states"]["idle"]["colorMode"], "custom")

            legacy = root / "legacy.json"
            legacy.write_text('{"successIdleSec": 7, "alertIdleSec": 11, "runningMaxSec": 17, "fps": 9}', encoding="utf-8")
            loaded = render.load_led_config(legacy)
            self.assertIsNone(loaded["states"])
            self.assertEqual(loaded["fps"], 9)

            bom = root / "bom.json"
            bom.write_bytes(b"\xef\xbb\xbf" + b'{"fps": 5}')
            self.assertEqual(render.load_led_config(bom)["fps"], 5)

    def test_load_led_config_returns_independent_objects(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text('{"fps": 5}', encoding="utf-8")
            first = render.load_led_config(path)
            first["fps"] = 20
            second = render.load_led_config(path)
            self.assertEqual(second["fps"], 5)


class TestPacketBuilders(unittest.TestCase):
    def test_target_constants(self):
        self.assertEqual(protocol.TARGET_VID, 0x373B)
        self.assertEqual(protocol.WIRED_PID, 0x119B)
        self.assertEqual(protocol.WIRELESS_24G_PID, 0x11FF)
        self.assertEqual(protocol.TARGET_USAGE_PAGE, 0xFF60)
        self.assertEqual(protocol.TARGET_USAGE, 0x0061)

    def test_default_config_56_exact_bytes(self):
        expected = [
            0x00, 0x00,
            0x03, 0x5A, 0x03, 0x00, 0x00, 0x2F, 0x54, 0xEB, 0x00, 0x00,
            0x01, 0x22, 0x01, 0x01, 0x00, 0xFF, 0x00, 0x00, 0x00,
            0x01, 0x5A, 0x03, 0x01, 0x00, 0xFF, 0x00, 0x00, 0x00,
            0x06, 0x5A, 0x02, 0x00, 0x01, 0x00, 0x78, 0xFF,
            0x01, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
            0xFF, 0xFF, 0x00, 0x08, 0x07, 0x00, 0x00, 0x00, 0x00, 0x00,
        ]
        self.assertEqual(len(expected), 56)
        self.assertEqual(protocol.DEFAULT_CONFIG_56, bytes(expected))
        self.assertIsInstance(protocol.DEFAULT_CONFIG_56, bytes)
        self.assertEqual(protocol.DEFAULT_CONFIG_64, bytes(expected) + bytes(8))

    def test_swift_selftest_packet_assertions(self):
        # This mirrors the exact call order of runSelfTest(), including the
        # shared sequence counter starting at 0x10.
        seq = _Sequence(0x10)

        buf64 = bytearray(protocol.DEFAULT_CONFIG_56 + bytes(8))
        buf64[30:38] = bytes([0x0A, 0x5A, 0x02, 0x00, 0x01, 0x00, 0xE6, 0x5A])
        buf64 = bytes(buf64)

        wired_write = protocol.make_write_config_packets(buf64, 56, 64, seq)
        self.assertEqual(len(wired_write), 2)
        self.assertTrue(all(len(packet) == 64 for packet in wired_write))
        self.assertEqual(
            (wired_write[0][1], wired_write[0][2], wired_write[0][4]),
            (0x15, 0, 56),
        )
        self.assertEqual(wired_write[0][38:46], list(buf64[30:38]))
        self.assertEqual(
            (wired_write[1][1], wired_write[1][2], wired_write[1][4]),
            (0x15, 0x38, 8),
        )
        self.assertEqual([packet[5] for packet in wired_write], [0x10, 0x11])
        self.assertEqual(wired_write[0][8:64], list(buf64[0:56]))
        self.assertEqual(wired_write[1][8:16], list(buf64[56:64]))
        self.assertEqual(wired_write[1][16:], [0] * 48)

        wifi_write = protocol.make_write_config_packets(buf64, 24, 32, seq)
        self.assertEqual(len(wifi_write), 3)
        self.assertTrue(all(len(packet) == 32 for packet in wifi_write))
        self.assertEqual(
            [(packet[2], packet[4]) for packet in wifi_write],
            [(0, 24), (24, 24), (48, 16)],
        )
        self.assertEqual(wifi_write[1][14:22], list(buf64[30:38]))
        self.assertEqual([packet[5] for packet in wifi_write], [0x12, 0x13, 0x14])
        self.assertEqual(wifi_write[0][8:32], list(buf64[0:24]))
        self.assertEqual(wifi_write[1][8:32], list(buf64[24:48]))
        self.assertEqual(wifi_write[2][8:24], list(buf64[48:64]))
        self.assertEqual(wifi_write[2][24:], [0] * 8)
        for packet in wired_write + wifi_write:
            self.assertEqual((packet[0], packet[1], packet[3], packet[6], packet[7]),
                             (0xAA, 0x15, 0, 0, 0))

        frame = render.FrameRenderer(render.default_style("running")).frame(0)
        wired_live = protocol.make_live_frame_packets(frame, 56, 64, seq)
        self.assertEqual(len(wired_live), 2)
        self.assertTrue(all(len(packet) == 64 for packet in wired_live))
        self.assertEqual((wired_live[0][1], wired_live[0][4]), (0x3C, 56))
        self.assertEqual((wired_live[1][2], wired_live[1][4]), (56, 16))
        self.assertEqual([packet[5] for packet in wired_live], [0x15, 0x16])

        wifi_live = protocol.make_live_frame_packets(frame, 24, 32, seq)
        self.assertEqual(len(wifi_live), 3)
        self.assertTrue(all(len(packet) == 32 for packet in wifi_live))
        self.assertEqual(
            [(packet[2], packet[4]) for packet in wifi_live],
            [(0, 24), (24, 24), (48, 24)],
        )
        self.assertEqual([packet[5] for packet in wifi_live], [0x17, 0x18, 0x19])
        payload = expected_live_payload(frame)
        self.assertEqual(len(payload), 72)
        self.assertEqual(packets_payload(wired_live), payload)
        self.assertEqual(packets_payload(wifi_live), payload)
        for packet in wired_live + wifi_live:
            self.assertEqual((packet[0], packet[1], packet[3], packet[6], packet[7]),
                             (0xAA, 0x3C, 0, 0, 0))

        wired_read = protocol.make_read_config_packets(56, 64, seq)
        wifi_read = protocol.make_read_config_packets(24, 32, seq)
        self.assertEqual(len(wired_read), 1)
        self.assertEqual(wired_read[0][:2], (0, 56))
        self.assertEqual(len(wired_read[0][2]), 64)
        self.assertEqual(wired_read[0][2][5], 0x1A)
        self.assertEqual(wired_read[0][2][:6], [0xAA, 0x14, 0, 0, 56, 0x1A])
        self.assertEqual(wired_read[0][2][6:], [0] * 58)
        self.assertEqual([request[1] for request in wifi_read], [24, 24, 16])
        self.assertEqual([request[0] for request in wifi_read], [0, 24, 48])
        self.assertTrue(all(len(request[2]) == 32 for request in wifi_read))
        self.assertEqual([request[2][5] for request in wifi_read], [0x1B, 0x1C, 0x1D])
        for offset, length, packet in wifi_read:
            self.assertEqual(
                packet[:6],
                [0xAA, 0x14, offset & 0xFF, (offset >> 8) & 0xFF, length, packet[5]],
            )
            self.assertEqual(packet[6:], [0] * 26)
        # 2 + 3 + 2 + 3 + 1 + 3 sequence numbers consumed.
        self.assertEqual(seq.value, 0x1E)

    def test_read_request_specs(self):
        three = [(0, 24), (24, 24), (48, 16)]
        self.assertEqual(protocol.read_request_specs(24), three)
        self.assertEqual(protocol.read_request_specs(23), three)
        self.assertEqual(protocol.read_request_specs(0), three)
        self.assertEqual(protocol.read_request_specs(-1), three)
        self.assertEqual(protocol.read_request_specs(25), [(0, 56)])
        self.assertEqual(protocol.read_request_specs(56), [(0, 56)])
        first = protocol.read_request_specs(56)
        first.append((1, 2))
        self.assertEqual(protocol.read_request_specs(56), [(0, 56)])

    def test_live_frame_rgb565_and_short_pixel_padding(self):
        seq = _Sequence(0x00)
        packets = protocol.make_live_frame_packets(
            [(255, 0, 0), (0, 255, 0), (0, 0, 255)], 56, 64, seq,
        )
        self.assertEqual(len(packets), 2)
        payload = packets_payload(packets)
        self.assertEqual(len(payload), 72)
        # RGB565 little-endian: red 0xF800, green 0x07E0, blue 0x001F.
        self.assertEqual(payload[:6], bytes([0x00, 0xF8, 0xE0, 0x07, 0x1F, 0x00]))
        self.assertEqual(payload[6:], bytes(66))
        self.assertEqual(seq.value, 2)

        white = protocol.make_live_frame_packets([(255, 255, 255)] * 36, 0, 64, _Sequence())
        self.assertEqual(len(white), 9)
        self.assertEqual([packet[4] for packet in white], [8] * 9)
        self.assertEqual([packet[2] for packet in white], list(range(0, 72, 8)))
        white_payload = packets_payload(white)
        self.assertEqual(white_payload, b"\xFF" * 72)

    def test_step_has_minimum_eight(self):
        buf = bytes(range(64))
        packets = protocol.make_write_config_packets(buf, 4, 64, _Sequence())
        self.assertEqual(len(packets), 8)
        self.assertEqual([packet[2] for packet in packets], [0, 8, 16, 24, 32, 40, 48, 56])
        self.assertEqual([packet[4] for packet in packets], [8] * 8)
        rebuilt = b"".join(bytes(packet[8:16]) for packet in packets)
        self.assertEqual(rebuilt, buf)

    def test_generator_pixels_accepted(self):
        pixels = ((255, 255, 255) for _ in range(36))
        packets = protocol.make_live_frame_packets(pixels, 56, 64, _Sequence())
        self.assertEqual(len(packets), 2)
        payload = packets_payload(packets)
        self.assertEqual(payload, b"\xFF" * 72)


class TestFrameRenderer(unittest.TestCase):
    def test_every_effect_renders_visible_pixels(self):
        expected_effect_period = render.default_style("running")["periodSec"]
        for effect in render.EFFECT_IDS:
            with self.subTest(effect=effect):
                style = make_style(effect=effect)
                pixels = render.FrameRenderer(style).frame(expected_effect_period / 4)
                self.assertEqual(len(pixels), 36)
                for pixel in pixels:
                    self.assertIsInstance(pixel, tuple)
                    self.assertEqual(len(pixel), 3)
                    self.assertTrue(all(isinstance(c, int) and 0 <= c <= 255 for c in pixel))
                self.assertTrue(any(pixel != BLACK for pixel in pixels), effect)

    def test_every_static_pattern_renders_expected_tones(self):
        for pattern in render.STATIC_IDS:
            with self.subTest(pattern=pattern):
                rows = render.STATIC_ROWS[pattern]
                style = make_style(
                    kind="static", staticPattern=pattern, colorMode="custom",
                    primaryHex="#FF0000", secondaryHex="#0000FF", brightness=50,
                )
                self.assertTrue(render.needs_live_daemon(style))
                self.assertFalse(render.is_animated(style))
                pixels = render.FrameRenderer(style).frame(3)
                tones = {"#": (128, 0, 0), "+": (0, 0, 128), "W": (64, 0, 64), ".": BLACK}
                self.assertEqual(len(pixels), 36)
                self.assertTrue(any(pixel != BLACK for pixel in pixels))
                self.assertTrue(
                    all(tones[char] == pixel for char, pixel in zip("".join(rows), pixels)),
                    pattern,
                )

    def test_all_candidates_signature_rainbow_neon(self):
        for candidate in render.candidate_pool("all30"):
            with self.subTest(candidate=candidate):
                style = render.apply_candidate(make_style(), candidate)
                style["brightness"] = 100
                time = style["periodSec"] / 4
                signature = render.FrameRenderer(style).frame(time)
                self.assertGreaterEqual(distinct_colors(signature), 3, candidate)
                for mode in ("rainbow", "neon"):
                    style["colorMode"] = mode
                    renderer = render.FrameRenderer(style)
                    colors = renderer.frame(time)
                    self.assertTrue(render.is_animated(style), candidate + mode)
                    self.assertGreaterEqual(distinct_colors(colors), 3, candidate + mode)
                    self.assertNotEqual(colors, renderer.frame(0), candidate + mode)
                    self.assertEqual(
                        renderer.frame(0), renderer.frame(style["periodSec"]), candidate + mode,
                    )
                    if style["kind"] == "static":
                        self.assertTrue(
                            all((a == BLACK) == (b == BLACK) for a, b in zip(signature, colors)),
                            candidate + mode,
                        )

    def test_audio_eq_spectrum(self):
        eq = render.FrameRenderer(make_style(effect="audio_eq", brightness=100))
        saw_pink_peak = False
        for tick in range(36):
            pixels = eq.frame(1.8 * tick / 36)
            last_row = pixels[30:36]
            self.assertTrue(all(g > b > r for r, g, b in last_row), tick)
            self.assertIn((0x22, 0xC5, 0x5E), last_row, tick)
            for r, g, b in pixels[:6]:
                if r > 20:
                    self.assertTrue(r > b > g, tick)
                    saw_pink_peak = True
            for r, g, b in pixels[6:12]:
                if (r, g, b) != BLACK:
                    self.assertTrue(r >= g and r >= b, tick)
        self.assertTrue(saw_pink_peak)

    def test_motion_styles(self):
        drawing = make_style(
            kind="custom", brightness=100, periodSec=2,
            customFrames=[["#FF4000", "#20CCFF", "#80FF10"]],
        )
        dynamic = make_style(effect="thinking_wave", periodSec=2)

        red_row = [(255, 0, 0)] * 6
        cascade = render._apply_motion("sweep_v", red_row + [BLACK] * 30, 0.08)
        self.assertTrue(cascade[0][0] >= 220 and cascade[0][1] >= 40)
        self.assertEqual(cascade[6], BLACK)
        self.assertTrue(render._apply_motion("sweep_v", red_row, 0.5)[0][0] >= 96)

        for motion in render.MOTION_IDS:
            for kind, base in (
                ("custom", drawing),
                ("effect", dynamic),
                ("static", make_style(kind="static", periodSec=2)),
            ):
                with self.subTest(motion=motion, kind=kind):
                    style = dict(base)
                    style["motionStyle"] = motion
                    forward = render.FrameRenderer(style)
                    samples = [forward.frame(tick / 8) for tick in range(16)]
                    self.assertTrue(
                        all(len(sample) == 36 and any(p != BLACK for p in sample) for sample in samples),
                        (motion, kind),
                    )
                    if motion != "normal":
                        self.assertTrue(render.is_animated(style), (motion, kind))
                        self.assertTrue(any(sample != samples[0] for sample in samples), (motion, kind))
                    style["direction"] = "reverse"
                    self.assertEqual(
                        render.FrameRenderer(style).frame(0.25), forward.frame(1.75),
                        (motion, kind),
                    )
                    style["direction"] = "pingpong"
                    pingpong = render.FrameRenderer(style)
                    for time in (0.25, 1.75):
                        self.assertEqual(pingpong.frame(time), forward.frame(0.5), (motion, kind, time))

    def test_rotation(self):
        drawing = make_style(
            kind="custom", brightness=100, periodSec=2,
            customFrames=[["#FF4000", "#20CCFF", "#80FF10"]],
        )
        for angle, destination in ((90, 5), (180, 35), (270, 30)):
            with self.subTest(angle=angle):
                rotated = dict(drawing)
                rotated["rotation"] = angle
                self.assertEqual(render.FrameRenderer(rotated).frame(0)[destination], (255, 64, 0))

    def test_speed_scale(self):
        dynamic = make_style(effect="thinking_wave", periodSec=2)
        scaled = dict(dynamic)
        scaled["speedScale"] = 0.15
        slow_period = render.effective_period(scaled)
        slow_frame = render.FrameRenderer(scaled).frame(0.25)
        scaled["speedScale"] = 3.5
        fast_period = render.effective_period(scaled)
        self.assertGreater(slow_period, 5 * fast_period)
        self.assertNotEqual(slow_frame, render.FrameRenderer(scaled).frame(0.25))
        self.assertEqual(slow_period, 2.0 / 0.15)
        self.assertEqual(fast_period, 2.0 / 3.5)

    def test_custom_frames_interpolation(self):
        custom = make_style(
            kind="custom", brightness=100, periodSec=2,
            customFrames=[["#FF0000"], ["#00FF00"]],
        )
        renderer = render.FrameRenderer(custom)
        red = renderer.frame(0)
        self.assertEqual(len(red), 36)
        self.assertEqual(red[0], (255, 0, 0))
        self.assertTrue(all(pixel == BLACK for pixel in red[1:]))
        self.assertEqual(renderer.frame(0.5)[0], (128, 128, 0))
        self.assertTrue(render.is_animated(custom))
        self.assertEqual(renderer.frame(1)[0], (0, 255, 0))

    def test_brightness_zero_is_black(self):
        style = make_style(effect="thinking_wave", brightness=0)
        self.assertEqual(render.FrameRenderer(style).frame(0.3), [BLACK] * 36)

    def test_frame_is_deterministic(self):
        style = make_style(effect="ai_openai_knot", colorMode="signature", brightness=100)
        renderer = render.FrameRenderer(style)
        self.assertEqual(renderer.frame(0.37), renderer.frame(0.37))
        # Two renderers from equal style mappings agree as well.
        self.assertEqual(renderer.frame(0.37), render.FrameRenderer(dict(style)).frame(0.37))


class TestFramePlayback(unittest.TestCase):
    def test_candidate_pools(self):
        self.assertEqual(render.candidate_pool("all30"), render.EFFECT_IDS + render.STATIC_IDS)
        self.assertEqual(render.candidate_pool("dynamic20"), render.EFFECT_IDS)
        self.assertEqual(render.candidate_pool("static10"), render.STATIC_IDS)
        ai_logos = render.candidate_pool("ai_logos")
        self.assertEqual(len(ai_logos), 20)
        self.assertEqual(
            ai_logos,
            [item for item in render.EFFECT_IDS if item.startswith("ai_")]
            + [item for item in render.STATIC_IDS if item.startswith("logo_")],
        )
        self.assertTrue(all(item.startswith("ai_") or item.startswith("logo_") for item in ai_logos))
        for name, count in (("all30", 60), ("ai_logos", 20), ("dynamic20", 20), ("static10", 40)):
            with self.subTest(name=name):
                pool = render.candidate_pool(name)
                self.assertEqual(len(pool), count)
                self.assertEqual(len(set(pool)), count)
        self.assertEqual(len(render.candidate_pool("does_not_exist")), 60)
        self.assertEqual(make_style()["randomPool"], "all30")
        first = render.candidate_pool("all30")
        first.append("extra")
        self.assertEqual(len(render.candidate_pool("all30")), 60)

    def test_pick_candidate_excludes_current(self):
        state = random.getstate()
        try:
            random.seed(7)
            pool = ["a", "b", "c"]
            for _ in range(50):
                self.assertIn(render.pick_candidate(pool, "b"), ("a", "c"))
                self.assertIn(render.pick_candidate(pool), pool)
            self.assertEqual(render.pick_candidate(["only"], "only"), "only")
            self.assertEqual(render.pick_candidate(["only"], None), "only")
            with self.assertRaises(IndexError):
                render.pick_candidate([], None)
        finally:
            random.setstate(state)

    def test_each_candidate_rotation(self):
        random_style = make_style(kind="random")
        for item in render.candidate_pool("all30"):
            with self.subTest(item=item):
                playback = render.FramePlayback(random_style, initial_id=item)
                self.assertEqual(playback.candidate, item)
                self.assertEqual(playback.style["kind"], "random")
                self.assertEqual(playback.pool, render.candidate_pool("all30"))
                self.assertEqual(playback.switch_interval, 12.0)
                self.assertEqual(playback.next_switch_elapsed, 12.0)
                self.assertEqual(playback.candidate_start, 0.0)
                self.assertFalse(playback.rotate_if_due(11.99))
                pixels = playback.renderer.frame(0.45)
                self.assertEqual(len(pixels), 36)
                self.assertTrue(any(pixel != BLACK for pixel in pixels), item)
                self.assertTrue(playback.rotate_if_due(12))
                self.assertNotEqual(playback.candidate, item)
                self.assertIn(playback.candidate, playback.pool)
                self.assertEqual(playback.candidate_start, 12.0)
                self.assertEqual(playback.next_switch_elapsed, 24.0)
                expected_kind = "effect" if playback.candidate in render.EFFECT_IDS else "static"
                self.assertEqual(playback.active_style["kind"], expected_kind)

    def test_preview_cycle_is_deterministic_fnv_order(self):
        random_style = make_style(kind="random")
        playback = render.FramePlayback(random_style, initial_id="logo_gemini", preview=True)
        pool = list(playback.pool)
        self.assertEqual(len(pool), 60)
        self.assertEqual(len({fnv1a64(item) for item in pool}), 60)

        ordered = sorted(pool, key=fnv1a64)
        start = ordered.index("logo_gemini")
        expected_sequence = ["logo_gemini"] + [
            ordered[(start + step) % len(ordered)] for step in range(1, len(ordered))
        ]
        self.assertEqual(
            render.next_preview_candidate(pool, "logo_gemini"), expected_sequence[1],
        )

        seen = set()
        actual_sequence = []
        for step in range(1, len(pool) + 1):
            self.assertNotIn(playback.candidate, seen, step)
            seen.add(playback.candidate)
            actual_sequence.append(playback.candidate)
            self.assertTrue(
                playback.rotate_if_due(step * random_style["randomSwitchSec"]), step,
            )
        self.assertEqual(playback.candidate, "logo_gemini")
        self.assertEqual(len(seen), 60)
        self.assertEqual(actual_sequence, expected_sequence)

    def test_next_preview_candidate_helpers(self):
        self.assertEqual(fnv1a64("a"), 0xAF63DC4C8601EC8C)
        self.assertEqual(render.candidate_hash("foobar"), 0x85944171F73967E8)
        pool = ["a", "b", "c"]
        cycle = sorted(pool, key=fnv1a64)
        self.assertEqual(
            render.next_preview_candidate(pool, "a"),
            cycle[(cycle.index("a") + 1) % len(cycle)],
        )
        self.assertEqual(render.next_preview_candidate(pool, "not-in-pool"), cycle[0])
        self.assertEqual(render.next_preview_candidate(["only"], "only"), "only")
        self.assertEqual(render.next_preview_candidate(["only"], "missing"), "only")
        with self.assertRaises(IndexError):
            render.next_preview_candidate([], "x")

    def test_fixed_switch_interval(self):
        random_style = make_style(kind="random")
        fixed = make_style(kind="random")
        fixed["randomSwitchSec"] = 0
        fixed_playback = render.FramePlayback(fixed, initial_id="logo_gemini", preview=True)
        self.assertEqual(render.FramePlayback(fixed).next_switch_elapsed, math.inf)
        self.assertEqual(fixed_playback.switch_interval, math.inf)
        self.assertEqual(fixed_playback.next_switch_elapsed, math.inf)
        self.assertFalse(fixed_playback.rotate_if_due(86400))
        self.assertEqual(fixed_playback.candidate, "logo_gemini")
        self.assertEqual(fixed_playback.candidate_start, 0.0)
        self.assertEqual(render.FramePlayback(random_style).next_switch_elapsed, 12)

    def test_switch_interval_and_boundaries(self):
        style = make_style(kind="random", randomSwitchSec=5)
        playback = render.FramePlayback(style, initial_id="logo_gemini", preview=True)
        self.assertEqual(playback.switch_interval, 5.0)
        self.assertEqual(playback.next_switch_elapsed, 5.0)
        self.assertFalse(playback.rotate_if_due(4.999))
        self.assertTrue(playback.rotate_if_due(5.0))
        self.assertEqual(playback.candidate_start, 5.0)
        self.assertEqual(playback.next_switch_elapsed, 10.0)
        self.assertFalse(playback.rotate_if_due(9.99))
        self.assertTrue(playback.rotate_if_due(10.0))
        self.assertEqual(playback.candidate_start, 10.0)
        self.assertEqual(playback.next_switch_elapsed, 15.0)

    def test_non_preview_rotation_excludes_current(self):
        state = random.getstate()
        try:
            random.seed(7)
            style = make_style(kind="random")
            playback = render.FramePlayback(style, initial_id="logo_gemini")
            for _ in range(10):
                previous = playback.candidate
                self.assertTrue(playback.rotate_if_due(playback.next_switch_elapsed))
                self.assertIsNotNone(playback.candidate)
                self.assertNotEqual(playback.candidate, previous)
                self.assertIn(playback.candidate, playback.pool)
        finally:
            random.setstate(state)

    def test_unknown_initial_id_picks_from_pool(self):
        random_style = make_style(kind="random")
        playback = render.FramePlayback(random_style, initial_id="not-a-candidate")
        self.assertIn(playback.candidate, render.candidate_pool("all30"))
        expected_kind = "effect" if playback.candidate in render.EFFECT_IDS else "static"
        self.assertEqual(playback.active_style["kind"], expected_kind)
        self.assertEqual(len(playback.renderer.frame(0.1)), 36)

    def test_non_random_playback_is_fixed(self):
        style = make_style(effect="thinking_wave")
        playback = render.FramePlayback(style, initial_id="logo_gemini", preview=True)
        self.assertEqual(playback.pool, [])
        self.assertIsNone(playback.candidate)
        self.assertEqual(playback.switch_interval, math.inf)
        self.assertEqual(playback.next_switch_elapsed, math.inf)
        self.assertEqual(playback.candidate_start, 0.0)
        self.assertEqual(playback.active_style, style)
        self.assertFalse(playback.rotate_if_due(10 ** 9))
        pixels = playback.renderer.frame(0.25)
        self.assertEqual(len(pixels), 36)
        self.assertTrue(any(pixel != BLACK for pixel in pixels))

    def test_playback_does_not_mutate_input_and_copies_style(self):
        random_style = make_style(kind="random")
        snapshot = copy.deepcopy(random_style)
        playback = render.FramePlayback(random_style, initial_id="logo_gemini")
        self.assertEqual(random_style, snapshot)
        self.assertEqual(playback.style["kind"], "random")
        self.assertIsNot(playback.style, random_style)
        self.assertEqual(playback.active_style["kind"], "static")
        self.assertEqual(playback.active_style["staticPattern"], "logo_gemini")
        self.assertEqual(playback.active_style["effect"], "ai_gemini_star")
        self.assertEqual(
            playback.renderer.frame(0),
            render.FrameRenderer(playback.active_style).frame(0),
        )
        playback.active_style["brightness"] = 1
        self.assertEqual(playback.style["brightness"], 95)
        self.assertEqual(random_style["brightness"], 95)
        self.assertIsNot(playback.active_style, playback.style)

        effect_playback = render.FramePlayback(random_style, initial_id="ai_gemini_star")
        self.assertEqual(effect_playback.active_style["kind"], "effect")
        self.assertEqual(effect_playback.active_style["effect"], "ai_gemini_star")
        self.assertEqual(effect_playback.active_style["staticPattern"], "logo_gemini")

    def test_rotate_if_due_updates_renderer(self):
        random_style = make_style(kind="random")
        playback = render.FramePlayback(random_style, initial_id="logo_gemini", preview=True)
        before_style = copy.deepcopy(playback.active_style)
        before_renderer = playback.renderer
        self.assertTrue(playback.rotate_if_due(12))
        self.assertIsNot(playback.renderer, before_renderer)
        self.assertNotEqual(playback.active_style, before_style)
        self.assertEqual(playback.active_style["staticPattern"] if playback.active_style["kind"] == "static" else playback.active_style["effect"], playback.candidate)
        self.assertEqual(playback.renderer.frame(0.2), render.FrameRenderer(playback.active_style).frame(0.2))
        # The base style stays random; only active_style gets the candidate applied.
        self.assertEqual(playback.style["kind"], "random")


if __name__ == "__main__":
    unittest.main(verbosity=2)
