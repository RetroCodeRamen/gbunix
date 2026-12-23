"""Desk > Apps > Notes round trip on the real CGB ROM in PyBoy, both SRAM
profiles, no mocks.

G-Shell -> desk -> Apps > Notes creates /home/notes.txt (absent before) ->
Start saves -> back in Desk with the pointer where it was and "Notes saved"
in the status bar -> Apps > Notes reopens the saved text -> an insertion
cancelled with B+Start returns to Desk with no status notice -> System >
Exit to shell, with notes.txt persisted.

Failure, also on both profiles: notes.txt holds 47 bytes (inline, no data
block) and the block pool is exhausted, so one insertion cannot be saved.
Desk must show "Notes not saved" and the file must be unchanged."""
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test import CPU, P, sym
from kernel.state import TERMINAL_PID, STACK_FAULT
from tools.capture_screenshots import wait, tiles, tap, type_command, shell_has
from tools.save_tool import import_file, inspect, capacity, MAP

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



NOTES_AT = (20, 36)          # Apps menu, second entry


def poll(g, polls, what):
    polls.clear()
    wait(g, lambda: bool(polls), what)


def open_notes(g):
    click(g, 20, 4); click(g, *NOTES_AT)       # Apps > Notes
    text(g, 3, b'EDIT')


def back_on_desk(g):
    screen(g, 2, DESK)
    assert xy(g) == NOTES_AT, xy(g)            # same Desk, pointer unmoved
    return row(g, 17)


def session(g, polls, failure):
    wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'shell')
    g.tick(30, False); type_command(g, 'desk'); screen(g, 2, DESK)
    assert row(g, 17).startswith(b' Desk')
    open_notes(g)
    poll(g, polls, 'editor accepting input')
    g.button('a', 8); g.tick(30, False)        # insert 'a' at the start
    poll(g, polls, 'editor accepting save')
    g.button('start', 8); g.tick(30, False)    # save and exit
    status = back_on_desk(g)
    if failure:
        assert status.startswith(b'Notes not saved'), status
    else:
        assert status.startswith(b'Notes saved'), status
        open_notes(g)                          # reopen: saved text is shown
        # Saved text "a" under the cursor (reverse video), then end of text.
        assert tiles(g)[40:42] == b'\xe1 ', tiles(g)[40:60]
        poll(g, polls, 'editor accepting input')
        g.button('a', 8); g.tick(30, False)
        poll(g, polls, 'editor accepting cancel')
        g.button_press('b'); g.button_press('start'); g.tick(12, False)
        g.button_release('b'); g.button_release('start')
        status = back_on_desk(g)
        assert status.startswith(b' Desk'), status   # cancel: no notice
    click(g, 124, 4); click(g, 90, 52)         # System > Exit to shell
    text(g, 1, b'G-Shell')
    assert not g.memory[STACK_FAULT]


def run(td, suffix, save, failure):
    rom = td / ('desknotes%s.gbc' % suffix)
    rom.write_bytes((P / ('dist/gbunix-0.7.4%s.gbc' % suffix)).read_bytes())
    ram = Path(str(rom) + '.ram')
    ram.write_bytes(save)
    g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
    g.set_emulation_speed(0)
    polls = []
    g.hook_register(sym['term_poll'] // 16384, sym['term_poll'], lambda _: polls.append(1), None)
    try:
        session(g, polls, failure)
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
        assert not any(n == 'notes.txt' for n, owner, _ in inspect(save)[0].values() if owner == 4)
        files = run(td, suffix, save, False)
        assert files[b'notes.txt'] == b'a', files.get(b'notes.txt')
        print('PASS Desk > Apps > Notes create, save, reopen, cancel, exit; persisted', name, flush=True)
        full = exhaust(import_file(save, 'notes.txt', b'n' * 47))
        files = run(td, suffix, full, True)
        assert files[b'notes.txt'] == b'n' * 47
        print('PASS Notes failed save reported on Desk, file unchanged', name, flush=True)
