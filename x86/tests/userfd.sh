#!/bin/sh
# Focused QEMU regression for TanuX P2f kernel-internal console descriptors.
# Checks PID 2 owns fds 0/1/2, live stdout token emit, invalid fd/direction
# reject, ring-3 stdout write then exit, close on exit before collect,
# zombie write reject, matching collect, later-generation fresh table,
# fault close then collect, free-page restore, retained P2d/P2e checks,
# and shell continuity. Writes only under x86/build.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
# C-027f P4: kernel `version` line 2 comes from x86/MILESTONE.
PC_VERSION_LINE="PC $(cat "$ROOT/MILESTONE") experimental"; export PC_VERSION_LINE
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/userfd-serial.log"
QEMU_LOG="$BUILD/userfd-qemu.log"
MONITOR="$BUILD/userfd.mon"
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
timeout -k 2 50 "$QEMU" \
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
python3 "$ROOT/tests/leave_gsh.py" "$MONITOR" "$SERIAL"
leave_status=$?
python3 - "$MONITOR" "$SERIAL" <<'PY'
import socket, sys, time

monitor, serial = sys.argv[1], sys.argv[2]

def text():
    try:
        return open(serial, "r", encoding="utf-8", errors="replace").read()
    except FileNotFoundError:
        return ""

def wait(needle, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if needle in text():
            return True
        time.sleep(0.05)
    return False

need_boot = (
    "user: probe ok (returning+terminal ring3 diagnostic only)",
    "uctx: creating bounded disposable context",
    "uctx: memory owned",
    "ident: pid 2 gen 1 parent 1",
    "ident: live queryable",
    "fd: pid 2 owns 0/1/2",
    "fd: live stdout write",
    "5911",
    "fd: invalid direction rejected",
    "fd: invalid fd rejected",
    "uctx: second create rejected",
    "uctx: live maps isolated",
    "uctx: invalid entry rejected",
    "uctx: invalid stack rejected",
    "5913",
    "fd: ring3 stdout write",
    "uctx: explicit exit ok",
    "fd: closed on exit",
    "fd: zombie write rejected",
    "ident: exit status 0 after page free",
    "ident: unreaped create rejected",
    "uctx: cleanup ok",
    "uctx: repeat cleanup ok",
    "uctx: first maps revoked",
    "ident: stale generation collect rejected",
    "ident: matching collect",
    "ident: missing identity collect rejected",
    "fd: missing identity rejected",
    "fd: later generation fresh table",
    "uctx: fault recovered",
    "ident: later generation ",
    "fd: fault closed descriptors",
    "ident: fault status 255 retained",
    "uctx: fault cleanup ok",
    "ident: fault collected",
    "uctx: second context isolated",
    "uctx: kernel read blocked",
    "uctx: relaunch after fault ok",
    "uctx: ok (bounded disposable user context only)",
    "ident: ok (one kernel-internal user identity only)",
    "fd: ok (kernel-internal console descriptors only)",
    "shell: ready",
    "tanux> ",
)
for item in need_boot:
    if not wait(item, 12.0):
        raise SystemExit("missing before shell inject: %r" % item)

deadline = time.time() + 4.0
sock = None
last = None
while time.time() < deadline:
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        s.connect(monitor)
        s.settimeout(2.0)
        try:
            s.recv(4096)
        except socket.timeout:
            pass
        sock = s
        break
    except OSError as err:
        last = err
        s.close()
        time.sleep(0.05)
if sock is None:
    raise SystemExit("monitor not ready: %s" % last)

def sendkey(key):
    sock.sendall(("sendkey %s 30\n" % key).encode("ascii"))
    time.sleep(0.08)

def run_line(line):
    for ch in line:
        if ch == " ":
            sendkey("spc")
        else:
            sendkey(ch)
    sendkey("ret")

try:
    run_line("version")
    if not wait(__import__("os").environ["PC_VERSION_LINE"], 4.0):
        raise SystemExit("missing P2f version after user descriptors")
    run_line("help")
    if not wait("commands: help echo clear mem uptime version ls cat run gsh reboot shutdown", 4.0):
        raise SystemExit("shell continuity help failed")
    if not wait("tanux> ", 2.0):
        raise SystemExit("prompt missing after help")
    print("PASS: user descriptors + shell continuity")
finally:
    sock.close()
PY
inject_status=$?
if [ "$leave_status" -ne 0 ]; then
    inject_status=$leave_status
fi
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

need "user: probe ok (returning+terminal ring3 diagnostic only)"
need "uctx: memory owned"
need "ident: pid 2 gen 1 parent 1"
need "ident: live queryable"
need "fd: pid 2 owns 0/1/2"
need "fd: live stdout write"
need "5911"
need "5912"
need "fd: stdin eof"
need "fd: invalid direction rejected"
need "fd: invalid fd rejected"
need "uctx: second create rejected"
need "uctx: invalid entry rejected"
need "uctx: invalid stack rejected"
need "5913"
need "fd: ring3 stdout write"
need "uctx: explicit exit ok"
need "fd: closed on exit"
need "fd: zombie write rejected"
need "ident: exit status 0 after page free"
need "ident: unreaped create rejected"
need "uctx: repeat cleanup ok"
need "uctx: first maps revoked"
need "ident: stale generation collect rejected"
need "ident: matching collect"
need "ident: missing identity collect rejected"
need "fd: missing identity rejected"
need "fd: later generation fresh table"
need "uctx: fault recovered"
need "ident: later generation "
need "fd: fault closed descriptors"
need "ident: fault status 255 retained"
need "ident: fault collected"
need "uctx: second context created"
need "uctx: second context isolated"
need "uctx: kernel read blocked"
need "uctx: relaunch after fault ok"
need "uctx: free_pages "
need "uctx: ok (bounded disposable user context only)"
need "ident: ok (one kernel-internal user identity only)"
need "fd: ok (kernel-internal console descriptors only)"
need "shell: ready"
need "$PC_VERSION_LINE"
need "commands: help echo clear mem uptime version ls cat run gsh reboot shutdown"

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "uctx: free-page leak" "$SERIAL"; then
    echo "user context leaked pages" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "fd: live stdout write failed" "$SERIAL"; then
    echo "live stdout write failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "fd: invalid fd accepted" "$SERIAL"; then
    echo "invalid fd was accepted" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "fd: invalid direction accepted" "$SERIAL"; then
    echo "invalid descriptor direction was accepted" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "fd: zombie write accepted" "$SERIAL"; then
    echo "zombie write succeeded" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "fd: descriptors still open after exit" "$SERIAL"; then
    echo "descriptors remained open after exit" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "fd: later generation inherited table" "$SERIAL"; then
    echo "later generation inherited descriptor state" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "ident: unreaped create accepted" "$SERIAL"; then
    echo "unreaped identity allowed create" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if [ "$inject_status" -ne 0 ]; then
    echo "userfd injection failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

echo "PASS: TanuX P2f console descriptors, identity collect, fault close, shell continuity"
echo "----- serial -----"
cat "$SERIAL"
