"""C-043 palette tokens (docs/contract/GUI-GUIDE.md section 3) on the GBC.

Static part, from the sources:
- `c_sdk/sdcc/gfx.h` defines every GFX_PAL_* token and `ui.h` maps the
  control roles onto them (UI_NORMAL/UI_DISABLED cream, UI_ACTIVE navy,
  UI_PANEL mountain).
- Each token's GBC rendering in `kernel/color.py` PALETTES keeps the
  guide's role: the palette's field colour (0), and for cream also the
  border and text colours (1-3), is nearer to that token's reference value
  than to any other guide token. Copper shares the accent-tasks palette
  on the GBC, so copper is checked with accent-tasks set aside. Text
  (colour 3) stands out from the field.

PyBoy part, real CGB ROM, both SRAM profiles, no mocks: after `desk` the
BG palette RAM holds exactly PALETTES, and the Desk attribute map uses the
tokens: leaf and panel edges cream graphics, menu titles cream, Desk
button navy, the focused icon label navy and the others mountain, each
icon in its app accent; System > About Desk has a navy title, copper X and
a mountain footer. Then System > Exit to shell."""
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test import CPU, P
from kernel.color import PALETTES
from kernel.state import TERMINAL_PID, STACK_FAULT
from tools.capture_screenshots import wait, tiles, tap, type_command, shell_has
from tools.save_tool import inspect
from tools.version import VERSION

SDK = P / 'c_sdk' / 'sdcc'
DESK = b'\x02Apps Places System'


def defines(text, prefix):
    raw = dict(re.findall(r'#define (%s\w*) (\w+)' % prefix, text))
    out = {}
    for name, value in raw.items():
        while not value.isdigit():
            value = raw.get(value) or out[value]
        out[name] = int(value)
    return out


gfx = (SDK / 'gfx.h').read_text()
TOK = defines(gfx, 'GFX_PAL_')
TILE = int(re.search(r'#define GFX_TILE (\d+)', gfx).group(1))
NEED = {'CREAM', 'NAVY', 'MOUNTAIN', 'COPPER', 'ACCENT_PAINT', 'ACCENT_NOTES', 'ACCENT_TASKS'}
assert {'GFX_PAL_' + n for n in NEED} <= set(TOK), sorted(TOK)
T = {n: TOK['GFX_PAL_' + n] for n in NEED}
assert all(0 <= v < len(PALETTES) == 8 for v in T.values()), T
ui = {k: v for k, v in re.findall(r'#define (UI_\w+) (GFX_PAL_\w+)', (SDK / 'ui.h').read_text())}
assert ui == {'UI_NORMAL': 'GFX_PAL_CREAM', 'UI_ACTIVE': 'GFX_PAL_NAVY', 'UI_PANEL': 'GFX_PAL_MOUNTAIN',
              'UI_DISABLED': 'GFX_PAL_CREAM'}, ui

# Guide reference values, parsed from the palette table.
guide = {}
for names, values in re.findall(r'^\| (`[a-z-]+`.*?) \| (`#[0-9A-F]{6}`.*?) \|',
                                (P / 'docs' / 'contract' / 'GUI-GUIDE.md').read_text(), re.M):
    for n, v in zip(re.findall(r'`([a-z-]+)`', names), re.findall(r'#([0-9A-F]{6})', values)):
        guide[n] = tuple(int(v[i:i + 2], 16) * 31 / 255 for i in (0, 2, 4))
assert set(guide) == {'cream', 'ink', 'copper', 'navy', 'border-light', 'border-dark',
                      'accent-paint', 'accent-notes', 'accent-tasks'}, sorted(guide)


def rgb(v):
    return v & 31, v >> 5 & 31, v >> 10 & 31


def nearest(c, skip=()):
    d = {n: sum((a - b) ** 2 for a, b in zip(c, g)) for n, g in guide.items() if n not in skip}
    return min(d, key=d.get)


def luma(c):
    return .299 * c[0] + .587 * c[1] + .114 * c[2]


ROLE = [('CREAM', 0, 'cream', ()), ('CREAM', 1, 'border-light', ()), ('CREAM', 2, 'border-dark', ()),
        ('CREAM', 3, 'ink', ()), ('NAVY', 0, 'navy', ()), ('MOUNTAIN', 0, 'navy', ()),
        ('ACCENT_NOTES', 0, 'accent-notes', ()), ('ACCENT_PAINT', 0, 'accent-paint', ()),
        ('ACCENT_TASKS', 0, 'accent-tasks', ()), ('COPPER', 0, 'copper', ('accent-tasks',))]
