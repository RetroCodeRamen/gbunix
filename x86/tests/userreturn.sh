#!/bin/sh
# Focused QEMU regression for TanuX P2c returning ring-3 diagnostic.
# Checks actual ring-3 resume, register preservation, unknown-op error,
# terminal kernel return, and shell continuity. Writes only under x86/build.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
# C-027f P4: kernel `version` line 2 comes from x86/MILESTONE.
PC_VERSION_LINE="PC $(cat "$ROOT/MILESTONE") experimental"; export PC_VERSION_LINE
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/userreturn-serial.log"
QEMU_LOG="$BUILD/userreturn-qemu.log"
MONITOR="$BUILD/userreturn.mon"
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
    "gdt: user selectors 0x1B/0x23 and TSS 0x28 loaded",
    "user: entering ring 3 probe",
    "user: returning service ok",
    "user: unknown op error ok",
    "user: ring3 resume confirmed",
    "user: trap returned to kernel",
    "user: probe ok (returning+terminal ring3 diagnostic only)",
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
        raise SystemExit("missing P2e version after returning probe")
    run_line("help")
    if not wait("commands: help echo clear mem uptime version ls cat run gsh reboot shutdown", 4.0):
        raise SystemExit("shell continuity help failed")
    if not wait("tanux> ", 2.0):
        raise SystemExit("prompt missing after help")
    print("PASS: returning ring3 diagnostic + shell continuity")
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

need "gdt: user selectors 0x1B/0x23 and TSS 0x28 loaded"
need "user: entering ring 3 probe"
need "user: returning service ok"
need "user: unknown op error ok"
need "user: ring3 resume confirmed"
need "user: trap returned to kernel"
need "user: frame cs=0x0000001b ss=0x00000023 magic ok"
need "user: probe ok (returning+terminal ring3 diagnostic only)"
need "shell: ready"
need "$PC_VERSION_LINE"
need "commands: help echo clear mem uptime version ls cat run gsh reboot shutdown"

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if [ "$inject_status" -ne 0 ]; then
    echo "userreturn injection failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

echo "PASS: TanuX P2c returning ring-3 diagnostic, register/error checks, shell continuity"
echo "----- serial -----"
cat "$SERIAL"
