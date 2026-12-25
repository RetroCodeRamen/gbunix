#!/bin/sh
# Focused QEMU check of the PS/2 mouse and the arrow-key pointer (C-033,
# C-051; ABI call 60). Boots the floppy and runs `hwtest mouse`, which uses
# the unchanged c_sdk/sdcc/mouse.h and prints position and buttons at every
# button change. QEMU mouse events come from QMP, keys from the monitor.
#   1. arrow keys: Enter, Esc and Ctrl are the pointer buttons, the pointer
#      speeds up and stops at every edge, Enter in the box passes;
#   2. mouse at 3x: three counts are one canvas pixel, the rest is kept,
#      left, right and middle buttons, a drag, a click that is over before
#      the next frame, clamping at both corners, keys and mouse together,
#      the pointer picture, a click in the box passes;
#   3. mouse use at the shell prompt types nothing, a button held while the
#      program starts is no click, and at 2x two counts are one pixel.
# Writes only under x86/build. Does not touch physical disks or the
# network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/mouse-serial.log"
QEMU_LOG="$BUILD/mouse-qemu.log"
MONITOR="$BUILD/mouse.mon"
QMP="$BUILD/mouse.qmp"
DUMP="$BUILD/mouse"
QEMU=${QEMU:-qemu-system-i386}

if [ ! -f "$IMG" ]; then
    echo "missing image: $IMG" >&2
    exit 1
fi
if ! command -v "$QEMU" >/dev/null 2>&1; then
    echo "missing emulator: $QEMU" >&2
    exit 1
fi

rm -f "$SERIAL" "$QEMU_LOG" "$MONITOR" "$QMP" "$DUMP"-*.ppm

timeout -k 2 200 "$QEMU" \
    -machine pc \
    -cpu pentium \
    -m 32 \
    -drive file="$IMG",format=raw,if=floppy \
    -boot a \
    -display none \
    -serial file:"$SERIAL" \
    -monitor unix:"$MONITOR",server,nowait \
    -qmp unix:"$QMP",server,nowait \
    -no-reboot \
    >"$QEMU_LOG" 2>&1 &
qpid=$!

cleanup() {
    kill "$qpid" 2>/dev/null || true
    wait "$qpid" 2>/dev/null || true
    rm -f "$MONITOR" "$QMP"
}
trap cleanup EXIT

set +e
python3 - "$MONITOR" "$QMP" "$SERIAL" "$DUMP" "$ROOT" <<'PY'
import json, os, re, socket, sys, time

monitor, qmp_path, serial, dump, root = sys.argv[1:6]
PROMPT = "/home> "
LEFT, RIGHT, MIDDLE = 16, 32, 128 # primary, secondary, menu
KEYS, MOUSE = 1, 3
ARROWS = "with the arrow keys, press Enter\n"
CLICK = "with the mouse, click left\n"
LINE = re.compile(r"  at (\d+) (\d+) down (\d+) up (\d+) held (\d+) source (\d+)\n")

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

