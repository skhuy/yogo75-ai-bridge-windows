"""yogo75-ai-bridge Windows port: LED catalog, style decoding, frame rendering.

Ported faithfully from ``Sources/yogo-led/main.swift`` in the yogo75-ai-bridge
project (MIT License, Copyright (c) 2026 zhouguangyu123).  The Swift ``RGB``
tuple, ``StateLedStyle``/``LedConfig`` decoders, palette / motion / frame
renderer logic, ``LightingCandidate`` pools and ``FramePlayback`` are
reproduced here with Python's standard library only.

Coordinate system: 6x6 pixels, row-major, ``index = y * 6 + x``.  Colors are
``(r, g, b)`` tuples of ints in ``0..255``.  Styles/configs are plain dicts
using the same camelCase keys as the JSON on disk.

Two intentional portability differences from the Swift source:

* Candidate draws use Python's :mod:`random` instead of Swift's system RNG.
  Preview ordering still uses the deterministic FNV-1a ordering.
* Values that Swift's ``JSONDecoder`` would reject (NaN/Infinity, non-integral
  numbers for Int fields, wrong JSON types) keep the field's default instead
  of aborting a whole decode, except that :func:`load_led_config` returns the
  default config when the JSON document itself is unreadable.
"""

from __future__ import annotations

import copy
import json
import math
import random
from collections.abc import Mapping, Sequence
from typing import Any

# ---------------------------------------------------------------------------
# Catalogs (LEDEffect / StaticPattern / MotionStyle, CaseIterable order)
# ---------------------------------------------------------------------------

EFFECT_IDS: list[str] = [
    "ai_gemini_star",
    "ai_openai_knot",
    "ai_claude_sun",
    "ai_deepseek_whale",
    "ai_codex_code",
    "ai_antigravity_a",
    "ai_kimi_moon",
    "ai_grok_slash",
    "ai_perplexity_prism",
    "ai_doubao_pulse",
    "thinking_wave",
    "orbit_dots",
    "spinner_ring",
    "question_pulse",
    "cross_flash",
    "check_pulse",
    "solid_breath",
    "matrix_rain",
    "audio_eq",
    "radar_sweep",
]

STATIC_IDS: list[str] = [
    "logo_gemini",
    "logo_openai",
    "logo_claude",
    "logo_deepseek",
    "logo_codex",
    "logo_antigravity",
    "logo_kimi",
    "logo_grok",
    "logo_perplexity",
    "logo_ai_chip",
    "icon_doubao",
    "icon_qwen",
    "icon_terminal",
    "icon_robot",
    "icon_rocket",
    "icon_bolt",
    "icon_wifi",
    "icon_bug",
    "icon_shield",
    "icon_hourglass",
    "pixel_heart",
    "pixel_smile",
    "pixel_cat",
    "pixel_ghost",
    "pixel_invader",
    "pixel_crown",
    "pixel_diamond",
    "pixel_music",
    "pixel_sword",
    "pixel_gamepad",
    "mood_coffee",
    "mood_fire",
    "mood_sun",
    "mood_cloud",
    "mood_rain",
    "mood_snow",
    "mood_leaf",
    "mood_flower",
    "mood_paw",
    "mood_star",
]

MOTION_IDS: list[str] = [
    "normal",
    "breathe",
    "pulse",
    "sparkle",
    "wave",
    "strobe",
    "ripple_out",
    "ripple_in",
    "sweep_h",
    "sweep_v",
    "radar",
    "checker",
    "scroll_left",
    "scroll_up",
    "bounce_v",
    "shake",
    "flicker",
    "aurora_tint",
    "curtain_open",
    "glitch",
]

LED_STATES: tuple[str, ...] = (
    "thinking",
    "running",
    "confirm",
    "error",
    "success",
    "idle",
    "off",
)

# 6 rows x 6 characters per static pattern.  Characters: '#', '+', 'W' are lit
# tones, '.' is off.  Mirrors StaticPattern.rows in main.swift.
STATIC_ROWS: dict[str, list[str]] = {
    "logo_gemini": ["..+...", "..##..", ".#WW#+", "+#WW#.", "..##..", "...+.."],
    "logo_openai": ["..##+.", "+#+.##", "W#..+#", "#+..#W", "##.+#+", ".+##.."],
    "logo_claude": ["#.+..#", ".##.#.", "++WW#+", ".#WW++", "..#.##", "#.+..#"],
    "logo_deepseek": ["....#+", ".###.#", "#W####", "#####.", ".#++..", "......"],
    "logo_codex": ["...+..", ".#.+#.", "#..+.#", "#.+..#", ".#+.#.", "..+..."],
    "logo_antigravity": ["..WW..", "..##..", ".#..#.", ".#++#.", "#....#", "#+..+#"],
    "logo_kimi": ["..#+..", ".##..W", "##....", "##+...", "+#W..+", ".+###."],
    "logo_grok": ["..##.W", ".#..W#", "#..W.#", "#.W..#", ".W..#.", "W.##.."],
    "logo_perplexity": ["..WW..", ".#++#.", "#+..+#", "#+##+#", ".#++#.", "..WW.."],
    "logo_ai_chip": ["..++..", ".####.", "+#WW#+", "+#WW#+", ".####.", "..++.."],
    "icon_doubao": [".####.", "#WW++#", "#+..+#", "#....#", ".####.", ".#+..."],
    "icon_qwen": ["..W...", ".#W+#.", "#+WW+#", "#.++.#", ".#++#.", "..##.."],
    "icon_terminal": ["W++++#", "#....#", ".#....", "..W...", ".#....", "#..+++"],
    "icon_robot": ["..+W..", ".####.", "#W##W#", "+####+", ".#++#.", ".####."],
    "icon_rocket": ["....+#", "...#W#", "..#W+#", ".####.", "+##+..", "W+...."],
    "icon_bolt": ["...+W.", "..+#..", ".+###.", "...##.", "..+#..", ".W...."],
    "icon_wifi": [".####.", "#....#", ".++++.", "+....+", "..WW..", "..WW.."],
    "icon_bug": [".+..+.", "..WW..", "#.##.#", ".#++#.", "##++##", ".####."],
    "icon_shield": ["##WW##", "#++++#", "#+..+#", ".#++#.", ".#WW#.", "..##.."],
    "icon_hourglass": ["######", ".#WW#.", "..++..", "..+#..", ".#++#.", "##WW##"],
    "pixel_heart": [".##.##", "#W####", "#W+++#", ".#++#.", "..##..", "...#.."],
    "pixel_smile": [".++++.", "+W##W+", "##..##", "#.##.#", ".#..#.", "..++.."],
    "pixel_cat": ["#....#", "##..##", "#++++#", "#W##W#", ".#+W#.", "..##.."],
    "pixel_ghost": ["..##..", ".#++#.", "#W##W#", "#++++#", "######", "#.##.#"],
    "pixel_invader": [".+..+.", "#.##.#", "#W##W#", ".####.", ".#..#.", "+....+"],
    "pixel_crown": ["W....W", "#.++.#", "##WW##", ".####.", ".#++#.", ".####."],
    "pixel_diamond": [".####.", "#+WW+#", "##++##", ".#++#.", "..##..", "...+.."],
    "pixel_music": ["..#++W", "..#..#", "..#..#", ".##.##", "#W#+W#", ".#..#."],
    "pixel_sword": [".....W", "....W#", "...W#.", "#.+#..", ".##...", "+..#.."],
    "pixel_gamepad": ["......", ".####.", "##++##", "#W+W+#", "###.##", "#....#"],
    "mood_coffee": [".+.W..", "..+...", "#####+", "#WW#.+", "#####+", ".##..."],
    "mood_fire": ["...#..", "..##..", ".#+#.#", "#++###", "#+WW+#", ".####."],
    "mood_sun": ["+..+..", "..##.+", ".#WW#.", "+#WW#.", "..##..", "+..+.+"],
    "mood_cloud": ["......", "..##..", ".#WW#.", "#W+++#", "#++++#", ".####."],
    "mood_rain": ["...+..", "..+#..", ".+W##.", "#WW###", "#++###", ".####."],
    "mood_snow": ["#.+..#", ".#+.#.", "++WW++", "++WW++", ".#.++.", "#..+.#"],
    "mood_leaf": ["...+W#", "..#+##", ".#+###", "#+###.", "#W##..", "+....."],
    "mood_flower": [".##.#.", "#++###", ".+WW+.", "#+WW+#", "##++##", ".#..#."],
    "mood_paw": [".W..W.", ".+..+.", "#.##.#", "..++..", ".#++#.", ".####."],
    "mood_star": ["..W...", "..W+..", "##++##", ".#++#.", ".#..#.", "#....#"],
}

