#!/usr/bin/env python3
"""Draw changelog/icon.png (48x48): a newspaper page in GitHub's dark theme.

Uses only the standard library:
    python3 tools/build_icon.py
"""

from pathlib import Path
import struct
import zlib

SIZE = 48
OUT = Path(__file__).resolve().parents[1] / "changelog" / "icon.png"

BG = (13, 17, 23, 255)
PAGE = (230, 237, 243, 255)
INK = (110, 118, 129, 255)
HEAD = (13, 17, 23, 255)
GREEN = (63, 185, 80, 255)
PURPLE = (163, 113, 247, 255)
CLEAR = (0, 0, 0, 0)


def rounded(x, y, x0, y0, x1, y1, r):
    """True when (x, y) lies inside the rounded rectangle."""
    if not (x0 <= x < x1 and y0 <= y < y1):
        return False
    cx = min(max(x, x0 + r), x1 - 1 - r)
    cy = min(max(y, y0 + r), y1 - 1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r + r


def pixel(x, y):
    if not rounded(x, y, 0, 0, SIZE, SIZE, 9):
        return CLEAR
    colour = BG
    if rounded(x, y, 9, 8, 39, 40, 3):
        colour = PAGE
        if 13 <= x < 35 and 12 <= y < 17:          # masthead
            colour = HEAD
        for top in (21, 26, 31):                   # text lines
            if 13 <= x < 35 and top <= y < top + 2:
                colour = INK
        if 13 <= x < 22 and 21 <= y < 33:          # picture
            colour = PURPLE
    if (x - 37) ** 2 + (y - 37) ** 2 <= 49:        # "new" dot
        colour = GREEN if (x - 37) ** 2 + (y - 37) ** 2 <= 30 else BG
    return colour


def png(rows):
    raw = b"".join(b"\x00" + bytes(c for px in row for c in px) for row in rows)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    rows = [[pixel(x, y) for x in range(SIZE)] for y in range(SIZE)]
    OUT.write_bytes(png(rows))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
