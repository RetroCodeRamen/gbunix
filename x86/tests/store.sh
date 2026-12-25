#!/bin/sh
# Focused QEMU regression for TanuX PC /etc/store.conf floppy mode
# (C-010d, C-036c, C-039). Boots the floppy image, drives G-Shell,
# and requires packed `store` to report the applied mode, including
# overlay apply of live and fast, malformed fallback, missing-file
# default, and restore. Live mode is not built, and `store` must say so.
# Saving to the floppy is tested by persist.sh.
# Writes only under x86/build. Does not touch physical disks or
# the network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
PC_VERSION_LINE="PC $(cat "$ROOT/MILESTONE") experimental"; export PC_VERSION_LINE
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/store-serial.log"
QEMU_LOG="$BUILD/store-qemu.log"
MONITOR="$BUILD/store.mon"
QEMU=${QEMU:-qemu-system-i386}

if [ ! -f "$IMG" ]; then
    echo "missing image: $IMG" >&2
    exit 1
fi

if ! command -v "$QEMU" >/dev/null 2>&1; then
    echo "missing emulator: $QEMU" >&2
    exit 1
fi

rm -f "$SERIAL" "$QEMU_LOG" "$MONITOR"

set +e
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
python3 - "$MONITOR" "$SERIAL" <<'PY'
import socket, sys, time

monitor, serial = sys.argv[1:3]
GSH_PROMPT = "/home> "
STORE_FAST = "mode fast\n"
STORE_LIVE = "mode live is not available yet\nmode fast\n"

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
        elif ch == ">":
            sendkey(sock, "shift-dot")
        elif ch == "=":
            sendkey(sock, "equal")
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

def output_after(cmd):
    blob = serial_text()
    marker = "> " + cmd + "\n"
    found = blob.rfind(marker)
    if found < 0:
        return None
    rest = blob[found + len(marker):]
    ends = []
    prompt_at = rest.find(GSH_PROMPT)
    closed_at = rest.find("G-Shell closed.")
    if prompt_at >= 0:
        ends.append(prompt_at)
    if closed_at >= 0:
        ends.append(closed_at)
    if ends:
        rest = rest[:min(ends)]
    return rest

def wait_prompt_after(cmd, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        blob = serial_text()
        marker = "> " + cmd + "\n"
        found = blob.rfind(marker)
        if found >= 0 and GSH_PROMPT in blob[found + len(marker):]:
            return output_after(cmd)
        time.sleep(0.05)
    raise SystemExit("G-Shell prompt missing after %r" % cmd)

def require_ok(cmd, timeout, needles=(), banned=()):
    run_line(sock, cmd)
    rest = wait_prompt_after(cmd, timeout)
    if rest is None:
        raise SystemExit("%r was not reprinted" % cmd)
    for needle in needles:
        if needle not in rest:
            raise SystemExit("%r missed %r in %r" % (cmd, needle, rest))
    for needle in banned:
        if needle in rest:
            raise SystemExit("%r unexpectedly contained %r" % (cmd, needle))
    return rest

def exact_output(rest, expect, label):
    if rest is None:
        raise SystemExit("%s produced no output" % label)
    got = rest.replace("\r", "")
    if got != expect:
        raise SystemExit("%s output %r != %r" % (label, got, expect))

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

sock = connect_monitor(4.0)
try:
    rest = require_ok("store", 6.0)
    exact_output(rest, STORE_FAST, "factory store")
    require_ok("echo mode=live > /etc/store.conf", 8.0,
               banned=("sh: command failed", "Cannot launch"))
    rest = require_ok("cat /etc/store.conf", 6.0)
    exact_output(rest, "mode=live\n\n", "cat /etc/store.conf after mode=live")
    rest = require_ok("store", 6.0)
    exact_output(rest, STORE_LIVE, "store after mode=live")
    require_ok("echo mode=fast > /etc/store.conf", 8.0,
               banned=("sh: command failed", "Cannot launch"))
    rest = require_ok("cat /etc/store.conf", 6.0)
    exact_output(rest, "mode=fast\n\n", "cat /etc/store.conf after mode=fast")
    rest = require_ok("store", 6.0)
    exact_output(rest, STORE_FAST, "store after mode=fast")
    require_ok("echo mode=slow > /etc/store.conf", 8.0,
               banned=("sh: command failed", "Cannot launch"))
    rest = require_ok("cat /etc/store.conf", 6.0)
    exact_output(rest, "mode=slow\n\n", "malformed store.conf stays on disk")
    rest = require_ok("store", 6.0)
    exact_output(rest, STORE_FAST, "store after malformed mode")
    require_ok("rm /etc/store.conf", 4.0, banned=("rm failed",))
    rest = require_ok("cat /etc/store.conf", 4.0)
    if rest is None or "open failed" not in rest:
        raise SystemExit("missing /etc/store.conf did not print open failed: %r" % rest)
    rest = require_ok("store", 6.0)
    exact_output(rest, STORE_FAST, "store after missing store.conf")
    require_ok("restore /etc/store.conf", 4.0, banned=("restore failed",))
    rest = require_ok("cat /etc/store.conf", 6.0)
    exact_output(rest, "mode=fast\n\n", "cat restored factory store.conf")
    rest = require_ok("store", 6.0)
    exact_output(rest, STORE_FAST, "store after restore")
    run_line(sock, "exit")
    if not wait_for("G-Shell closed.", 6.0):
        raise SystemExit("G-Shell closed. missing after exit")
    if not wait_for("shell: ready", 6.0):
        raise SystemExit("kernel shell fallback missing")
    if not wait_for("tanux> ", 4.0):
        raise SystemExit("kernel shell prompt missing")
    run_line(sock, "version")
    if not wait_for(__import__("os").environ["PC_VERSION_LINE"], 4.0):
        raise SystemExit("version did not report the PC milestone line")
finally:
    sock.close()
print("PASS: PC store.conf floppy mode")
PY
inject_status=$?
set -e

if [ -n "${qpid:-}" ] && kill -0 "$qpid" 2>/dev/null; then
    kill "$qpid" 2>/dev/null || true
    wait "$qpid" 2>/dev/null || true
fi
qpid=""

if [ ! -f "$SERIAL" ]; then
    echo "QEMU produced no serial log" >&2
    cat "$QEMU_LOG" >&2 || true
    exit 1
fi

need() {
    if ! grep -F -q "$1" "$SERIAL"; then
        echo "serial log missing: $1" >&2
        cat "$SERIAL" >&2
        exit 1
    fi
}

need "gsh: boot PID 2"
need "G-Shell ready."
need "/home> "
need "mode fast"
need "mode live"
need "G-Shell closed."
need "gsh: fallback to kernel shell"
need "$PC_VERSION_LINE"

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "exc: fatal" "$SERIAL"; then
    echo "kernel faulted during store test" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if [ "$inject_status" -ne 0 ]; then
    echo "store keyboard injection failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

echo "PASS: TanuX PC store.conf floppy mode"
echo "----- serial -----"
cat "$SERIAL"
