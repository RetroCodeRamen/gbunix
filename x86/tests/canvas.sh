#!/bin/sh
# Focused QEMU check of the graphics canvas (C-021, C-050, C-051; ABI
# calls 57-59). Boots the floppy, runs `hwtest canvas` from G-Shell and:
#   1. compares a screendump with the whole expected picture, built here
#      from kernel/font.py, kernel/color.py and the tokens in palette.h:
#      640x480, cream border, 160x144 centred, every Game Boy pixel one
#      uniform 3x3 block;
#   2. returns to G-Shell and requires the text screen to look exactly as
#      before (mode, font, colours), with the earlier text still there;
#   3. repeats 1 with scale=2 in /etc/screen.conf (2x2 blocks).
# Writes only under x86/build. Does not touch physical disks or the
# network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
REPO=$(CDPATH= cd -- "$ROOT/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/canvas-serial.log"
QEMU_LOG="$BUILD/canvas-qemu.log"
MONITOR="$BUILD/canvas.mon"
DUMP="$BUILD/canvas"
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

timeout -k 2 100 "$QEMU" \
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
import ast, os, re, socket, sys, time

monitor, serial, dump, repo = sys.argv[1:5]
PROMPT = "/home> "
CREAM, NAVY, MOUNTAIN, PAINT, TASKS = 0, 1, 2, 4, 5
TILE, FLIP_X, FLIP_Y = 8, 32, 64

# ---- the expected 160x144 picture ----

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(repo, "kernel"))
from font import tiles
FONT = tiles()

def source(*parts):
    with open(os.path.join(repo, *parts), encoding="utf-8") as fh:
        return fh.read()

def split(v):
    return v >> 16 & 255, v >> 8 & 255, v & 255

GB = ast.literal_eval(re.search(r"^PALETTES=(\[.*\])$", source("kernel", "color.py"), re.M).group(1))
TOKEN = {name: split(int(value, 16)) for name, value in
         re.findall(r"^#define TX_RGB_(\w+)\s+0x(\w{6})u", source("x86", "kernel", "palette.h"), re.M)}
# Tokens replace these Game Boy colours; white is cream (GUI-GUIDE rule 3).
SPECIAL = {(0, 0): "CREAM", (0, 1): "BORDER_LIGHT", (0, 2): "BORDER_DARK",
           (0, 3): "INK", (1, 0): "NAVY", (4, 3): "INK"}

def color(pal, c):
    v = GB[pal][c]
    if (pal, c) in SPECIAL or v == 0x7fff:
        return TOKEN[SPECIAL.get((pal, c), "CREAM")]
    return tuple((v >> s & 31) << 3 | (v >> s & 31) >> 2 for s in (0, 5, 10))

def picture():
    corner = bytes([255, 255] + [128, 128] * 7)
    solid = [bytes([255 * (c & 1), 255 * (c >> 1)] * 8) for c in range(4)]
    grid = [[(32, CREAM)] * 20 for _ in range(18)]

    def text(y, x, s, pal):
        for i, ch in enumerate(s):
            grid[y][x + i] = (ord(ch), pal)

    text(0, 1, " TanuX PC canvas  ", NAVY)
    for y, x, flip in ((0, 0, 0), (0, 19, FLIP_X), (17, 0, FLIP_Y), (17, 19, FLIP_X | FLIP_Y)):
        grid[y][x] = (4, TILE | NAVY | flip)
    for i, (name, pal) in enumerate((("cream   ", CREAM), ("navy    ", NAVY),
                                     ("mountain", MOUNTAIN), ("paint   ", PAINT),
                                     ("tasks   ", TASKS))):
        text(2 + 2 * i, 1, name, pal)
        for c in range(4):
            grid[2 + 2 * i][10 + 2 * c] = grid[2 + 2 * i][11 + 2 * c] = (c, TILE | pal)
    grid[12][6] = (ord("R") | 128, CREAM)
    text(15, 1, "Enter if good", CREAM)
    text(16, 1, "n bad   s skip", CREAM)

    out = [[None] * 160 for _ in range(144)]
    for row in range(18):
        for col in range(20):
            tile, attr = grid[row][col]
            data = ((solid + [corner])[tile] if attr & TILE
                    else FONT[tile * 16:tile * 16 + 16])
            for y in range(8):
                for x in range(8):
                    sy = 7 - y if attr & FLIP_Y else y
                    sx = 7 - x if attr & FLIP_X else x
                    lo, hi = data[sy * 2], data[sy * 2 + 1]
                    c = (lo >> (7 - sx) & 1) | (hi >> (7 - sx) & 1) << 1
                    out[row * 8 + y][col * 8 + x] = color(attr & 7, c)
    for y in range(16): # the 16x16 bitmap at cell row 12, column 2
        for x in range(16):
            out[96 + y][16 + x] = color(CREAM, ((x >> 2) + (y >> 1)) & 3)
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

def sendkey(key):
    sock.sendall(("sendkey %s 30\n" % key).encode("ascii"))
    time.sleep(0.08)