_EFFECT_ID_SET = frozenset(EFFECT_IDS)
_STATIC_ID_SET = frozenset(STATIC_IDS)
_MOTION_ID_SET = frozenset(MOTION_IDS)
_LED_STATE_SET = frozenset(LED_STATES)
_COLOR_MODES = frozenset(("signature", "rainbow", "neon", "custom"))
_KINDS = frozenset(("effect", "static", "random", "preset", "custom"))
_DIRECTIONS = frozenset(("forward", "reverse", "pingpong"))
_POOL_NAMES = frozenset(("all30", "ai_logos", "dynamic20", "static10"))

RGB = tuple[int, int, int]
_BLACK: RGB = (0, 0, 0)
_WHITE: RGB = (255, 255, 255)
_TWO_PI = 2.0 * math.pi


def _rgb32(value: int) -> RGB:
    """Split a 0xRRGGBB integer into an ``(r, g, b)`` tuple."""
    return ((value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF)


NEON_STOPS: list[RGB] = [
    _rgb32(0xFF1CF7),
    _rgb32(0x00F5FF),
    _rgb32(0x8A2BE2),
    _rgb32(0x39FF14),
    _rgb32(0xFF1CF7),
]

# (effect id, matching static logo id, palette).  Order mirrors the Swift
# switch in signatureStops(for:).
_AI_LOGO_PALETTES: list[tuple[str, str, tuple[int, ...]]] = [
    ("ai_gemini_star", "logo_gemini", (0x4285F4, 0x9B72CB, 0xD96570, 0xFFFFFF)),
    ("ai_openai_knot", "logo_openai", (0x10A37F, 0x34D399, 0xA7F3D0, 0xFFFFFF)),
    ("ai_claude_sun", "logo_claude", (0xD97757, 0xF4A261, 0xFDE68A, 0xFFF7ED)),
    ("ai_deepseek_whale", "logo_deepseek", (0x1E40AF, 0x3B82F6, 0x38BDF8, 0xE0F2FE)),
    ("ai_codex_code", "logo_codex", (0x10B981, 0x22D3EE, 0x818CF8, 0xECFEFF)),
    ("ai_antigravity_a", "logo_antigravity", (0x6366F1, 0xA855F7, 0x38BDF8, 0xF0F9FF)),
    ("ai_kimi_moon", "logo_kimi", (0x60A5FA, 0xC4B5FD, 0xFDE047, 0xF8FAFC)),
    ("ai_grok_slash", "logo_grok", (0xF97316, 0xEF4444, 0xFACC15, 0xFFFFFF)),
    ("ai_perplexity_prism", "logo_perplexity", (0x0EA5E9, 0x2DD4BF, 0xA78BFA, 0xECFEFF)),
]

_OTHER_PALETTES: dict[str, tuple[int, ...]] = {
    "ai_doubao_pulse": (0x3B82F6, 0xEC4899, 0xF59E0B, 0xFFFFFF),
    "logo_ai_chip": (0x06B6D4, 0x8B5CF6, 0xF472B6, 0xFFFFFF),
    "icon_doubao": (0x246BFD, 0x48DEFF, 0xFF46AD, 0xFFE9A6),
    "icon_qwen": (0x5436ED, 0x994BFF, 0xFF69DC, 0xD7FCFF),
    "icon_terminal": (0x037B69, 0x19D78B, 0x95FA36, 0xDFFFF7),
    "icon_robot": (0x375EF3, 0x18BEFD, 0x4BFFD4, 0xFDE16D),
    "icon_rocket": (0x4631C6, 0x458BFF, 0xFF5699, 0xFFF781),
    "icon_bolt": (0xFF7321, 0xFFAB19, 0xFFE137, 0xFFFBD2),
    "icon_wifi": (0x056AFF, 0x08B8FF, 0x16FFBA, 0xE5FFF2),
    "icon_bug": (0x7B30C9, 0xF54570, 0xFF7F32, 0xD5FF74),
    "icon_shield": (0x154BD4, 0x367CF8, 0x00F7CE, 0xF4FFAD),
    "icon_hourglass": (0x8735D0, 0xCA55E8, 0xFFAC36, 0xFFF1A3),
    "pixel_heart": (0xD80D56, 0xFF286C, 0xFF80AA, 0xFFF0FE),
    "pixel_smile": (0xF79412, 0xFFCB25, 0xFFE65E, 0xFFFFF3),
    "pixel_cat": (0xAE4AEF, 0xEF69AF, 0xFFAB60, 0xFFF6CF),
    "pixel_ghost": (0x4125CF, 0x815DFF, 0x26E4FF, 0xF7EFFF),
    "pixel_invader": (0x008D85, 0x23D955, 0xAFFF48, 0xFAF7A8),
    "pixel_crown": (0xEB5628, 0xFF9C16, 0xF6D835, 0xFFF8B5),
    "pixel_diamond": (0x164FCF, 0x2989FF, 0x42EFEE, 0xF2FEFF),
    "pixel_music": (0x7736F2, 0xBC43FF, 0xFF49BA, 0xFFE2F6),
    "pixel_sword": (0x236FC3, 0x24C8E0, 0x71FF8A, 0xFAFFF6),
    "pixel_gamepad": (0x3456CE, 0x6D76FF, 0xFD4A94, 0xFDF5AA),
    "mood_coffee": (0xAC3C23, 0xEF7F36, 0xFFC76B, 0xFFFFCD),
    "mood_fire": (0xD92C27, 0xFF5F15, 0xFFA326, 0xFFF6AC),
    "mood_sun": (0xF88317, 0xFCB83A, 0xFFDE41, 0xFFFAD2),
    "mood_cloud": (0x477CDE, 0x68B3F9, 0xACE9FF, 0xF9FFFF),
    "mood_rain": (0x1741B8, 0x008EED, 0x32D8FF, 0xCCFBFF),
    "mood_snow": (0x5975ED, 0x40B4FD, 0x86F4FF, 0xF7FCFF),
    "mood_leaf": (0x008145, 0x39CD54, 0x96F529, 0xE8FFAE),
    "mood_flower": (0xCE266E, 0xFD58A3, 0xFF9BBB, 0xFFF387),
    "mood_paw": (0x9C44C7, 0xD764DB, 0xFF977F, 0xFFF5CF),
    "mood_star": (0xEB6C31, 0xFFB71B, 0xFFE74B, 0xFDFED5),
    "thinking_wave": (0x7C3AED, 0x06B6D4, 0xF472B6, 0xE0F2FE),
    "orbit_dots": (0x3B82F6, 0x93C5FD, 0xF97316, 0xFDE047),
    "spinner_ring": (0x06B6D4, 0x8B5CF6, 0xEC4899, 0xFFFFFF),
    "question_pulse": (0xF59E0B, 0xFDE047, 0xFB923C, 0xFFFBEB),
    "cross_flash": (0xDC2626, 0xFF2E63, 0xF97316, 0xFFE4E6),
    "check_pulse": (0x16A34A, 0x34D399, 0xA3E635, 0xECFDF5),
    "solid_breath": (0x6366F1, 0xEC4899, 0xF59E0B, 0x38BDF8),
    "matrix_rain": (0x064E3B, 0x10B981, 0x4ADE80, 0xECFDF5),
    "audio_eq": (0x22C55E, 0xA3E635, 0xFACC15, 0xF97316, 0xEF4444, 0xEC4899),
    "radar_sweep": (0x0D9488, 0x2DD4BF, 0xFACC15, 0xFFFFFF),
}

_SIGNATURE_PALETTES: dict[str, tuple[int, ...]] = {}
for _ai_id, _logo_id, _stops in _AI_LOGO_PALETTES:
    _SIGNATURE_PALETTES[_ai_id] = _stops
    _SIGNATURE_PALETTES[_logo_id] = _stops
_SIGNATURE_PALETTES.update(_OTHER_PALETTES)

# Extra glyph tables baked into FrameRenderer in main.swift.
_FX_GEMINI = STATIC_ROWS["logo_gemini"]
_FX_WHALE = STATIC_ROWS["logo_deepseek"]
_FX_CODEX = STATIC_ROWS["logo_codex"]
_FX_LIFT = STATIC_ROWS["logo_antigravity"]
_FX_MOON = STATIC_ROWS["logo_kimi"]
_FX_GROK = STATIC_ROWS["logo_grok"]
_FX_PRISM = STATIC_ROWS["logo_perplexity"]
_FX_BUBBLE = [".####.", "#....#", "#+..+#", "#....#", ".####.", ".#...."]
_FX_QUESTION = [".####.", "#....#", "...##.", "..#...", "......", "..#..."]
_FX_CHECK = ["......", ".....#", "....#.", "#..#..", ".##...", "......"]
_FX_RAIN_OFFSETS = (2, 5, 1, 4, 0, 3)


def static_grid_rows(pattern_id: str) -> list[str]:
    """Swift ``staticGridRows(for:)``: unknown pattern ids fall back to gemini."""
    return STATIC_ROWS.get(pattern_id, STATIC_ROWS["logo_gemini"])


def signature_stops(candidate_id: str) -> list[RGB]:
    """Return the signature color stops for an effect / static pattern id.

    Unknown ids fall back to the ``ai_gemini_star`` palette, matching Swift's
    ``signatureStops(for:)`` default branch.  ``audio_eq`` has six stops; every
    other catalog entry has four.
    """
    values = _SIGNATURE_PALETTES.get(candidate_id)
    if values is None:
        values = _SIGNATURE_PALETTES["ai_gemini_star"]
    return [_rgb32(value) for value in values]


# ---------------------------------------------------------------------------
# Math helpers (Swift Double semantics)
# ---------------------------------------------------------------------------

_INT64_MIN = -(1 << 63)
_INT64_MAX = (1 << 63) - 1


def _clamp(value: float, lower: float, upper: float) -> float:
    """Swift ``clamp(_:to:)``: ``min(max(value, lower), upper)``."""
    return min(max(value, lower), upper)


def _swift_round(value: float) -> int:
    """Swift ``Double.rounded()`` default rule: nearest, ties away from zero.

    Python's built-in ``round`` is banker's rounding, which differs for exact
    ``.5`` values (e.g. 127.5 -> 128 here, 128 in Swift).
    """
    if value >= 0.0:
        lower = math.floor(value)
        return int(lower) + 1 if value - lower >= 0.5 else int(lower)
    upper = math.ceil(value)
    return int(upper) - 1 if upper - value >= 0.5 else int(upper)


def _byte(value: float) -> int:
    """``UInt8(clamping: Int(value.rounded()))`` used by blend/hsvToRgb."""
    result = _swift_round(value)
    if result < 0:
        return 0
    if result > 255:
        return 255
    return result


def parse_hex(hex_value: Any) -> RGB | None:
    """Swift ``parseHex``: exactly ``#RRGGBB`` (ASCII hex) or ``None``."""
    if not isinstance(hex_value, str) or len(hex_value) != 7 or hex_value[0] != "#":
        return None
    body = hex_value[1:]
    if any(ch not in "0123456789abcdefABCDEF" for ch in body):
        return None
    value = int(body, 16)
    return ((value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF)


def blend(a: RGB, b: RGB, by: float, intensity: float) -> RGB:
    """Swift ``blend(_:_:by:intensity:)``.

    Mixes ``a`` toward ``b`` by ``by`` (clamped 0..1), then scales by
    ``intensity`` (clamped 0..1) and rounds with ties away from zero.
    """
    mix = _clamp(float(by), 0.0, 1.0)
    gain = _clamp(float(intensity), 0.0, 1.0)

    def channel(source: int, target: int) -> int:
        value = float(source) + (float(target) - float(source)) * mix
        return _byte(value * gain)

    return (channel(a[0], b[0]), channel(a[1], b[1]), channel(a[2], b[2]))


def _wrapped(t: float) -> float:
    """Swift ``wrapped``: fractional part via ``t - floor(t)``."""
    return t - math.floor(t)


def _palette_sample(stops: Sequence[RGB], t: float, level: float) -> RGB:
    """Swift ``paletteSample``: linear interpolation between palette stops."""
    if not stops:
        return _BLACK
    position = _clamp(float(t), 0.0, 1.0) * float(len(stops) - 1)
    left = int(position)
    right = min(left + 1, len(stops) - 1)
    return blend(stops[left], stops[right], position - float(left), level)


def _hsv_to_rgb(h: float, s: float, v: float) -> RGB:
    """Swift ``hsvToRgb`` (hue wraps, channels rounded half away from zero)."""
    hue = _wrapped(h) * 6.0

    def channel(offset: float) -> int:
        k = (offset + hue) % 6.0
        value = v * (1.0 - s * _clamp(min(k, 4.0 - k), 0.0, 1.0))
        return _byte(255.0 * value)

    return (channel(5.0), channel(3.0), channel(1.0))


def _animation_cycle(elapsed: float, period: float, direction: str) -> float:
    """Swift ``animationCycle``: normalized phase with direction handling."""
    raw_cycle = (max(0.0, float(elapsed)) % period) / period
    if direction == "reverse":
        return (1.0 - raw_cycle) % 1.0
    if direction == "pingpong":
        return raw_cycle * 2.0 if raw_cycle < 0.5 else (1.0 - raw_cycle) * 2.0
    return raw_cycle


def _wrapped_dist(d: float) -> float:
    """Swift ``wrappedDist``: shortest signed distance, in ``[-0.5, 0.5]``."""
    return d - math.floor(d + 0.5)


def _gaussian_band(d: float, width: float) -> float:
    """Swift ``gaussianBand``: periodic gaussian band."""
    return math.exp(-((_wrapped_dist(d) / width) ** 2))


def _rotate_grid(pixels: Sequence[RGB], degrees: int) -> list[RGB]:
    """Swift ``rotateGrid``: rotate a 6x6 grid clockwise by 90/180/270 degrees."""
    if degrees == 0:
        return list(pixels)
    output: list[RGB] = []
    for index in range(36):
        x = index % 6
        y = index // 6
        if degrees == 90:
            output.append(pixels[(5 - x) * 6 + y])
        elif degrees == 180:
            output.append(pixels[35 - index])
        elif degrees == 270:
            output.append(pixels[x * 6 + 5 - y])
        else:
            output.append(pixels[index])
    return output


# ---------------------------------------------------------------------------
# StateLedStyle defaults and Swift JSON-decoder semantics
# ---------------------------------------------------------------------------

def _base_style() -> dict[str, Any]:
    """A fresh copy of ``StateLedStyle()`` default values."""
    return {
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
    }


def default_style(state: str) -> dict[str, Any]:
    """Return ``LEDState.defaultStyle`` for ``state`` as a fresh style dict.

    ``thinking``, ``running``, ``confirm``, ``error``, ``success``, ``idle``
    and ``off`` match main.swift (running is ``StateLedStyle()``).  Unknown or
    non-string states fall back to the running defaults, matching Swift's
    ``LEDState(rawValue:) ?? .running`` decoding behavior.
    """
    style = _base_style()
    if state == "thinking":
        style.update({
            "effect": "thinking_wave",
            "primaryHex": "#8A5CFF",
            "secondaryHex": "#38BDF8",
            "brightness": 90,
        })
    elif state == "confirm":
        style.update({
            "effect": "question_pulse",
            "primaryHex": "#FFC800",
            "secondaryHex": "#FF8C00",
        })
    elif state == "error":
        style.update({
            "effect": "cross_flash",
            "primaryHex": "#FF1E1E",
            "secondaryHex": "#FF6B6B",
            "brightness": 100,
        })
    elif state == "success":
        style.update({
            "kind": "preset",
            "effect": "check_pulse",
            "primaryHex": "#00E65A",
            "secondaryHex": "#89FFAF",
            "brightness": 90,
            "presetMode": 10,
        })
    elif state == "idle":
        style.update({
            "kind": "preset",
            "effect": "solid_breath",
            "brightness": 90,
            "presetMode": 6,
        })
    elif state == "off":
        style.update({
            "kind": "preset",
            "primaryHex": "#000000",
            "brightness": 0,
            "presetMode": 0,
        })
    # "running" and unknown states keep _base_style().
    return style


def _swift_int(value: Any) -> int | None:
    """Best-effort Swift ``JSONDecoder.decode(Int.self)`` for one JSON value.

    Accepts integers in the Int64 range and finite integral floats (Swift's
    JSONDecoder accepts integral decimal literals such as ``8.0`` as Int).
    Booleans, strings, null, non-integral and out-of-range numbers fail, which
    callers translate to "keep the default" (``try?`` in Swift).
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if _INT64_MIN <= value <= _INT64_MAX else None
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        if value < _INT64_MIN or value > _INT64_MAX:
            return None
        if not value.is_integer():
            return None
        return int(value)
    return None


def _swift_double(value: Any) -> float | None:
    """Best-effort Swift ``JSONDecoder.decode(Double.self)`` for one value."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        try:
            result = float(value)
        except OverflowError:
            return None
        return result if math.isfinite(result) else None
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    return None


def normalize_style(raw: dict, state: str | None = None) -> dict:
    """Normalize a raw style mapping like Swift ``StateLedStyle.init(from:)``.

    Starts from ``default_style(state)`` (unknown/``None`` -> running, matching
    ``decoder.codingPath.last``) and then applies the decoder's rules:

    * ``colorMode`` missing, non-string or not in
      ``signature/rainbow/neon/custom`` becomes ``"custom"`` (never the state
      default).
    * ``kind`` must be one of ``effect/static/random/preset/custom``; invalid
      values keep the state default.
    * ``effect`` accepts known effect ids and maps the legacy alias
      ``"star_breath"`` to ``"ai_gemini_star"``.
    * ``staticPattern``, ``randomPool``, ``motionStyle`` and ``direction``
      must be known ids/values, otherwise the state default is kept.
    * ``randomSwitchSec`` clamps to 0..60, ``brightness`` 0..100,
      ``periodSec`` 0.5..12, ``speedScale`` 0.15..3.5, ``presetMode`` 0..255,
      ``speed`` 1..5; non-numeric fields keep their default.
    * ``primaryHex``/``secondaryHex`` must be valid ``#RRGGBB`` strings.
    * ``rotation`` is normalized modulo 360 then rounded to the nearest
      multiple of 90 degrees (ties upward), e.g. -90 -> 270, 315 -> 0.
    * ``customFrames`` must be a non-empty array of arrays of strings; at most
      4 frames and 36 cells per frame are kept and invalid cell colors become
      ``"#000000"``.  Invalid structure keeps the default ``[["#000000"]]``.

    The input mapping and its nested lists are never modified.  A non-mapping
    ``raw`` yields the untouched state default.
    """
    style = default_style(state if isinstance(state, str) else "")

    if not isinstance(raw, Mapping):
        return style

    # colorMode is special: missing/invalid always decodes to "custom".
    mode = raw.get("colorMode")
    style["colorMode"] = mode if isinstance(mode, str) and mode in _COLOR_MODES else "custom"

    kind = raw.get("kind")
    if isinstance(kind, str) and kind in _KINDS:
        style["kind"] = kind

    effect_name = raw.get("effect")
    if isinstance(effect_name, str):
        normalized_effect = "ai_gemini_star" if effect_name == "star_breath" else effect_name
        if normalized_effect in _EFFECT_ID_SET:
            style["effect"] = normalized_effect

    pattern = raw.get("staticPattern")
    if isinstance(pattern, str) and pattern in _STATIC_ID_SET:
        style["staticPattern"] = pattern

    pool = raw.get("randomPool")
    if isinstance(pool, str) and pool in _POOL_NAMES:
        style["randomPool"] = pool

    random_switch = _swift_int(raw.get("randomSwitchSec"))
    if random_switch is not None:
        style["randomSwitchSec"] = min(max(random_switch, 0), 60)

    for key in ("primaryHex", "secondaryHex"):
        hex_value = raw.get(key)
        if isinstance(hex_value, str) and parse_hex(hex_value) is not None:
            style[key] = hex_value

    brightness = _swift_int(raw.get("brightness"))
    if brightness is not None:
        style["brightness"] = min(max(brightness, 0), 100)

    period = _swift_double(raw.get("periodSec"))
    if period is not None:
        style["periodSec"] = _clamp(period, 0.5, 12.0)

    motion = raw.get("motionStyle")
    if isinstance(motion, str) and motion in _MOTION_ID_SET:
        style["motionStyle"] = motion

    direction = raw.get("direction")
    if isinstance(direction, str) and direction in _DIRECTIONS:
        style["direction"] = direction

    speed_scale = _swift_double(raw.get("speedScale"))
    if speed_scale is not None:
        style["speedScale"] = _clamp(speed_scale, 0.15, 3.5)

    degrees = _swift_int(raw.get("rotation"))
    if degrees is None:
        degrees = int(style["rotation"])
    positive_degrees = (degrees % 360 + 360) % 360
    style["rotation"] = ((positive_degrees + 45) // 90 * 90) % 360

    preset_mode = _swift_int(raw.get("presetMode"))
    if preset_mode is not None:
        style["presetMode"] = min(max(preset_mode, 0), 255)

    speed = _swift_int(raw.get("speed"))
    if speed is not None:
        style["speed"] = min(max(speed, 1), 5)

    frames = raw.get("customFrames")
    if isinstance(frames, list) and frames:
        decoded_frames: list[list[str]] = []
        valid_frames = True
        for frame in frames:
            if not isinstance(frame, list):
                valid_frames = False
                break
            cells: list[str] = []
            for cell in frame:
                if not isinstance(cell, str):
                    valid_frames = False
                    break
                cells.append(cell if parse_hex(cell) is not None else "#000000")
            if not valid_frames:
                break
            decoded_frames.append(cells)
        if valid_frames:
            # prefix(4) frames, then prefix(36) cells per frame; empty frames
            # are legal in Swift and stay empty.
            style["customFrames"] = [frame[:36] for frame in decoded_frames[:4]]

    return style


def effective_period(style: Mapping) -> float:
    """Swift ``StateLedStyle.effectivePeriod``: clamp(period / speedScale, 0.30...30)."""
    period = float(style.get("periodSec", 2.0))
    speed_scale = float(style.get("speedScale", 1.0))
    quotient = period / speed_scale if speed_scale != 0.0 else math.inf
    return _clamp(quotient, 0.30, 30.0)


def needs_live_daemon(style: Mapping) -> bool:
    """Swift ``needsLiveDaemon``: true unless ``kind == "preset"``."""
    return style.get("kind", "effect") != "preset"


def is_animated(style: Mapping) -> bool:
    """Swift ``isAnimated`` for a style mapping (missing keys use defaults)."""
    kind = style.get("kind", "effect")
    color_mode = style.get("colorMode", "signature")
    motion_style = style.get("motionStyle", "normal")
    if kind == "effect" or kind == "random":
        return True
    if kind == "static":
        return color_mode in ("rainbow", "neon") or motion_style != "normal"
    if kind == "custom":
        frames = style.get("customFrames")
        frame_count = len(frames) if isinstance(frames, Sequence) and not isinstance(frames, str) else 1
        return frame_count > 1 or motion_style != "normal"
    return False


# ---------------------------------------------------------------------------
# LedConfig decoding
# ---------------------------------------------------------------------------

def default_led_config() -> dict:
    """Return a fresh ``LedConfig()`` with the six configurable state defaults.

    Shape: ``{"successIdleSec": 180, "alertIdleSec": 600, "runningMaxSec": 1800,
    "fps": 8, "states": {thinking, running, confirm, error, success, idle}}``.
    ``off`` is not stored in ``states`` (mirroring the Swift decoder).
    """
    return {
        "successIdleSec": 180,
        "alertIdleSec": 600,
        "runningMaxSec": 1800,
        "fps": 8,
        "states": {
            state: default_style(state)
            for state in LED_STATES
            if state != "off"
        },
    }


def _bounded_config_int(raw: Mapping, key: str, lower: int, upper: int, fallback: int) -> int:
    """Swift ``LedConfig.bounded``: try Int, then integral finite Double."""
    value = _swift_int(raw.get(key))
    if value is not None:
        return min(max(value, lower), upper)
    number = _swift_double(raw.get(key))
    if number is None or not math.isfinite(number) or not number.is_integer():
        return fallback
    clamped = _clamp(number, float(lower), float(upper))
    return int(clamped)


def normalize_led_config(raw: dict) -> dict:
    """Normalize a raw config mapping like Swift ``LedConfig.init(from:)``.

    * ``successIdleSec`` clamps to 0..86400 (default 180)
    * ``alertIdleSec`` clamps to 1..86400 (default 600)
    * ``runningMaxSec`` clamps to 1..86400 (default 1800)
    * ``fps`` clamps to 1..20 (default 8)
    * Integer fields accept JSON integers and finite integral Doubles; strings,
      booleans, non-integral numbers and absurd values fall back/clamp exactly
      as the Swift ``bounded`` helper does.
    * ``states`` must be a JSON object to be present.  The ``"off"`` key and
      unknown keys are ignored; each remaining known state entry that is an
      object is normalized with ``normalize_style(entry, state=state)``.
      Entries that are not objects are omitted.  If ``states`` is absent or
      not an object, the result has ``"states": None`` (Swift keeps it ``nil``
      and ``style_for_state`` falls back to the state default).  An empty
      object yields ``{}``.

    Unknown top-level keys are dropped, like Swift's synthesized decoder.
    The input mapping is not modified.
    """
    if not isinstance(raw, Mapping):
        return default_led_config()

    config = default_led_config()
    config["successIdleSec"] = _bounded_config_int(raw, "successIdleSec", 0, 86400, 180)
    config["alertIdleSec"] = _bounded_config_int(raw, "alertIdleSec", 1, 86400, 600)
    config["runningMaxSec"] = _bounded_config_int(raw, "runningMaxSec", 1, 86400, 1800)
    config["fps"] = _bounded_config_int(raw, "fps", 1, 20, 8)

    states_raw = raw.get("states")
    if isinstance(states_raw, Mapping):
        states: dict[str, dict] = {}
        for state in LED_STATES:
            if state == "off":
                continue
            entry = states_raw.get(state)
            if isinstance(entry, Mapping):
                states[state] = normalize_style(entry, state=state)
        config["states"] = states
    else:
        config["states"] = None
    return config


def _reject_json_constant(token: str) -> None:
    """Reject NaN/Infinity like Swift's JSONDecoder does."""
    raise ValueError("Invalid JSON constant: " + token)


def load_led_config(path: Any) -> dict:
    """Read and normalize a JSON LED config file.

    Returns :func:`default_led_config` when the file is missing, unreadable,
    not valid JSON (including NaN/Infinity literals), or when the decoded root
    is not a JSON object.  A UTF-8 BOM is tolerated.  Valid but partial files
    are normalized with :func:`normalize_led_config` (legacy files without
    ``states`` keep ``"states": None``).
    """
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            raw = json.load(handle, parse_constant=_reject_json_constant)
    except (OSError, ValueError, UnicodeError, RecursionError):
        return default_led_config()
    if not isinstance(raw, Mapping):
        return default_led_config()
    return normalize_led_config(raw)


def style_for_state(config: dict, state: str) -> dict:
    """Swift ``LedConfig.style(for:)``: state entry or that state's default.

    Returns a fresh normalized style dict.  ``states`` entries are normalized
    with ``state=state`` so raw configs behave like a Swift decode.  ``off``
    is never taken from ``states`` (the decoder ignores it), and unknown
    states fall back to the running default.
    """
    state_name = state if isinstance(state, str) else ""
    if (
        state_name != "off"
        and state_name in _LED_STATE_SET
        and isinstance(config, Mapping)
    ):
        states = config.get("states")
        if isinstance(states, Mapping):
            entry = states.get(state_name)
            if isinstance(entry, Mapping):
                return normalize_style(entry, state=state_name)
    return default_style(state_name)


# ---------------------------------------------------------------------------
# LightingCandidate: pools, random/pick, deterministic preview ordering
# ---------------------------------------------------------------------------

def candidate_pool(name: str) -> list[str]:
    """Return candidate ids for a ``randomPool`` name.

    ``"all30"`` -> all 60 ids (20 effects then 40 static patterns),
    ``"ai_logos"`` -> the 10 ``ai_*`` effects + 10 ``logo_*`` patterns (20),
    ``"dynamic20"`` -> the 20 effects, ``"static10"`` -> the 40 static
    patterns.  Unknown names behave like Swift's default branch (all 60).
    A new list is returned each call.
    """
    effects = list(EFFECT_IDS)
    patterns = list(STATIC_IDS)
    if name == "dynamic20":
        return effects
    if name == "static10":
        return patterns
    if name == "ai_logos":
        return (
            [item for item in effects if item.startswith("ai_")]
            + [item for item in patterns if item.startswith("logo_")]
        )
    return effects + patterns


def candidate_hash(candidate_id: str) -> int:
    """FNV-1a 64-bit hash of a candidate id (Swift ``nextPreview`` order)."""
    value = 0xCBF29CE484222325
    for byte in candidate_id.encode("utf-8"):
        value ^= byte
        value = (value * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return value


def pick_candidate(pool: Sequence[str], current: str | None = None) -> str:
    """Random pick from ``pool`` excluding ``current`` (Python ``random``).

    Mirrors Swift ``LightingCandidate.pick(from:excluding:)``: excludes the
    previous candidate even on a manual reroll, falls back to ``pool[0]`` when
    nothing else is available.  An empty pool raises ``IndexError`` (Swift
    would trap on ``pool[0]``).
    """
    choices = [candidate for candidate in pool if candidate != current]
    if choices:
        return random.choice(choices)
    return pool[0]


def next_preview_candidate(pool: Sequence[str], current: str) -> str:
    """Deterministic next candidate: Swift ``LightingCandidate.nextPreview``.

    Sorts the pool by the FNV-1a 64-bit hash of each id and returns the item
    after ``current`` (wrapping around).  If ``current`` is not in the pool it
    behaves like Swift's index ``-1``, i.e. returns the hash-first item.
    """
    cycle = sorted(pool, key=candidate_hash)
    if not cycle:
        raise IndexError("candidate pool is empty")
    try:
        index = cycle.index(current)
    except ValueError:
        index = -1
    return cycle[(index + 1) % len(cycle)]


def apply_candidate(style: Mapping, candidate_id: str) -> dict:
    """Swift ``LightingCandidate.applying(to:)`` on a style mapping.

    Returns a deep copy with ``kind="effect"`` + ``effect=id`` for an effect
    candidate, or ``kind="static"`` + ``staticPattern=id`` for a static
    pattern.  Raises ``ValueError`` for an id outside both catalogs.
    """
    result = copy.deepcopy(dict(style))
    if candidate_id in _EFFECT_ID_SET:
        result["kind"] = "effect"
        result["effect"] = candidate_id
    elif candidate_id in _STATIC_ID_SET:
        result["kind"] = "static"
        result["staticPattern"] = candidate_id
    else:
        raise ValueError("unknown candidate id: " + repr(candidate_id))
    return result


# ---------------------------------------------------------------------------
# MotionStyle.apply(to:cycle:)
# ---------------------------------------------------------------------------

def _apply_motion(motion: str, pixels: Sequence[RGB], cycle: float) -> list[RGB]:
    """Swift ``MotionStyle.apply(to:cycle:)`` over a 6x6 pixel grid."""
    if motion == "normal":
        return list(pixels)

    angle = _TWO_PI * cycle

    def sample(x: int, y: int, offset: float, vertical: bool = False) -> RGB:
        position = float(y if vertical else x) + offset
        left = math.floor(position)
        a = left % 6
        b = (a + 1) % 6
        if vertical:
            first = pixels[a * 6 + x]
            second = pixels[b * 6 + x]
        else:
            first = pixels[y * 6 + a]
            second = pixels[y * 6 + b]
        return blend(first, second, position - math.floor(position), 1.0)

    def highlight(pixel: RGB, level: float, white_mix: float) -> RGB:
        if pixel == _BLACK:
            return _BLACK
        shaded = blend(pixel, _BLACK, 0.0, level)
        return blend(shaded, _WHITE, white_mix, 1.0)

    def sheen(pixel: RGB, band: float) -> RGB:
        return highlight(pixel, 0.38 + 0.62 * band, 0.26 * band)

    output: list[RGB] = []
    for index, pixel in enumerate(pixels):
        x = index % 6
        y = index // 6
        dx = float(x) - 2.5
        dy = float(y) - 2.5

        if motion == "scroll_left":
            output.append(sample(x, y, 6.0 * cycle))
            continue
        if motion == "scroll_up":
            output.append(sample(x, y, 6.0 * cycle, True))
            continue
        if motion == "bounce_v":
            output.append(sample(x, y, -math.sin(angle), True))
            continue
        if motion == "shake":
            output.append(sample(x, y, math.sin(3.0 * angle) * (0.5 + 0.5 * math.cos(angle))))
            continue
        if motion == "pulse":
            band = max(
                _gaussian_band(cycle - 0.16, 0.08),
                0.82 * _gaussian_band(cycle - 0.36, 0.09),
            )
            output.append(highlight(pixel, 0.34 + 0.66 * band, 0.18 * band))
            continue
        if motion == "sparkle":
            seed = _wrapped(math.sin(float(index + 1) * 78.233) * 43758.5453)
            twinkle = (0.5 + 0.5 * math.sin(_TWO_PI * (cycle * 2.0 + seed))) ** 2
            output.append(
                highlight(pixel, 0.42 + 0.58 * twinkle, 0.28 * max(0.0, twinkle - 0.5))
            )
            continue
        if motion == "wave":
            output.append(sheen(pixel, _gaussian_band(cycle - float(x + y) / 10.0, 0.18)))
            continue
        if motion == "ripple_out" or motion == "ripple_in":
            radius = math.hypot(dx, dy) / 4.0
            band = _gaussian_band(
                cycle + (radius if motion == "ripple_in" else -radius), 0.18
            )
            output.append(sheen(pixel, band))
            continue
        if motion == "sweep_h":
            output.append(sheen(pixel, _gaussian_band(cycle - float(x) / 6.0, 0.18)))
            continue
        if motion == "sweep_v":
            output.append(sheen(pixel, _gaussian_band(cycle - float(y) / 6.0, 0.18)))
            continue
        if motion == "radar":
            lag = _wrapped(cycle - math.atan2(dy, dx) / _TWO_PI)
            output.append(sheen(pixel, math.exp(-3.2 * lag)))
            continue
        if motion == "aurora_tint":
            r = float(pixel[0])
            g = float(pixel[1])
            b = float(pixel[2])
            peak = max(r, g, b)
            delta = peak - min(r, g, b)
            if peak <= 0.0:
                output.append(_BLACK)
                continue
            if delta == 0.0:
                hue = 0.0
            elif peak == r:
                hue = (g - b) / delta / 6.0
            elif peak == g:
                hue = ((b - r) / delta + 2.0) / 6.0
            else:
                hue = ((r - g) / delta + 4.0) / 6.0
            output.append(
                _hsv_to_rgb(hue + cycle, max(delta / peak, 0.45), peak / 255.0)
            )
            continue
        if motion == "glitch":
            lag = _wrapped(cycle - float(y) / 6.0)
            if lag >= 0.18:
                output.append(pixel)
                continue
            peak = math.sin(math.pi * lag / 0.18)
            shifted = sample(x, y, (1.0 if y % 2 == 0 else -1.0) * 1.6 * peak)
            value = max(shifted[0], shifted[1], shifted[2])
            accent: RGB = (0, value, value) if y % 2 == 0 else (value, 0, value)
            output.append(blend(shifted, accent, 0.9 * peak, 1.0))
            continue

        # Remaining styles compute a brightness/level and scale the pixel.
        if motion == "breathe":
            level = 0.34 + 0.66 * (0.5 + 0.5 * math.cos(angle))
        elif motion == "strobe":
            level = 1.0 if (cycle < 0.12 or (0.22 <= cycle < 0.34)) else 0.28
        elif motion == "checker":
            parity = 1.0 if (x + y) % 2 == 0 else -1.0
            level = 0.42 + 0.58 * (0.5 + 0.5 * parity * math.cos(angle))
        elif motion == "flicker":
            seed = float(index) * 2.39
            level = (
                0.72
                + 0.14 * math.sin(3.0 * angle + seed)
                + 0.09 * math.sin(7.0 * angle - seed)
                + 0.05 * math.cos(11.0 * angle + dy)
            )
        elif motion == "curtain_open":
            edge = (1.0 - math.cos(angle)) * 1.8
            level = 0.24 + 0.76 * _clamp(edge - abs(dx) + 0.5, 0.0, 1.0)
        else:
            # Invalid motion names resolve to .normal in FrameRenderer, so this
            # branch is only reachable if _apply_motion is called directly.
            output.append(pixel)
            continue
        output.append(blend(pixel, _BLACK, 0.0, level))
    return output


# ---------------------------------------------------------------------------
# FrameRenderer
# ---------------------------------------------------------------------------

class FrameRenderer:
    """Swift ``FrameRenderer``: renders one 6x6 RGB frame for a style mapping.

    ``style_dict`` is normalized with :func:`normalize_style` (so missing or
    invalid fields follow the Swift decoder rules; notably a missing
    ``colorMode`` becomes ``"custom"``).  Values are captured at construction,
    exactly like the Swift struct's stored properties.
    """

    def __init__(self, style_dict: dict):
        style = normalize_style(style_dict)
        self.style = style
        self._kind = style["kind"]
        if style["kind"] == "static":
            rows = static_grid_rows(style["staticPattern"])
            self._static_grid: list[str] | None = list("".join(rows))
        else:
            self._static_grid = None
        self._effect = style["effect"] if style["effect"] in _EFFECT_ID_SET else "ai_gemini_star"
        self._mode = style["colorMode"]
        self._stops = signature_stops(
            style["staticPattern"] if style["kind"] == "static" else style["effect"]
        )
        self._primary = parse_hex(style["primaryHex"]) or _BLACK
        self._secondary = parse_hex(style["secondaryHex"]) or _BLACK
        self._brightness = float(style["brightness"]) / 100.0
        self._motion = style["motionStyle"] if style["motionStyle"] in _MOTION_ID_SET else "normal"
        self._direction = style["direction"]
        self._rotation = int(style["rotation"])
        self._period = effective_period(style)
        if style["kind"] == "custom":
            frames: list[list[RGB]] = []
            for hexes in style["customFrames"][:4]:
                pixels = [parse_hex(cell) or _BLACK for cell in hexes[:36]]
                pixels.extend([_BLACK] * (36 - len(pixels)))
                frames.append(pixels)
            self._frames = frames
        else:
            self._frames = []

    def frame(self, elapsed: float) -> list[tuple[int, int, int]]:
        """Render the frame at ``elapsed`` seconds (36 row-major RGB pixels)."""
        cycle = _animation_cycle(elapsed, self._period, self._direction)
        pixels = _apply_motion(self._motion, self._base_frame(cycle), cycle)
        if self._brightness == 1.0:
            output = pixels
        else:
            output = [blend(pixel, _BLACK, 0.0, self._brightness) for pixel in pixels]
        return _rotate_grid(output, self._rotation)

    def _base_frame(self, cycle: float) -> list[RGB]:
        if self._frames:
            frames = self._frames
            position = cycle * float(len(frames))
            index = min(int(position), len(frames) - 1)
            next_index = (index + 1) % len(frames)
            return [
                blend(first, second, position - float(index), 1.0)
                for first, second in zip(frames[index], frames[next_index])
            ]

        angle = _TWO_PI * cycle
        pulse = 0.5 + 0.5 * math.cos(angle)
        orbit_x = 2.1 * math.cos(angle)
        orbit_y = 2.1 * math.sin(angle)
        mode = self._mode
        stops = self._stops
        primary = self._primary
        secondary = self._secondary
        effect = self._effect
        static_grid = self._static_grid
        result: list[RGB] = []

        for index in range(36):
            x = float(index % 6)
            y = float(index // 6)
            spatial = (x + y) / 10.0

            def color(tint: float, level: float, signature: float | None = None) -> RGB:
                if mode == "rainbow":
                    return _hsv_to_rgb(x * 0.11 + y * 0.08 - cycle, 0.92, level)
                if mode == "neon":
                    return _palette_sample(
                        NEON_STOPS, _wrapped(x * 0.14 - y * 0.10 + cycle), level
                    )
                if mode == "signature":
                    position = signature if signature is not None else 0.56 * spatial + 0.44 * tint
                    return _palette_sample(stops, position, level)
                return blend(primary, secondary, tint, level)

            def glyph(mark: str, level: float) -> RGB:
                if mark == "#":
                    return color(0.0, level, signature=spatial * 0.68)
                if mark == "+":
                    return color(1.0, level, signature=0.42 + spatial * 0.4)
                if mark == "W":
                    return color(0.5, level, signature=0.88 + spatial * 0.12)
                return _BLACK

            if static_grid is not None:
                result.append(glyph(static_grid[index], 1.0))
                continue

            dx = x - 2.5
            dy = y - 2.5
            radius = math.hypot(dx, dy)
            bearing = math.atan2(dy, dx)

            if effect == "ai_gemini_star":
                mark = _FX_GEMINI[index // 6][index % 6]
                if mark == "W":
                    result.append(glyph("W", 0.84 + 0.16 * pulse))
                elif mark == "+" or mark == "#":
                    tip = radius > 2.0
                    if tip:
                        result.append(color(0.85, 0.28 + 0.72 * pulse))
                    else:
                        result.append(color(0.1, 0.60 + 0.40 * pulse))
                else:
                    result.append(_BLACK)
            elif effect == "ai_openai_knot":
                lobe = 6.0 * (bearing - angle)
                ridge = 2.04 + 0.40 * math.cos(lobe)
                band = max(0.0, 1.0 - abs(radius - ridge) / 0.92)
                result.append(
                    color(
                        0.5 + 0.5 * math.sin(lobe),
                        band * (0.78 + 0.22 * math.cos(lobe)),
                    )
                )
            elif effect == "ai_claude_sun":
                rays = 0.5 + 0.5 * math.cos(9.0 * bearing + 0.45 * math.sin(angle))
                crest = 0.5 + 0.5 * math.cos(2.4 * radius - angle)
                level = 1.0 if radius < 1.0 else (rays ** 0.7) * (0.26 + 0.74 * crest)
                result.append(color(crest, level))
            elif effect == "ai_deepseek_whale":
                row = index // 6 - (1 if math.sin(angle) < -0.35 else 0)
                if row >= 0:
                    mark = _FX_WHALE[row][index % 6]
                    if mark != ".":
                        result.append(glyph(mark, 0.88 + 0.12 * pulse))
                        continue
                wave = 4.95 + 0.48 * math.sin(angle - 1.3 * x)
                result.append(color(1.0, max(0.0, 1.0 - abs(y - wave) / 0.7) * 0.63))
            elif effect == "ai_codex_code":
                mark = _FX_CODEX[index // 6][index % 6]
                if mark == "#":
                    result.append(color(0.0, 0.84))
                elif mark != "+":
                    result.append(_BLACK)
                else:
                    cursor = 0.5 + 0.5 * math.cos(angle - y * math.pi / 3.0)
                    result.append(color(1.0, 0.20 + 0.80 * cursor))
            elif effect == "ai_antigravity_a":
                mark = _FX_LIFT[index // 6][index % 6]
                if mark == "." and y >= 4.0 and abs(dx) < 1.5:
                    exhaust = 0.5 + 0.5 * math.sin(angle + y * 1.8)
                    result.append(color(1.0, 0.68 * exhaust))
                else:
                    result.append(glyph(mark, 0.4 + 0.6 * pulse if mark == "+" else 0.92))
            elif effect == "ai_kimi_moon":
                mark = _FX_MOON[index // 6][index % 6]
                if index == 11:
                    result.append(color(1.0, 0.15 + 0.85 * (pulse ** 3)))
                else:
                    result.append(glyph(mark, 0.78 + 0.22 * pulse))
            elif effect == "ai_grok_slash":
                mark = _FX_GROK[index // 6][index % 6]
                if mark == "W":
                    beam = 0.5 + 0.5 * math.cos(angle + x * math.pi / 3.0)
                    result.append(color(1.0, 0.30 + 0.70 * beam))
                else:
                    result.append(glyph(mark, 0.73))
            elif effect == "ai_perplexity_prism":
                facet = pulse if dx * dy >= 0.0 else 1.0 - pulse
                result.append(glyph(_FX_PRISM[index // 6][index % 6], 0.35 + 0.65 * facet))
            elif effect == "ai_doubao_pulse":
                mark = _FX_BUBBLE[index // 6][index % 6]
                if mark == "+":
                    result.append(color(1.0, 0.22 + 0.78 * pulse))
                else:
                    ripple = 0.5 + 0.5 * math.cos(angle - radius * 1.8)
                    result.append(glyph(mark, 0.55 + 0.45 * ripple))
            elif effect == "thinking_wave":
                wave = angle - x * math.pi / 3.0
                distance = abs(dy - 1.8 * math.sin(wave))
                result.append(
                    color(0.5 + 0.5 * math.cos(wave), max(0.0, 1.0 - distance / 1.6))
                )
            elif effect == "orbit_dots":
                first = math.hypot(dx - orbit_x, dy - orbit_y)
                second = math.hypot(dx + orbit_x, dy + orbit_y)
                level = max(0.0, 1.0 - min(first, second) / 1.65)
                planet = 0.0 if first < second else 1.0
                result.append(
                    color(planet, level, signature=(2.0 * planet + 1.0 - level) / 3.0)
                )
            elif effect == "spinner_ring":
                ring = max(0.0, 1.0 - abs(math.hypot(dx, dy) - 2.2))
                trail = (cycle - math.atan2(dy, dx) / _TWO_PI + 1.0) % 1.0
                result.append(
                    color(1.0 - trail, ring * (0.08 + 0.92 * ((1.0 - trail) ** 2)))
                )
            elif effect == "question_pulse":
                if _FX_QUESTION[index // 6][index % 6] != "#":
                    result.append(_BLACK)
                else:
                    result.append(color(y / 5.0, 0.45 + 0.55 * pulse))
            elif effect == "cross_flash":
                if abs(dx) != abs(dy):
                    result.append(_BLACK)
                else:
                    result.append(color(abs(dx) / 2.5 * pulse, 0.18 + 0.82 * (pulse ** 3)))
            elif effect == "check_pulse":
                if _FX_CHECK[index // 6][index % 6] != "#":
                    result.append(_BLACK)
                else:
                    result.append(color(x / 5.0, 0.35 + 0.65 * pulse))
            elif effect == "solid_breath":
                result.append(
                    color(
                        0.5 - 0.5 * math.sin(angle),
                        0.20 + 0.80 * pulse,
                        signature=spatial + 0.15 * math.sin(angle) * math.sin(math.pi * spatial),
                    )
                )
            elif effect == "matrix_rain":
                head = cycle * (12.0 if index % 3 == 0 else 6.0) + _FX_RAIN_OFFSETS[index % 6]
                trail = (head - y + 6.0) % 6.0
                head_glow = math.exp(-trail)
                result.append(
                    color(
                        head_glow,
                        math.exp(-1.05 * trail),
                        signature=0.85 * head_glow + 0.15 * spatial,
                    )
                )
            elif effect == "audio_eq":
                height = (
                    3.1
                    + 1.5 * math.sin(angle + 1.75 * x)
                    + 1.1 * math.cos(2.0 * angle - x)
                )
                fill = _clamp(height - (5.0 - y), 0.0, 1.0)
                row = (5.0 - y) / 5.0
                result.append(color(row, fill, signature=row))
            elif effect == "radar_sweep":
                if radius <= 3.1:
                    lag = (cycle - bearing / _TWO_PI + 1.0) % 1.0
                    result.append(
                        color(1.0 - lag, 0.82 if radius < 1.0 else math.exp(-5.0 * lag))
                    )
                else:
                    result.append(_BLACK)
            else:
                # Unreachable for normalized styles; Swift falls back to gemini.
                mark = _FX_GEMINI[index // 6][index % 6]
                result.append(glyph(mark, 1.0))
        return result


# ---------------------------------------------------------------------------
# FramePlayback
# ---------------------------------------------------------------------------

class FramePlayback:
    """Swift ``FramePlayback``: candidate rotation state for a style.

    Attributes:
        style: normalized base style (``kind == "random"`` stays random).
        pool: candidate ids (``[]`` when the style is not random).
        switch_interval: seconds between switches (12 default by
            ``randomSwitchSec``), or ``math.inf`` when fixed (non-random pool
            or ``randomSwitchSec == 0``).
        candidate: current candidate id or ``None``.
        candidate_start: elapsed time when the current candidate started
            (``0.0`` initially; only updated on rotation).
        next_switch_elapsed: elapsed time of the next allowed rotation.
        renderer: :class:`FrameRenderer` for ``active_style``.
        active_style: base style with the candidate applied
            (``kind="effect"``/``"static"``), or the base style when fixed.
        preview: whether preview ordering (deterministic) is active.

    The constructor never mutates ``style_dict``.  Random picks (initial and
    non-preview rotation) use the :mod:`random` module.
    """

    def __init__(self, style_dict: dict, initial_id: str | None = None, preview: bool = False):
        style = normalize_style(style_dict)
        self.style = style
        self.preview = bool(preview)
        self.pool: list[str] = (
            candidate_pool(style["randomPool"]) if style["kind"] == "random" else []
        )
        if self.pool:
            if initial_id is not None and initial_id in self.pool:
                self.candidate: str | None = initial_id
            else:
                self.candidate = pick_candidate(self.pool)
        else:
            self.candidate = None
        seconds = float(style["randomSwitchSec"])
        self.switch_interval: float = (
            math.inf if (not self.pool or seconds == 0.0) else seconds
        )
        self.next_switch_elapsed: float = self.switch_interval
        self.candidate_start: float = 0.0
        if self.candidate is not None:
            self.active_style = apply_candidate(style, self.candidate)
        else:
            self.active_style = copy.deepcopy(style)
        self.renderer = FrameRenderer(self.active_style)

    def rotate_if_due(self, elapsed: float) -> bool:
        """Rotate candidates when ``elapsed >= next_switch_elapsed``.

        Mirrors Swift ``rotateIfDue(at:)``.  Preview mode follows the
        deterministic FNV-1a cycle via :func:`next_preview_candidate`; all
        other rotations use :func:`pick_candidate` excluding the current id.
        Returns ``True`` when a rotation happened.
        """
        if not self.pool or not (elapsed >= self.next_switch_elapsed):
            return False
        if self.preview and self.candidate is not None:
            next_id = next_preview_candidate(self.pool, self.candidate)
        else:
            next_id = pick_candidate(self.pool, self.candidate)
        self.candidate = next_id
        self.active_style = apply_candidate(self.style, next_id)
        self.renderer = FrameRenderer(self.active_style)
        self.candidate_start = float(elapsed)
        self.next_switch_elapsed = elapsed + self.switch_interval
        return True
