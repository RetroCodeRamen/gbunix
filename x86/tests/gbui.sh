#!/bin/sh
# Focused QEMU check of the GBUI toolkit (docs/GBUI.md, C-022) with the
# unchanged c_sdk/sdcc/guidemo.c. Boots the floppy, runs guidemo from
# G-Shell, and compares screendumps of the whole 160x144 canvas, pointer
# included, with the picture built here from kernel/font.py and palette.h:
#   1. mouse at 3x: window, a disabled menu item, the About dialog (a click
#      outside it is ignored, the button reacts on its first and last pixel
#      and not beside them), the name prompt on the text screen (accept,
#      cancel, too long), Close, back in G-Shell with status 0;
#   2. arrow keys, Enter and Esc at 3x: dialog, prompt, leave;
#   3. part 1 again at 2x: the same canvas places must give the same result.
# Writes only under x86/build. Does not touch physical disks or the
# network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
REPO=$(CDPATH= cd -- "$ROOT/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/gbui-serial.log"
QEMU_LOG="$BUILD/gbui-qemu.log"
MONITOR="$BUILD/gbui.mon"
DUMP="$BUILD/gbui"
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

timeout -k 2 280 "$QEMU" \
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
ASK = "Your name (11 max)> "
CREAM, NAVY, MOUNTAIN = 0, 1, 2
CENTRE = (80, 72)

# ---- expected pictures ----

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(repo, "kernel"))
from font import tiles
FONT = tiles()

with open(os.path.join(repo, "x86", "kernel", "palette.h"), encoding="utf-8") as fh:
    TOKEN = {n: tuple(int(v[i:i + 2], 16) for i in (0, 2, 4)) for n, v in
             re.findall(r"^#define TX_RGB_(\w+)\s+0x(\w{6})u", fh.read(), re.M)}
# Field and text colour of each palette.
COLORS = {CREAM: (TOKEN["CREAM"], TOKEN["INK"]),
          NAVY: (TOKEN["NAVY"], TOKEN["CREAM"]),
          MOUNTAIN: (TOKEN["ROW_TEAL"], TOKEN["CREAM"])}
POINTER = {1: TOKEN["INK"], 2: TOKEN["CREAM"], 3: TOKEN["ROW_AMBER"]}

with open(os.path.join(repo, "c_sdk", "sdcc", "lib", "ui_session.c"), encoding="utf-8") as fh:
    CURSOR = [int(v) for v in
              re.search(r"cursor\[\]=\{([\d,]+)\}", fh.read()).group(1).split(",")]

def label(grid, row, col, width, text, pal):
    for i, ch in enumerate(text[:width].ljust(width)):
        grid[row][col + i] = (ord(ch), pal)

def window(value):
    grid = [[(32, CREAM)] * 20 for _ in range(18)]
    label(grid, 0, 0, 14, " GBUI Demo", NAVY)
    label(grid, 0, 14, 6, " Close", MOUNTAIN)
    label(grid, 1, 0, 7, " Edit", MOUNTAIN)
    label(grid, 1, 7, 7, " About", MOUNTAIN)
    label(grid, 1, 14, 6, " Print", CREAM) # disabled
    label(grid, 4, 1, 18, " Native application", NAVY)
    label(grid, 7, 1, 18, value, CREAM)
    label(grid, 17, 0, 20, " A Click B Close", NAVY)
    return grid

def dialog(value):
    grid = window(value)
    label(grid, 5, 1, 18, " GBUI", NAVY)
    for row in range(6, 12):
        label(grid, row, 1, 18, " Toolkit example" if row == 7 else "", CREAM)
    label(grid, 10, 6, 8, "   OK", MOUNTAIN)
    return grid