NAMED = {" ": "spc", "/": "slash", ".": "dot", "=": "equal", ">": "shift-dot"}

def start_line(text):
    start = len(serial_text())
    for ch in text:
        sendkey(NAMED.get(ch, ch))
    sendkey("ret")
    return wait_from(start, "> " + text + "\n", 6.0)

def run_line(text):
    start = start_line(text)
    # From the newline that ends the command: it may print nothing.
    end = wait_from(start - 1, "\n" + PROMPT, 8.0) - len(PROMPT)
    return serial_text()[start:end]

def fetch(command, path):
    """Run a monitor command that writes PATH; return the finished file."""
    if os.path.exists(path):
        os.unlink(path)
    sock.sendall((command + "\n").encode("ascii"))
    last = -1
    deadline = time.time() + 5.0
    while time.time() < deadline:
        time.sleep(0.1)
        size = os.path.getsize(path) if os.path.exists(path) else 0
        if size and size == last:
            with open(path, "rb") as fh:
                return fh.read()
        last = size
    raise SystemExit("no file from: " + command)

def screendump(name):
    path = "%s-%s.ppm" % (dump, name)
    data = fetch('screendump "%s"' % path, path)
    m = re.match(rb"P6\s+(\d+)\s+(\d+)\s+255\s", data)
    if not m:
        raise SystemExit("not a PPM: " + path)
    w, h = int(m.group(1)), int(m.group(2))
    body = data[m.end():]
    if len(body) != w * h * 3:
        raise SystemExit("short PPM: " + path)
    return w, h, body

def near(a, b): # the VGA DAC keeps 6 bits per channel
    return all(abs(p - q) <= 4 for p, q in zip(a, b))

def check_picture(name, scale):
    # The picture is drawn dark and then loaded once more while visible.
    time.sleep(1.0)
    w, h, body = screendump(name)
    if (w, h) != (640, 480):
        raise SystemExit("canvas screen is %dx%d, not 640x480" % (w, h))
    left, top = (640 - 160 * scale) // 2, (480 - 144 * scale) // 2
    want = picture()
    for y in range(480):
        for x in range(640):
            at = (y * 640 + x) * 3
            got = tuple(body[at:at + 3])
            gx, gy = (x - left) // scale, (y - top) // scale
            inside = 0 <= gx < 160 and 0 <= gy < 144
            exp = want[gy][gx] if inside else TOKEN["CREAM"]
            if not near(got, exp):
                raise SystemExit("scale %d: pixel (%d, %d), Game Boy pixel (%d, %d), is %r, not %r"
                                 % (scale, x, y, gx, gy, got, exp))
            # Exact equality inside one block, not only near the colour.
            if inside:
                a = ((top + gy * scale) * 640 + left + gx * scale) * 3
                if got != tuple(body[a:a + 3]):
                    raise SystemExit("block (%d, %d) is not uniform" % (gx, gy))
    print("PASS: %dx canvas: 640x480, 160x144 at (%d, %d), every pixel as expected"
          % (scale, left, top))

def run_canvas(name, scale):
    at = start_line("hwtest canvas")
    at = wait_from(at, "Press Enter if it is good, n if not\n", 6.0)
    check_picture(name, scale)
    sendkey("ret")
    at = wait_from(at, "PASS  Canvas\n", 6.0)
    wait_from(at, PROMPT, 6.0)

wait_from(0, "TanuX splash: waiting for key", 10.0)
sock = connect_monitor(4.0)
sock.setblocking(True)
try:
    sendkey("spc")
    at = wait_from(0, "G-Shell ready.", 22.0)
    wait_from(at, PROMPT, 6.0)

    run_line("clear")
    before = screendump("text-before")
    if before[:2] == (640, 480):
        raise SystemExit("text screen already looks like graphics")
    run_line("echo first line")
    run_canvas("3x", 3)

    time.sleep(0.2)
    cells = fetch('pmemsave 0xb8000 4000 "%s-text.bin"' % dump, dump + "-text.bin")
    rows = [cells[r * 160:r * 160 + 160:2].decode("latin-1").rstrip() for r in range(25)]
    for line in ("first line", "PASS  Canvas"):
        if line not in rows:
            raise SystemExit("text screen lacks %r after the canvas: %r" % (line, rows))
    if run_line("status") != "0\n":
        raise SystemExit("hwtest canvas did not exit 0")
    run_line("clear")
    # The cursor blinks, so allow a few tries to meet the same phase.
    for _ in range(20):
        after = screendump("text-after")
        if after == before:
            break
    else:
        raise SystemExit("text screen differs after the canvas: %r, was %r" % (after[:2], before[:2]))
    print("PASS: text screen is identical after the canvas (%dx%d)" % after[:2])

    run_line("echo scale=2 > /etc/screen.conf")
    run_canvas("2x", 2)
finally:
    sock.close()
PY
status=$?
set -e

if [ "$status" -ne 0 ]; then
    echo "canvas session failed" >&2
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

echo "PASS: TanuX PC graphics canvas"
