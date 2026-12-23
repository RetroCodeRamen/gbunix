"""Desk > Apps > Paint outcome on the real CGB ROM in PyBoy, both SRAM
profiles, no mocks.

Paint exits 0 after both a save (Start then A) and a quit (Start then B),
so Desk compares a fingerprint of /home/paint.gfx taken before and after
the launch, as for Notes. Row 17 after Paint returns:

(a) paint.gfx absent, one ink pixel, Start then A: "Picture saved", pointer
    unmoved, and paint.gfx is a 68-byte GBP1 file holding that pixel;
(b) reopen, ink another pixel, Start then B: no notice, file unchanged;
(c) reopen, Start then A with no change: no notice (same bytes);
(d) every block allocated, paint.gfx absent: Paint shows "Save failed!",
    then Start then B quits; no notice and no file is created;
(e) a malformed 68-byte non-GBP1 paint.gfx: Paint refuses it with status 2
    and Desk shows "Picture not saved"; the file is unchanged.
Each session ends with System > Exit to shell."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test import CPU, P
from kernel.state import TERMINAL_PID, STACK_FAULT
from tools.capture_screenshots import wait, tiles, tap, type_command, shell_has
from tools.save_tool import import_file, inspect, capacity, MAP

DESK = b'\x02Apps Places System'
PAINT_AT = (20, 20)          # Apps menu, first entry
IDLE = b' Desk'              # row 17 with no notice
# Blank art (tone 3 everywhere) with pixel (7, 7) set to ink 0: tile 0,
# row 7 is bitmap bytes 14 and 15, bit 0 (mask 1) cleared in both planes.
BITMAP = bytearray(b'\xff' * 64)
BITMAP[14] = BITMAP[15] = 0xfe
SAVED = b'GBP1' + bytes(BITMAP)
MALFORMED = b'XXXX' + b'\xff' * 64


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


def launch(g):
    click(g, 20, 4); click(g, *PAINT_AT)       # Apps > Paint


def open_paint(g):
    launch(g)
    screen(g, 3, b'PAINT')


def back_on_desk(g):
    screen(g, 2, DESK)
    assert xy(g) == PAINT_AT, xy(g)            # same Desk, pointer unmoved
    return row(g, 17)


def leave(g):
    click(g, 124, 4); click(g, 90, 52)         # System > Exit to shell
    wait(g, lambda: g.memory[TERMINAL_PID] == 1 and not g.memory[0xff40] & 8
         and b'G-Shell' in tiles(g), 'G-Shell')
    assert not g.memory[STACK_FAULT]


def save_round_trips(g):
    open_paint(g)                              # (a) create
    tap(g, 'a')                                # ink 0 at (7, 7)
    tap(g, 'start'); tap(g, 'a')
    status = back_on_desk(g)
    assert status.startswith(b'Picture saved'), status
    open_paint(g)                              # (b) change, then quit
    tap(g, 'right'); tap(g, 'a')               # ink 0 at (8, 7)
    tap(g, 'start'); tap(g, 'b')
    status = back_on_desk(g)
    assert status.startswith(IDLE), status
    open_paint(g)                              # (c) save the same bytes
    tap(g, 'start'); tap(g, 'a')
    status = back_on_desk(g)
    assert status.startswith(IDLE), status


def failed_save(g):
    open_paint(g)                              # (d) no free block
    tap(g, 'a')
    tap(g, 'start'); tap(g, 'a')
    wait(g, lambda: row(g, 17) == b'Save failed! ST Menu', 'Save failed footer')
    assert g.memory[TERMINAL_PID] == 3
    tap(g, 'start'); tap(g, 'b')
    status = back_on_desk(g)
    assert status.startswith(IDLE), status


def refused(g):
    launch(g)                                  # (e) Paint exits 2 at once
    wait(g, lambda: g.memory[TERMINAL_PID] == 2 and g.memory[0xff40] & 8
         and row(g, 17).startswith(b'Picture not saved'), 'Picture not saved')
    status = back_on_desk(g)
    assert status.startswith(b'Picture not saved'), status


def run(td, suffix, save, case):
    rom = td / ('deskpaint%s.gbc' % suffix)
    rom.write_bytes((P / (('dist/gbunix-'+_TV+'%s.gbc') % suffix)).read_bytes())
    ram = Path(str(rom) + '.ram')
    ram.write_bytes(save)
    g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
    g.set_emulation_speed(0)
    try:
        wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'shell')
        g.tick(30, False); type_command(g, 'desk'); screen(g, 2, DESK)
        assert row(g, 17).startswith(IDLE)
        case(g)
        leave(g)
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
        name = suffix or '128k'
        save = profile(blank, suffix)
        assert not any(n == 'paint.gfx' for n, owner, _ in inspect(save)[0].values() if owner == 4)
        files = run(td, suffix, save, save_round_trips)
        art = files.get(b'paint.gfx')
        assert art == SAVED and len(art) == 68, art
        print('PASS Desk > Apps > Paint saved, quit and same-bytes save reported', name, flush=True)
        files = run(td, suffix, exhaust(bytearray(save)), failed_save)
        assert b'paint.gfx' not in files, sorted(files)
        print('PASS Paint failed save then quit: no notice, no file', name, flush=True)
        files = run(td, suffix, import_file(save, 'paint.gfx', MALFORMED), refused)
        assert files[b'paint.gfx'] == MALFORMED
        print('PASS Paint refused a malformed file: Picture not saved', name, flush=True)
