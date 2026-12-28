"""yogo75-ai-bridge Windows port: raw-HID packet builders for the Yogo75 PRO.

Ported from ``Sources/yogo-led/main.swift`` (project yogo75-ai-bridge, MIT
License).  Only the pure packet-building logic is reproduced here; all IOKit /
HID I/O stays in the platform layer.

This module uses the Python standard library only.
"""

from __future__ import annotations

from typing import Callable, Iterable, Sequence

TARGET_VID = 0x373B        # 14139
WIRED_PID = 0x119B         # 4507 (USB wired, 64-byte HID)
WIRELESS_24G_PID = 0x11FF  # 4607 (2.4G dongle, 32-byte HID)
TARGET_USAGE_PAGE = 0xFF60  # 65376
TARGET_USAGE = 0x0061      # 97

# Packet opcodes (first payload byte after the 0xAA magic, pkt[1]).
CMD_UNLOCK = 0x10
CMD_READ_CONFIG = 0x14
CMD_WRITE_CONFIG = 0x15
CMD_LIVE_FRAME = 0x3C
CMD_PREPARE = 0x3D

HEADER_LEN = 8
CONFIG_BLOCK_LEN = 64
LIVE_FRAME_PIXELS = 36
LIVE_FRAME_PAYLOAD_LEN = LIVE_FRAME_PIXELS * 2  # 72 bytes of RGB565

# Captured fallback 56-byte lighting block (indexes 8..63 of wired write packet,
# where dot-matrix lives at [30..37]).  Mirrors ``defaultConfig56`` in main.swift.
DEFAULT_CONFIG_56 = bytes([
    # [0..1] reserved
    0x00, 0x00,
    # [2..29] backlight & sidelight config (28 bytes -> wired [10..37])
    0x03, 0x5A, 0x03, 0x00, 0x00, 0x2F, 0x54, 0xEB, 0x00, 0x00,
    0x01, 0x22, 0x01, 0x01, 0x00, 0xFF, 0x00, 0x00, 0x00,
    0x01, 0x5A, 0x03, 0x01, 0x00, 0xFF, 0x00, 0x00, 0x00,
    # [30..37] dot-matrix section placeholder (8 bytes -> wired [38..45])
    0x06, 0x5A, 0x02, 0x00, 0x01, 0x00, 0x78, 0xFF,
    # [38..55] tail (18 bytes -> wired [46..63])
    0x01, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0xFF, 0xFF, 0x00, 0x08, 0x07, 0x00, 0x00, 0x00, 0x00, 0x00,
])

# Convenience: the 64-byte buffer used when the config block cannot be read
# (``defaultConfig56 + [0] * 8`` in main.swift's readLiveConfig64 fallback).
DEFAULT_CONFIG_64 = DEFAULT_CONFIG_56 + bytes(CONFIG_BLOCK_LEN - len(DEFAULT_CONFIG_56))

assert len(DEFAULT_CONFIG_56) == 56
assert len(DEFAULT_CONFIG_64) == 64


def read_request_specs(max_data_len: int) -> list[tuple[int, int]]:
    """Return the ``(offset, length)`` config-read requests for a transport.

    Swift: ``makeReadConfigPackets`` selects ``[(0, 24), (24, 24), (48, 16)]``
    when ``maxDataLen <= 24`` (2.4G dongle) and ``[(0, 56)]`` otherwise
    (wired USB).  A new list is returned on every call.
    """
    if max_data_len <= 24:
        return [(0, 24), (24, 24), (48, 16)]
    return [(0, 56)]


def _seq_byte(next_seq: Callable[[], int]) -> int:
    """Consume one sequence number from ``next_seq`` and keep it a single byte."""
    return int(next_seq()) & 0xFF


