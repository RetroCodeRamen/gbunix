#!/bin/sh
# Focused QEMU check of Desk (docs/DESK.md, C-034) with the unchanged
# c_sdk/sdcc/desk.c. Boots the floppy, runs desk from G-Shell, and compares
# screendumps of the whole 160x144 canvas, pointer included, with the
# picture built here from desk_art.h, kernel/font.py and palette.h:
#   1. mouse: the desktop, each menu by its first and last pixel, the lit
#      item, right button (closes a menu, does nothing on the desktop),
#      About Desk, Tasks (gbtop) and back; Files (unchanged files.c,
#      fileview.c and fileops.c, compared in the same way): Places > Home,
#      a preview, Notes from the preview with its File menu (five programs
#      at once), saved text, New folder, Delete, Places > Programs with a
#      second page, Places > Processes; Paint (unchanged paint.c, its whole
#      picture compared too): Apps > Paint, draw, save (Picture saved), open
#      again with the saved picture, save unchanged and quit without saving
#      (no message); Notes (unchanged notes.c and notesmenu.c, compared in
#      the same way): Apps > Notes, type, save (Notes saved), open again,
#      Save as, Revert, discard (Notes not saved); System > Exit to shell;
#   2. keys: Enter opens Paint on a damaged picture (Picture not saved),
#      Ctrl opens Apps, Esc closes it, Notes takes a letter from its
#      on-screen picker (Alt+Enter), saves with the keys alone and refuses
#      a file that is not text (Notes not saved), arrows and Enter leave
#      through System > Exit to shell.
# "desk.sh files" (make files-test) runs another, short session with the same
# pictures: Files started from G-Shell, New file, New folder, Rename, a refused
# Rename, the preview, removing the folder and the file, and the folder's
# listing in G-Shell. Each session has its own output files.
# After each exit the screendump must be the 720x400 text screen with the
# G-Shell prompt, and the program must have ended with status 0.
# Writes only under x86/build. Does not touch physical disks or the
# network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
REPO=$(CDPATH= cd -- "$ROOT/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SESSION=${1:-desk}
case "$SESSION" in
desk | files) ;;
*)
    echo "usage: desk.sh [desk|files]" >&2
    exit 1
    ;;
esac
SERIAL="$BUILD/$SESSION-serial.log"
QEMU_LOG="$BUILD/$SESSION-qemu.log"
MONITOR="$BUILD/$SESSION.mon"
DUMP="$BUILD/$SESSION"
QEMU=${QEMU:-qemu-system-i386}

if [ ! -f "$IMG" ]; then
    echo "missing image: $IMG" >&2
    exit 1
fi
if ! command -v "$QEMU" >/dev/null 2>&1; then
    echo "missing emulator: $QEMU" >&2
    exit 1
fi

rm -f "$SERIAL" "$QEMU_LOG" "$MONITOR" "$DUMP"-*.ppm "$DUMP-text.bin"

timeout -k 2 400 "$QEMU" \
    -machine pc \
    -cpu pentium \
    -m 32 \
    -drive file="$IMG",format=raw,if=floppy \
    -boot a \
    -display none \
    -serial file:"$SERIAL" \
    -monitor unix:"$MONITOR",server,nowait \
    -no-reboot \
    >"$QEMU_LOG" 2>&1 &
qpid=$!

cleanup() {
    kill "$qpid" 2>/dev/null || true
    wait "$qpid" 2>/dev/null || true
    rm -f "$MONITOR"
}
trap cleanup EXIT

set +e
python3 - "$MONITOR" "$SERIAL" "$DUMP" "$REPO" "$SESSION" <<'PY'
import os, re, socket, sys, time

monitor, serial, dump, repo, session = sys.argv[1:6]
PROMPT = "/home> "
SCALE = 3
START = (32, 34) # Desk's first pointer place, on the Paint icon
CREAM, NAVY, MOUNTAIN, PAINT, COPPER = 0, 1, 2, 4, 5
TILE = 8

# ---- expected pictures ----

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(repo, "kernel"))
from font import tiles
FONT = tiles()

def source(*path):
    with open(os.path.join(repo, *path), encoding="utf-8") as fh:
        return fh.read()

ART = {name: [int(v) for v in re.findall(r"\d+", body)] for name, body in
       re.findall(r"char (\w+)\[\]=\{([\d,\s]+)\}", source("c_sdk", "sdcc", "desk_art.h"))}

RGB = {n: tuple(int(v[i:i + 2], 16) for i in (0, 2, 4)) for n, v in
       re.findall(r"^#define (?:TX|CV)_RGB_(\w+)\s+0x(\w{6})u",
                  source("x86", "kernel", "palette.h"), re.M)}
PALETTE = {pal: [RGB[n] for n in names.split()] for pal, names in (
    (CREAM, "CREAM BORDER_LIGHT BORDER_DARK INK"),
    (NAVY, "NAVY SLATE GRAY CREAM"),
    (MOUNTAIN, "ROW_TEAL LAKE MIST CREAM"),
    (PAINT, "ROW_AMBER GOLD PEACH INK"),
    (COPPER, "ROW_RED CLAY ROSE CREAM"))}
POINTER = {1: RGB["INK"], 2: RGB["CREAM"], 3: RGB["ROW_AMBER"]}

ICONS = ("Paint", "Notes", "Tasks")
ITEMS = {1: ICONS, 2: ("Home", "Programs", "Processes"),
         3: ("Task Manager", "About Desk", "Exit to shell")}
