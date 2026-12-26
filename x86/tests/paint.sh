#!/bin/sh
# Focused QEMU check of Paint and the file preview started from G-Shell, with
# the unchanged c_sdk/sdcc/paint.c and fileview.c. (desk.sh starts them from
# Desk.) Screendumps of the whole 160x144 canvas at scale 3 are compared with
# pictures built here from kernel/font.py and palette.h:
#   1. paint: a new picture, three points in two inks with the keys; the mouse
#      changes nothing, because paint.c reads only buttons; save; text screen,
#      G-Shell prompt, status 0; /home/paint.gfx is in the writable layer;
#   2. fileview /home/paint.gfx: GBP1 icon; Back and Paint with the mouse
#      (status 0 and 13);
#   3. paint again: the saved picture; a change and quit leave the file as is.
# Writes only under x86/build. Does not touch physical disks or the
# network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
REPO=$(CDPATH= cd -- "$ROOT/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/paint-serial.log"
QEMU_LOG="$BUILD/paint-qemu.log"
MONITOR="$BUILD/paint.mon"
DUMP="$BUILD/paint"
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

timeout -k 2 150 "$QEMU" \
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
python3 - "$MONITOR" "$SERIAL" "$DUMP" "$REPO" <<'PY'
import os, re, socket, sys, time

monitor, serial, dump, repo = sys.argv[1:5]
PROMPT = "/home> "
FILE = "/home/paint.gfx"
SCALE = 3
CREAM, NAVY, MOUNTAIN, PAINT = 0, 1, 2, 4
TILE = 8

# ---- expected pictures ----

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(repo, "kernel"))
from font import tiles
FONT = tiles()

def source(*path):
    with open(os.path.join(repo, *path), encoding="utf-8") as fh:
        return fh.read()

RGB = {n: tuple(int(v[i:i + 2], 16) for i in (0, 2, 4)) for n, v in
       re.findall(r"^#define (?:TX|CV)_RGB_(\w+)\s+0x(\w{6})u",
                  source("x86", "kernel", "palette.h"), re.M)}
PALETTE = {pal: [RGB[n] for n in names.split()] for pal, names in (
    (CREAM, "CREAM BORDER_LIGHT BORDER_DARK INK"),
    (NAVY, "NAVY SLATE GRAY CREAM"),
    (MOUNTAIN, "ROW_TEAL LAKE MIST CREAM"),
    (PAINT, "ROW_AMBER GOLD PEACH INK"))}
POINTER = {1: RGB["INK"], 2: RGB["CREAM"], 3: RGB["ROW_AMBER"]}
CURSOR = [int(v) for v in re.search(r"cursor\[\]=\{([\d,]+)\}",
          source("c_sdk", "sdcc", "lib", "ui_session.c")).group(1).split(",")]

def bar(grid, row, col, width, text, pal):
    for i, ch in enumerate(text[:width].ljust(width)):
        grid[row][col + i] = (ord(ch), pal)

def paint(art, at, ink, menu=False):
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
    if menu:
        bar(grid, 17, 0, 20, "A Save B Quit ST Art", PAINT)
    else:
        bar(grid, 17, 0, 20, "A Ink B Rub ST Menu", NAVY)
    return grid, tiles

def preview(path):
    """fileview on a Paint picture."""
    grid = [[(32, CREAM)] * 20 for _ in range(18)]
    bar(grid, 0, 0, 14, " File preview", NAVY)
    bar(grid, 0, 14, 6, " Close", MOUNTAIN)
    bar(grid, 1, 0, 20, path, MOUNTAIN)
    bar(grid, 2, 0, 20, " GBP1 icon", MOUNTAIN)
    bar(grid, 15, 0, 10, "   Paint", MOUNTAIN)
    bar(grid, 15, 10, 10, "   Back", MOUNTAIN)
    bar(grid, 16, 0, 20, " A Click B Back", CREAM)
    bar(grid, 17, 0, 20, " Files", NAVY)
    return grid

def pixel(data, tile, x, y):
    at = tile * 16 + y * 2
    return (data[at] >> (7 - x) & 1) | (data[at + 1] >> (7 - x) & 1) << 1

def render(grid, tiles, pointer):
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
                c = pixel(CURSOR, 0, x, y)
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
        sendkey({" ": "spc", "/": "slash", ".": "dot", "-": "minus"}.get(ch, ch))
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

def expect(name, grid, tiles=None, pointer=None):
    """Wait until the whole canvas shows GRID with the pointer at POINTER."""
    want = render(grid, tiles, pointer)
    deadline = time.time() + 6.0
    while True:
        got = canvas(name)
        if got: # the VGA DAC keeps 6 bits per channel
            bad = [(x, y) for y in range(144) for x in range(160)
                   if got[y][x] is None or
                   any(abs(a - b) > 4 for a, b in zip(got[y][x], want[y][x]))]
            if not bad:
                return
        if time.time() > deadline:
            raise SystemExit("%s: %s" % (name, "%d canvas pixels differ, first at %r"
                             % (len(bad), bad[0]) if got else "no graphics screen"))
        time.sleep(0.1)

