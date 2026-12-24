"""TanuX boot splash art: 160x144 CGB pixel art, built deterministically.

The artwork is adapted from the approved docs/assets/tanux-logo.png for the
Game Boy LCD: a double ring with a copper leaf, the forward-leaning TanuX
wordmark and the prompt rendered with the system's own 5x7 font. It is
described as geometry and small shape tables rather than converted from the
PNG, so the result is reviewable, reproducible and needs no image libraries.

Output (BLOB) is copied by the fixed-ROM splash routine from the banked
boot-font bank:
  TILE_BYTES  2bpp tile patterns for VRAM 9000h (signed tile indices 0..127)
  MAP_BYTES   18 rows x 32 tile indices for BG map 9800h (columns 20..31 blank)
  8 bytes     splash BG palette 0
  8 bytes     shell BG palette 0, restored after the splash
"""
import math
from kernel.font import G

W, H = 160, 144
CREAM, COPPER, NAVY, DEEP = 0, 1, 2, 3


def rgb(r, g, b):
    """24-bit sRGB reference -> CGB BGR555."""
    return (r >> 3) | (g >> 3) << 5 | (b >> 3) << 10


# Brand references (docs/BRANDING.md, owner change 2026-12-23): ring and
# wordmark use the GUI guide's mountain navy #0B3F56, the copper leaf #AD673B
# and the cream field are unchanged. CGB colours are 15-bit; the quantised
# BGR555 values (and their rendered 24-bit equivalents) are:
#   cream  F4ECD4 -> 6BBE (F7EFD6)   copper AD673B -> 1D95 (AD6339)
#   navy   0B3F56 -> 28E1 (083952)   deep   06222F -> 1480 (002129)
PALETTE = (rgb(0xF4, 0xEC, 0xD4),  # cream paper
           rgb(0xAD, 0x67, 0x3B),  # copper leaf
           rgb(0x0B, 0x3F, 0x56),  # mountain navy ring and wordmark
           rgb(0x06, 0x22, 0x2F))  # deep navy prompt text
# Shell palette 0 from kernel/color.py; build_splash asserts it matches.
SHELL_PALETTE0 = (0x77ff, 0x4ed5, 0x2529, 0x0c83)
PROMPT = 'PRESS A TO START'

# Layout, in LCD pixels.
EMBLEM_X, EMBLEM_Y, EMBLEM = 56, 16, 48
WORD_Y = 72
PROMPT_ROW = 15


def _emblem(img):
    c = EMBLEM / 2
    # Leaf frame: base B, unit axis toward the upper-right tip, normal N.
    ax, ay = 1 / math.sqrt(2), -1 / math.sqrt(2)
    nx, ny = -ay, ax
    length, half = 29.0, 8.5
    bx, by = 25.0 - 13.5 * ax, 23.5 - 13.5 * ay
    for y in range(EMBLEM):
        for x in range(EMBLEM):
            px, py = x + 0.5, y + 0.5
            dx, dy = px - c, py - c
            r = math.hypot(dx, dy)
            ang = math.degrees(math.atan2(-dy, dx)) % 360
            colour = None
            if 20.6 <= r < 23.6:
                colour = NAVY
            elif 17.2 <= r < 18.4 and not (28 <= ang <= 64 or 206 <= ang <= 246):
                colour = NAVY
            u = (px - bx) * ax + (py - by) * ay
            v = (px - bx) * nx + (py - by) * ny
            if -6.5 <= u < 0 and abs(v) <= 1.0:
                colour = COPPER  # stem
            elif 0 <= u <= length:
                t = u / length
                w = half * t ** 0.8 * (1 - t) / 0.2897
                if 0.12 < t < 0.86:
                    w -= 1.5 * (1 - (u / 6.0) % 1.0)  # forward-pointing teeth
                av = abs(v)
                if w - 2.1 < av <= w:
                    colour = COPPER  # outline
                elif av <= w and av <= 0.75 and u <= length - 3:
                    colour = COPPER  # midrib
                elif av <= w - 1.4:
                    for u0 in (7.0, 13.0, 19.0):
                        if u >= u0 and abs(av - (u - u0) * 1.1) <= 0.6:
                            colour = COPPER  # side veins
            if colour is not None:
                img[EMBLEM_Y + y][EMBLEM_X + x] = colour


