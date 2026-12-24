#!/bin/sh
# Focused QEMU check: pg /MANUAL.TXT shows the packed manual's first
# page with no pager test text, then q returns to G-Shell. Asserts the visible page from a
# VGA text dump. Writes only under x86/build. Does not touch physical
# disks or the network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/manual-serial.log"
QEMU_LOG="$BUILD/manual-qemu.log"
MONITOR="$BUILD/manual.mon"
VGA_FIRST="$BUILD/manual-first-vga.bin"
QEMU=${QEMU:-qemu-system-i386}

if [ ! -f "$IMG" ]; then
    echo "missing image: $IMG" >&2
    exit 1
fi

if ! command -v "$QEMU" >/dev/null 2>&1; then
    echo "missing emulator: $QEMU" >&2
    exit 1
fi

rm -f "$SERIAL" "$QEMU_LOG" "$MONITOR" "$VGA_FIRST"

set +e
timeout -k 2 90 "$QEMU" \
    -machine pc \
    -cpu pentium \
    -m 32 \
    -drive file="$IMG",format=raw,if=floppy \
    -boot a \
    -display none \
    -serial file:"$SERIAL" \
    -monitor unix:"$MONITOR",server,nowait \
    -no-reboot \
    -no-shutdown \
    -device isa-debug-exit,iobase=0xf4,iosize=0x04 \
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
python3 - "$MONITOR" "$SERIAL" "$VGA_FIRST" <<'PY'
import os, socket, sys, time

monitor, serial, vga_first = sys.argv[1:4]
GSH_PROMPT = "/usr/bin> "
MORE = "-- More -- ("
MANUAL_FIRST = "TanuX PC manual (pre-1.0)"

def serial_text():
    try:
        with open(serial, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except FileNotFoundError:
        return ""

def wait_for(needle, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if needle in serial_text():
            return True
        time.sleep(0.05)
    return False

def prompt_count():
    return serial_text().count(GSH_PROMPT)

def wait_prompt_increase(before, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if prompt_count() > before:
            return True
        time.sleep(0.05)
    return False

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

def sendkey(sock, key):
    sock.sendall(("sendkey %s 30\n" % key).encode("ascii"))
    time.sleep(0.08)

def type_text(sock, text):
    for ch in text:
        if ch == " ":
            sendkey(sock, "spc")
        elif ch == "/":
            sendkey(sock, "slash")
        elif ch == ".":
            sendkey(sock, "dot")
        elif "a" <= ch <= "z":
            sendkey(sock, ch)
        elif "A" <= ch <= "Z":
            sendkey(sock, "shift-%s" % ch.lower())
        elif "0" <= ch <= "9":
            sendkey(sock, ch)
        else:
            raise SystemExit("unsupported inject char %r" % ch)

def run_line(sock, text):
    type_text(sock, text)
    sendkey(sock, "ret")

def dump_vga(sock, path):
    if os.path.exists(path):
        os.unlink(path)
    sock.sendall(('pmemsave 0xb8000 4000 "%s"\n' % path).encode("ascii"))
    deadline = time.time() + 3.0
    while time.time() < deadline:
        if os.path.exists(path) and os.path.getsize(path) == 4000:
            break
        time.sleep(0.05)
    else:
        raise SystemExit("no VGA text dump at %s" % path)
    with open(path, "rb") as fh:
        raw = fh.read()
    chars = raw[::2]
    rows = []
    for r in range(25):
        row = "".join(chr(chars[r * 80 + c]) for c in range(80))
        rows.append(row.rstrip())
    return rows

def wait_dump(sock, path, pred, timeout, label):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        last = dump_vga(sock, path)
        if pred(last):
            return last
        time.sleep(0.05)
    raise SystemExit("%s VGA wait failed: %r" % (label, last[:6] if last else None))

if not wait_for("TanuX splash: waiting for key", 8.0):
    raise SystemExit("splash did not wait for a key")
sock = connect_monitor(4.0)
try:
    sendkey(sock, "spc")
finally:
    sock.close()
if not wait_for("TanuX splash: continue", 4.0):
    raise SystemExit("splash did not continue after key")
if not wait_for("G-Shell ready.", 18.0):
    raise SystemExit("G-Shell ready banner missing")
if not wait_for(GSH_PROMPT, 6.0):
    raise SystemExit("G-Shell prompt missing")
if not wait_for("Type pg /MANUAL.TXT for the manual.", 4.0):
    raise SystemExit("motd missed the packed-manual hint")

sock = connect_monitor(4.0)
try:
    # C-009c: G-Shell starts in /home, so the motd hint uses the
    # absolute path, and the manual opening reads as a manual.
    before = prompt_count()
    run_line(sock, "pg /MANUAL.TXT")
    rows = wait_dump(
        sock, vga_first,
        lambda rows: rows[0] == MANUAL_FIRST and MORE in rows[24],
        8.0, "first page")
    if rows[0] != MANUAL_FIRST:
        raise SystemExit("first VGA row is not the manual title: %r" % rows[0])
    if MORE not in rows[24]:
        raise SystemExit("first page missed pager status: %r" % rows[24])
    # The pager wrap fixture lives in /usr/bin/pgwrap.txt, not here.
    page = "\n".join(rows)
    if "WRAP-TAIL" in page or "packed wrap line" in page:
        raise SystemExit("manual first page still carries pager test text: %r" % rows[:10])
    sendkey(sock, "q")
    if not wait_prompt_increase(before, 8.0):
        raise SystemExit("q did not return to the G-Shell prompt")
finally:
    sock.close()

print("PASS: pg /MANUAL.TXT shows its first page without test text and quits")
PY
status=$?
set -e
if [ "$status" -ne 0 ]; then
    echo "manual QEMU session failed" >&2
    cat "$QEMU_LOG" >&2 || true
    cat "$SERIAL" >&2 || true
    exit 1
fi

if ! grep -F -q "G-Shell ready." "$SERIAL"; then
    echo "serial log missing G-Shell ready." >&2
    cat "$SERIAL" >&2
    exit 1
fi

if ! grep -F -q "Type pg /MANUAL.TXT for the manual." "$SERIAL"; then
    echo "serial log missing the packed-manual motd hint" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "WRAP-TAIL" "$ROOT/rootfs/MANUAL.TXT"; then
    echo "packed manual still carries the pager wrap fixture line" >&2
    exit 1
fi

echo "PASS: TanuX PC user manual first page via pg /MANUAL.TXT"
