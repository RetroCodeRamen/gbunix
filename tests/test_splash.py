#!/usr/bin/env python3
"""TanuX boot splash in the instruction harness: ROM art, A semantics, skips.

Drives the joypad explicitly (splash_user=False). Run after python3 build.py.
"""
import json
from tests.test import CPU, sym, rom, P
from kernel.splash_art import BLOB, TILES, MAP, TILE_BYTES, MAP_BYTES, SPLASH_PALETTE, RESTORE_PALETTE
from kernel.splash import SETTLE

A, B, SELECT, START = 16, 32, 64, 128
LOOP = range(sym['splash_release'], sym['splash_done'])


def manual(buttons=0):
    c = CPU(); c.splash_user = False; c.buttons = buttons
    return c


def steps_in_loop(c, n):
    """Run n instructions; every one must stay inside the splash wait loop
    (including its joypad/LY reads), never reaching the LCD-off point."""
    for _ in range(n):
        assert c.pc in LOOP or c.pc >= sym['joy'] and c.pc < sym['joy'] + 40, hex(c.pc)
        c.step()
    assert c.m[0xff40] == 0x81


m = json.loads((P / 'dist' / 'ROM-MANIFEST.json').read_text())
assert m['splash_offset'] == m['font_offset'] + m['font_bytes']
assert m['splash_offset'] // 16384 == m['font_offset'] // 16384
assert m['splash_bytes'] == len(BLOB) and m['splash_tiles'] * 16 == TILE_BYTES
assert rom[m['splash_offset']:m['splash_offset'] + len(BLOB)] == BLOB
assert TILE_BYTES <= 2048 and TILES[:16] == bytes(16)
assert all(MAP[r * 32 + col] == 0 for r in range(18) for col in range(20, 32))

# Normal power-on: art in VRAM bank 0 at 9000h, map at 9800h, LCD on with
# signed tile data; the 8000h-8FFFh font is untouched.
c = manual(); c.until(sym['splash_release'])
font = bytes(c.m[0x8000:0x9000])
assert c.m[0xff40] == 0x81 and c.vbank == 0
assert bytes(c.m[0x9000:0x9000 + TILE_BYTES]) == TILES
assert bytes(c.m[0x9800:0x9800 + MAP_BYTES]) == MAP
assert c.rombank == 1, 'ROM bank 1 must own 4000h while waiting'
# No A: stays at the splash indefinitely (no timer bypass).
steps_in_loop(c, 200000)
# A press alone does not continue while held.
c.buttons = A; steps_in_loop(c, 50000)
before = c.m[0xc000:0xc030]
c.buttons = 0; c.until(sym['splash_done'], 200000)
assert c.m[0xff40] == 0x81
c.until(sym['splash_exit'])
assert c.m[0xff40] == 0 and c.rombank == 1
assert bytes(c.m[0x9000:0x9000 + TILE_BYTES]) == bytes(TILE_BYTES)
assert bytes(c.m[0x9800:0x9c00]) == bytes(1024)
assert bytes(c.m[0x8000:0x9000]) == font
assert c.m[0xc000:0xc030] == before, 'splash wrote kernel input/command state'
assert c.buttons == 0
print('PASS: splash art, map, indefinite wait, held press, release and exact VRAM restore')

# A held from power-on does not count: release, then a fresh press.
c = manual(A); c.until(sym['splash_release'])
steps_in_loop(c, 50000)
c.buttons = 0; steps_in_loop(c, 50000)   # release alone does not continue
c.buttons = A; steps_in_loop(c, 20000)
c.buttons = 0; c.until(sym['splash_exit'], 200000)
print('PASS: power-on held A needs release and a fresh press')

# Contact bounce: a release shorter than SETTLE frames restarts the count.
c = manual(); c.until(sym['splash_press'])  # initial release must be sampled first
c.buttons = A; steps_in_loop(c, 2000)
c.buttons = 0; c.until(sym['splash_frame'])
c.step()
c.buttons = A; steps_in_loop(c, 2000)    # bounced back down: still at splash
c.buttons = 0; c.until(sym['splash_exit'], 200000)
print('PASS: bounce restarts the', SETTLE, 'frame release window')

# One instruction count for a complete splash (press already released).
c = manual(); c.until(sym['splash'])
n = 0
while c.pc != sym['splash_press']:
    c.step(); n += 1
c.buttons = A; c.until(sym['splash_settle']); c.buttons = 0
while c.pc != sym['splash_done']:
    c.step()
k = 0
while c.pc != sym['splash_exit']:
    c.step(); k += 1
print('INFO: splash setup', n, 'instructions; teardown', k, 'instructions')

# Recovery chord (B) and Start+Select: no splash, nothing written to 9000h.
for chord, name in ((B, 'B recovery'), (START | SELECT, 'Start+Select factory')):
    c = manual(chord)
    seen = False
    for _ in range(3000000):
        if c.pc == sym['init_start']:
            break
        seen |= c.pc == sym['splash_release']
        c.step()
    else:
        raise AssertionError(name + ' did not reach init')
    assert not seen and c.m[0xff40] != 0x81 and bytes(c.m[0x9000:0x9000 + TILE_BYTES]) == bytes(TILE_BYTES), name
    assert (c.m[0xcb19] != 0) == (chord != B), (name, 'SAFE')
    print('PASS:', name, 'skips the splash')