def _letters():
    """Upright 24-pixel-high heavy letters as (x0, set of (x, y))."""
    def rect(s, x0, x1, y0, y1):
        s.update((x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1))

    t = set(); rect(t, 0, 21, 0, 4); rect(t, 8, 13, 5, 23)
    a = set(); rect(a, 1, 15, 8, 11); rect(a, 11, 15, 8, 23); rect(a, 0, 15, 14, 16)
    rect(a, 0, 4, 14, 23); rect(a, 0, 15, 20, 23); a -= {(15, 8), (0, 23)}
    n = set(); rect(n, 0, 4, 8, 23); rect(n, 0, 14, 8, 12); rect(n, 10, 14, 8, 23); n.discard((14, 8))
    u = set(); rect(u, 0, 4, 8, 23); rect(u, 10, 14, 8, 23); rect(u, 0, 14, 19, 23); u.discard((0, 23))
    xs = set()
    for y in range(24):
        f = y / 23
        for px in range(22):
            if abs(px - (3 + 15 * f)) <= 3.2 or abs(px - (18 - 15 * f)) <= 3.2:
                xs.add((px, y))
    # The distinctive cut: a slit that detaches the upper-right arm.
    xs -= {(px, 8) for px in range(12, 22)}
    return [(0, t), (24, a), (42, n), (59, u), (76, xs)]


def _wordmark(img):
    letters = _letters()
    width = max(x0 + max(p[0] for p in s) for x0, s in letters) + 1 + 23 // 3
    left = (W - width) // 2
    for x0, shape in letters:
        for x, y in shape:
            img[WORD_Y + y][left + x0 + x + (23 - y) // 3] = NAVY


def _prompt(img):
    col = (20 - len(PROMPT)) // 2
    for i, ch in enumerate(PROMPT):
        rows = G.get(ch, [0] * 7)
        for r, bits in enumerate(rows):
            for b in range(5):
                if bits >> (4 - b) & 1:
                    img[PROMPT_ROW * 8 + 1 + r][(col + i) * 8 + 1 + b] = DEEP


def image():
    img = [[CREAM] * W for _ in range(H)]
    _emblem(img)
    _wordmark(img)
    _prompt(img)
    return img


def _encode(img, tx, ty):
    out = bytearray()
    for y in range(8):
        lo = hi = 0
        for x in range(8):
            c = img[ty * 8 + y][tx * 8 + x]
            lo |= (c & 1) << (7 - x)
            hi |= (c >> 1 & 1) << (7 - x)
        out += bytes((lo, hi))
    return bytes(out)


def build():
    img = image()
    index = {bytes(16): 0}  # tile 0 is blank cream paper
    order = [bytes(16)]
    tilemap = bytearray(18 * 32)
    for ty in range(18):
        for tx in range(20):
            pat = _encode(img, tx, ty)
            if pat not in index:
                index[pat] = len(order)
                order.append(pat)
            tilemap[ty * 32 + tx] = index[pat]
    assert len(order) <= 128, len(order)  # signed indices 0..127 -> 9000h..97FFh
    tiles = b''.join(order)
    pal = b''.join(v.to_bytes(2, 'little') for v in PALETTE)
    shell = b''.join(v.to_bytes(2, 'little') for v in SHELL_PALETTE0)
    return img, tiles, bytes(tilemap), pal, shell


IMAGE, TILES, MAP, SPLASH_PALETTE, RESTORE_PALETTE = build()
TILE_COUNT = len(TILES) // 16
TILE_BYTES = len(TILES)
MAP_BYTES = len(MAP)
BLOB = TILES + MAP + SPLASH_PALETTE + RESTORE_PALETTE
assert TILE_BYTES % 16 == 0 and MAP_BYTES == 576 and len(BLOB) == TILE_BYTES + MAP_BYTES + 16


def png(path, scale=1):
    """Host-side preview of the exact composed image (not an emulator capture)."""
    import struct, zlib
    rgb24 = []
    for v in PALETTE:
        r, g, b = v & 31, v >> 5 & 31, v >> 10 & 31
        rgb24.append((r << 3 | r >> 2, g << 3 | g >> 2, b << 3 | b >> 2))
    raw = bytearray()
    for row in IMAGE:
        line = bytearray([0])
        for c in row:
            line += bytes(rgb24[c]) * scale
        raw += bytes(line) * scale
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
    hdr = struct.pack('>IIBBBBB', W * scale, H * scale, 8, 2, 0, 0, 0)
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', hdr) + chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + chunk(b'IEND', b''))


if __name__ == '__main__':
    import sys
    if len(sys.argv) > 1:
        png(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    print('tiles', TILE_COUNT, 'tile_bytes', TILE_BYTES, 'map_bytes', MAP_BYTES, 'blob_bytes', len(BLOB))
