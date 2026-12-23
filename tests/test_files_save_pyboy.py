"""Files edit feedback on the real CGB ROM in PyBoy, both SRAM profiles, no
mocks.

G-Shell -> desk -> Places > Home -> Files -> note.txt -> Open -> Edit ->
insert 'a' -> Start saves -> back in Files at /home with " Saved" on the
status row (16), no modal -> Refresh clears it -> reopen, Start with no
change (identical bytes) -> no notice -> reopen, insertion cancelled with
B+Start -> no notice -> Close -> Desk -> System > Exit to shell, with
note.txt = "aabc" persisted.

Failure, also on both profiles: a 47-byte file (inline, no data block) and
every free block allocated, so one insertion cannot be saved. Files must
still show the "Not saved" modal (not "Unable to open"), OK returns to
/home with no " Saved" line, and the file is unchanged."""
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


def edit(g, polls, name, keys):
    """Files -> preview -> Edit, then key presses; ('b', 'start') = cancel."""
    choose(g, name); click(g, 38, 124)          # Open -> preview
    screen(g, 4, b'File preview')
    click(g, 38, 124)                           # Edit
    text(g, 4, b'EDIT')
    for key in keys:
        poll(g, polls, 'editor accepting %s' % (key,))
        if isinstance(key, tuple):
            for k in key:
                g.button_press(k)
            g.tick(12, False)
            for k in key:
                g.button_release(k)
        else:
            g.button(key, 8)
        g.tick(30, False)


def in_files(g):
    """Back in the same Files browser at /home; returns the status row."""
    screen(g, 3, b'Files')
    assert row(g, 2).strip() == b'/home', row(g, 2)
    return row(g, 16).strip()


def session(g, polls, name, failure):
    wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'shell')
    g.tick(30, False); type_command(g, 'desk'); screen(g, 2, DESK)
    click(g, 64, 4); click(g, 66, 20)           # Places > Home
    assert in_files(g) == b'', row(g, 16)
    if failure:
        edit(g, polls, name, ('a', 'start'))
        wait(g, lambda: b'Not saved' in row(g, 7), 'Not saved notice')
        assert b'Unable to open' not in tiles(g)
        g.tick(15, False); click(g, 80, 84)     # OK
        status = in_files(g)
        assert status == b'', status            # no false " Saved"
    else:
        edit(g, polls, name, ('a', 'start'))    # change + save
        status = in_files(g)
        assert status == b'Saved', status
        click(g, *REFRESH)                      # one-shot: next listing clears it
        status = in_files(g)
        assert status == b'', status
        edit(g, polls, name, ('start',))        # identical bytes rewritten
        status = in_files(g)
        assert status == b'', status
        edit(g, polls, name, ('a', ('b', 'start')))   # insertion, then cancel
        status = in_files(g)
        assert status == b'', status
    click(g, 137, 4); screen(g, 2, DESK)        # Close Files -> Desk
    click(g, 124, 4); click(g, 90, 52)          # System > Exit to shell
    text(g, 1, b'G-Shell')
    assert not g.memory[STACK_FAULT]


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


def run(td, suffix, save, name, failure):
    rom = td / ('filesave%s.gbc' % suffix)
    rom.write_bytes((P / (('dist/gbunix-'+_TV+'%s.gbc') % suffix)).read_bytes())
    ram = Path(str(rom) + '.ram')
    ram.write_bytes(save)
    g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
    g.set_emulation_speed(0)
    polls = []
    g.hook_register(sym['term_poll'] // 16384, sym['term_poll'], lambda _: polls.append(1), None)
    try:
        session(g, polls, name, failure)
        # Let init settle so the next boot of this save is not safe mode.
        wait(g, lambda: g.memory[TERMINAL_PID] == 1, 'shell foreground')
    finally:
        g.stop(save=True)
    entries, _, errors = inspect(ram.read_bytes())
    assert not errors, errors
    return {n.encode(): d for n, owner, d in entries.values() if owner == 4}


blank = CPU().boot().sram
with TemporaryDirectory() as td:
    td = Path(td)
    for suffix in ('', '-32k'):
        label = suffix or '128k'
        save = profile(blank, suffix)
        files = run(td, suffix, import_file(save, 'note.txt', b'abc'), b'note.txt', False)
        assert files[b'note.txt'] == b'aabc', files.get(b'note.txt')
        print('PASS Files edit: Saved status, cleared, identical save and cancel silent, persisted',
              label, flush=True)
        full = exhaust(import_file(save, 'small', b'x' * 47))
        files = run(td, suffix, full, b'small', True)
        assert files[b'small'] == b'x' * 47
        print('PASS Files failed save still Not saved, no Saved line, file unchanged', label, flush=True)
