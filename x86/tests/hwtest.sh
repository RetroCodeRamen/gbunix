#!/bin/sh
# Focused QEMU regression for the PC self-test /usr/bin/hwtest. Boots the
# floppy image and runs hwtest from G-Shell three times:
#   1. answers every key prompt with that key, checks in VGA text dumps
#      that a typed line shows once (C-011b) and the Shift+PageUp
#      look-back, requires every check to PASS except
#      Ctrl+C (SKIP: this kernel does not deliver SIGINT yet), requires
#      the whole summary on one screen, returns to the shell with status
#      0, and compares /home/hwtest.log with what was printed;
#   2. with a background job running, requires the refusal and status 1; then
#      presses wrong keys and n, and requires FAIL and status 1, so the
#      test can fail;
#   3. skips every guided check and picks reboot.
# Writes only under x86/build. Does not touch physical disks or the
# network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/hwtest-serial.log"
QEMU_LOG="$BUILD/hwtest-qemu.log"
MONITOR="$BUILD/hwtest.mon"
VGA="$BUILD/hwtest-vga.bin"
QEMU=${QEMU:-qemu-system-i386}

if [ ! -f "$IMG" ]; then
    echo "missing image: $IMG" >&2
    exit 1
fi

if ! command -v "$QEMU" >/dev/null 2>&1; then
    echo "missing emulator: $QEMU" >&2
    exit 1
fi

rm -f "$SERIAL" "$QEMU_LOG" "$MONITOR" "$VGA"

set +e
timeout -k 2 300 "$QEMU" \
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
set -e

cleanup() {
    if [ -n "${qpid:-}" ] && kill -0 "$qpid" 2>/dev/null; then
        kill "$qpid" 2>/dev/null || true
        wait "$qpid" 2>/dev/null || true
    fi
    rm -f "$MONITOR"
}
trap cleanup EXIT

set +e
python3 - "$MONITOR" "$SERIAL" "$VGA" <<'PY'
import os, socket, sys, time

monitor, serial, vga = sys.argv[1:4]
PROMPT = "/home> "
AUTO = ["Pager pg", "Console size", "Memory", "Ramdisk", "Files", "Restore",
        "Directories", "Child CWD", "Spawn and wait", "Process table",
        "Timer sleep", "Background job", "Signals", "Pipes", "FD limits",
        "Text utilities", "Config files", "Boot version", "Graphics calls",
        "GBUI calls"]
KEYS = [("Key Enter", "Press Enter", "ret"),
        ("Key Esc", "Press Esc", "esc"),
        ("Key Backspace", "Press Backspace", "backspace"),
        ("Key Space", "Press Space", "spc"),
        ("Key Ctrl tap", "Tap Ctrl alone", "ctrl"),
        ("Key Alt tap", "Tap Alt alone", "alt"),
        ("Key Up", "Press Up", "up"),
        ("Key Down", "Press Down", "down"),
        ("Key Left", "Press Left", "left"),
        ("Key Right", "Press Right", "right"),
        ("Key Ctrl+D", "Hold Ctrl and press D", "ctrl-d"),
        ("Key Alt+Enter", "Hold Alt and press Enter", "alt-ret")]
CTRL_C = "Hold Ctrl and press C, then press Enter"
CHORDS = "Press Ctrl+K, then Alt+K, then Enter"
LINE = "Type hello and press Enter"
ONCE = "Press Enter if /test> hello shows once, n if hello shows again below it"
SCROLL = "Then press Enter if it did, n if it did not"
CANVAS = "Press Enter if it is good, n if not" # canvas.sh checks the picture
ARROWS = "Move the pointer into the box with the arrow keys, press Enter"
MOUSE = "Move the pointer into the box with the mouse, click left" # see mouse.sh
WINDOW = "nothing. Then click Yes in the dialog" # see gbui.sh
DESK = "Press Enter to start Desk. Open each menu, then leave with System,\nExit to shell" # see desk.sh
DESK_GOOD = "Press Enter if Desk looked right, n if not"
PAINT = "Press Enter to start Paint. In Paint press Enter to draw a dot, tap\nCtrl, then press Enter to save" # see desk.sh
NOTES = "Press Enter to start Notes. In Notes type a word, tap Ctrl, click\nSave, then hold Ctrl and press D" # see desk.sh
BROWSER = ("Press Enter to start Files. Click hwfiles.txt, Open, then Notes. Type a\n"
           "word, tap Ctrl, click Save, hold Ctrl and press D, then click Close") # see desk.sh
POWER = "r = reboot, o = power off, Enter = back to the shell"

