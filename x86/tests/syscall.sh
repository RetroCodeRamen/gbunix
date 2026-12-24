#!/bin/sh
# Focused QEMU regression for the TanuX P3b public int 0x80 syscall gate.
# A ring-3 stub writes hello, opens and reads motd.txt, checks EBADF/EFAULT
# style errors, and exits with status 7. Retains P2c-P2f diagnostics and
# shell continuity. Writes only under x86/build.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
# C-027f P4: kernel `version` line 2 comes from x86/MILESTONE.
PC_VERSION_LINE="PC $(cat "$ROOT/MILESTONE") experimental"; export PC_VERSION_LINE
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/syscall-serial.log"
QEMU_LOG="$BUILD/syscall-qemu.log"
MONITOR="$BUILD/syscall.mon"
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
timeout -k 2 55 "$QEMU" \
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
    "uctx: ok (bounded disposable user context only)",
    "fd: ok (kernel-internal console descriptors only)",
    "ramdisk: ok",
    "idt: int 0x80 syscall gate DPL3",
    "syscall: int 0x80 DPL3 gate",
    "syscall: entering ring 3",
    "hello",
    "Welcome to TanuX PC.",
    "syscall: ebadf",
    "syscall: efault",
    "syscall: exit status 7",
    "syscall: ok (public int 0x80 ABI v0)",
    "shell: ready",
    "tanux> ",
)
for item in need_boot:
    if not wait(item, 16.0):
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
        raise SystemExit("missing PC milestone version after public syscall demo")
    run_line("help")
    if not wait("commands: help echo clear mem uptime version ls cat run gsh reboot shutdown", 4.0):
        raise SystemExit("shell continuity help failed")
    if not wait("tanux> ", 2.0):
        raise SystemExit("prompt missing after help")
    print("PASS: public syscall + shell continuity")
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
need "uctx: ok (bounded disposable user context only)"
need "fd: ok (kernel-internal console descriptors only)"
need "ramdisk: ok"
need "idt: int 0x80 syscall gate DPL3"
need "syscall: int 0x80 DPL3 gate"
need "hello"
need "Welcome to TanuX PC."
need "syscall: ebadf"
need "syscall: efault"
need "syscall: exit status 7"
need "syscall: ok (public int 0x80 ABI v0)"
need "shell: ready"
need "$PC_VERSION_LINE"
need "commands: help echo clear mem uptime version ls cat run gsh reboot shutdown"

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "syscall: fail" "$SERIAL"; then
    echo "public syscall demo failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "syscall: skipped" "$SERIAL"; then
    echo "public syscall demo was skipped" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "syscall: free-page leak" "$SERIAL"; then
    echo "public syscall demo leaked pages" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "exc: fatal" "$SERIAL"; then
    echo "kernel faulted during public syscall demo" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if [ "$inject_status" -ne 0 ]; then
    echo "syscall injection failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

echo "PASS: TanuX P3b public int 0x80 syscalls, motd read, EBADF/EFAULT, exit 7, shell continuity"
echo "----- serial -----"
cat "$SERIAL"
