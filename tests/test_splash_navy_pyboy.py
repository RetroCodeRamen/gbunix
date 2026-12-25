#!/usr/bin/env python3
"""TanuX splash in mountain navy (owner change 2026-12-23), both profiles.

Pins the splash colours to literal values, independent of kernel/splash_art.py
(test_splash and test_splash_pyboy compare against that module, so they would
not notice the art drifting back to forest green):
  - PALETTE is cream 6BBE, copper 1D95, navy 28E1, deep navy 1480 (BGR555),
    never the pre-change forest 1D04 / deep green 0C82;
  - the double ring and the wordmark use the navy index, the leaf copper,
    the prompt deep navy;
  - both ROMs carry those palette bytes in the splash blob at the manifest
    offset, and PyBoy CGB palette RAM holds them while the splash waits;
  - contrast against the cream field (WCAG 2 relative luminance of the
    quantised colours) stays at least 7:1 for ring/wordmark and prompt.
Prints the measured ratios. This is an emulator check; it does not replace
the physical GBC look the owner still has to do (LCD tint and gamma differ).
Run after python3 build.py.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
from pyboy import PyBoy
from tools.capture_screenshots import splash_visible, tiles
from tools.version import VERSION
from kernel.splash_art import (PALETTE, IMAGE, TILE_BYTES, MAP_BYTES, CREAM, COPPER, NAVY, DEEP,
                               EMBLEM_X, EMBLEM_Y, EMBLEM, WORD_Y, PROMPT_ROW)

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = (0x6BBE, 0x1D95, 0x28E1, 0x1480)
FOREST = (0x1D04, 0x0C82)

# 1. Literal palette, no forest left.
assert PALETTE == EXPECTED, tuple(hex(v) for v in PALETTE)
assert not set(FOREST) & set(PALETTE)
print('PASS: splash palette is cream/copper/navy/deep navy', ' '.join('%04X' % v for v in PALETTE))

# 2. Which index each element uses.
cx = cy = EMBLEM / 2
ring = [IMAGE[EMBLEM_Y + y][EMBLEM_X + x] for y in range(EMBLEM) for x in range(EMBLEM)
        if 20.6 <= ((x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2) ** 0.5 < 23.6]
assert ring and set(ring) == {NAVY}, set(ring)
emblem = {IMAGE[EMBLEM_Y + y][EMBLEM_X + x] for y in range(EMBLEM) for x in range(EMBLEM)}
assert emblem == {CREAM, COPPER, NAVY}, emblem
word = {c for row in IMAGE[WORD_Y:PROMPT_ROW * 8] for c in row}
assert word == {CREAM, NAVY}, word
prompt = {c for row in IMAGE[PROMPT_ROW * 8:PROMPT_ROW * 8 + 8] for c in row}
assert prompt == {CREAM, DEEP}, prompt
print('PASS: ring and wordmark navy, leaf copper, prompt deep navy')


# 3. Contrast of the quantised colours against cream.
def lum(v):
    out = []
    for s in (v & 31, v >> 5 & 31, v >> 10 & 31):
        c = (s << 3 | s >> 2) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = out
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b):
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


ratios = {name: round(ratio(PALETTE[CREAM], PALETTE[i]), 2) for name, i in
          (('copper', COPPER), ('navy', NAVY), ('deep', DEEP))}
assert ratios['navy'] >= 7 and ratios['deep'] >= 7, ratios
print('PASS: contrast on cream', ratios)

# 4. ROM bytes and live CGB palette RAM, both profiles.
manifest = json.loads((ROOT / 'dist' / 'ROM-MANIFEST.json').read_text())
pal_off = manifest['splash_offset'] + TILE_BYTES + MAP_BYTES
want = b''.join(v.to_bytes(2, 'little') for v in EXPECTED)


def bg_palette0(g):
    old = g.memory[0xff68]
    out = []
    for i in range(8):
        g.memory[0xff68] = i
        out.append(g.memory[0xff69])
    g.memory[0xff68] = old
    return tuple(out[i] | out[i + 1] << 8 for i in (0, 2, 4, 6))


with TemporaryDirectory() as td:
    for profile in ('', '-32k'):
        src = ROOT / 'dist' / ('gbunix-' + VERSION + profile + '.gbc')
        assert src.read_bytes()[pal_off:pal_off + 8] == want, profile
        f = Path(td) / ('cart' + profile + '.gbc')
        shutil.copyfile(src, f)
        g = PyBoy(str(f), window='null', cgb=True, sound_emulated=False)
        g.set_emulation_speed(0)
        try:
            n = 0
            while not splash_visible(g):
                g.tick(1, False); n += 1
                assert n < 600, tiles(g)
            g.tick(3, False)
            assert splash_visible(g) and bg_palette0(g) == EXPECTED, tuple(hex(v) for v in bg_palette0(g))
        finally:
            g.stop(save=False)
        print('PASS: %s ROM splash palette bytes and PyBoy palette RAM are navy' % (profile[1:] or '128k'))
