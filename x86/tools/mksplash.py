#!/usr/bin/env python3
"""Convert x86/assets/tanux-logo.png into the TanuX PC splash payload.

The packed blob is documented in x86/docs/BOOT.md. Pixels are indexed
with only the splash palette (cream, copper, forest, deep green, and
intermediate shades) and stored with simple count/color RLE. The on-disk
payload must stay within 24 KiB.
"""
from __future__ import annotations

import argparse
import pathlib
import struct
import sys

try:
    from PIL import Image
except ImportError as exc:  # pragma: no cover - build environment check
    raise SystemExit("mksplash.py requires system python3 with Pillow") from exc

MAGIC = 0x31535854  # TXS1
WIDTH = 320
HEIGHT = 200
MAX_BYTES = 24 * 1024
HEADER_BYTES = 16

CREAM = (0xF4, 0xEC, 0xD4)
COPPER = (0xAD, 0x67, 0x3B)
FOREST = (0x23, 0x46, 0x3A)
DEEP = (0x12, 0x26, 0x1F)

PALETTE = [
    CREAM,                          # 0
    COPPER,                         # 1
    FOREST,                         # 2
    DEEP,                           # 3
    (0xE4, 0xC8, 0xA0),             # 4 cream-copper
    (0xD0, 0x9A, 0x68),             # 5 light copper
    (0x8C, 0x54, 0x32),             # 6 dark copper
    (0xC8, 0xA8, 0x88),             # 7 muted
    (0x8A, 0x9A, 0x78),             # 8 cream-forest
    (0x4A, 0x6A, 0x52),             # 9 mid forest
    (0x1A, 0x36, 0x2C),             # 10 forest-deep
    (0xF0, 0xD8, 0xB0),             # 11 light cream
    (0xC4, 0x78, 0x48),             # 12 copper mid
    (0xE8, 0xB0, 0x78),             # 13 leaf highlight
    (0x2C, 0x50, 0x40),             # 14 ring mid
    (0xB8, 0x86, 0x58),             # 15 copper-cream edge
]

# 5x7 glyphs for the PRESS ANY KEY prompt. Each row is five bits, MSB left.
FONT = {
    " ": (0, 0, 0, 0, 0, 0, 0),
    "A": (0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "E": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F),
    "K": (0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11),
    "N": (0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11),
    "P": (0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10),
    "R": (0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11),
    "S": (0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E),
    "Y": (0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04),
}


def nearest_index(rgb):
    r, g, b = rgb
    best = 0
    best_d = 1 << 30
    for i, (pr, pg, pb) in enumerate(PALETTE):
        d = (r - pr) * (r - pr) + (g - pg) * (g - pg) + (b - pb) * (b - pb)
        if d < best_d:
            best_d = d
            best = i
    return best


def is_background(rgba):
    r, g, b, a = rgba
    if a < 16:
        return True
    return r < 18 and g < 18 and b < 18


def compose(src_path):
    src = Image.open(src_path).convert("RGBA")
    keyed = Image.new("RGBA", src.size, CREAM + (255,))
    pixels = src.load()
    out = keyed.load()
    for y in range(src.size[1]):
        for x in range(src.size[0]):
            px = pixels[x, y]
            if is_background(px):
                continue
            r, g, b, a = px
            if a < 255:
                # Blend anti-aliased edges toward the cream field.
                inv = 255 - a
                r = (r * a + CREAM[0] * inv) // 255
                g = (g * a + CREAM[1] * inv) // 255
                b = (b * a + CREAM[2] * inv) // 255
            out[x, y] = (r, g, b, 255)

    max_w = 288
    max_h = 118
    scale = min(max_w / keyed.size[0], max_h / keyed.size[1])
    new_size = (
        max(1, int(round(keyed.size[0] * scale))),
        max(1, int(round(keyed.size[1] * scale))),
    )
    try:
        resample = Image.Resampling.LANCZOS
    except AttributeError:
        resample = Image.LANCZOS
    logo = keyed.resize(new_size, resample)

    canvas = Image.new("RGB", (WIDTH, HEIGHT), CREAM)
    ox = (WIDTH - logo.size[0]) // 2
    oy = 28
    canvas.paste(logo.convert("RGB"), (ox, oy))

    prompt = "PRESS ANY KEY"
    glyph_w = 6
    text_w = len(prompt) * glyph_w - 1
    tx = (WIDTH - text_w) // 2
    ty = 168
    draw = canvas.load()
    for i, ch in enumerate(prompt):
        rows = FONT[ch]
        gx = tx + i * glyph_w
        for row, bits in enumerate(rows):
            for col in range(5):
                if bits & (1 << (4 - col)):
                    draw[gx + col, ty + row] = FOREST
    return canvas


def index_image(img):
    px = img.load()
    indexed = []
    for y in range(HEIGHT):
        for x in range(WIDTH):
            indexed.append(nearest_index(px[x, y]))
    return indexed


def rle_encode(indices):
    out = bytearray()
    i = 0
    n = len(indices)
    while i < n:
        color = indices[i]
        run = 1
        i += 1
        while i < n and indices[i] == color and run < 255:
            run += 1
            i += 1
        out.append(run)
        out.append(color)
    out.append(0)
    return bytes(out)


def pack(src_path):
    img = compose(src_path)
    indexed = index_image(img)
    rle = rle_encode(indexed)
    palette = b"".join(bytes(rgb) for rgb in PALETTE)
    header = struct.pack(
        "<IHHHH I",
        MAGIC,
        len(PALETTE),
        WIDTH,
        HEIGHT,
        0,
        len(rle),
    )
    if len(header) != HEADER_BYTES:
        raise SystemExit("splash header size mismatch")
    blob = header + palette + rle
    if len(blob) > MAX_BYTES:
        raise SystemExit(
            "splash payload %d exceeds %d bytes" % (len(blob), MAX_BYTES)
        )
    pad = (512 - (len(blob) % 512)) % 512
    return blob + bytes(pad), img


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logo", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument(
        "--preview",
        help="optional host PNG preview; written only when requested",
    )
    args = parser.parse_args()

    blob, img = pack(pathlib.Path(args.logo))
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(blob)
    if args.preview:
        img.save(args.preview)
    print(
        "splash payload %d bytes (%d sectors) from %s"
        % (len(blob), len(blob) // 512, args.logo)
    )


if __name__ == "__main__":
    sys.exit(main())