def show(name, *state):
    expect(name, *paint(*state))

def move(dx, dy): # canvas pixels
    dx, dy = dx * SCALE, dy * SCALE
    while dx or dy:
        sx, sy = max(-60, min(60, dx)), max(-60, min(60, dy))
        command("mouse_move %d %d" % (sx, sy))
        dx, dy = dx - sx, dy - sy
        time.sleep(0.04)
    time.sleep(0.15)

def press(button): # 1 left, 2 right
    command("mouse_button %d" % button)
    time.sleep(0.1)
    command("mouse_button 0")
    time.sleep(0.15)

def finish(name, at, status):
    """Text mode again, at a working G-Shell prompt, with this exit STATUS."""
    wait_from(at, PROMPT, 6.0)
    deadline = time.time() + 4.0
    while screendump(name)[0] != (720, 400):
        if time.time() > deadline:
            raise SystemExit("%s: not the text screen" % name)
        time.sleep(0.1)
    cells = fetch('pmemsave 0xb8000 4000 "%s-text.bin"' % dump, dump + "-text.bin")
    rows = [cells[r * 160:r * 160 + 160:2].decode("latin-1").rstrip() for r in range(25)]
    rows = [r for r in rows if r]
    if not rows or rows[-1] != PROMPT.rstrip():
        raise SystemExit("%s: no G-Shell prompt: %r" % (name, rows))
    got = run_line("status")
    if got != "%d\n" % status:
        raise SystemExit("%s: status %r, not %d" % (name, got, status))

# ---- the session ----

ART = {(7, 7): 0, (8, 7): 0, (8, 8): 1}

def draw_and_save():
    if run_line("ls -l /home") != "":
        raise SystemExit("/home is not empty at the start")
    at = start_line("paint")
    show("new", {}, (7, 7), 0)
    sendkey("ret")
    sendkey("right")
    sendkey("ret")
    sendkey("alt") # next ink
    sendkey("down")
    sendkey("ret")
    show("drawn", ART, (8, 8), 1)
    print("PASS: paint starts from G-Shell and draws with the keys")

    move(20, 10)
    press(1)
    press(2)
    time.sleep(0.3) # a late change would show now
    show("mouse", ART, (8, 8), 1)
    sendkey("right") # and Paint still takes keys
    show("after-mouse", ART, (9, 8), 1)
    print("PASS: the mouse does not change the picture")

    sendkey("ctrl")
    show("menu", ART, (9, 8), 1, True)
    sendkey("ret")
    finish("saved", at, 0)
    names = run_line("ls -l /home")
    if names != "paint.gfx\n":
        raise SystemExit("no saved picture in /home: %r" % names)
    print("PASS: save returns to G-Shell in text mode; the picture is in /home")

def view():
    # The pointer starts at (80, 72), the centre. Buttons are on rows 120-127.
    for name, dx, status in (("back", 40, 0), ("paint", -40, 13)):
        at = start_line("fileview " + FILE)
        expect("view-" + name, preview(FILE), None, (80, 72))
        move(dx, 52)
        expect("view-%s-at" % name, preview(FILE), None, (80 + dx, 124))
        press(1)
        finish("view-%s-end" % name, at, status)
    print("PASS: fileview shows a GBP1 icon; Back and Paint work with the mouse")

def open_again():
    run_line("copy %s /home/old.gfx" % FILE)
    at = start_line("paint " + FILE)
    show("again", ART, (7, 7), 0)
    sendkey("esc") # rubs a point out
    show("rubbed", {k: v for k, v in ART.items() if k != (7, 7)}, (7, 7), 0)
    sendkey("ctrl")
    sendkey("esc")
    finish("quit", at, 0)
    if run_line("cmp %s /home/old.gfx" % FILE) != "Files are identical\n":
        raise SystemExit("quit without saving changed the file")
    print("PASS: paint opens the saved picture; quit leaves the file as it was")

wait_from(0, "TanuX splash: waiting for key", 10.0)
sock = connect_monitor(4.0)
try:
    sendkey("spc")
    at = wait_from(0, "G-Shell ready.", 22.0)
    wait_from(at, PROMPT, 6.0)
    draw_and_save()
    view()
    open_again()
finally:
    sock.close()
PY
status=$?
set -e

if [ "$status" -ne 0 ]; then
    echo "Paint session failed" >&2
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

echo "PASS: TanuX PC Paint"
