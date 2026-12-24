#!/usr/bin/env python3
"""Render the shared TanuX logo into the TanuX PC splash payload.

The logo source is the one shared asset, docs/assets/tanux-logo.png
(C-043, docs/contract/GUI-GUIDE.md rule 5). Colours come from the PC
palette-token table, x86/kernel/palette.h (`TX_RGB_` lines). The
packed blob is documented in x86/docs/BOOT.md. Pixels are indexed with
a 16-entry splash palette built from the cream, copper and navy tokens
and stored with simple count/color RLE. The on-disk payload must stay
within 24 KiB.

Rendition (GUI-GUIDE section 3, Splash; owner answer OQ-12,
2026-12-24): cream field, navy (mountain) ring and wordmark, copper
leaf, `PRESS ANY KEY` in navy. The shared logo is drawn on a light
field; its copper strokes become the copper token and its dark strokes
become the navy token, with coverage taken from the logo's luminance.
Before OQ-12 the ring used the ink (forest) token; only that role moved.
"""
from __future__ import annotations

import argparse
import pathlib
import re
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
PALETTE_ENTRIES = 16

DEFAULT_TOKENS = pathlib.Path(__file__).resolve().parent.parent / "kernel" / "palette.h"
TOKEN_RE = re.compile(r"^#define\s+TX_RGB_([A-Z0-9_]+)\s+0x([0-9A-Fa-f]{6})u?\s*$")
REQUIRED_TOKENS = ("CREAM", "NAVY", "COPPER")
# Token that draws the ring, wordmark and prompt (OQ-12: navy).
RING_TOKEN = "NAVY"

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


def load_tokens(path):
    """Return {NAME: (r, g, b)} from the TX_RGB_ lines of palette.h."""
    tokens = {}
    text = pathlib.Path(path).read_text(encoding="ascii")
    for line in text.splitlines():
        m = TOKEN_RE.match(line.strip())
        if m:
            value = int(m.group(2), 16)
            tokens[m.group(1)] = ((value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF)
    missing = [name for name in REQUIRED_TOKENS if name not in tokens]
    if missing:
        raise SystemExit("token table %s lacks TX_RGB_%s" % (path, ", TX_RGB_".join(missing)))
    return tokens


def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def build_palette(tokens):
    """16 splash entries: tokens first, then blends of those tokens."""
    cream = tokens["CREAM"]
    copper = tokens["COPPER"]
    navy = tokens[RING_TOKEN]
    black = (0, 0, 0)
    palette = [
        cream,                      # 0 token cream (field)
        copper,                     # 1 token copper (leaf)
        navy,                       # 2 token navy (ring, wordmark, prompt)
        mix(navy, black, 0.4),      # 3 deep navy
    ]
    for t in (0.2, 0.4, 0.6, 0.8):  # 4-7 cream to copper
        palette.append(mix(cream, copper, t))
    for t in (0.2, 0.4, 0.6, 0.8):  # 8-11 cream to navy (ring antialiasing)
        palette.append(mix(cream, navy, t))
    palette.append(mix(copper, navy, 0.5))      # 12 copper meets navy
    palette.append(mix(copper, black, 0.25))    # 13 dark copper
    palette.append(mix(cream, copper, 0.1))     # 14 copper tint
    palette.append(mix(cream, navy, 0.1))       # 15 navy tint
    if len(palette) != PALETTE_ENTRIES:
        raise SystemExit("splash palette is not %d entries" % PALETTE_ENTRIES)
    return palette


def nearest_index(palette, rgb):
    r, g, b = rgb
    best = 0
    best_d = 1 << 30
    for i, (pr, pg, pb) in enumerate(palette):
        d = (r - pr) * (r - pr) + (g - pg) * (g - pg) + (b - pb) * (b - pb)
        if d < best_d:
            best_d = d
            best = i
    return best


def luminance(rgb):
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]