LEFT = {1: 0, 2: 4, 3: 5}
APPS, PLACES, SYSTEM = 1, 2, 3

def bar(grid, row, col, width, text, pal):
    for i, ch in enumerate(text[:width].ljust(width)):
        grid[row][col + i] = (ord(ch), pal)

def hit(menu, at):
    """The item under the pointer, or None."""
    x, y = at
    if menu:
        left = LEFT[menu] * 8
        return (y - 16) // 16 if left <= x < left + 120 and 16 <= y < 64 else None
    return (y - 16) // 32 if 8 <= x < 48 and 16 <= y < 112 else None

def desk(menu, lit, note=None, tone=COPPER):
    cells = [0] * 20 + ART["view"] + [1] * 20
    accent = (PAINT, MOUNTAIN, COPPER)
    grid = [[(32, CREAM)] * 20]
    for row in range(16):
        grid.append([(t, TILE | (CREAM if t < 2 else MOUNTAIN if t < 60
                                 else accent[(t - 60) // 4]))
                     for t in cells[row * 20:row * 20 + 20]])
    grid.append([(32, CREAM)] * 20)
    for n, (col, text) in enumerate(((0, " Apps"), (6, "Places"), (13, "System"))):
        bar(grid, 0, col, 7, text, NAVY if menu == n + 1 else CREAM)
    grid[0][0] = (2, TILE | CREAM) # leaf
    for n, text in enumerate(ICONS):
        bar(grid, 5 + 4 * n, 1, 5, text, NAVY if not menu and lit == n else MOUNTAIN)
    if menu:
        for n, text in enumerate(ITEMS[menu]):
            pal = NAVY if lit == n else CREAM
            bar(grid, 2 + 2 * n, LEFT[menu], 15, text, pal)
            bar(grid, 3 + 2 * n, LEFT[menu], 15, "", pal)
    bar(grid, 17, 0, 7, " Desk", NAVY)
    bar(grid, 17, 7, 13, " Tasks", CREAM)
    bar(grid, 17, 17, 3, "1/1", CREAM) # page counter (C-034c)
    if note:
        bar(grid, 17, 0, 17, note, tone)
    return grid

FOOT = "A Ink B Rub ST Menu"
CHOICE = "A Save B Quit ST Art"

def paint(art, at, ink, foot, tone=NAVY):
    """Paint's screen and its tiles; ART maps (x, y) to a tone, 3 elsewhere."""
    tiles = []
    for i in range(8): # four tones, then the same with the cursor's outline
        for j in range(16):
            mask = 0 if i < 4 else 255 if j < 2 or j >= 14 else 129
            tiles.append((255 if i >> (j & 1) & 1 else 0) ^ mask)
    for top, left in ((0, 0), (0, 8), (8, 0), (8, 8)): # the real-size icon
        for y in range(8):
            row = [art.get((left + x, top + y), 3) for x in range(8)]
            for plane in (0, 1):
                tiles.append(sum((c >> plane & 1) << 7 - x for x, c in enumerate(row)))
    grid = [[(32, MOUNTAIN)] * 20 for _ in range(18)]
    bar(grid, 0, 0, 20, " PAINT     16 x 16", NAVY)
    for y in range(16):
        for x in range(16):
            grid[1 + y][x] = (art.get((x, y), 3) + 4 * ((x, y) == at), TILE | NAVY)
    for n in range(4):
        grid[2 + n // 2][17 + n % 2] = (8 + n, TILE | NAVY)
    for row, text in ((5, "INK"), (13, "SEL"), (14, "tone")):
        bar(grid, row, 16, 4, text, MOUNTAIN)
    for i in range(3):
        bar(grid, 6 + 2 * i, 16, 1, ">" if ink == i else "", MOUNTAIN)
        grid[6 + 2 * i][17] = grid[6 + 2 * i][18] = (i, TILE | NAVY)
    bar(grid, 17, 0, 20, foot, tone)
    return grid, tiles

PICKER = source("c_sdk", "sdcc", "lib", "gbui_picker.c")
KEYS = "".join(re.search(r'keys\[\]=\s*"(.*)"\s*"(.*)";', PICKER).groups())
KEYS = KEYS.encode("ascii").decode("unicode_escape")
ENTER = [int(v) for v in re.search(r"enter\[\]=\{([\d,]+)\}", PICKER).group(1).split(",")]
NOTES_TILES = [0] * (252 * 16) + ENTER
CURSOR = [int(v) for v in re.search(r"cursor\[\]=\{([\d,]+)\}",
          source("c_sdk", "sdcc", "lib", "ui_session.c")).group(1).split(",")]
HINT = " A Keys B Del Start"
FILE_MENU = (" Save", " Save as", " Revert", " Close")

def notes(name, text, at, status=HINT, pick=0, focus=False):
    """The Notes window with the text cursor before character AT and picker
    key PICK selected, in reverse while the picker has the FOCUS."""
    grid = [[(32, CREAM)] * 20 for _ in range(18)]
    bar(grid, 0, 0, 14, " " + name, NAVY)
    bar(grid, 0, 14, 6, " Close", MOUNTAIN)
    row, col = 1, 0
    for i, ch in enumerate(text + " "):
        if col == 20:
            row, col = row + 1, 0
        grid[row][col] = (ord(" " if ch == "\n" else ch) | (128 if i == at else 0), CREAM)
        row, col = (row + 1, 0) if ch == "\n" else (row, col + 1)
    bar(grid, 14, 0, 20, status, NAVY)
    for i, ch in enumerate(KEYS[:60]):
        pal = NAVY if i == pick else MOUNTAIN
        lit = 128 if focus and i == pick else 0
        grid[15 + i // 20][i % 20] = (252, TILE | pal) if ch == "\n" else (ord(ch) | lit, pal)
    return grid

def file_menu(grid):
    for n, text in enumerate(FILE_MENU):
        bar(grid, 1 + n, 0, 10, text, MOUNTAIN)
    return grid

def dialog(grid, title, message, accept, cancel=None):
    bar(grid, 5, 1, 18, title, NAVY)
    for row in range(6, 12):
        bar(grid, row, 1, 18, message if row == 7 else "", CREAM)
    bar(grid, 10, 2 if cancel else 6, 8, accept, MOUNTAIN)
    if cancel:
        bar(grid, 10, 10, 8, cancel, MOUNTAIN)
    return grid

def discard(grid, title):
    return dialog(grid, title, " Discard changes?", " Discard", " Cancel")

def window(title):
    grid = [[(32, CREAM)] * 20 for _ in range(18)]
    bar(grid, 0, 0, 14, title, NAVY)
    bar(grid, 0, 14, 6, " Close", MOUNTAIN)
    return grid

def files(folder, names, chosen=None, status="", page=0, empty=" (empty)"):
    """Files showing one PAGE of NAMES, all names of FOLDER."""
    grid = window(" Files")
    bar(grid, 1, 0, 6, "  Up", MOUNTAIN if folder != "/" else CREAM)
    bar(grid, 1, 6, 7, " Home", MOUNTAIN)
    bar(grid, 1, 13, 7, " Root", MOUNTAIN)
    bar(grid, 2, 0, 20, folder, MOUNTAIN)
    bar(grid, 3, 0, 20, " Name  (/ = folder)", MOUNTAIN)
    for n, name in enumerate(names[9 * page:9 * page + 9] or [empty]):
        bar(grid, 4 + n, 0, 20, name, NAVY if n == chosen else CREAM)
    bar(grid, 13, 0, 7, " < Prev", MOUNTAIN if page else CREAM)
    bar(grid, 13, 7, 6, "Refresh", MOUNTAIN)
    bar(grid, 13, 13, 7, " Next >", MOUNTAIN if len(names) > 9 * page + 9 else CREAM)
    bar(grid, 14, 0, 20, " Select a file" if chosen is None else names[9 * page + chosen], CREAM)
    bar(grid, 15, 0, 10, "   Open", CREAM if chosen is None else MOUNTAIN)
    bar(grid, 15, 10, 10, "  Cancel", MOUNTAIN)
    bar(grid, 16, 0, 20, status, CREAM)
    bar(grid, 17, 0, 20, " Tools  A Click B Up", MOUNTAIN)
    return grid

def preview(path, text):
    """fileview on a short text file."""
    grid = window(" File preview")
    bar(grid, 1, 0, 20, path, MOUNTAIN)
    bar(grid, 2, 0, 20, "  Preview: 160 max", MOUNTAIN)
    for n, line in enumerate(text.split("\n")):
        bar(grid, 3 + n, 0, 20, line, CREAM)
    bar(grid, 14, 0, 10, "   Notes", MOUNTAIN)
    bar(grid, 15, 0, 10, "   Edit", MOUNTAIN)
    bar(grid, 15, 10, 10, "   Back", MOUNTAIN)
    bar(grid, 16, 0, 20, " A Click B Back", CREAM)
    bar(grid, 17, 0, 20, " Files", NAVY)
    return grid

def tools(path, folder):
    """fileops on PATH, a folder or a file; both can be written."""
    grid = window(" File tools")
    bar(grid, 1, 0, 20, " File actions", MOUNTAIN)
    bar(grid, 3, 0, 20, path, MOUNTAIN)
    for n, (text, use) in enumerate((
            ("   New file", folder), ("   New folder", folder), ("    Rename", True),
            ("    Delete", True), ("     Copy", not folder), ("  New picture", folder))):
        bar(grid, 5 + 2 * n, 2, 16, text, MOUNTAIN if use else CREAM)
    bar(grid, 16, 0, 20, " Folder" if folder else " File", CREAM)
    bar(grid, 17, 0, 20, " A Click B Back", NAVY)
    return grid

def about(grid):
    for n, (text, pal) in enumerate((
            ("About Desk", NAVY), ("", CREAM), (" TanuX", CREAM),
            (" Native desktop", CREAM), (" A Click B Back", CREAM), ("", CREAM),
            ("        B Back", MOUNTAIN))):
        bar(grid, 3 + n, 2, 16, text, pal)
    bar(grid, 3, 16, 2, " X", COPPER)
    return grid

def pixel(data, tile, x, y):
    at = tile * 16 + y * 2
    return (data[at] >> (7 - x) & 1) | (data[at + 1] >> (7 - x) & 1) << 1

def render(grid, pointer=None, tiles=ART["patterns"], arrow=ART["arrow"]):
    out = [[None] * 160 for _ in range(144)]
    for row in range(18):
        for col in range(20):
            tile, attr = grid[row][col]
            data = tiles if attr & TILE else FONT
            colors = PALETTE[attr & 7]
            for y in range(8):
                for x in range(8):
                    out[row * 8 + y][col * 8 + x] = colors[pixel(data, tile, x, y)]
    if pointer:
        for y in range(8):
            for x in range(8):
                c = pixel(arrow, 0, x, y)
                px, py = pointer[0] + x, pointer[1] + y
                if c and px < 160 and py < 144:
                    out[py][px] = POINTER[c]
    return out

# ---- the machine ----

def serial_text():
    try:
        with open(serial, encoding="utf-8", errors="replace") as fh:
            return fh.read().replace("\r", "")
    except FileNotFoundError:
        return ""

def wait_from(start, needle, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        at = serial_text().find(needle, start)
        if at >= 0:
            return at + len(needle)
        time.sleep(0.05)
    raise SystemExit("missing %r after:\n%s" % (needle, serial_text()[start:][-1500:]))

def connect_monitor(timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            s.connect(monitor)
            return s
        except OSError:
            s.close()
            time.sleep(0.05)
    raise SystemExit("monitor socket not ready")

def command(text):
    sock.sendall((text + "\n").encode("ascii"))
    try: # drop the monitor's echo
        while sock.recv(65536, socket.MSG_DONTWAIT):
            pass
    except BlockingIOError:
        pass

def sendkey(key, hold=30):
    command("sendkey %s %d" % (key, hold))
    time.sleep(hold / 1000.0 + 0.06)

def start_line(text):
    start = len(serial_text())
    for ch in text:
        sendkey({" ": "spc", "/": "slash", ".": "dot", ">": "shift-dot",
                 "-": "minus"}.get(ch, ch))
    sendkey("ret")
    return wait_from(start, "> " + text + "\n", 6.0)

def run_line(text):
    start = start_line(text)
    end = wait_from(start - 1, "\n" + PROMPT, 8.0) - len(PROMPT)
    return serial_text()[start:end]

def fetch(cmd, path):
    """Run a monitor command that writes PATH; return the finished file."""
    if os.path.exists(path):
        os.unlink(path)
    command(cmd)
    last = -1
    deadline = time.time() + 5.0
    while time.time() < deadline:
        time.sleep(0.05)
        size = os.path.getsize(path) if os.path.exists(path) else 0
        if size and size == last:
            with open(path, "rb") as fh:
                return fh.read()
        last = size
    raise SystemExit("no file from: " + cmd)

def screendump(name):
    path = "%s-%s.ppm" % (dump, name)
    data = fetch('screendump "%s"' % path, path)
    head = re.match(rb"P6\s+(\d+)\s+(\d+)\s+255\s", data)
    if not head:
        return (0, 0), b""
    size = int(head.group(1)), int(head.group(2))
    body = data[head.end():]
    return (size, body) if len(body) == size[0] * size[1] * 3 else ((0, 0), b"")

def canvas(name):
    """The screen as 144 rows of 160 colours; None while it is not graphics.
    Two corners of every scaled pixel must agree, or it is None there."""
    size, body = screendump(name)
    if size != (640, 480):
        return None
    left, top = (640 - 160 * SCALE) // 2, (480 - 144 * SCALE) // 2

    def at(x, y):
        i = (y * 640 + x) * 3
        return tuple(body[i:i + 3])

    out = []
    for y in range(144):
        line = []
        for x in range(160):
            a = at(left + x * SCALE, top + y * SCALE)
            b = at(left + x * SCALE + SCALE - 1, top + y * SCALE + SCALE - 1)
            line.append(a if a == b else None)
        out.append(line)
    return out

def differences(got, want): # the VGA DAC keeps 6 bits per channel
    return [(x, y) for y in range(144) for x in range(160)
            if got[y][x] is None or
            any(abs(a - b) > 4 for a, b in zip(got[y][x], want[y][x]))]

def expect(name, grid, pointer, tiles=ART["patterns"], arrow=ART["arrow"]):
    """Wait until the whole canvas shows GRID with the pointer at POINTER."""
    want = render(grid, pointer, tiles, arrow)
    deadline = time.time() + 6.0
    while True:
        got = canvas(name)
        bad = differences(got, want) if got else "no graphics screen"
        if not bad:
            return
        if time.time() > deadline:
            raise SystemExit("%s: %s; canvas pixels differ, first at %r"
                             % (name, len(bad) if got else bad, bad[0]))
        time.sleep(0.1)

def text_screen():
    cells = fetch('pmemsave 0xb8000 4000 "%s-text.bin"' % dump, dump + "-text.bin")
    return [cells[r * 160:r * 160 + 160:2].decode("latin-1").rstrip() for r in range(25)]

# ---- pointer: all places are canvas pixels ----

where = START

def move(x, y):
    global where
    dx, dy = (x - where[0]) * SCALE, (y - where[1]) * SCALE
    while dx or dy:
        sx, sy = max(-60, min(60, dx)), max(-60, min(60, dy))
        command("mouse_move %d %d" % (sx, sy))
        dx, dy = dx - sx, dy - sy
        time.sleep(0.04)
    where = (x, y)
    time.sleep(0.15)

def click(x, y, button=1): # 1 left, 2 right
    move(x, y)
    command("mouse_button %d" % button)
    time.sleep(0.1)
    command("mouse_button 0")
    time.sleep(0.15)

def show(name, menu, note=None, tone=COPPER):
    """Desk with MENU open and the item under the pointer lit."""
    expect(name, desk(menu, hit(menu, where), note, tone), where)

def show_paint(name, *state):
    grid, tiles = paint(*state)
    expect(name, grid, None, tiles)

def use_paint():
    """Every way out of Paint, and what Desk says after it."""
    click(8, 8)
    click(24, 24) # Apps > Paint
    show_paint("paint-new", {}, (7, 7), 0, FOOT)
    sendkey("ret")
    sendkey("right")
    show_paint("paint-dot", {(7, 7): 0}, (8, 7), 0, FOOT)
    sendkey("ctrl")
    show_paint("paint-menu", {(7, 7): 0}, (8, 7), 0, CHOICE, PAINT)
    sendkey("ret")
    show("paint-saved", 0, "Picture saved", NAVY)

    click(24, 40) # the icon: the saved picture is there again
    show_paint("paint-again", {(7, 7): 0}, (7, 7), 0, FOOT)
    sendkey("ctrl")
    show_paint("paint-again-menu", {(7, 7): 0}, (7, 7), 0, CHOICE, PAINT)
    sendkey("ret")
    show("paint-unchanged", 0)

    click(24, 40)
    show_paint("paint-third", {(7, 7): 0}, (7, 7), 0, FOOT)
    sendkey("esc") # rubs the dot out
    sendkey("alt")
    sendkey("down")
    sendkey("ret")
    show_paint("paint-ink", {(7, 8): 1}, (7, 8), 1, FOOT)
    sendkey("ctrl")
    show_paint("paint-ink-menu", {(7, 8): 1}, (7, 8), 1, CHOICE, PAINT)
    sendkey("esc")
    show("paint-quit", 0)
    print("PASS: Apps > Paint draws, saves (Picture saved), opens again, quits")

def show_notes(name, *state):
    expect(name, notes(*state), None, NOTES_TILES)

def show_helper(name, grid):
    """notesmenu over the Notes window; its pointer starts in the centre."""
    global where
    where = (80, 72)
    expect(name, grid, where, NOTES_TILES, CURSOR)

def on_desk(name, at, *note):
    """Desk again, with its own pointer where it was."""
    global where
    where = at
    show(name, 0, *note)

def type_keys(text):
    for ch in text:
        sendkey({" ": "spc", "/": "slash", ".": "dot", "\n": "ret"}.get(
            ch, "shift-" + ch.lower() if ch.isupper() else ch))

def save_as(path):
    at = len(serial_text())
    sendkey("ctrl")
    show_helper("notes-as-menu", file_menu(notes("notes.txt", "PC\nHello", 0)))
    click(20, 20) # Save as
    wait_from(at, "Save as> ", 6.0)
    type_keys(path + "\n")

def use_notes():
    """Every way out of Notes, and what Desk says after it."""
    icon = (24, 56)
    click(8, 8)
    click(24, 40) # Apps > Notes
    menu_at = where
    show_notes("notes-new", "notes.txt", "", 0)
    type_keys("PC\nHellx")
    sendkey("backspace")
    type_keys("o")
    text = "PC\nHello"
    show_notes("notes-typed", "notes.txt*", text, 8)
    # Notes still owns the picture when it starts the menu, so open it often.
    for _ in range(6):
        sendkey("ctrl")
        show_helper("notes-menu", file_menu(notes("notes.txt*", text, 8)))
        sendkey("esc")
        show_notes("notes-menu-closed", "notes.txt*", text, 8)
    sendkey("ctrl")
    show_helper("notes-menu", file_menu(notes("notes.txt*", text, 8)))
    click(20, 12) # Save
    show_notes("notes-saved", "notes.txt", text, 8, " Saved")
    sendkey("ctrl-d")
    on_desk("notes-back", menu_at, "Notes saved", NAVY)

    click(*icon) # the saved text is there again
    show_notes("notes-again", "notes.txt", text, 0)
    sendkey("ctrl-d")
    on_desk("notes-unchanged", icon)

    click(*icon)
    show_notes("notes-third", "notes.txt", text, 0)
    type_keys("x")
    show_notes("notes-x", "notes.txt*", "x" + text, 1)
    sendkey("ctrl")
    show_helper("notes-x-menu", file_menu(notes("notes.txt*", "x" + text, 1)))
    click(20, 28) # Revert
    expect("notes-revert", discard(file_menu(notes("notes.txt*", "x" + text, 1)), " Revert"),
           where, NOTES_TILES, CURSOR)
    click(40, 84) # Discard
    show_notes("notes-reverted", "notes.txt", text, 0)

    save_as("/home/two.txt")
    show_notes("notes-as", "two.txt", text, 0, " Saved")
    sendkey("ctrl-d")
    on_desk("notes-as-back", icon) # notes.txt itself did not change

    click(*icon)
    show_notes("notes-fourth", "notes.txt", text, 0)
    save_as("/home/two.txt") # there already
    show_notes("notes-as-refused", "notes.txt", text, 0, " Not saved")
    type_keys("y")
    show_notes("notes-y", "notes.txt*", "y" + text, 1)
    asked = discard(notes("notes.txt*", "y" + text, 1), " Close")
    sendkey("ctrl-d")
    show_helper("notes-close", asked)
    sendkey("esc") # the same as Cancel
    show_notes("notes-kept", "notes.txt*", "y" + text, 1)
    sendkey("ctrl-d")
    show_helper("notes-close-again", asked)
    click(40, 84) # Discard
    on_desk("notes-discarded", icon, "Notes not saved")
    print("PASS: Apps > Notes types, saves (Notes saved), Save as, Revert, "
          "discards (Notes not saved)")

def show_window(name, grid):
    """A GBUI program that just started: its pointer is in the centre."""
    global where
    where = (80, 72)
    expect(name, grid, where, NOTES_TILES, CURSOR)

def look(name, grid):
    """The same program after a click: its pointer stays."""
    expect(name, grid, where, NOTES_TILES, CURSOR)

OPEN, TOOLS, CLOSE = (40, 124), (20, 140), (140, 4)

def use_files(programs):
    """Places; /home holds only memo.txt, PROGRAMS are those of /usr/bin."""
    path, name = "/home/memo.txt", "memo.txt"
    click(60, 8)
    click(60, 24) # Places > Home
    menu_at = where
    show_window("files-home", files("/home", [name]))
    click(20, 36)
    look("files-chosen", files("/home", [name], 0))
    click(*OPEN)
    show_window("files-preview", preview(path, "hi\n"))
    click(40, 116) # Notes
    show_notes("files-notes", name, "hi\n", 0)
    type_keys("x")
    show_notes("files-notes-x", name + "*", "xhi\n", 1)
    sendkey("ctrl") # G-Shell, Desk, Files, Notes and its menu
    show_helper("files-notes-menu", file_menu(notes(name + "*", "xhi\n", 1)))
    click(20, 12) # Save
    show_notes("files-notes-saved", name, "xhi\n", 1, " Saved")
    sendkey("ctrl-d")
    show_window("files-saved", files("/home", [name], status=" Saved"))
    click(20, 36)
    click(*OPEN)
    show_window("files-preview-saved", preview(path, "xhi\n"))
    click(120, 124) # Back
    show_window("files-back", files("/home", [name]))
    print("PASS: Places > Home opens Files; Notes from the preview saves with its menu")

    at = len(serial_text())
    click(*TOOLS) # nothing selected: the folder itself
    show_window("tools-folder", tools("/home", True))
    click(80, 60) # New folder
    wait_from(at, "Name (11 max)> ", 6.0)
    type_keys("docs\n")
    show_window("tools-made", dialog(tools("/home", True), " Done", " Saved", "   OK"))
    click(80, 84) # OK
    both = [name, "docs/"]
    show_window("files-docs", files("/home", both))
    click(20, 44)
    look("files-docs-chosen", files("/home", both, 1))
    click(*OPEN)
    look("files-docs-open", files("/home/docs", []))
    click(20, 100, 2) # right button: up
    look("files-up", files("/home", both))
    click(20, 36)
    click(*TOOLS)
    show_window("tools-file", tools(path, False))
    click(80, 92) # Delete
    asked = dialog(tools(path, False), " Delete", " Remove this file?", " Delete", " Cancel")
    look("tools-delete", asked)
    click(40, 84)
    look("tools-deleted", dialog(asked, " Done", " Saved", "   OK"))
    click(80, 84)
    show_window("files-deleted", files("/home", ["docs/"]))
    click(*CLOSE)
    on_desk("files-closed", menu_at)
    print("PASS: Files makes and opens a folder and deletes a file")

    click(60, 8)
    click(60, 40) # Places > Programs
    menu_at = where
    show_window("files-programs", files("/usr/bin", programs))
    click(130, 108) # Next
    look("files-programs-next", files("/usr/bin", programs, page=1))
    click(20, 108) # Prev
    look("files-programs-prev", files("/usr/bin", programs))
    click(*CLOSE)
    on_desk("files-programs-closed", menu_at)

    click(60, 8)
    click(60, 56) # Places > Processes; the PC has no /proc yet
    menu_at = where
    show_window("files-processes", files("/proc", [], empty=" Unavailable"))
    click(120, 124) # Cancel
    on_desk("files-processes-closed", menu_at)
    print("PASS: Places > Programs and Processes open Files and return")

def begin():
    global where
    at = start_line("desk")
    where = START
    show("start", 0)
    return at

def finish(name, at):
    """Text mode again, at a working G-Shell prompt, status 0."""
    wait_from(at, PROMPT, 6.0)
    deadline = time.time() + 4.0
    while screendump(name)[0] != (720, 400):
        if time.time() > deadline:
            raise SystemExit("%s: not the text screen: %r" % (name, screendump(name)[0]))
        time.sleep(0.1)
    rows = [r for r in text_screen() if r]
    if not rows or rows[-1] != PROMPT.rstrip():
        raise SystemExit("%s: no G-Shell prompt: %r" % (name, rows))
    if run_line("status") != "0\n":
        raise SystemExit("%s: %s did not exit 0" % (name, session))
    if run_line("echo back") != "back\n":
        raise SystemExit("%s: G-Shell does not work after %s" % (name, session))

def with_mouse():
    programs = run_line("ls -l /usr/bin").splitlines()
    if len(programs) < 19 or run_line("ls -l") != "":
        raise SystemExit("unexpected /usr/bin or /home: %r" % programs)
    run_line("echo hi > /home/memo.txt")
    at = begin()
    # Titles: Apps is 0-47, Places 48-103, System 104-159, rows 0-15.
    for name, menu, first, last in (("apps", APPS, 0, 47),
                                    ("places", PLACES, 48, 103),
                                    ("system", SYSTEM, 104, 159)):
        click(first, 0)
        show(name, menu)
        click(150, 100) # outside every item: closes the menu
        show(name + "-closed", 0)
        click(last, 15)
        show(name + "-last", menu)
        for item in range(3):
            move(LEFT[menu] * 8 + 119, 16 + 16 * item) # last column
            show("%s-item-%d" % (name, item), menu)
    click(70, 120, 2)
    show("right-closes", 0)
    click(70, 120, 2)
    show("right-on-desktop", 0)
    print("PASS: mouse: desktop, Apps, Places, System, right button")

    for name, x, y in (("x", 128, 24), ("back", 16, 72)):
        click(110, 8)
        click(60, 40)
        expect("about-" + name, about(desk(SYSTEM, 1)), where)
        click(x, y)
        show("about-closed-" + name, 0)
    print("PASS: About Desk opens and closes")

    click(24, 104)
    wait_text("GBTOP")
    sendkey("esc")
    show("tasks-back", 0)
    print("PASS: Tasks runs and returns")
    use_files(programs)
    use_paint()
    use_notes()

    click(110, 8)
    move(159, 63)
    show("exit-lit", SYSTEM)
    click(100, 56)
    finish("exit", at)
    print("PASS: System > Exit to shell with the mouse")
    for path in ("/home/notes.txt", "/home/two.txt"): # cat adds a line feed
        if run_line("cat " + path) != "PC\nHello\n":
            raise SystemExit("Notes did not save " + path)

def wait_text(word):
    deadline = time.time() + 6.0
    while True:
        rows = text_screen()
        if any(word in "".join(r.split()) or word in r for r in rows):
            return
        if time.time() > deadline:
            raise SystemExit("no %s on the text screen: %r" % (word, rows))
        time.sleep(0.1)

def locate(menu):
    """Where the pointer is on Desk with MENU open; None if not clear."""
    got = canvas("keys")
    for lit in (None, 0, 1, 2) if got else ():
        bad = differences(got, render(desk(menu, lit)))
        if bad and len(bad) <= 64:
            # The left column of the arrow is all outline.
            tip = min(x for x, y in bad), min(y for x, y in bad)
            if hit(menu, tip) == lit and not differences(got, render(desk(menu, lit), tip)):
                return tip
    return None

def locate_on(grid, tiles, arrow):
    """The same on a picture that does not follow the pointer."""
    got = canvas("keys")
    bad = differences(got, render(grid, None, tiles)) if got else []
    if not bad:
        return None
    tip = min(x for x, y in bad), min(y for x, y in bad)
    return None if differences(got, render(grid, tip, tiles, arrow)) else tip

def steer(menu, axis, low, high, less, more, *look):
    """Tap arrow keys until the pointer is between LOW and HIGH on AXIS.
    MENU is Desk's menu or, with its tiles and pointer in LOOK, a grid."""
    global where
    find = locate_on if look else locate
    for _ in range(80):
        tip = find(menu, *look)
        if tip and tip != find(menu, *look): # still moving
            continue
        if tip and low <= tip[axis] <= high:
            where = tip
            return
        if tip:
            far = max(low - tip[axis], tip[axis] - high)
            sendkey(less if tip[axis] > high else more, 300 if far > 40 else 60)
        time.sleep(0.05)
    raise SystemExit("the arrow keys did not reach %d to %d" % (low, high))

def with_keys():
    run_line("echo x > /home/paint.gfx") # not a picture: Paint must refuse it
    at = begin()
    sendkey("ret")
    show("paint-refused", 0, "Picture not saved")
    if "Cannot open art\n" not in serial_text()[at:]:
        raise SystemExit("Paint did not say why it refused the picture")
    print("PASS: a damaged picture gives Picture not saved")

    sendkey("ctrl") # opening and closing a menu clears the message
    sendkey("esc")
    steer(0, 1, 48, 79, "up", "down") # the Notes icon
    icon = where
    sendkey("ret")
    show_notes("keys-notes", "notes.txt", "PC\nHello", 0)
    sendkey("down")
    type_keys("k")
    text = "PC\nkHello"
    show_notes("keys-notes-typed", "notes.txt*", text, 4)
    # The on-screen picker: Alt+Enter is A without typing a new line (C-042c).
    sendkey("alt-ret")
    show_notes("keys-picker", "notes.txt*", text, 4, HINT, 0, True)
    sendkey("right")
    show_notes("keys-picker-b", "notes.txt*", text, 4, HINT, 1, True)
    sendkey("alt-ret")
    show_notes("keys-picked", "notes.txt*", "PC\nkbHello", 5, HINT, 1, True)
    type_keys("z") # the keyboard still types while the picker has the focus
    text = "PC\nkbzHello"
    show_notes("keys-picker-typed", "notes.txt*", text, 6, HINT, 1, True)
    sendkey("esc") # back to the text; deletes nothing
    show_notes("keys-picker-left", "notes.txt*", text, 6, HINT, 1)
    print("PASS: Notes takes a letter from the on-screen picker and from the keyboard")
    sendkey("ctrl")
    grid = file_menu(notes("notes.txt*", text, 6, HINT, 1))
    show_helper("keys-notes-menu", grid)
    steer(grid, 0, 0, 79, "left", "right", NOTES_TILES, CURSOR)
    steer(grid, 1, 8, 15, "up", "down", NOTES_TILES, CURSOR)
    sendkey("ret") # Save: this Enter must not reach the text
    show_notes("keys-notes-saved", "notes.txt", text, 6, " Saved", 1)
    sendkey("ctrl-d")
    on_desk("keys-notes-back", icon, "Notes saved", NAVY)
    sendkey("ctrl")
    sendkey("esc")
    print("PASS: Notes saves with the keys alone")

    sendkey("ctrl")
    show("ctrl-apps", APPS)
    sendkey("esc")
    show("esc-closes", 0)
    sendkey("esc")
    show("esc-on-desktop", 0)
    steer(0, 1, 0, 15, "up", "down")
    steer(0, 0, 104, 150, "left", "right")
    sendkey("ret")
    show("enter-system", SYSTEM)
    steer(SYSTEM, 1, 48, 63, "up", "down")
    sendkey("ret")
    finish("keys-exit", at)
    if run_line("cat /home/notes.txt") != text + "\n": # cat adds a line feed
        raise SystemExit("Notes did not save the typed and picked letters")
    print("PASS: Ctrl, Esc, arrows, and Enter on Exit to shell")

def refused():
    """Notes must leave a file that is not text alone, and Desk says so."""
    run_line("rm /home/notes.txt")
    run_line("copy /usr/bin/hello /home/notes.txt")
    at = begin()
    click(24, 56)
    show("notes-refused", 0, "Notes not saved")
    if "Cannot open text\n" not in serial_text()[at:]:
        raise SystemExit("Notes did not say why it refused the file")
    click(110, 8)
    click(100, 56)
    finish("refused-exit", at)
    if run_line("cmp /usr/bin/hello /home/notes.txt") != "Files are identical\n":
        raise SystemExit("Notes changed a file it refused")
    print("PASS: a file that is not text gives Notes not saved")

# ---- Files from G-Shell ----

NEW_FILE, NEW_FOLDER, RENAME, DELETE = (80, 44), (80, 60), (80, 76), (80, 92)
ACCEPT, OK = (40, 84), (80, 84)

def use_tools(name, chosen, path, folder, button):
    """Open File tools for the item on line CHOSEN, or for the shown folder,
    and click BUTTON."""
    if chosen is not None:
        click(20, 36 + 8 * chosen)
    click(*TOOLS)
    show_window(name, tools(path, folder))
    click(*button)

def answer(name, at, prompt, text, path, folder, title=" Done", message=" Saved"):
    """Type TEXT in the prompt, then compare the result dialog and accept it."""
    wait_from(at, prompt + "> ", 6.0)
    type_keys(text + "\n")
    show_window(name, dialog(tools(path, folder), title, message, "   OK"))
    click(*OK)

def remove(name, chosen, path, folder):
    use_tools(name + "-tools", chosen, path, folder, DELETE)
    asked = dialog(tools(path, folder), " Delete",
                   " Remove empty dir?" if folder else " Remove this file?",
                   " Delete", " Cancel")
    look(name + "-asked", asked)
    click(*ACCEPT)
    look(name + "-done", dialog(asked, " Done", " Saved", "   OK"))
    click(*OK)

def listing(want):
    got = run_line("ls -l /home/w")
    if got != want:
        raise SystemExit("/home/w holds %r, not %r" % (got, want))

def files_from_shell():
    top, ask, rename = "/home/w", "Name (11 max)", "Rename: new name"
    if run_line("mkdir " + top) != "":
        raise SystemExit("mkdir failed")
    at = start_line("files " + top)
    show_window("empty", files(top, []))

    start = len(serial_text())
    use_tools("new-file", None, top, True, NEW_FILE)
    answer("new-file-made", start, ask, "a.txt", top, True)
    show_window("one", files(top, ["a.txt"]))
    start = len(serial_text())
    use_tools("new-folder", None, top, True, NEW_FOLDER)
    answer("new-folder-made", start, ask, "sub", top, True)
    show_window("two", files(top, ["a.txt", "sub/"]))
    print("PASS: Files from G-Shell makes a file and a folder")

    start = len(serial_text())
    use_tools("rename", 0, top + "/a.txt", False, RENAME)
    answer("renamed", start, rename, "b.txt", top + "/a.txt", False)
    show_window("two-renamed", files(top, ["b.txt", "sub/"]))
    path = top + "/b.txt"
    start = len(serial_text())
    use_tools("rename-taken", 0, path, False, RENAME)
    answer("rename-refused", start, rename, "sub", path, False,
           " Failed", " Operation refused")
    look("rename-kept", tools(path, False))
    click(*CLOSE)
    show_window("two-kept", files(top, ["b.txt", "sub/"]))
    print("PASS: Rename gives the new name and refuses one that is taken")

    click(*CLOSE)
    finish("closed", at)
    listing("b.txt\nsub/\n")
    run_line("echo hi > " + path)
    print("PASS: Close returns to G-Shell; ls shows the same names")

    at = start_line("files " + top)
    show_window("again", files(top, ["b.txt", "sub/"]))
    click(20, 36)
    click(*OPEN)
    show_window("preview", preview(path, "hi\n"))
    click(120, 124) # Back
    show_window("preview-back", files(top, ["b.txt", "sub/"]))
    remove("rmdir", 1, top + "/sub", True)
    show_window("one-left", files(top, ["b.txt"]))
    remove("unlink", 0, path, False)
    show_window("none-left", files(top, []))
    click(*CLOSE)
    finish("closed-again", at)
    listing("")
    print("PASS: Files previews the file, then removes it and the folder")

wait_from(0, "TanuX splash: waiting for key", 10.0)
sock = connect_monitor(4.0)
try:
    sendkey("spc")
    at = wait_from(0, "G-Shell ready.", 22.0)
    wait_from(at, PROMPT, 6.0)
    if session == "files":
        files_from_shell()
    else:
        with_mouse()
        with_keys()
        refused()
finally:
    sock.close()
PY
status=$?
set -e

if [ "$status" -ne 0 ]; then
    echo "$SESSION session failed" >&2
    cat "$SERIAL" >&2 || true
    cat "$QEMU_LOG" >&2 || true
    exit 1
fi
for bad in "SMOKE:FAIL" "exc: fatal"; do
    if grep -F -q "$bad" "$SERIAL"; then
        echo "serial log contains: $bad" >&2
        exit 1
    fi
done

if [ "$SESSION" = files ]; then
    echo "PASS: TanuX PC Files from G-Shell"
else
    echo "PASS: TanuX PC Desk"
fi
