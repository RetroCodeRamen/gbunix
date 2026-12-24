"""Notes, the graphical (GBUI) text editor, from G-Shell on the real CGB ROM
in PyBoy, both SRAM profiles, no mocks.

1. notes /home/n.txt (absent): A focuses the character picker, the D-pad
   picks letters, A types "hi"; B returns to the text, Left moves the
   cursor, B deletes "h"; Select switches to the symbol page and A types
   "8". Title shows " n.txt*". Start > Save shows " Saved" and drops the
   marker; B+Start with nothing unsaved closes at once.
2. notes /home/n.txt reopens "8i" (cursor on "8"). One insertion, then
   B+Start asks "Discard changes?": B cancels (still modified), the second
   B+Start and Discard close without saving.
3. edit /home/n.txt still works from G-Shell (text editor): A, Start,
   "Saved.". Final bytes b'a8i'."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test import CPU, P, sym
from kernel.state import TERMINAL_PID, STACK_FAULT
from tools.capture_screenshots import wait, tiles, tap, type_command, shell_has
from tools.save_tool import inspect


def row(g, n):
    a = 0x9c00 + 32 * n
    return bytes(g.memory[0, a:a + 20])


def canvas(g):
    return g.memory[0xff40] & 8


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


def poll(g, polls, what):
    polls.clear()
    wait(g, lambda: bool(polls), what)


def key(g, polls, name, n=1):
    for _ in range(n):
        poll(g, polls, 'notes accepting ' + name)
        g.button(name, 8); g.tick(30, False)


def chord(g, polls):
    """B+Start: Close."""
    poll(g, polls, 'notes accepting close')
    g.button_press('b'); g.button_press('start'); g.tick(12, False)
    g.button_release('b'); g.button_release('start'); g.tick(30, False)


def notes(g, title):
    wait(g, lambda: canvas(g) and row(g, 0).startswith(title)
         and row(g, 14).startswith(b' A Keys'), repr(title))
    g.tick(35, False)
    assert not g.memory[STACK_FAULT]


def shell(g):
    wait(g, lambda: g.memory[TERMINAL_PID] == 1 and not canvas(g)
         and shell_has(g, 'G-Shell'), 'G-Shell')
    g.tick(30, False)


def session(g, polls):
    wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'shell')
    g.tick(30, False)
    type_command(g, 'notes /home/n.txt')
    notes(g, b' n.txt ')                       # new file, unmodified
    assert row(g, 1)[:1] == b'\xa0', row(g, 1)  # empty text: cursor cell
    key(g, polls, 'a')                         # focus the picker
    key(g, polls, 'right', 7)                  # 'h'
    key(g, polls, 'a')
    key(g, polls, 'right')                     # 'i'
    key(g, polls, 'a')
    wait(g, lambda: row(g, 1)[:3] == b'hi\xa0', 'typed hi')
    assert row(g, 0).startswith(b' n.txt*'), row(g, 0)
    key(g, polls, 'b')                         # back to the text
    key(g, polls, 'left')                      # cursor onto 'i'
    wait(g, lambda: row(g, 1)[:3] == b'h\xe9 ', 'cursor moved')
    key(g, polls, 'b')                         # delete 'h'
    wait(g, lambda: row(g, 1)[:2] == b'\xe9 ', 'deleted h')
    key(g, polls, 'a')                         # picker again
    key(g, polls, 'select')                    # symbol page: sel 8 = '8'
    key(g, polls, 'a')
    key(g, polls, 'b')
    wait(g, lambda: row(g, 1)[:3] == b'8\xe9 ', 'typed 8')
    key(g, polls, 'start')                     # File menu (notesmenu)
    wait(g, lambda: row(g, 1).startswith(b' Save') and row(g, 4).startswith(b' Close'), 'File menu')
    g.tick(35, False)
    click(g, 20, 12)                           # Save
    wait(g, lambda: row(g, 14).startswith(b' Saved') and row(g, 0).startswith(b' n.txt '), 'Saved')
    chord(g, polls)                            # nothing unsaved: closes
    shell(g)

    type_command(g, 'notes /home/n.txt')
    notes(g, b' n.txt ')
    assert row(g, 1)[:3] == b'\xb8i ', row(g, 1)   # reopened "8i"
    key(g, polls, 'a'); key(g, polls, 'a')     # type 'a' (page 0, sel 0)
    wait(g, lambda: row(g, 0).startswith(b' n.txt*'), 'modified')
    chord(g, polls)
    wait(g, lambda: b'Discard changes?' in row(g, 7), 'discard dialog')
    g.tick(35, False)
    tap(g, 'b'); g.tick(35, False)             # Cancel: stays in Notes
    notes(g, b' n.txt*')
    assert row(g, 1)[:3] == b'a\xb8i', row(g, 1)
    chord(g, polls)
    wait(g, lambda: b'Discard changes?' in row(g, 7), 'discard dialog again')
    g.tick(35, False)
    click(g, 40, 84)                           # Discard
    shell(g)

    type_command(g, 'edit /home/n.txt')        # the text editor is unchanged
    wait(g, lambda: tiles(g).startswith(b'GB/UNIX EDIT'), 'edit')
    poll(g, polls, 'edit accepting input')
    g.button('a', 8); g.tick(30, False)
    poll(g, polls, 'edit accepting save')
    g.button('start', 8); g.tick(30, False)
    wait(g, lambda: shell_has(g, 'Saved.'), 'edit saved')
    g.tick(30, False)
    assert not g.memory[STACK_FAULT]


def run(td, suffix, save):
    rom = td / ('notes%s.gbc' % suffix)
    rom.write_bytes((P / (('dist/gbunix-'+_TV+'%s.gbc') % suffix)).read_bytes())
    ram = Path(str(rom) + '.ram')
    ram.write_bytes(save)
    g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
    g.set_emulation_speed(0)
    polls = []
    g.hook_register(sym['term_poll'] // 16384, sym['term_poll'], lambda _: polls.append(1), None)
    try:
        session(g, polls)
    finally:
        g.stop(save=True)
    entries, _, errors = inspect(ram.read_bytes())
    assert not errors, errors
    return {n.encode(): d for n, owner, d in entries.values() if owner == 4}


blank = CPU().boot().sram
with TemporaryDirectory() as td:
    td = Path(td)
    for suffix in ('', '-32k'):
        data = bytearray(blank[:32768] if suffix else blank)
        if suffix:
            data[6] = 49
        assert not inspect(data)[2]
        files = run(td, suffix, data)
        assert files[b'n.txt'] == b'a8i', files.get(b'n.txt')
        print('PASS Notes type, move, delete, save, reopen, discard dialog; edit still saves',
              suffix or '128k', flush=True)
