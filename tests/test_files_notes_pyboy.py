"""Files > preview > Notes, and Notes File > Save as and Revert, on the real
CGB ROM in PyBoy, both SRAM profiles, no mocks.

/home holds note.txt = "abc" and keep.txt = "keep". G-Shell -> desk ->
Places > Home -> Files.

1. note.txt -> Open -> preview row 14 "Notes" opens /usr/bin/notes on that
   file (title " note.txt"). A, A types 'a' -> Start > Save shows " Saved"
   -> B+Start closes at once -> Files at /home shows "Saved".
2. Reopen note.txt in Notes, type 'a' ("aaabc", unsaved). Start > Save as,
   G-Shell readline prompt "Save as": /home/keep.txt exists, so the save is
   refused (" Not saved", title still " note.txt*"). Start > Save as
   /home/new.txt creates it with the buffer bytes, the title becomes
   " new.txt" with no marker, B+Start closes at once, Files shows no
   "Saved" (note.txt itself is unchanged).
3. Reopen note.txt in Notes, type 'a'. Start > Revert asks "Discard
   changes?": B cancels (text still modified), Start > Revert > Discard
   restores the bytes last loaded ("aabc", cursor at the start, no marker).
   B+Start closes at once, Files shows no "Saved".
Then Close Files -> Desk -> System > Exit to shell. SRAM: note.txt "aabc",
new.txt "aaabc", keep.txt "keep"."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test import CPU, P, sym
from kernel.state import TERMINAL_PID, STACK_FAULT
from tools.capture_screenshots import wait, tiles, tap, type_command, shell_has
from tools.save_tool import import_file, inspect

DESK = b'\x02Apps Places System'
OPEN = (38, 124)             # Files: Open (selected file -> preview)
NOTES = (38, 116)            # preview row 14: Notes
SAVE, SAVE_AS, REVERT = (20, 12), (20, 20), (20, 28)   # notesmenu rows 1-3
DISCARD = (40, 84)           # dialog accept button (row 10, columns 2-9)


def row(g, n):
    a = 0x9c00 + 32 * n
    return bytes(g.memory[0, a:a + 20])


def canvas(g):
    return g.memory[0xff40] & 8


def xy(g):
    return g.memory[0xfe01] - 8, g.memory[0xfe00] - 16


def screen(g, pid, title):
    wait(g, lambda: g.memory[TERMINAL_PID] == pid and canvas(g)
         and row(g, 0).strip().startswith(title), str(title))
    g.tick(35, False)
    assert not g.memory[STACK_FAULT]


def text(g, pid, marker):
    wait(g, lambda: g.memory[TERMINAL_PID] == pid and not canvas(g)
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


def poll(g, polls, what):
    polls.clear()
    wait(g, lambda: bool(polls), what)


def key(g, polls, name):
    poll(g, polls, 'notes accepting ' + name)
    g.button(name, 8); g.tick(30, False)


def close(g, polls):
    """B+Start: Close (at once when nothing is unsaved)."""
    poll(g, polls, 'notes accepting close')
    g.button_press('b'); g.button_press('start'); g.tick(12, False)
    g.button_release('b'); g.button_release('start'); g.tick(30, False)


def notes(g, title):
    wait(g, lambda: g.memory[TERMINAL_PID] == 4 and canvas(g)
         and row(g, 0).startswith(title), repr(title))
    g.tick(35, False)
    assert not g.memory[STACK_FAULT]


def choose(g, name):
    for i in range(4, 13):
        if row(g, i).strip() == name:
            click(g, 20, 8 * i + 4)
            assert row(g, 14).strip() == name
            return
    raise AssertionError(name)


def in_files(g):
    """Back in the same Files browser at /home; returns the status row."""
    screen(g, 3, b'Files')
    assert row(g, 2).strip() == b'/home', row(g, 2)
    return row(g, 16).strip()


def open_notes(g, name):
    """Files -> name -> Open -> preview -> Notes (row 14)."""
    choose(g, name); click(g, *OPEN)
    screen(g, 4, b'File preview')
    assert row(g, 14).startswith(b'   Notes'), row(g, 14)
    click(g, *NOTES)
    title = b' ' + name + b' '
    wait(g, lambda: canvas(g) and row(g, 0).startswith(title)
         and row(g, 14).startswith(b' A Keys'), 'Notes on ' + repr(name))
    g.tick(35, False)
    assert not g.memory[STACK_FAULT]


def menu(g, polls, at):
    key(g, polls, 'start')                     # File menu (notesmenu)
    wait(g, lambda: row(g, 1).startswith(b' Save') and row(g, 4).startswith(b' Close'), 'File menu')
    g.tick(35, False)
    click(g, *at)


def save_as(g, polls, path):
    menu(g, polls, SAVE_AS)
    text(g, 4, b'Save as')                     # GBUI prompt: G-Shell readline
    g.tick(30, False)
    type_command(g, path)


def type_a(g, polls):
    """Picker focus, then A types 'a' (page 0, selection 0) at the cursor."""
    key(g, polls, 'a'); key(g, polls, 'a')


def session(g, polls):
    wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'shell')
    g.tick(30, False); type_command(g, 'desk'); screen(g, 2, DESK)
    click(g, 64, 4); click(g, 66, 20)          # Places > Home
    assert in_files(g) == b'', row(g, 16)

    # 1. Files preview -> Notes, type, Save, Close: Files says Saved.
    open_notes(g, b'note.txt')
    assert row(g, 1)[:4] == b'\xe1bc ', row(g, 1)   # "abc", cursor on 'a'
    type_a(g, polls)
    wait(g, lambda: row(g, 0).startswith(b' note.txt*'), 'modified')
    menu(g, polls, SAVE)
    wait(g, lambda: row(g, 14).startswith(b' Saved')
         and row(g, 0).startswith(b' note.txt '), 'Saved')
    close(g, polls)
    status = in_files(g)
    assert status == b'Saved', status

    # 2. Save as: an existing name is refused, a new name is created.
    open_notes(g, b'note.txt')
    assert row(g, 1)[:5] == b'\xe1abc ', row(g, 1)  # saved "aabc"
    type_a(g, polls)
    wait(g, lambda: row(g, 0).startswith(b' note.txt*'), 'modified again')
    save_as(g, polls, '/home/keep.txt')
    wait(g, lambda: canvas(g) and row(g, 14).startswith(b' Not saved')
         and row(g, 0).startswith(b' note.txt*'), 'Save as existing refused')
    g.tick(35, False)
    save_as(g, polls, '/home/new.txt')
    wait(g, lambda: canvas(g) and row(g, 14).startswith(b' Saved')
         and row(g, 0).startswith(b' new.txt '), 'Saved as new.txt')
    g.tick(35, False)
    assert row(g, 1)[:6] == b'a\xe1abc ', row(g, 1)  # buffer and cursor kept
    close(g, polls)                            # nothing unsaved: closes
    status = in_files(g)
    assert status == b'', status               # note.txt itself unchanged

    # 3. Revert with unsaved changes: Cancel keeps them, Discard reloads.
    open_notes(g, b'note.txt')
    type_a(g, polls)
    wait(g, lambda: row(g, 0).startswith(b' note.txt*'), 'modified for revert')
    menu(g, polls, REVERT)
    wait(g, lambda: b'Discard changes?' in row(g, 7), 'revert dialog')
    assert b' Revert' in row(g, 5), row(g, 5)  # dialog title (column 1)
    g.tick(35, False)
    tap(g, 'b'); g.tick(35, False)             # Cancel: changes kept
    notes(g, b' note.txt*')
    assert row(g, 1)[:6] == b'a\xe1abc ', row(g, 1)
    menu(g, polls, REVERT)
    wait(g, lambda: b'Discard changes?' in row(g, 7), 'revert dialog again')
    g.tick(35, False)
    click(g, *DISCARD)
    notes(g, b' note.txt ')
    assert row(g, 1)[:5] == b'\xe1abc ', row(g, 1)  # "aabc", cursor at start
    close(g, polls)                            # reverted: nothing unsaved
    status = in_files(g)
    assert status == b'', status

    click(g, 137, 4); screen(g, 2, DESK)       # Close Files -> Desk
    click(g, 124, 4); click(g, 90, 52)         # System > Exit to shell
    text(g, 1, b'G-Shell')
    assert not g.memory[STACK_FAULT]


def profile(blank, suffix):
    data = bytearray(blank[:32768] if suffix else blank)
    if suffix:
        data[6] = 49
    assert not inspect(data)[2]
    return data


def run(td, suffix, save):
    rom = td / ('filenotes%s.gbc' % suffix)
    rom.write_bytes((P / (('dist/gbunix-'+_TV+'%s.gbc') % suffix)).read_bytes())
    ram = Path(str(rom) + '.ram')
    ram.write_bytes(save)
    g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
    g.set_emulation_speed(0)
    polls = []
    g.hook_register(sym['term_poll'] // 16384, sym['term_poll'], lambda _: polls.append(1), None)
    try:
        session(g, polls)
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
        save = profile(blank, suffix)
        # note.txt first: same listing slot as test_files_save_pyboy.
        save = import_file(import_file(save, 'note.txt', b'abc'), 'keep.txt', b'keep')
        files = run(td, suffix, save)
        assert files[b'note.txt'] == b'aabc', files.get(b'note.txt')
        assert files[b'new.txt'] == b'aaabc', files.get(b'new.txt')
        assert files[b'keep.txt'] == b'keep', files.get(b'keep.txt')
        print('PASS Files > Notes save (Saved), Save as refuses existing and creates new, '
              'Revert cancel and discard; SRAM bytes match', suffix or '128k', flush=True)