def render(grid, pointer=None):
    out = [[None] * 160 for _ in range(144)]
    for row in range(18):
        for col in range(20):
            tile, pal = grid[row][col]
            for y in range(8):
                bits = FONT[tile * 16 + y * 2]
                for x in range(8):
                    out[row * 8 + y][col * 8 + x] = COLORS[pal][bits >> (7 - x) & 1]
    if pointer:
        for y in range(8):
            for x in range(8):
                c = (CURSOR[y * 2] >> (7 - x) & 1) | (CURSOR[y * 2 + 1] >> (7 - x) & 1) << 1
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

NAMED = {" ": "spc", "/": "slash", ".": "dot", "=": "equal", ">": "shift-dot"}

def type_text(text):
    for ch in text:
        sendkey("shift-" + ch.lower() if ch.isupper() else NAMED.get(ch, ch))

def start_line(text):
    start = len(serial_text())
    type_text(text)
    sendkey("ret")
    return wait_from(start, "> " + text + "\n", 6.0)

def run_line(text):
    start = start_line(text)
    # From the newline that ends the command: it may print nothing.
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

def canvas(name):
    """The screen as 144 rows of 160 colours; None while it is not graphics.
    Two corners of every scaled pixel must agree, or it is None there."""
    path = "%s-%s.ppm" % (dump, name)
    data = fetch('screendump "%s"' % path, path)
    head = re.match(rb"P6\s+640\s+480\s+255\s", data)
    if not head or len(data) - head.end() != 640 * 480 * 3:
        return None
    body = data[head.end():]
    left, top = (640 - 160 * scale) // 2, (480 - 144 * scale) // 2

    def at(x, y):
        i = (y * 640 + x) * 3
        return tuple(body[i:i + 3])

    out = []
    for y in range(144):
        line = []
        for x in range(160):
            a = at(left + x * scale, top + y * scale)
            b = at(left + x * scale + scale - 1, top + y * scale + scale - 1)
            line.append(a if a == b else None)
        out.append(line)
    return out

def differences(got, want): # the VGA DAC keeps 6 bits per channel
    return [(x, y) for y in range(144) for x in range(160)
            if got[y][x] is None or
            any(abs(a - b) > 4 for a, b in zip(got[y][x], want[y][x]))]

def expect(name, grid, pointer):
    """Wait until the whole canvas shows GRID with the pointer at POINTER."""
    name = "%dx-%s" % (scale, name)
    want = render(grid, pointer)
    deadline = time.time() + 6.0
    while True:
        got = canvas(name)
        bad = differences(got, want) if got else "no graphics screen"
        if not bad:
            return
        if time.time() > deadline:
            raise SystemExit("%s: %s; Game Boy pixels differ, first at %r"
                             % (name, len(bad) if got else bad, bad[0]))
        time.sleep(0.1)

def text_screen():
    cells = fetch('pmemsave 0xb8000 4000 "%s-text.bin"' % dump, dump + "-text.bin")
    return [cells[r * 160:r * 160 + 160:2].decode("latin-1").rstrip() for r in range(25)]

# ---- mouse: all places are canvas pixels ----

where = CENTRE

def click(x, y):
    """Move the pointer to X, Y and click the left button."""
    global where
    dx, dy = (x - where[0]) * scale, (y - where[1]) * scale
    while dx or dy:
        sx, sy = max(-60, min(60, dx)), max(-60, min(60, dy))
        command("mouse_move %d %d" % (sx, sy))
        dx, dy = dx - sx, dy - sy
        time.sleep(0.04)
    where = (x, y)
    time.sleep(0.15)
    command("mouse_button 1")
    time.sleep(0.1)
    command("mouse_button 0")
    time.sleep(0.15)

def prompt(open_it, text, end):
    """Open the prompt, check the text screen, type TEXT and press END."""
    global where
    start = len(serial_text())
    open_it()
    wait_from(start, ASK, 6.0)
    time.sleep(0.2)
    rows = text_screen()
    if rows[0] != ASK.rstrip() or any(rows[1:]):
        raise SystemExit("prompt screen: %r" % rows)
    type_text(text)
    sendkey(end)
    where = CENTRE # ui_start puts the pointer back