def connect(path, timeout=4.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            s.connect(path)
            return s
        except OSError:
            s.close()
            time.sleep(0.05)
    raise SystemExit("socket not ready: " + path)

def sendkey(key, hold=30):
    sock.sendall(("sendkey %s %d\n" % (key, hold)).encode("ascii"))
    time.sleep(hold / 1000.0 + 0.1)

NAMED = {" ": "spc", "/": "slash", ".": "dot", "=": "equal", ">": "shift-dot"}

def start_line(text):
    start = len(serial_text())
    for ch in text:
        sendkey(NAMED.get(ch, ch))
    sendkey("ret")
    return wait_from(start, "> " + text + "\n", 6.0)

def run_line(text):
    start = start_line(text)
    end = wait_from(start - 1, "\n" + PROMPT, 8.0) - len(PROMPT)
    return serial_text()[start:end]

def qmp(command, **arguments):
    msg = {"execute": command}
    if arguments:
        msg["arguments"] = arguments
    qsock.write(json.dumps(msg) + "\n")
    qsock.flush()
    while True:
        reply = json.loads(qsock.readline())
        if "error" in reply:
            raise SystemExit("QMP: %r" % reply)
        if "return" in reply:
            return

def move(dx, dy):
    qmp("input-send-event", events=[
        {"type": "rel", "data": {"axis": "x", "value": dx}},
        {"type": "rel", "data": {"axis": "y", "value": dy}}])

def button(name, down):
    qmp("input-send-event", events=[
        {"type": "btn", "data": {"button": name, "down": down}}])

def push(dx, dy):
    """Far more movement than the canvas has, in small steps."""
    for _ in range(8):
        move(dx, dy)
        time.sleep(0.03)

seen = 0 # serial offset of the next unread line

def event():
    global seen
    deadline = time.time() + 4.0
    while time.time() < deadline:
        m = LINE.search(serial_text(), seen)
        if m:
            seen = m.end()
            return tuple(int(v) for v in m.groups())
        time.sleep(0.02)
    raise SystemExit("no pointer line after:\n" + serial_text()[seen:])

def expect(what, *want):
    got = event()
    if got != want:
        raise SystemExit("%s: got %r, not %r (x, y, down, up, held, source)"
                         % (what, got, want))

def click(what, x, y, name="left", bit=LEFT):
    time.sleep(0.1) # let earlier movement arrive
    button(name, True)
    expect(what, x, y, bit, 0, bit, MOUSE)
    button(name, False)
    expect(what + ", release", x, y, 0, bit, 0, MOUSE)

def key(what, name, bit, x, y):
    sendkey(name)
    expect(what, x, y, bit, 0, bit, KEYS)
    expect(what + ", release", x, y, 0, bit, 0, KEYS)

def quiet(what):
    time.sleep(0.3)
    if LINE.search(serial_text(), seen):
        raise SystemExit("%s: unexpected event %r" % (what, event()))

def begin(prompt, start):
    """The prompt comes just before the picture, which drops earlier input."""
    global seen
    seen = wait_from(start, prompt, 6.0)
    time.sleep(1.0)

# ---- the pointer picture ----

with open(os.path.join(root, "kernel", "palette.h"), encoding="utf-8") as fh:
    TOKEN = {n: tuple(int(v[i:i + 2], 16) for i in (0, 2, 4)) for n, v in
             re.findall(r"^#define TX_RGB_(\w+)\s+0x(\w{6})u", fh.read(), re.M)}
# 1 outline, 2 light, 3 amber, "." transparent.
INKS = {"1": TOKEN["INK"], "2": TOKEN["CREAM"], "3": TOKEN["ROW_AMBER"]}

def shape_from(data):
    out = []
    for lo, hi in zip(data[::2], data[1::2]):
        out.append("".join(".123"[(lo >> b & 1) | (hi >> b & 1) << 1]
                           for b in range(7, -1, -1)))
    return out

# The cursor of c_sdk/sdcc/lib/ui_session.c, as hwtest loads it.
SHAPE = shape_from([128, 0, 192, 0, 160, 64, 144, 96, 136, 112, 188, 64, 200, 16, 152, 0])

def check_pointer(name, scale, px, py):
    """Compare the canvas around PX, PY (None: no pointer) with the picture."""
    path = "%s-%s.ppm" % (dump, name)
    sock.sendall(('screendump "%s"\n' % path).encode("ascii"))
    size, deadline = -1, time.time() + 5.0
    while True:
        time.sleep(0.1)
        now = os.path.getsize(path) if os.path.exists(path) else 0
        if now and now == size:
            break
        size = now
        if time.time() > deadline:
            raise SystemExit("no screendump")
    with open(path, "rb") as fh:
        data = fh.read()
    head = re.match(rb"P6\s+640\s+480\s+255\s", data)
    if not head:
        raise SystemExit("screendump is not 640x480")
    body = data[head.end():]
    left, top = (640 - 160 * scale) // 2, (480 - 144 * scale) // 2
    # All rows above the text line, without the words in the box.
    for y in range(top, top + 120 * scale):
        for x in range(left, left + 160 * scale):
            gx, gy = (x - left) // scale, (y - top) // scale
            if gx < 64 and 64 <= gy < 80:
                continue
            want = TOKEN["NAVY"] if gx < 64 and 48 <= gy < 96 else TOKEN["CREAM"]
            if 0 <= gx - px < 8 and 0 <= gy - py < 8:
                want = INKS.get(SHAPE[gy - py][gx - px], want)
            got = body[(y * 640 + x) * 3:(y * 640 + x) * 3 + 3]
            if any(abs(a - b) > 4 for a, b in zip(got, want)):
                raise SystemExit("%s: Game Boy pixel (%d, %d) is %r, not %r"
                                 % (name, gx, gy, tuple(got), want))

wait_from(0, "TanuX splash: waiting for key", 10.0)
sock = connect(monitor)
raw = connect(qmp_path)
raw.settimeout(5.0)
qsock = raw.makefile("rw", encoding="utf-8")
try:
    qsock.readline() # greeting
    qmp("qmp_capabilities")
    sendkey("spc")
    at = wait_from(0, "G-Shell ready.", 22.0)
    wait_from(at, PROMPT, 6.0)
    if "mouse: PS/2 on IRQ12\n" not in serial_text():
        raise SystemExit("the kernel found no mouse")

    # 1. Arrow keys.
    begin(ARROWS, start_line("hwtest mouse"))
    key("Enter", "ret", LEFT, 80, 72)
    key("Esc", "esc", RIGHT, 80, 72)
    key("Ctrl alone", "ctrl", MIDDLE, 80, 72)
    sendkey("right", 1500)
    key("right edge", "ret", LEFT, 159, 72)
    sendkey("down", 1500)
    key("lower right corner", "ret", LEFT, 159, 143)
    # 75 frames cover 159 pixels only when the pointer speeds up.
    sendkey("left", 1500)
    key("lower left corner", "ret", LEFT, 0, 143)
    sendkey("up", 1500)
    key("upper left corner", "ret", LEFT, 0, 0)
    sendkey("down", 700)
    for _ in range(20):
        sendkey("ret")
        deadline = time.time() + 4.0
        while time.time() < deadline: # a line, or the end of the check
            new = serial_text()[seen:]
            if "PASS  Arrow pointer\n" in new or LINE.search(new):
                break
            time.sleep(0.02)
        if "PASS  Arrow pointer\n" in new:
            break
        x, y = event()[:2]
        event()
        sendkey("down" if y < 48 else "up", 100)
    at = wait_from(seen, "PASS  Arrow pointer\n", 1.0)
    print("PASS: arrow keys move, speed up, clamp and click")

    # 2. Mouse at 3x.
    begin(CLICK, at)
    click("mouse without movement", 80, 72)
    move(-30, 0)
    click("30 counts left", 70, 72)
    move(0, 30)
    click("30 counts down", 70, 82)
    move(2, 0)
    click("2 counts are no pixel yet", 70, 82)
    move(1, 0)
    click("the third count", 71, 82)
    click("right button", 71, 82, "right", RIGHT)
    click("middle button", 71, 82, "middle", MIDDLE)
    button("left", True)
    expect("drag start", 71, 82, LEFT, 0, LEFT, MOUSE)
    move(60, -30)
    time.sleep(0.1)
    button("right", True)
    expect("second button", 91, 72, RIGHT, 0, LEFT | RIGHT, MOUSE)
    button("left", False)
    expect("drag end", 91, 72, 0, LEFT, RIGHT, MOUSE)
    button("right", False)
    expect("second release", 91, 72, 0, RIGHT, 0, MOUSE)
    button("left", True) # over at once, then away from the place
    button("left", False)
    move(90, 0)
    expect("quick click", 91, 72, LEFT, 0, LEFT, MOUSE)
    expect("quick click, release", 91, 72, 0, LEFT, 0, MOUSE)
    click("after the quick click", 121, 72)
    push(100, 100)
    click("lower right corner", 159, 143)
    push(-100, -100)
    click("upper left corner", 0, 0)
    move(30, 60)
    click("back from the corner at once", 10, 20)
    key("Enter with a mouse", "ret", LEFT, 10, 20)
    sendkey("right", 300)
    time.sleep(0.1)
    button("left", True)
    x, y, down, up, held, source = event()
    if not 14 <= x <= 60 or (y, down, up, held, source) != (20, LEFT, 0, LEFT, MOUSE):
        raise SystemExit("arrow key, then mouse: %r" % ((x, y, down, up, held, source),))
    button("left", False)
    event()

    push(-100, -100)
    move(300, 300)
    time.sleep(0.3)
    check_pointer("3x-free", 3, 100, 100)
    move(-120, -150)
    time.sleep(0.3)
    check_pointer("3x-box", 3, 60, 50) # over the box edge; 100, 100 is clean
    push(100, 100)
    time.sleep(0.3)
    check_pointer("3x-gone", 3, 159, 143)
    push(-100, -100)
    move(30, 180)
    time.sleep(0.1)
    key("Enter in the box is not the mouse", "ret", LEFT, 10, 60)
    button("left", True)
    at = wait_from(seen, "PASS  Mouse\n", 4.0)
    button("left", False)
    wait_from(at, PROMPT, 6.0)
    if run_line("status") != "0\n":
        raise SystemExit("hwtest mouse did not exit 0")
    print("PASS: mouse at 3x: position, buttons, clamping, picture")

    # 3. At the prompt, then 2x.
    push(50, -50)
    button("right", True)
    button("right", False)
    if run_line("echo quiet") != "quiet\n":
        raise SystemExit("mouse input disturbed the prompt")
    run_line("echo scale=2 > /etc/screen.conf")
    button("left", True)
    at = start_line("hwtest mouse")
    begin(ARROWS, at)
    quiet("button held at the start")
    button("left", False)
    quiet("its release")
    sendkey("s")
    at = wait_from(seen, "SKIP  Arrow pointer (skipped)\n", 4.0)
    begin(CLICK, at)
    move(-30, 20)
    click("2x", 65, 82)
    check_pointer("2x", 2, 65, 82)
    push(100, 100)
    click("2x corner", 159, 143)
    sendkey("n")
    at = wait_from(seen, "FAIL  Mouse\n", 4.0)
    wait_from(at, PROMPT, 6.0)
    if run_line("status") != "1\n":
        raise SystemExit("a failed mouse check did not exit 1")
    print("PASS: quiet prompt, held button, mouse at 2x")
finally:
    raw.close()
    sock.close()
PY
status=$?
set -e

if [ "$status" -ne 0 ]; then
    echo "mouse session failed" >&2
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

echo "PASS: TanuX PC mouse and pointer"
