#!/usr/bin/env python3
"""Melody in Frame: Show Your SYMPHONY Prelude Notes.

Renders the framed "Your Melody" card as a 1024x1024 PNG using only the
Python 3 standard library. No network access. Deterministic: two runs
produce byte-identical output.
"""

import os
import struct
import zlib

WIDTH = 1024
HEIGHT = 1024

NAVY = (16, 30, 51)
NAVY_SOFT = (24, 44, 74)
IVORY = (247, 243, 232)
IVORY_EDGE = (232, 224, 203)
INK = (20, 33, 61)
GOLD = (201, 162, 39)
GOLD_SOFT = (222, 190, 92)
MUTED = (122, 130, 148)

# 5x7 bitmap face: each glyph is 7 rows of 5 characters, '1' = filled.
GLYPHS = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "o": ("00000", "00000", "01110", "10001", "10001", "10001", "01110"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


class Canvas:
    """A 1024x1024 RGB pixel buffer with simple drawing helpers."""

    def __init__(self, width=WIDTH, height=HEIGHT):
        self.width = width
        self.height = height
        self.pixels = bytearray(width * height * 3)

    def put(self, x, y, colour):
        if 0 <= x < self.width and 0 <= y < self.height:
            i = (y * self.width + x) * 3
            self.pixels[i] = colour[0]
            self.pixels[i + 1] = colour[1]
            self.pixels[i + 2] = colour[2]

    def rect(self, x0, y0, x1, y1, colour):
        x0 = max(0, x0)
        y0 = max(0, y0)
        x1 = min(self.width, x1)
        y1 = min(self.height, y1)
        for y in range(y0, y1):
            base = y * self.width * 3
            for x in range(x0, x1):
                i = base + x * 3
                self.pixels[i] = colour[0]
                self.pixels[i + 1] = colour[1]
                self.pixels[i + 2] = colour[2]

    def hline(self, x0, x1, y, colour, thick=1):
        self.rect(x0, y, x1, y + thick, colour)

    def vline(self, x, y0, y1, colour, thick=1):
        self.rect(x, y0, x + thick, y1, colour)

    def disc(self, cx, cy, rx, ry, colour):
        for y in range(cy - ry, cy + ry + 1):
            for x in range(cx - rx, cx + rx + 1):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0:
                    self.put(x, y, colour)

    def line(self, x0, y0, x1, y1, colour, thick=1):
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for s in range(steps + 1):
            x = x0 + (x1 - x0) * s // steps
            y = y0 + (y1 - y0) * s // steps
            self.rect(x, y, x + thick, y + thick, colour)

def draw_text(canvas, text, cx, y, scale, colour, centered=True):
    """Draw text with the 5x7 bitmap face. cx is the centre (or left edge)."""
    total = len(text) * 6 * scale - scale
    x = cx - total // 2 if centered else cx
    for ch in text:
        glyph = GLYPHS.get(ch, GLYPHS[" "])
        for row in range(7):
            for col in range(5):
                if glyph[row][col] == "1":
                    canvas.rect(
                        x + col * scale, y + row * scale,
                        x + col * scale + scale, y + row * scale + scale,
                        colour,
                    )
        x += 6 * scale


def quaver(canvas, cx, cy, s, colour):
    """A decorative eighth note centred near (cx, cy)."""
    rx = 7 * s
    ry = 5 * s
    canvas.disc(cx, cy, rx, ry, colour)
    canvas.vline(cx + rx - 1, cy - 26 * s, cy + 2, colour, thick=3 * s)
    top = cy - 26 * s
    canvas.line(cx + rx - 1, top, cx + rx + 9 * s, top + 7 * s, colour, thick=3 * s)
    canvas.line(cx + rx + 9 * s, top + 7 * s, cx + rx + 12 * s, top + 16 * s, colour, thick=3 * s)


def _chunk(kind, data):
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def encode_png(canvas):
    ihdr = struct.pack(">IIBBBBB", canvas.width, canvas.height, 8, 2, 0, 0, 0)
    raw = bytearray()
    for y in range(canvas.height):
        raw.append(0)
        start = y * canvas.width * 3
        raw += canvas.pixels[start:start + canvas.width * 3]
    png = bytearray(b"\x89PNG\r\n\x1a\n")
    png += _chunk(b"IHDR", ihdr)
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += _chunk(b"IEND", b"")
    return bytes(png)


def build():
    canvas = Canvas()
    # 1. Navy background with faint vertical sheen bands.
    canvas.rect(0, 0, WIDTH, HEIGHT, NAVY)
    for x in range(0, 1024, 128):
        canvas.rect(x, 0, x + 48, HEIGHT, NAVY_SOFT)
    # 2. Double gold frame.
    canvas.rect(28, 28, 996, 34, GOLD)
    canvas.rect(28, 990, 996, 996, GOLD)
    canvas.rect(28, 28, 34, 996, GOLD)
    canvas.rect(990, 28, 996, 996, GOLD)
    canvas.rect(44, 44, 980, 48, GOLD_SOFT)
    canvas.rect(44, 976, 980, 980, GOLD_SOFT)
    canvas.rect(44, 44, 48, 980, GOLD_SOFT)
    canvas.rect(976, 44, 980, 980, GOLD_SOFT)
    # 3. Masthead.
    quaver(canvas, 176, 128, 2, GOLD_SOFT)
    quaver(canvas, 848, 128, 2, GOLD_SOFT)
    draw_text(canvas, "SYMPHONY", 512, 92, 7, GOLD)
    draw_text(canvas, "PRELUDE", 512, 168, 4, GOLD_SOFT)
    canvas.hline(312, 712, 226, GOLD, thick=2)
    # 4. Ivory card.
    canvas.rect(72, 262, 952, 872, IVORY)
    canvas.rect(72, 262, 952, 268, IVORY_EDGE)
    canvas.rect(84, 274, 940, 278, GOLD)
    canvas.rect(84, 856, 940, 860, GOLD)
    # 5. Card heading.
    draw_text(canvas, "YOUR MELODY", 512, 296, 4, INK)
    canvas.hline(392, 492, 334, GOLD, thick=2)
    canvas.hline(532, 632, 334, GOLD, thick=2)
    # 6. Melody number.
    draw_text(canvas, "MELODY No.", 512, 356, 3, MUTED)
    draw_text(canvas, "0317", 512, 392, 9, INK)
    canvas.hline(412, 612, 478, GOLD, thick=2)
    # 7. Staff.
    for y in (668, 646, 624, 602, 580):
        canvas.hline(150, 874, y, INK, thick=3)
    canvas.vline(150, 580, 671, INK, thick=3)
    canvas.vline(874, 580, 671, INK, thick=3)
    # 8. Notes.
    melody = ["C5", "E5", "G5", "A5", "G5", "E5", "D5", "C5"]
    steps = {"C5": 4, "D5": 5, "E5": 6, "G5": 8, "A5": 9}
    slot = (874 - 150 - 60) // 8
    for i, name in enumerate(melody):
        cx = 150 + 30 + slot * i + 41
        cy = 668 - steps[name] * 11
        if name == "A5":
            canvas.hline(cx - 20, cx + 20, cy, INK, thick=3)
        canvas.disc(cx, cy, 12, 9, INK)
        canvas.disc(cx - 2, cy, 10, 8, INK)
        canvas.vline(cx + 10, cy - 46, cy + 2, INK, thick=4)
        draw_text(canvas, name, cx, 700, 3, INK)
    # 9. Card footnotes.
    draw_text(canvas, "EIGHT NOTES - ONE VOICE", 512, 762, 3, MUTED)
    draw_text(canvas, "ONE PASS - ONE MELODY", 512, 800, 2, GOLD)
    # 10. Footer on navy.
    draw_text(canvas, "PRELUDE PASS - BNB CHAIN", 512, 908, 3, GOLD_SOFT)
    draw_text(canvas, "SYMPHONY-OPUS.PAGES.DEV", 512, 946, 2, MUTED)
    return canvas


def verify_png(path):
    """Read the written PNG back and check its magic and IHDR size."""
    with open(path, "rb") as f:
        data = f.read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "bad PNG magic"
    width, height = struct.unpack(">II", data[16:24])
    assert (width, height) == (WIDTH, HEIGHT), "unexpected PNG size"
    return len(data)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(encode_png(build()))
    size = verify_png(path)
    print("wrote " + path + " (" + str(size) + " bytes)")


if __name__ == "__main__":
    main()