for token, index, want, skip in ROLE:
    c = rgb(PALETTES[T[token]][index])
    got = nearest(c, skip)
    assert guide[got] == guide[want], (token, index, c, got, want)
for token in NEED:
    pal = PALETTES[T[token]]
    assert abs(luma(rgb(pal[3])) - luma(rgb(pal[0]))) >= 12, (token, pal)
print('PASS: C-043 palette tokens in gfx.h/ui.h; GBC renderings keep the guide roles', flush=True)

ART, SCENE = TILE | T['CREAM'], TILE | T['MOUNTAIN']
ICONS = {TILE | T['ACCENT_PAINT'], TILE | T['ACCENT_NOTES'], TILE | T['ACCENT_TASKS']}


def row(g, n, bank=0):
    a = 0x9c00 + 32 * n
    return bytes(g.memory[bank, a:a + 20])


def bg_palettes(g):
    old = g.memory[0xff68]
    out = []
    for i in range(64):
        g.memory[0xff68] = i
        out.append(g.memory[0xff69])
    g.memory[0xff68] = old
    return [tuple(out[p * 8 + i] | out[p * 8 + i + 1] << 8 for i in (0, 2, 4, 6)) for p in range(8)]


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


def check_desk(g):
    assert bg_palettes(g) == [tuple(p) for p in PALETTES], bg_palettes(g)
    top, bottom = row(g, 0, 1), row(g, 17, 1)
    assert top[0] == ART and set(top[1:]) == {T['CREAM']}, top
    assert set(bottom[:7]) == {T['NAVY']} and set(bottom[7:]) == {T['CREAM']}, bottom
    assert set(row(g, 1, 1)) == {ART} and set(row(g, 16, 1)) == {ART}
    seen = set()
    for n in range(2, 16):
        a = row(g, n, 1)
        if n in (5, 9, 13):          # icon labels, columns 1-5; pointer on Paint
            assert set(a[1:6]) == {T['NAVY'] if n == 5 else T['MOUNTAIN']}, (n, a)
            a = a[:1] + a[6:]
        seen |= set(a)
    assert seen <= {ART, SCENE} | ICONS and ICONS <= seen and SCENE in seen, sorted(seen)


def check_about(g):
    assert b'About Desk' in row(g, 3)
    title, foot = row(g, 3, 1), row(g, 9, 1)
    assert set(title[2:16]) == {T['NAVY']} and set(title[16:18]) == {T['COPPER']}, title
    assert set(foot[2:18]) == {T['MOUNTAIN']}, foot
    for n in range(4, 9):
        assert set(row(g, n, 1)[2:18]) == {T['CREAM']}, (n, row(g, n, 1))


def session(g):
    wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'shell')
    g.tick(30, False); type_command(g, 'desk'); desk_screen(g)
    check_desk(g)
    click(g, 124, 4); click(g, 90, 36)          # System > About Desk
    check_about(g)
    tap(g, 'b'); g.tick(35, False)
    assert g.memory[TERMINAL_PID] == 2 and b'About Desk' not in row(g, 3)
    click(g, 124, 4); click(g, 90, 52)          # System > Exit to shell
    wait(g, lambda: g.memory[TERMINAL_PID] == 1 and not g.memory[0xff40] & 8
         and b'G-Shell' in tiles(g), 'G-Shell')
    assert not g.memory[STACK_FAULT]


blank = CPU().boot().sram
with TemporaryDirectory() as td:
    td = Path(td)
    for suffix in ('', '-32k'):
        label = suffix or '128k'
        rom = td / ('tokens%s.gbc' % suffix)
        rom.write_bytes((P / ('dist/gbunix-%s%s.gbc' % (VERSION, suffix))).read_bytes())
        data = bytearray(blank[:32768] if suffix else blank)
        if suffix:
            data[6] = 49
        assert not inspect(data)[2]
        Path(str(rom) + '.ram').write_bytes(data)
        g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
        g.set_emulation_speed(0)
        try:
            session(g)
        finally:
            g.stop(save=False)
        print('PASS: C-043 Desk palette RAM and token attributes, About card, Exit', label, flush=True)
