"""Files > preview > Paint save feedback on the real CGB ROM in PyBoy, both
SRAM profiles, no mocks.

Paint exits 0 after both a save (Start then A) and a quit (Start then B),
so Files compares a fingerprint of the chosen file taken before and after
the launch, as it does for Edit. /home/pic.gfx is seeded as a valid 68-byte
GBP1 file (blank art: tone 3 everywhere).

(a) Desk > Places > Home > Files, select pic.gfx, Open: the preview says
    "GBP1 icon" and offers Paint. Paint, one ink pixel at (7, 7), Start
    then A: Files is back at /home with " Saved" on row 16; Refresh clears
    it;
(b) Paint again, ink (8, 7), Start then B: no Saved, file unchanged;
(c) Paint again, Start then A with no change: no Saved (same bytes);
(e) Edit note.txt from the same session still shows Saved (Edit path
    unchanged); then Close -> Desk -> System > Exit to shell. pic.gfx is
    68 bytes, GBP1, with only pixel (7, 7) inked; note.txt is "aabc".

(d) The requested failure case cannot be built: overwriting a 68-byte
    block-backed file needs no free block, because the bounded replacement
    (gb_replace_if, A6) reuses the old head block (docs/DURABILITY.md step 3;
    tests/test_replace.py replaces a chained file on a full pool). So this
    session records that fact instead of faking a "Save failed!": with
    every block allocated, ink, Start then A must save (no "Save failed!"
    footer), Files shows Saved, and pic.gfx holds the new pixel."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test import CPU, P, sym
from kernel.state import TERMINAL_PID, STACK_FAULT
from tools.capture_screenshots import wait, tiles, tap, type_command, shell_has
from tools.save_tool import import_file, inspect, capacity, MAP

DESK = b'\x02Apps Places System'
REFRESH = (76, 108)          # browser row 13, columns 7-12
BLANK = b'GBP1' + b'\xff' * 64
# Pixel (7, 7) set to ink 0: tile 0, row 7 is bitmap bytes 14 and 15,
# bit 0 (mask 1) cleared in both planes.
BITMAP = bytearray(b'\xff' * 64)
BITMAP[14] = BITMAP[15] = 0xfe
INKED = b'GBP1' + bytes(BITMAP)
FAILED = b'Save failed! ST Menu'


def row(g, n):
    a = 0x9c00 + 32 * n
    return bytes(g.memory[0, a:a + 20])


def xy(g):
    return g.memory[0xfe01] - 8, g.memory[0xfe00] - 16


def screen(g, pid, title):
    wait(g, lambda: g.memory[TERMINAL_PID] == pid and g.memory[0xff40] & 8
         and row(g, 0).strip().startswith(title), str(title))
    g.tick(35, False)
    assert not g.memory[STACK_FAULT]


def text(g, pid, marker):
    wait(g, lambda: g.memory[TERMINAL_PID] == pid and not g.memory[0xff40] & 8
         and marker in tiles(g), repr(marker))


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


def choose(g, name):
    for i in range(4, 13):
        if row(g, i).strip() == name:
            click(g, 20, 8 * i + 4)
            assert row(g, 14).strip() == name
            return
    raise AssertionError(name)


def poll(g, polls, what):
    polls.clear()
    wait(g, lambda: bool(polls), what)


def in_files(g):
    """Back in the same Files browser at /home; returns the status row."""
    screen(g, 3, b'Files')
    assert row(g, 2).strip() == b'/home', row(g, 2)
    return row(g, 16).strip()


def paint(g):
    """Files -> pic.gfx -> Open -> preview (GBP1 icon) -> Paint."""
    choose(g, b'pic.gfx'); click(g, 38, 124)  # Open -> preview
    screen(g, 4, b'File preview')
    assert b'GBP1 icon' in row(g, 2), row(g, 2)
    assert b'Paint' in row(g, 15)[:10], row(g, 15)
    click(g, 38, 124)                           # Paint (fileview action 13)
    screen(g, 4, b'PAINT')


def save_after_paint(g):
    """Start then A; Paint must exit rather than show Save failed!."""
    tap(g, 'start'); tap(g, 'a')
    wait(g, lambda: row(g, 17) == FAILED or (
        g.memory[TERMINAL_PID] == 3 and g.memory[0xff40] & 8
        and row(g, 0).strip().startswith(b'Files')), 'Paint exit or Save failed')
    assert row(g, 17) != FAILED, 'overwriting pic.gfx needed a free block'


def edit(g, polls, name, keys):
    """Files -> preview -> Edit, then key presses."""
    choose(g, name); click(g, 38, 124)          # Open -> preview
    screen(g, 4, b'File preview')
    click(g, 38, 124)                           # Edit
    text(g, 4, b'EDIT')
    for key in keys:
        poll(g, polls, 'editor accepting %s' % (key,))
        g.button(key, 8)
        g.tick(30, False)


def to_files(g):
    wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'shell')
    g.tick(30, False); type_command(g, 'desk'); screen(g, 2, DESK)
    click(g, 64, 4); click(g, 66, 20)           # Places > Home
    status = in_files(g)
    assert status == b'', status


def leave(g):
    click(g, 137, 4); screen(g, 2, DESK)        # Close Files -> Desk
    click(g, 124, 4); click(g, 90, 52)          # System > Exit to shell
    text(g, 1, b'G-Shell')
    assert not g.memory[STACK_FAULT]


def round_trips(g, polls):
    to_files(g)
    paint(g)                                    # (a) ink, save
    tap(g, 'a')                                 # ink 0 at (7, 7)
    save_after_paint(g)
    status = in_files(g)
    assert status == b'Saved', status
    click(g, *REFRESH)                          # one-shot: next listing clears it
    status = in_files(g)
    assert status == b'', status
    paint(g)                                    # (b) ink, quit
    tap(g, 'right'); tap(g, 'a')                # ink 0 at (8, 7)
    tap(g, 'start'); tap(g, 'b')
    status = in_files(g)
    assert status == b'', status
    paint(g)                                    # (c) same bytes saved
    save_after_paint(g)
    status = in_files(g)
    assert status == b'', status
    edit(g, polls, b'note.txt', ('a', 'start'))  # (e) Edit path unchanged
    status = in_files(g)
    assert status == b'Saved', status
    leave(g)


def full_pool(g, polls):
    to_files(g)
    paint(g)                                    # (d) every block allocated
    tap(g, 'a')
    save_after_paint(g)                         # no block needed: it saves
    status = in_files(g)
    assert status == b'Saved', status
    leave(g)


def run(td, suffix, save, case):
    rom = td / ('filespaint%s.gbc' % suffix)
    rom.write_bytes((P / (('dist/gbunix-'+_TV+'%s.gbc') % suffix)).read_bytes())
    ram = Path(str(rom) + '.ram')
    ram.write_bytes(save)
    g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
    g.set_emulation_speed(0)
    polls = []
    g.hook_register(sym['term_poll'] // 16384, sym['term_poll'], lambda _: polls.append(1), None)
    try:
        case(g, polls)
        # Let init settle so the next boot of this save is not safe mode.
        wait(g, lambda: g.memory[TERMINAL_PID] == 1, 'shell foreground')
    finally:
        g.stop(save=True)
    entries, _, errors = inspect(ram.read_bytes())
    assert not errors, errors
    return {n.encode(): d for n, owner, d in entries.values() if owner == 4}


def profile(blank, suffix):
    data = bytearray(blank[:32768] if suffix else blank)
    if suffix:
        data[6] = 49
    assert not inspect(data)[2]
    return data


def exhaust(s):
    """Fill every free data block with pool files (at most 130 blocks each)."""
    k = 0
    while True:
        free = sum(1 for i in range(1, capacity(s) + 1) if not s[MAP + i - 1])
        if not free:
            return s
        n = min(free, 130)
        s = import_file(s, 'pool%d' % k, b'x' * (n * 504)); k += 1


blank = CPU().boot().sram
with TemporaryDirectory() as td:
    td = Path(td)
    for suffix in ('', '-32k'):
        label = suffix or '128k'
        save = import_file(profile(blank, suffix), 'pic.gfx', BLANK)
        files = run(td, suffix, import_file(save, 'note.txt', b'abc'), round_trips)
        art = files.get(b'pic.gfx')
        assert art == INKED and len(art) == 68 and art[:4] == b'GBP1', art
        assert files[b'note.txt'] == b'aabc', files.get(b'note.txt')
        print('PASS Files > Paint: Saved, cleared, quit and same-bytes save silent; Edit still Saved',
              label, flush=True)
        files = run(td, suffix, exhaust(bytearray(save)), full_pool)
        assert files[b'pic.gfx'] == INKED, files.get(b'pic.gfx')
        print('PASS Files > Paint on a full pool: overwrite needs no block, saved and reported',
              label, flush=True)
