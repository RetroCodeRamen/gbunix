"""Desktop controls contract (docs/DESKTOP-ROUNDTRIP.md, "Controls contract")
on the real CGB ROM in PyBoy, both SRAM profiles, no mocks.

A activates, B is Back/Cancel, Close returns to the caller and Desk is left
only through System > Exit to shell. One session from G-Shell:

- Desk: B on the bare desktop stays; System > About Desk, B closes it.
- Files (browser): B goes up a folder and does nothing more at /; Home
  returns. File preview: B, Back and Close each return to Files at /home.
  File tools: B and Close each return to Files.
- Notice (ui_notice, shown here as "Unable to open" because edit refuses a
  201-byte file with status 2): its title-bar Close returns to Files (this
  failed before ui_notice resolved Close), and so does B.
- Files' Cancel button returns to Desk. Desk > Paint, Start then B quits
  without saving. System > Exit to shell.

Paint/Notes/Tasks B and Start behaviour is also covered by
test_graphics_pyboy; the editor's own controls (B delete, Start save,
B+Start cancel) are the documented exception and are not changed here."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test import CPU, P
from kernel.state import TERMINAL_PID, STACK_FAULT
from tools.capture_screenshots import wait, tiles, tap, type_command, shell_has
from tools.save_tool import import_file, inspect

DESK = b'\x02Apps Places System'
CLOSE = (137, 4)             # row 0, columns 14-19
BACK = (120, 124)            # row 15, columns 10-19: preview Back, browser Cancel
OPEN = (38, 124)             # row 15, columns 0-9: browser Open, preview Edit
TOOLS = (20, 140)            # row 17, columns 0-6
HOME = (72, 12)              # row 1, columns 6-12
BIG = b'x' * 201             # textual, writable, one byte over edit's limit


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


def back(g):
    tap(g, 'b'); g.tick(35, False)


def folder(g, path):
    """Files browser (PID 3) listing path. Waits for row 2, so a notice
    still on screen (same " Files" title, row 2 blank) fails here."""
    wait(g, lambda: g.memory[TERMINAL_PID] == 3 and g.memory[0xff40] & 8
         and row(g, 0).strip().startswith(b'Files') and row(g, 2).strip() == path,
         'Files at %r' % path)
    g.tick(35, False)
    assert not g.memory[STACK_FAULT]


def choose(g, name):
    for i in range(4, 13):
        if row(g, i).strip() == name:
            click(g, 20, 8 * i + 4)
            assert row(g, 14).strip() == name
            return
    raise AssertionError(name)


def preview(g, name):
    choose(g, name); click(g, *OPEN)
    screen(g, 4, b'File preview')


def notice(g):
    """Open big.txt for editing; edit refuses it and Files shows a notice."""
    preview(g, b'big.txt'); click(g, *OPEN)
    wait(g, lambda: g.memory[TERMINAL_PID] == 3 and b'Unable to open' in row(g, 7),
         'Unable to open notice')
    g.tick(35, False)
    assert row(g, 2).strip() == b''


def session(g):
    wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'shell')
    g.tick(30, False); type_command(g, 'desk'); screen(g, 2, DESK)
    back(g)                                     # bare desktop: B stays
    assert g.memory[TERMINAL_PID] == 2 and row(g, 0).startswith(DESK)
    click(g, 124, 4); click(g, 90, 36)          # System > About Desk
    assert b'About Desk' in row(g, 3)
    back(g)
    assert g.memory[TERMINAL_PID] == 2 and b'About Desk' not in row(g, 3)
    click(g, 64, 4); click(g, 66, 20)           # Places > Home
    folder(g, b'/home')
    back(g); folder(g, b'/')                    # B = Up
    back(g); folder(g, b'/')                    # nothing above /
    click(g, *HOME); folder(g, b'/home')
    preview(g, b'note.txt'); back(g); folder(g, b'/home')
    preview(g, b'note.txt'); click(g, *BACK); folder(g, b'/home')
    preview(g, b'note.txt'); click(g, *CLOSE); folder(g, b'/home')
    click(g, *TOOLS); screen(g, 4, b'File tools')
    back(g); folder(g, b'/home')
    click(g, *TOOLS); screen(g, 4, b'File tools')
    click(g, *CLOSE); folder(g, b'/home')
    notice(g); click(g, *CLOSE); folder(g, b'/home')
    notice(g); back(g); folder(g, b'/home')
    click(g, *BACK); screen(g, 2, DESK)         # browser Cancel -> Desk
    click(g, 32, 34)                            # Paint icon
    screen(g, 3, b'PAINT')
    tap(g, 'a')                                 # one ink pixel, then discard
    tap(g, 'start'); tap(g, 'b')
    screen(g, 2, DESK)
    click(g, 124, 4); click(g, 90, 52)          # System > Exit to shell
    wait(g, lambda: g.memory[TERMINAL_PID] == 1 and not g.memory[0xff40] & 8
         and b'G-Shell' in tiles(g), 'G-Shell')
    assert not g.memory[STACK_FAULT]


def profile(blank, suffix):
    data = bytearray(blank[:32768] if suffix else blank)
    if suffix:
        data[6] = 49
    assert not inspect(data)[2]
    return data


blank = CPU().boot().sram
with TemporaryDirectory() as td:
    td = Path(td)
    for suffix in ('', '-32k'):
        label = suffix or '128k'
        rom = td / ('controls%s.gbc' % suffix)
        rom.write_bytes((P / (('dist/gbunix-'+_TV+'%s.gbc') % suffix)).read_bytes())
        ram = Path(str(rom) + '.ram')
        save = import_file(import_file(profile(blank, suffix), 'note.txt', b'abc'), 'big.txt', BIG)
        ram.write_bytes(save)
        g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
        g.set_emulation_speed(0)
        try:
            session(g)
            # Let init settle so the next boot of this save is not safe mode.
            wait(g, lambda: g.memory[TERMINAL_PID] == 1, 'shell foreground')
        finally:
            g.stop(save=True)
        entries, _, errors = inspect(ram.read_bytes())
        assert not errors, errors
        home = {n.encode(): d for n, owner, d in entries.values() if owner == 4}
        assert home[b'note.txt'] == b'abc' and home[b'big.txt'] == BIG
        assert b'paint.gfx' not in home, sorted(home)
        print('PASS desktop controls: B back, Close to caller, notice Close, Paint discard, Exit',
              label, flush=True)