def begin():
    global where
    at = start_line("guidemo")
    where = CENTRE
    expect("start", window("Game Boy"), CENTRE)
    return at

def finish(at):
    wait_from(at, PROMPT, 6.0)
    if run_line("status") != "0\n":
        raise SystemExit("guidemo did not exit 0")
    if run_line("echo back") != "back\n":
        raise SystemExit("G-Shell does not work after guidemo")

def with_mouse():
    at = begin()
    click(130, 12) # Print is disabled
    expect("disabled", window("Game Boy"), (130, 12))

    click(70, 12)
    expect("dialog", dialog("Game Boy"), (70, 12))
    # Close is outside the dialog; the others are one pixel beside OK.
    for x, y in ((138, 4), (47, 84), (112, 84), (80, 79), (80, 88)):
        click(x, y)
        expect("dialog-stays", dialog("Game Boy"), (x, y))
    click(48, 80) # first pixel of OK
    expect("dialog-closed", window("Game Boy"), (48, 80))
    click(111, 15) # last pixel of About
    expect("dialog-again", dialog("Game Boy"), (111, 15))
    click(111, 87) # last pixel of OK
    expect("dialog-closed", window("Game Boy"), (111, 87))

    prompt(lambda: click(24, 12), "PC mouse", "ret")
    expect("accepted", window("PC mouse"), CENTRE)
    prompt(lambda: click(24, 12), "no", "ctrl-d")
    expect("cancelled", window("PC mouse"), CENTRE)
    prompt(lambda: click(24, 12), "abcdefghijkl", "ret") # 12, one too many
    expect("too-long", window("PC mouse"), CENTRE)
    click(112, 0) # first pixel of Close
    finish(at)
    print("PASS: %dx mouse: window, menu, dialog, prompt, Close" % scale)

def steer(grid, axis, low, high, less, more):
    """Tap arrow keys until the pointer is between LOW and HIGH on AXIS."""
    plain = render(grid)

    def find():
        got = canvas("%dx-keys" % scale)
        bad = differences(got, plain) if got else []
        # The tip is the first pixel of the picture, and an outline.
        return (min(x for x, y in bad), min(y for x, y in bad)) if bad else None

    for _ in range(60):
        tip = find()
        if tip and tip != find(): # still moving, as in desk.sh
            continue
        if tip:
            if low <= tip[axis] <= high:
                expect("keys", grid, tip)
                return
            sendkey(less if tip[axis] > high else more, 60)
        time.sleep(0.05)
    raise SystemExit("the arrow keys did not reach %d to %d" % (low, high))

def with_keys():
    at = begin()
    grid = window("Game Boy")
    sendkey("up", 700)
    steer(grid, 1, 8, 15, "up", "down") # on About
    sendkey("ret")
    time.sleep(0.3)
    steer(dialog("Game Boy"), 1, 8, 15, "up", "down") # shows the dialog
    sendkey("esc")
    time.sleep(0.3)
    sendkey("left", 500)
    steer(grid, 0, 8, 47, "left", "right") # on Edit
    prompt(lambda: sendkey("ret"), "Keys", "ret")
    expect("keys-accepted", window("Keys"), CENTRE)
    sendkey("esc")
    finish(at)
    print("PASS: %dx keys: arrows, Enter, Esc, typed text" % scale)

scale = 3
wait_from(0, "TanuX splash: waiting for key", 10.0)
sock = connect_monitor(4.0)
try:
    sendkey("spc")
    at = wait_from(0, "G-Shell ready.", 22.0)
    wait_from(at, PROMPT, 6.0)
    with_mouse()
    with_keys()
    run_line("echo scale=2 > /etc/screen.conf")
    scale = 2
    with_mouse()
finally:
    sock.close()
PY
status=$?
set -e

if [ "$status" -ne 0 ]; then
    echo "GBUI session failed" >&2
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

echo "PASS: TanuX PC GBUI toolkit and guidemo"