def serial_text():
    try:
        with open(serial, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read().replace("\r", "")
    except FileNotFoundError:
        return ""

def wait_from(start, needle, timeout):
    """Wait for NEEDLE after offset START; return the offset past it."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        at = serial_text().find(needle, start)
        if at >= 0:
            return at + len(needle)
        time.sleep(0.05)
    raise SystemExit("missing %r after:\n%s" % (needle, serial_text()[start:][-1500:]))

def connect_monitor(timeout):
    deadline = time.time() + timeout
    last_err = None
    while time.time() < deadline:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.connect(monitor)
            sock.settimeout(2.0)
            try:
                sock.recv(4096)
            except socket.timeout:
                pass
            return sock
        except OSError as err:
            last_err = err
            sock.close()
            time.sleep(0.05)
    raise SystemExit("monitor socket not ready: %s" % last_err)

def sendkey(key):
    sock.sendall(("sendkey %s 30\n" % key).encode("ascii"))
    time.sleep(0.08)

NAMED = {" ": "spc", "/": "slash", ".": "dot", "-": "minus", "&": "shift-7"}

def start_line(text):
    """Type a G-Shell line; return the offset of its output."""
    start = len(serial_text())
    for ch in text:
        sendkey(NAMED.get(ch, ch))
    sendkey("ret")
    return wait_from(start, "> " + text + "\n", 6.0)

def run_line(text, timeout=8.0):
    start = start_line(text)
    end = wait_from(start, "\n" + PROMPT, timeout) - len(PROMPT)
    return serial_text()[start:end]

def dump_vga():
    if os.path.exists(vga):
        os.unlink(vga)
    sock.sendall(('pmemsave 0xb8000 4000 "%s"\n' % vga).encode("ascii"))
    deadline = time.time() + 3.0
    while not (os.path.exists(vga) and os.path.getsize(vga) == 4000):
        if time.time() > deadline:
            raise SystemExit("no VGA text dump")
        time.sleep(0.05)
    with open(vga, "rb") as fh:
        chars = fh.read()[::2]
    return ["".join(chr(c) for c in chars[r * 80:r * 80 + 80]).rstrip()
            for r in range(25)]

def answer_canvas(at, key, line):
    """The prompt comes just before the picture, which drops earlier keys."""
    at = wait_from(at, CANVAS + "\n", 5.0)
    time.sleep(1.0)
    sendkey(key)
    return wait_from(at, line, 5.0)

def use_pointers(at):
    """The box is at the left edge, level with the pointer."""
    at = wait_from(at, ARROWS + "\n", 5.0)
    time.sleep(1.0)
    sock.sendall(b"sendkey left 1500\n")
    time.sleep(1.7)
    sendkey("ret")
    at = wait_from(at, "PASS  Arrow pointer\n", 5.0)
    at = wait_from(at, MOUSE + "\n", 5.0)
    time.sleep(1.0)
    for _ in range(4):
        sock.sendall(b"mouse_move -100 0\n")
        time.sleep(0.05)
    sock.sendall(b"mouse_button 1\n")
    time.sleep(0.1)
    sock.sendall(b"mouse_button 0\n")
    return wait_from(at, "PASS  Mouse\n", 5.0)

def use_window(at):
    """Click Good in the window, then Yes: three counts per canvas pixel,
    from the centre (80, 72) to (32, 44) and on to (48, 84)."""
    at = wait_from(at, WINDOW + "\n", 5.0)
    time.sleep(1.0)
    for dx, dy in ((-72, -42), (24, 60)):
        for _ in range(2):
            sock.sendall(b"mouse_move %d %d\n" % (dx, dy))
            time.sleep(0.1)
        sock.sendall(b"mouse_button 1\n")
        time.sleep(0.1)
        sock.sendall(b"mouse_button 0\n")
        time.sleep(0.4)
    return wait_from(at, "PASS  GBUI window\n", 5.0)

def use_desk(at):
    """From Desk's first pointer place (32, 34) to System (116, 8), then
    down to Exit to shell (116, 56)."""
    at = wait_from(at, DESK + "\n", 5.0)
    sendkey("ret")
    time.sleep(1.5)
    for dx, dy in ((84, -26), (0, 48)):
        for _ in range(3): # three counts per canvas pixel
            sock.sendall(b"mouse_move %d %d\n" % (dx, dy))
            time.sleep(0.1)
        sock.sendall(b"mouse_button 1\n")
        time.sleep(0.1)
        sock.sendall(b"mouse_button 0\n")
        time.sleep(0.4)
    at = wait_from(at, DESK_GOOD + "\n", 5.0)
    sendkey("ret")
    return wait_from(at, "PASS  Desk\n", 5.0)

def use_paint(at):
    """Start Paint, draw a dot, open the menu, save."""
    at = wait_from(at, PAINT + "\n", 5.0)
    sendkey("ret")
    time.sleep(1.5)
    for key in ("ret", "ctrl", "ret"):
        sendkey(key)
        time.sleep(0.4)
    return wait_from(at, "PASS  Paint\n", 5.0)

def use_notes(at):
    """Start Notes, type hi, click Save in the menu (from the centre (80, 72)
    to (20, 12)), close."""
    at = wait_from(at, NOTES + "\n", 5.0)
    sendkey("ret")
    time.sleep(1.5)
    for key in ("h", "i", "ctrl"):
        sendkey(key)
    time.sleep(1.5)
    for _ in range(3): # three counts per canvas pixel
        sock.sendall(b"mouse_move -60 -60\n")
        time.sleep(0.1)
    sock.sendall(b"mouse_button 1\n")
    time.sleep(0.1)
    sock.sendall(b"mouse_button 0\n")
    time.sleep(1.5)
    sendkey("ctrl-d")
    return wait_from(at, "PASS  Notes\n", 5.0)

def use_browser(at):
    """Start Files; every program puts the pointer in the centre (80, 72).
    /home holds only hwfiles.txt here, so it is the first row."""
    def click(dx, dy): # even canvas pixels; three counts each
        for _ in range(6):
            sock.sendall(b"mouse_move %d %d\n" % (dx // 2, dy // 2))
            time.sleep(0.05)
        time.sleep(0.2)
        sock.sendall(b"mouse_button 1\n")
        time.sleep(0.1)
        sock.sendall(b"mouse_button 0\n")
        time.sleep(0.4)
    at = wait_from(at, BROWSER + "\n", 5.0)
    sendkey("ret")
    time.sleep(1.5)
    click(-60, -36) # hwfiles.txt (20, 36)
    click(20, 88)   # Open (40, 124)
    time.sleep(1.5)
    click(-40, 44)  # Notes (40, 116)
    time.sleep(1.5)
    for key in ("h", "i", "ctrl"):
        sendkey(key)
    time.sleep(1.5)
    click(-60, -60) # Save (20, 12)
    time.sleep(1.5)
    sendkey("ctrl-d")
    time.sleep(1.5)
    click(60, -68)  # Close (140, 4)
    return wait_from(at, "PASS  File browser\n", 5.0)

def refuse_pointers(at, key, word, note):
    for name, prompt in (("Arrow pointer", ARROWS), ("Mouse", MOUSE),
                         ("GBUI window", WINDOW), ("Desk", DESK),
                         ("Paint", PAINT), ("Notes", NOTES),
                         ("File browser", BROWSER)):
        at = wait_from(at, prompt + "\n", 5.0)
        time.sleep(1.0)
        sendkey(key)
        at = wait_from(at, "%s  %s%s\n" % (word, name, note), 5.0)
        status[name] = word
    return at

def type_hello(at):
    at = wait_from(at, LINE + "\n", 5.0)
    for key in ("h", "e", "l", "l", "o", "ret"):
        sendkey(key)
    return wait_from(at, ONCE + "\n", 5.0)

def expected_summary(status):
    names = list(status)
    rows = (len(names) + 2) // 3
    out = ["TanuX PC HW TEST SUMMARY"]
    for i in range(rows):
        out.append("     ".join("%-16s%s" % (name, status[name])
                                for name in names[i::rows]))
    n = {v: list(status.values()).count(v) for v in ("PASS", "FAIL", "SKIP")}
    out.append("PASS %d  FAIL %d  SKIP %d" % (n["PASS"], n["FAIL"], n["SKIP"]))
    out.append("TESTS FAILED" if n["FAIL"]
               else "DONE; SOME SKIPPED" if n["SKIP"] else "ALL TESTS PASSED")
    return out

def finish(start, status):
    """Check the summary, on the serial log and on one VGA screen."""
    end = wait_from(start, POWER + "\n", 8.0)
    lines = expected_summary(status)
    body = serial_text()[start:end]
    if "\n".join(lines) + "\n" not in body:
        raise SystemExit("summary mismatch, want:\n%s\ngot:\n%s"
                         % ("\n".join(lines), body[-1800:]))
    time.sleep(0.2)
    screen = dump_vga()
    if lines[0] not in screen or lines[-1] not in screen:
        raise SystemExit("summary does not fit one screen: %r" % screen)
    return body

wait_from(0, "TanuX splash: waiting for key", 8.0)
sock = connect_monitor(4.0)
try:
    sendkey("spc")
    at = wait_from(0, "G-Shell ready.", 22.0)
    wait_from(at, PROMPT, 6.0)

    # 1. Everything, answered correctly.
    at = start_line("hwtest")
    at = wait_from(at, "TanuX PC HW TEST\n", 30.0)
    report_at = at - len("TanuX PC HW TEST\n")
    status = {}
    for name in AUTO:
        at = wait_from(at, "PASS  %s\n" % name, 40.0)
        status[name] = "PASS"
    for name, prompt, key in KEYS:
        at = wait_from(at, "\n" + prompt + "\n", 8.0)
        sendkey(key)
        at = wait_from(at, "PASS  " + name, 5.0)
        status[name] = "PASS"
    at = wait_from(at, CTRL_C + "\n", 5.0)
    sendkey("ctrl-c")
    sendkey("ret")
    at = wait_from(at, "SKIP  Key Ctrl+C (no signal on this build)\n", 5.0)
    status["Key Ctrl+C"] = "SKIP"
    at = wait_from(at, CHORDS + "\n", 5.0)
    for key in ("ctrl-k", "alt-k", "ret"):
        sendkey(key)
    at = wait_from(at, "PASS  Key chords\n", 5.0)
    status["Key chords"] = "PASS"
    at = type_hello(at)
    time.sleep(0.2)
    live = dump_vga()
    if live[21:] != [LINE, "/test> hello", ONCE, ""]:
        raise SystemExit("typed line does not show exactly once: %r" % live[18:])
    sendkey("ret")
    at = wait_from(at, "PASS  Command line\n", 5.0)
    status["Command line"] = "PASS"
    at = wait_from(at, SCROLL + "\n", 5.0)
    time.sleep(0.2)
    live = dump_vga()
    if "SCROLL" in live[24] or not any(r == "scroll line 30" for r in live):
        raise SystemExit("unexpected screen before Shift+PageUp: %r" % live)
    sendkey("shift-pgup")
    time.sleep(0.3)
    back = dump_vga()
    if not back[24].endswith("SCROLL") or back[12:24] != live[:12]:
        raise SystemExit("Shift+PageUp did not look back 12 rows: %r" % back)
    sendkey("ret")
    at = wait_from(at, "PASS  Shift+PageUp\n", 5.0)
    status["Shift+PageUp"] = "PASS"
    at = answer_canvas(at, "ret", "PASS  Canvas\n")
    status["Canvas"] = "PASS"
    at = use_pointers(at)
    status["Arrow pointer"] = status["Mouse"] = "PASS"
    at = use_window(at)
    status["GBUI window"] = "PASS"
    at = use_desk(at)
    status["Desk"] = "PASS"
    at = use_paint(at)
    status["Paint"] = "PASS"
    at = use_notes(at)
    status["Notes"] = "PASS"
    at = use_browser(at)
    status["File browser"] = "PASS"
    finish(at, status)
    printed = serial_text()[report_at:]
    report = printed[:printed.index("Report: pg /home/hwtest.log\n")]
    sendkey("ret")
    wait_from(at, "\n" + PROMPT, 6.0)
    if run_line("status") != "0\n":
        raise SystemExit("hwtest did not exit 0")
    # The work directory is gone; only the report is left.
    if run_line("ls -l") != "hwtest.log\n":
        raise SystemExit("hwtest left files in /home")
    # The report has everything printed except the numbered scroll lines
    # and the typed hello (twice on serial, which cannot erase).
    want = "".join(line + "\n" for line in report.split("\n")[:-1]
                   if not line.startswith("scroll line ")
                   and line not in ("/test> hello", "> hello"))
    got = run_line("cat /home/hwtest.log")
    if got != want + "\n":
        raise SystemExit("report %r != %r" % (got, want + "\n"))

    # 2. Refusal while a job runs, then failures must be reported.
    # jobloop prints tick lines at any time, so these waits look for the
    # wanted line and then the prompt instead of comparing exact output.
    # G-Shell writes a number, the text after it and the line end in
    # separate calls, so jobloop can print between them. jobloop prints no
    # digits: the digits of the output are the number G-Shell printed.
    begin = start_line("jobloop &")
    at = wait_from(begin, " started", 6.0)
    pid = "".join(c for c in serial_text()[begin:at] if c in "0123456789")
    if not pid:
        raise SystemExit("no PID before ' started'")
    wait_from(at, PROMPT, 6.0)
    at = start_line("hwtest")
    at = wait_from(at, "Stop other jobs first\n", 6.0)
    wait_from(at, PROMPT, 6.0)
    begin = start_line("status")
    at = wait_from(begin, PROMPT, 6.0)
    if "".join(c for c in serial_text()[begin:at] if c in "0123456789") != "1":
        raise SystemExit("refused hwtest did not exit 1")
    wait_from(start_line("kill " + pid), PROMPT, 6.0)
    wait_from(start_line("wait " + pid), PROMPT, 6.0)

    at = start_line("hwtest")
    at = wait_from(at, "\nPress Enter\n", 90.0)
    for _ in range(3):
        sendkey("x")
    at = wait_from(at, "FAIL  Key Enter\n", 5.0)
    status["Key Enter"] = "FAIL"
    for name, prompt, _ in KEYS[1:]:
        at = wait_from(at, prompt + "\n", 5.0)
        sendkey("n")
        at = wait_from(at, "FAIL  " + name, 5.0)
        status[name] = "FAIL"
    at = wait_from(at, CTRL_C + "\n", 5.0)
    sendkey("c")
    at = wait_from(at, "FAIL  Key Ctrl+C\n", 5.0)
    status["Key Ctrl+C"] = "FAIL"
    at = wait_from(at, CHORDS + "\n", 5.0)
    sendkey("k")
    at = wait_from(at, "FAIL  Key chords\n", 5.0)
    status["Key chords"] = "FAIL"
    at = type_hello(at)
    sendkey("n")
    at = wait_from(at, "FAIL  Command line\n", 5.0)
    status["Command line"] = "FAIL"
    at = wait_from(at, SCROLL + "\n", 5.0)
    sendkey("n")
    at = wait_from(at, "FAIL  Shift+PageUp\n", 5.0)
    status["Shift+PageUp"] = "FAIL"
    at = answer_canvas(at, "n", "FAIL  Canvas\n")
    status["Canvas"] = "FAIL"
    at = refuse_pointers(at, "n", "FAIL", "")
    finish(at, status)
    sendkey("ret")
    wait_from(at, "\n" + PROMPT, 6.0)
    if run_line("status") != "1\n":
        raise SystemExit("hwtest with failures did not exit 1")

    # 3. Skip the guided checks and reboot. -no-reboot ends QEMU.
    at = start_line("hwtest")
    at = wait_from(at, "s skips a check, n marks it failed\n", 90.0)
    for name, prompt, _ in KEYS:
        at = wait_from(at, prompt + "\n", 5.0)
        sendkey("s")
        at = wait_from(at, "SKIP  " + name + " (skipped)\n", 5.0)
        status[name] = "SKIP"
    at = wait_from(at, CTRL_C + "\n", 5.0)
    sendkey("s")
    at = wait_from(at, "SKIP  Key Ctrl+C (skipped)\n", 5.0)
    status["Key Ctrl+C"] = "SKIP"
    at = wait_from(at, CHORDS + "\n", 5.0)
    sendkey("s")
    at = wait_from(at, "SKIP  Key chords (skipped)\n", 5.0)
    status["Key chords"] = "SKIP"
    at = type_hello(at)
    sendkey("s")
    at = wait_from(at, "SKIP  Command line (skipped)\n", 5.0)
    status["Command line"] = "SKIP"
    at = wait_from(at, SCROLL + "\n", 5.0)
    sendkey("s")
    at = wait_from(at, "SKIP  Shift+PageUp (skipped)\n", 5.0)
    status["Shift+PageUp"] = "SKIP"
    at = answer_canvas(at, "s", "SKIP  Canvas (skipped)\n")
    status["Canvas"] = "SKIP"
    at = refuse_pointers(at, "s", "SKIP", " (skipped)")
    finish(at, status)
    sendkey("r")
    wait_from(at, "power: shutdown hooks done", 8.0)
finally:
    sock.close()
print("PASS: hwtest guided run, report, failure run, reboot choice")
PY
inject_status=$?
set -e

if [ "$inject_status" -ne 0 ]; then
    echo "hwtest session failed" >&2
    cat "$SERIAL" >&2 || true
    cat "$QEMU_LOG" >&2 || true
    exit 1
fi

# The reboot choice must reset the machine, which ends QEMU here.
n=0
while kill -0 "$qpid" 2>/dev/null; do
    n=$((n + 1))
    if [ "$n" -gt 50 ]; then
        echo "QEMU still running after the reboot choice" >&2
        exit 1
    fi
    sleep 0.2
done
qpid=""

for bad in "SMOKE:FAIL" "exc: fatal"; do
    if grep -F -q "$bad" "$SERIAL"; then
        echo "serial log contains: $bad" >&2
        cat "$SERIAL" >&2
        exit 1
    fi
done

echo "PASS: TanuX PC hwtest self-test"
