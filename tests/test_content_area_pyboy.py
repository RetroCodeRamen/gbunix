"""C-051 content area query (C-043 item 4, first part) on the GBC.

Static part, from the sources:
- `c_sdk/sdcc/gfx.h` defines GFX_AREA_W/H/COLS/ROWS and `gfx_area(what)`,
  and the macro evaluates to 160 x 144 pixels and 20 x 18 cells (the whole
  Game Boy canvas, W = 8 * COLS, H = 8 * ROWS).
- `mouse.h` clamps the pointer through gfx_area, with no 159/143 literal.
- `lib/ui_session.c` centres the pointer through gfx_area (80, 72).
- `desk.c` writes its About and Tasks hit boxes in cells (PX(c)), with no
  raw pixel literals left on those lines.

PyBoy part, real CGB ROM, both SRAM profiles, no mocks: the hit boxes keep
their exact edges. System > About Desk stays open for clicks just outside
the X (127,24), the B Back row (15,72) and (144,79), and closes on the
first pixel inside: (128,24), (16,72) and (143,79). The lower panel Tasks
shortcut ignores (55,140), (112,140) and (60,131) and opens GBTop at
(56,132) and (111,143). B returns to Desk, then System > Exit to shell."""
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test import CPU, P
from kernel.state import TERMINAL_PID, STACK_FAULT
from tools.capture_screenshots import wait, tiles, tap, type_command, shell_has
from tools.save_tool import inspect
from tools.version import VERSION

SDK = P / 'c_sdk' / 'sdcc'
DESK = b'\x02Apps Places System'

gfx = (SDK / 'gfx.h').read_text()
area = dict((k, int(v)) for k, v in re.findall(r'#define (GFX_AREA_\w+) (\d+)', gfx))
assert set(area) == {'GFX_AREA_W', 'GFX_AREA_H', 'GFX_AREA_COLS', 'GFX_AREA_ROWS'}, area
body = re.search(r'#define gfx_area\(what\) (.+)', gfx).group(1).strip()
CHAIN = re.findall(r'\(what\)==(\w+)\?(\d+)u?:', body)
TAIL = int(re.search(r':(\d+)u?\)$', body).group(1))
assert len(CHAIN) == 3, body


def gfx_area(what):
    # Evaluate the C conditional chain a?b:c?d:e for one selector value.
    for sel, val in CHAIN:
        if area[sel] == what:
            return int(val)
    return TAIL


def code(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


size = {n: gfx_area(area['GFX_AREA_' + n]) for n in ('W', 'H', 'COLS', 'ROWS')}
assert size == {'W': 160, 'H': 144, 'COLS': 20, 'ROWS': 18}, size
assert size['W'] == 8 * size['COLS'] and size['H'] == 8 * size['ROWS'], size

mouse = (SDK / 'mouse.h').read_text()
assert '#include "gfx.h"' in mouse and 'gfx_area(GFX_AREA_W)' in mouse and 'gfx_area(GFX_AREA_H)' in mouse
assert not re.search(r'\b(159|143)\b', code(mouse)), 'pointer clamp literal in mouse.h'
session = (SDK / 'lib' / 'ui_session.c').read_text()
assert 'gb_mouse_x=gfx_area(GFX_AREA_W)/2' in session and 'gb_mouse_y=gfx_area(GFX_AREA_H)/2' in session
desk = (SDK / 'desk.c').read_text()
assert '#define PX(c) ((c)*8)' in desk
for line in code(desk).splitlines():
    if 'GB_POINTER_PRIMARY)&&x>=' in line or 'action=2;break;' in line:
        assert 'PX(' in line and not re.search(r'[<>]=?\d', line), line
print('PASS: C-051 gfx_area 160x144 / 20x18; mouse clamp, GBUI centre and Desk hit boxes use it',
      flush=True)


def row(g, n, bank=0):
    a = 0x9c00 + 32 * n
    return bytes(g.memory[bank, a:a + 20])


def xy(g):
    return g.memory[0xfe01] - 8, g.memory[0xfe00] - 16


def point(g, x, y):
    for axis, value in enumerate((x, y)):
        for _ in range(36):
            d = value - xy(g)[axis]
            if not d:
                break
            n = min(abs(d), 8)
            g.button(('left', 'right', 'up', 'down')[axis * 2 + (d > 0)], n)
            g.tick(n + 4, False)
        assert xy(g)[axis] == value, (xy(g), x, y)


def click(g, x, y):
    point(g, x, y); tap(g, 'a'); g.tick(35, False)


def desk_screen(g):
    wait(g, lambda: g.memory[TERMINAL_PID] == 2 and g.memory[0xff40] & 8
         and row(g, 0).startswith(DESK), 'Desk')
    g.tick(35, False)
    assert not g.memory[STACK_FAULT]


def about_open(g):
    return g.memory[TERMINAL_PID] == 2 and b'About Desk' in row(g, 3)


def open_about(g):
    click(g, 124, 4); click(g, 90, 36)          # System > About Desk
    assert about_open(g), row(g, 3)


def about_edges(g):
    for outside, inside in (([(127, 24), (15, 72)], (128, 24)), ([(144, 79)], (143, 79)), ([], (16, 72))):
        open_about(g)
        for x, y in outside:
            click(g, x, y)
            assert about_open(g), ('About closed at', x, y)
        click(g, *inside)
        assert not about_open(g), ('About still open at', inside)
        desk_screen(g)


def tasks_edges(g):
    for x, y in ((55, 140), (112, 140), (60, 131)):
        click(g, x, y)
        assert g.memory[TERMINAL_PID] == 2 and row(g, 0).startswith(DESK), ('Tasks opened at', x, y)
    for x, y in ((56, 132), (111, 143)):
        click(g, x, y)
        wait(g, lambda: g.memory[TERMINAL_PID] == 3 and not g.memory[0xff40] & 8
             and b'GBTOP' in tiles(g), 'GBTop from Tasks at %d,%d' % (x, y))
        g.button('b', 60); g.tick(100, False)
        desk_screen(g)


def run(g):
    wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'shell')
    g.tick(30, False); type_command(g, 'desk'); desk_screen(g)
    about_edges(g)
    tasks_edges(g)
    click(g, 124, 4); click(g, 90, 52)          # System > Exit to shell
    wait(g, lambda: g.memory[TERMINAL_PID] == 1 and not g.memory[0xff40] & 8
         and b'G-Shell' in tiles(g), 'G-Shell')
    assert not g.memory[STACK_FAULT]


blank = CPU().boot().sram
with TemporaryDirectory() as td:
    td = Path(td)
    for suffix in ('', '-32k'):
        label = suffix or '128k'
        rom = td / ('area%s.gbc' % suffix)
        rom.write_bytes((P / ('dist/gbunix-%s%s.gbc' % (VERSION, suffix))).read_bytes())
        data = bytearray(blank[:32768] if suffix else blank)
        if suffix:
            data[6] = 49
        assert not inspect(data)[2]
        Path(str(rom) + '.ram').write_bytes(data)
        g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
        g.set_emulation_speed(0)
        try:
            run(g)
        finally:
            g.stop(save=False)
        print('PASS: C-051 Desk About and Tasks hit-box edges in cells, Exit', label, flush=True)
