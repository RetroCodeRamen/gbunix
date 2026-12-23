"""Desktop round trip: G-Shell -> Desk -> Files -> preview -> Edit -> save ->
Files -> Desk -> System > Exit to shell, with the edit persisted in SRAM.

Also checks that a failed save (no free blocks) is reported by Files as
"Not saved" rather than "Unable to open", leaving the file unchanged.
Real CGB ROM in PyBoy, both SRAM profiles; no mocks."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test import CPU, P, sym
from kernel.state import TERMINAL_PID, STACK_FAULT
from tools.capture_screenshots import wait, tiles, tap, type_command, shell_has
from tools.save_tool import import_file, inspect

DESK = b'\x02Apps Places System'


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


def editor_insert_and_save(g, polls):
    """Insert the default 'a' at the start, then Start = save and exit."""
    for key in ('a', 'start'):
        polls.clear()
        wait(g, lambda: bool(polls), 'editor accepting input')
        g.button(key, 8); g.tick(30, False)


def open_in_editor(g, name):
    choose(g, name); click(g, 38, 124)          # Open -> preview
    screen(g, 4, b'File preview')
    click(g, 38, 124)                           # Edit
    text(g, 4, b'EDIT')


def round_trip(g, polls, name, failure):
    wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'shell')
    g.tick(30, False); type_command(g, 'desk'); screen(g, 2, DESK)
    click(g, 64, 4); click(g, 66, 20)           # Places > Home
    screen(g, 3, b'Files'); assert row(g, 2).strip() == b'/home'
    open_in_editor(g, name)
    editor_insert_and_save(g, polls)
    if failure:
        wait(g, lambda: b'Not saved' in row(g, 7), 'Not saved notice')
        assert b'Unable to open' not in tiles(g)
        g.tick(15, False); click(g, 80, 84)     # OK
    screen(g, 3, b'Files'); assert row(g, 2).strip() == b'/home'
    click(g, 137, 4); screen(g, 2, DESK)        # Close Files -> Desk
    click(g, 124, 4); click(g, 90, 52)          # System > Exit to shell
    text(g, 1, b'G-Shell')
    assert not g.memory[STACK_FAULT]


def run(td, suffix, save, name, failure):
    rom = td / ('deskedit%s.gbc' % suffix)
    rom.write_bytes((P / (('dist/gbunix-'+_TV+'%s.gbc') % suffix)).read_bytes())
    ram = Path(str(rom) + '.ram'); data = bytearray(save[:32768] if suffix else save)
    if suffix:
        data[6] = 49
    assert not inspect(data)[2]
    ram.write_bytes(data)
    g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
    g.set_emulation_speed(0)
    polls = []
    g.hook_register(sym['term_poll'] // 16384, sym['term_poll'], lambda _: polls.append(1), None)
    try:
        round_trip(g, polls, name, failure)
    finally:
        g.stop(save=True)
    entries, _, errors = inspect(ram.read_bytes())
    assert not errors, errors
    return {n.encode(): d for n, owner, d in entries.values() if owner == 4}


blank = CPU().boot().sram
with TemporaryDirectory() as td:
    td = Path(td)
    for suffix in ('', '-32k'):
        files = run(td, suffix, import_file(blank, 'note.txt', b'abc'), b'note.txt', False)
        assert files[b'note.txt'] == b'aabc', files.get(b'note.txt')
        print('PASS desk -> Files -> Edit -> save -> Files -> Desk -> shell, persisted',
              suffix or '128k', flush=True)
    # 128 KiB geometry only: exhaust the block pool exactly as test_editor does.
    full = import_file(blank, 'small', b'x' * 47)
    for pool in ('pool1', 'pool2'):
        full = import_file(full, pool, b'x' * (120 * 504))
    files = run(td, '', full, b'small', True)
    assert files[b'small'] == b'x' * 47
    print('PASS failed save reported as Not saved, file unchanged, clean return', flush=True)
