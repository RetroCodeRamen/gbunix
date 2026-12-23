"""Files > Tools > New picture on the real CGB ROM in PyBoy, both SRAM
profiles, no mocks.

File tools (fileops) action 6, "New picture" on row 15, creates a blank
68-byte GBP1 icon ("GBP1" + 64 x 0xFF, the blank Paint starts from) in the
displayed folder. The Folder/File label moved to row 16.

Session 1 (no other files seeded):
(a) G-Shell > desk > Places > Home > Files at /home, nothing selected >
    Tools: row 15 reads "New picture" and is enabled, row 16 reads
    "Folder". New picture > "Name (11 max)" > cat.gfx > Done/Saved > OK >
    Files lists cat.gfx. Select it > Open: "GBP1 icon" and Paint > Paint >
    ink (7, 7) > Start then A > Files at /home with " Saved" on row 16;
(b) Tools > New picture > cat.gfx again: Failed/"Operation refused" > OK >
    File tools > Close > Files (cat.gfx keeps its inked bytes);
(c) Tools > New picture > B+Start at the prompt: File tools, nothing made;
(d) cat.gfx selected > Tools: row 15 disabled (row 16 "File"); /rom/boot
    with nothing selected > Tools: row 15 disabled.
Close > Desk > System > Exit to shell. cat.gfx is 68 bytes, GBP1, only
(7, 7) inked; /home has no other new entries.

Session 2, every block allocated:
(e) a 68-byte file is not inline (inline holds at most 47 bytes), so New
    picture full.gfx needs a block: Failed, no entry is created."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test import CPU, P
from kernel.state import TERMINAL_PID, STACK_FAULT
from tools.capture_screenshots import wait, tiles, tap, type_command, shell_has
from tools.save_tool import import_file, inspect, capacity, MAP

DESK = b'\x02Apps Places System'
NAME = b'Name (11 max)'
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


def palette(g, r, c):
    return g.memory[1, 0x9c00 + 32 * r + c] & 7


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
    g.tick(30, False)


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
    for _ in range(28):
        for i in range(4, 13):
            if row(g, i).strip() == name:
                click(g, 20, 8 * i + 4)
                assert row(g, 14).strip() == name
                return
        assert row(g, 13)[13:].strip() == b'Next >', (name, row(g, 13))
        assert palette(g, 13, 13) == 2, (name, row(g, 13))
        click(g, 136, 108)
    raise AssertionError(name)


def contains(g, name):
    return any(row(g, i).strip() == name for i in range(4, 13))


def go(g, name):
    choose(g, name); click(g, 38, 124)          # Open


def path(g, name):
    assert row(g, 2).strip() == name, (row(g, 2), name)


def modal(g, marker):
    wait(g, lambda: marker in row(g, 7), repr(marker))
    g.tick(15, False)
    assert not g.memory[STACK_FAULT]


def ack(g):
    click(g, 80, 84)                            # one-button modal: OK


def close(g):
    click(g, 137, 4)


def tools(g):
    click(g, 24, 140); screen(g, 4, b'File tools')


def new_picture(g):
    """File tools row 15 (fileops action 6) -> the name prompt."""
    click(g, 76, 15 * 8 + 4)
    text(g, 4, NAME)


def in_files(g):
    """Back in the Files browser at /home; returns the status row."""
    screen(g, 3, b'Files')
    path(g, b'/home')
    return row(g, 16).strip()


def to_files(g):
    wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'shell')
    g.tick(30, False); type_command(g, 'desk'); screen(g, 2, DESK)
    click(g, 64, 4); click(g, 66, 20)           # Places > Home
    status = in_files(g)
    assert status == b'', status


def leave(g):
    close(g); screen(g, 2, DESK)                # Close Files -> Desk
    click(g, 124, 4); click(g, 90, 52)          # System > Exit to shell
    text(g, 1, b'G-Shell')
    assert not g.memory[STACK_FAULT]


def refused(g):
    """Failed modal -> OK -> still in File tools -> Close -> Files."""
    modal(g, b'Operation refused')
    assert row(g, 5).strip() == b'Failed', row(g, 5)   # gbui_dialog title row
    ack(g); screen(g, 4, b'File tools')
    close(g)


def session(g, polls):
    to_files(g)
    tools(g)                                    # (a) folder, nothing selected
    assert row(g, 15)[2:18].strip() == b'New picture', row(g, 15)
    assert palette(g, 15, 2) == 2, 'New picture disabled in /home'
    assert row(g, 16).strip() == b'Folder', row(g, 16)
    assert row(g, 13)[2:18].strip() == b'Copy', row(g, 13)   # rows 5-13 unchanged
    new_picture(g)
    type_command(g, 'cat.gfx')
    modal(g, b'Saved')
    assert row(g, 5).strip() == b'Done', row(g, 5)
    ack(g)
    in_files(g)                                 # fileops exits 0: Files relists
    assert contains(g, b'cat.gfx')
    go(g, b'cat.gfx')                           # Open -> preview
    screen(g, 4, b'File preview')
    assert b'GBP1 icon' in row(g, 2), row(g, 2)
    assert b'Paint' in row(g, 15)[:10], row(g, 15)
    click(g, 38, 124)                           # Paint (fileview action 13)
    screen(g, 4, b'PAINT')
    tap(g, 'a')                                 # ink 0 at (7, 7)
    tap(g, 'start'); tap(g, 'a')                # save
    wait(g, lambda: row(g, 17) == FAILED or (
        g.memory[TERMINAL_PID] == 3 and g.memory[0xff40] & 8
        and row(g, 0).strip().startswith(b'Files')), 'Paint exit or Save failed')
    assert row(g, 17) != FAILED, 'saving the new picture failed'
    status = in_files(g)
    assert status == b'Saved', status

    tools(g); new_picture(g)                    # (b) existing name
    type_command(g, 'cat.gfx')
    refused(g)
    in_files(g)
    assert contains(g, b'cat.gfx')

    tools(g); new_picture(g)                    # (c) B+Start cancels
    g.button_press('b'); g.button('start', 8); g.tick(8, False)
    g.button_release('b'); g.tick(20, False)
    screen(g, 4, b'File tools')
    close(g); in_files(g)

    choose(g, b'cat.gfx'); tools(g)             # (d) a file is selected
    assert row(g, 15)[2:18].strip() == b'New picture', row(g, 15)
    assert palette(g, 15, 2) == 0, 'New picture enabled for a file'
    assert row(g, 16).strip() == b'File', row(g, 16)
    click(g, 76, 15 * 8 + 4)                    # disabled: nothing happens
    screen(g, 4, b'File tools')
    assert NAME not in tiles(g)
    close(g); in_files(g)
    click(g, 132, 12); path(g, b'/')            # read-only /rom/boot
    go(g, b'rom/'); go(g, b'boot/')
    screen(g, 3, b'Files'); path(g, b'/rom/boot')
    tools(g)
    assert row(g, 16).strip() == b'Folder', row(g, 16)
    assert palette(g, 15, 2) == 0, 'New picture enabled under /rom/boot'
    assert palette(g, 5, 2) == 0 and palette(g, 7, 2) == 0   # as New file/folder
    close(g); screen(g, 3, b'Files')
    leave(g)


def full_pool(g, polls):
    to_files(g)
    tools(g)                                    # (e) every block allocated
    assert palette(g, 15, 2) == 2
    new_picture(g)
    type_command(g, 'full.gfx')
    refused(g)
    in_files(g)
    assert not contains(g, b'full.gfx')
    leave(g)


def run(td, suffix, save, case):
    rom = td / ('filesnewpic%s.gbc' % suffix)
    rom.write_bytes((P / (('dist/gbunix-'+_TV+'%s.gbc') % suffix)).read_bytes())
    ram = Path(str(rom) + '.ram')
    ram.write_bytes(save)
    g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
    g.set_emulation_speed(0)
    try:
        case(g, [])
        # Let init settle so the next boot of this save is not safe mode.
        wait(g, lambda: g.memory[TERMINAL_PID] == 1, 'shell foreground')
    finally:
        g.stop(save=True)
    return home(ram.read_bytes())


def home(s):
    entries, _, errors = inspect(s)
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
        save = profile(blank, suffix)
        before = home(save)
        files = run(td, suffix, save, session)
        art = files.get(b'cat.gfx')
        assert art == INKED and len(art) == 68 and art[:4] == b'GBP1', art
        assert set(files) == set(before) | {b'cat.gfx'}, sorted(set(files) ^ set(before))
        assert all(files[n] == d for n, d in before.items())
        print('PASS Files > Tools > New picture: blank GBP1 created, previewed, painted and Saved;'
              ' duplicate refused, cancel silent, disabled for files and read-only folders', label, flush=True)
        full = exhaust(bytearray(save))
        before = home(full)
        files = run(td, suffix, full, full_pool)
        assert b'full.gfx' not in files and set(files) == set(before), sorted(set(files) ^ set(before))
        print('PASS Files > Tools > New picture on a full pool: needs a block, Failed, nothing created',
              label, flush=True)