def make_write_config_packets(
    buf64: Sequence[int],
    max_data_len: int,
    report_size: int,
    next_seq: Callable[[], int],
) -> list[list[int]]:
    """Split a 64-byte config buffer into 0x15 write-config HID reports.

    Mirrors ``makeWriteConfigPackets`` in main.swift::

        total = 64; step = max(8, maxDataLen); while offset < total ...

    Each report is ``report_size`` bytes (64 wired / 32 wireless), zero-filled,
    with header ``AA 15 <offset lo> <offset hi> <chunk len> <seq> 00 00`` and up
    to ``max(8, max_data_len)`` data bytes starting at index 8.

    ``next_seq`` is a zero-argument callable producing the sequence byte; it is
    called exactly once per packet, in order.  ``buf64`` must hold at least 64
    bytes.  Raises ``IndexError`` (like the Swift trap) if the chosen
    ``max_data_len``/``report_size`` cannot hold the 8-byte header plus a chunk.
    """
    total = CONFIG_BLOCK_LEN
    step = max(8, max_data_len)
    out: list[list[int]] = []
    offset = 0
    while offset < total:
        chunk_len = min(step, total - offset)
        pkt = [0] * report_size
        pkt[0] = 0xAA
        pkt[1] = CMD_WRITE_CONFIG
        pkt[2] = offset & 0xFF
        pkt[3] = (offset >> 8) & 0xFF
        pkt[4] = chunk_len & 0xFF
        pkt[5] = _seq_byte(next_seq)
        pkt[6] = 0x00
        pkt[7] = 0x00
        for i in range(chunk_len):
            pkt[8 + i] = int(buf64[offset + i]) & 0xFF
        out.append(pkt)
        offset += chunk_len
    return out


def make_read_config_packets(
    max_data_len: int,
    report_size: int,
    next_seq: Callable[[], int],
) -> list[tuple[int, int, list[int]]]:
    """Build 0x14 read-config HID reports as ``(offset, len, packet)`` tuples.

    Mirrors ``makeReadConfigPackets`` in main.swift.  Uses
    :func:`read_request_specs` for the layout; each packet is ``report_size``
    bytes, zero-filled, with header ``AA 14 <offset lo> <offset hi> <len> <seq>``
    and zeros after the 6-byte header.  ``next_seq`` is called once per packet.
    """
    requests: list[tuple[int, int, list[int]]] = []
    for offset, length in read_request_specs(max_data_len):
        pkt = [0] * report_size
        pkt[0] = 0xAA
        pkt[1] = CMD_READ_CONFIG
        pkt[2] = offset & 0xFF
        pkt[3] = (offset >> 8) & 0xFF
        pkt[4] = length & 0xFF
        pkt[5] = _seq_byte(next_seq)
        requests.append((offset, length, pkt))
    return requests


def make_live_frame_packets(
    pixels: Iterable[tuple[int, int, int]],
    max_data_len: int,
    report_size: int,
    next_seq: Callable[[], int],
) -> list[list[int]]:
    """Encode a 6x6 RGB frame into 0x3C live-frame HID reports.

    Mirrors ``makeLiveFramePackets`` in main.swift.  Up to 36 ``(r, g, b)``
    pixels are used in row-major order (missing pixels become black).  Every
    pixel becomes little-endian RGB565::

        v = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)

    The 72-byte payload is chunked with ``step = max(8, max_data_len)`` into
    zero-filled ``report_size`` reports whose header is
    ``AA 3C <offset lo> <offset hi> <chunk len> <seq> 00 00``.  ``next_seq`` is
    called once per packet.
    """
    pixel_list = list(pixels)
    payload = bytearray()
    for i in range(LIVE_FRAME_PIXELS):
        if i < len(pixel_list):
            r, g, b = pixel_list[i]
        else:
            r, g, b = 0, 0, 0
        r = int(r) & 0xFF
        g = int(g) & 0xFF
        b = int(b) & 0xFF
        value = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
        payload.append(value & 0xFF)
        payload.append((value >> 8) & 0xFF)
    assert len(payload) == LIVE_FRAME_PAYLOAD_LEN

    step = max(8, max_data_len)
    packets: list[list[int]] = []
    offset = 0
    while offset < LIVE_FRAME_PAYLOAD_LEN:
        chunk_len = min(step, LIVE_FRAME_PAYLOAD_LEN - offset)
        pkt = [0] * report_size
        pkt[0] = 0xAA
        pkt[1] = CMD_LIVE_FRAME
        pkt[2] = offset & 0xFF
        pkt[3] = (offset >> 8) & 0xFF
        pkt[4] = chunk_len & 0xFF
        pkt[5] = _seq_byte(next_seq)
        pkt[6] = 0x00
        pkt[7] = 0x00
        for i in range(chunk_len):
            pkt[8 + i] = payload[offset + i]
        packets.append(pkt)
        offset += chunk_len
    return packets