def is_copper(rgb):
    r, g, b = rgb
    return r > b + 24 and r >= g


def snap(t):
    """Keep at most one edge shade per crossing so the RLE stays small."""
    if t < 0.3:
        return 0.0
    if t > 0.7:
        return 1.0
    return 0.5


def render_logo(src_path, tokens, max_w, max_h):
    src = Image.open(src_path).convert("RGBA")
    flat = Image.new("RGBA", src.size, (255, 255, 255, 255))
    flat.alpha_composite(src)
    flat = flat.convert("RGB")
    scale = min(max_w / flat.size[0], max_h / flat.size[1])
    new_size = (
        max(1, int(round(flat.size[0] * scale))),
        max(1, int(round(flat.size[1] * scale))),
    )
    try:
        resample = Image.Resampling.LANCZOS
    except AttributeError:
        resample = Image.LANCZOS
    small = flat.resize(new_size, resample)
    px = small.load()

    paper = 0.0
    dark = {True: 255.0, False: 255.0}
    for y in range(new_size[1]):
        for x in range(new_size[0]):
            rgb = px[x, y]
            lum = luminance(rgb)
            paper = max(paper, lum)
            cls = is_copper(rgb)
            dark[cls] = min(dark[cls], lum)

    cream = tokens["CREAM"]
    target = {True: tokens["COPPER"], False: tokens[RING_TOKEN]}
    out = Image.new("RGB", new_size, cream)
    dst = out.load()
    for y in range(new_size[1]):
        for x in range(new_size[0]):
            rgb = px[x, y]
            cls = is_copper(rgb)
            span = paper - dark[cls]
            if span < 1.0:
                continue
            t = (paper - luminance(rgb)) / span
            t = snap(max(0.0, min(1.0, t)))
            if t > 0.0:
                dst[x, y] = mix(cream, target[cls], t)
    return out


def compose(src_path, tokens):
    cream = tokens["CREAM"]
    ring = tokens[RING_TOKEN]
    logo = render_logo(src_path, tokens, 288, 118)

    canvas = Image.new("RGB", (WIDTH, HEIGHT), cream)
    ox = (WIDTH - logo.size[0]) // 2
    oy = 28
    canvas.paste(logo, (ox, oy))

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
                    draw[gx + col, ty + row] = ring
    return canvas


def index_image(img, palette):
    px = img.load()
    cache = {}
    indexed = []
    for y in range(HEIGHT):
        for x in range(WIDTH):
            rgb = px[x, y]
            idx = cache.get(rgb)
            if idx is None:
                idx = nearest_index(palette, rgb)
                cache[rgb] = idx
            indexed.append(idx)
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


def pack(src_path, tokens_path):
    tokens = load_tokens(tokens_path)
    palette = build_palette(tokens)
    img = compose(src_path, tokens)
    indexed = index_image(img, palette)
    rle = rle_encode(indexed)
    palette_bytes = b"".join(bytes(rgb) for rgb in palette)
    header = struct.pack(
        "<IHHHH I",
        MAGIC,
        len(palette),
        WIDTH,
        HEIGHT,
        0,
        len(rle),
    )
    if len(header) != HEADER_BYTES:
        raise SystemExit("splash header size mismatch")
    blob = header + palette_bytes + rle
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
        "--tokens",
        default=str(DEFAULT_TOKENS),
        help="PC palette-token table (default x86/kernel/palette.h)",
    )
    parser.add_argument(
        "--preview",
        help="optional host PNG preview; written only when requested",
    )
    args = parser.parse_args()

    blob, img = pack(pathlib.Path(args.logo), pathlib.Path(args.tokens))
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(blob)
    if args.preview:
        img.save(args.preview)
    print(
        "splash payload %d bytes (%d sectors) from %s, tokens %s"
        % (len(blob), len(blob) // 512, args.logo, args.tokens)
    )


if __name__ == "__main__":
    sys.exit(main())
