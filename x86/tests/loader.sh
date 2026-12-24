#!/bin/sh
# Focused QEMU regression for the TanuX P3c i386 program loader.
# Runs hello from the ramdisk, rejects bad header / wrong arch / oversized
# / SM83 GBX files, recovers a fault in a loaded program, and requires
# free pages to return to the pre-run baseline after each attempt.
# Writes only under x86/build. Does not touch physical disks or the network.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
# C-027f P4: kernel `version` line 2 comes from x86/MILESTONE.
PC_VERSION_LINE="PC $(cat "$ROOT/MILESTONE") experimental"; export PC_VERSION_LINE
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/loader-serial.log"
QEMU_LOG="$BUILD/loader-qemu.log"
MONITOR="$BUILD/loader.mon"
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
timeout -k 2 70 "$QEMU" \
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
import re, socket, sys, time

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

def last_free():
    matches = re.findall(r"loader: free_after ([0-9]+)", text())
    if not matches:
        return None
    return int(matches[-1])

def last_before():
    matches = re.findall(r"loader: free_before ([0-9]+)", text())
    if not matches:
        return None
    return int(matches[-1])

need_boot = (
    "user: probe ok (returning+terminal ring3 diagnostic only)",
    "uctx: ok (bounded disposable user context only)",
    "fd: ok (kernel-internal console descriptors only)",
    "ramdisk: ok",
    "syscall: ok (public int 0x80 ABI v0)",
    "shell: ready",
    "tanux> ",
)
for item in need_boot:
    if not wait(item, 18.0):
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

def type_text(line):
    for ch in line:
        if ch == " ":
            sendkey("spc")
        elif "a" <= ch <= "z":
            sendkey(ch)
        elif "A" <= ch <= "Z":
            sendkey("shift-%s" % ch.lower())
        elif "0" <= ch <= "9":
            sendkey(ch)
        else:
            raise SystemExit("unsupported inject char %r" % ch)

def run_line(line):
    type_text(line)
    sendkey("ret")

def require_run(cmd, needle, timeout=6.0):
    before_count = text().count("loader: free_before ")
    run_line(cmd)
    if not wait(needle, timeout):
        raise SystemExit("missing after %r: %r" % (cmd, needle))
    deadline = time.time() + timeout
    while time.time() < deadline:
        if text().count("loader: free_after ") > before_count:
            break
        time.sleep(0.05)
    else:
        raise SystemExit("missing free_after after %r" % cmd)
    before = last_before()
    after = last_free()
    if before is None or after is None or before != after:
        raise SystemExit("free pages did not return after %r: before=%s after=%s" % (
            cmd, before, after
        ))

try:
    run_line("ls")
    if not wait("hello ", 4.0):
        raise SystemExit("ls did not list hello")
    require_run("run hello alpha beta", "hello: argv0=hello")
    if "hello: argc=3" not in text():
        raise SystemExit("hello did not print argc")
    if "hello: argv1=alpha" not in text() or "hello: argv2=beta" not in text():
        raise SystemExit("hello did not print argv")
    if "loader: exit status 0" not in text():
        raise SystemExit("hello did not exit 0")
    require_run("run badhdr", "loader: bad header")
    require_run("run sm83gbx", "loader: SM83 GBX rejected")
    require_run("run badarch", "loader: wrong architecture")
    require_run("run toobig", "loader: oversized")
    require_run("run fault", "loader: fault recovered")
    run_line("version")
    if not wait(__import__("os").environ["PC_VERSION_LINE"], 4.0):
        raise SystemExit("missing PC milestone version after loader checks")
    run_line("help")
    if not wait("commands: help echo clear mem uptime version ls cat run gsh reboot shutdown", 4.0):
        raise SystemExit("shell continuity help failed")
    if not wait("tanux> ", 2.0):
        raise SystemExit("prompt missing after help")
    print("PASS: i386 loader + reject/fault/free-page checks")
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

need "ramdisk: ok"
need "hello "
need "hello: argc=3"
need "hello: argv0=hello"
need "hello: argv1=alpha"
need "hello: argv2=beta"
need "loader: exit status 0"
need "loader: bad header"
need "loader: SM83 GBX rejected"
need "loader: wrong architecture"
need "loader: oversized"
need "loader: fault recovered"
need "shell: ready"
need "$PC_VERSION_LINE"
need "commands: help echo clear mem uptime version ls cat run gsh reboot shutdown"

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "exc: fatal" "$SERIAL"; then
    echo "kernel faulted during loader test" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "loader: cleanup failed" "$SERIAL"; then
    echo "loader cleanup failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

python3 - "$SERIAL" <<'PY'
import re, sys
text = open(sys.argv[1], "r", encoding="utf-8", errors="replace").read()
befores = [int(x) for x in re.findall(r"loader: free_before ([0-9]+)", text)]
afters = [int(x) for x in re.findall(r"loader: free_after ([0-9]+)", text)]
if len(befores) < 6 or len(befores) != len(afters):
    raise SystemExit("expected matched free_before/free_after pairs, got %d/%d" % (
        len(befores), len(afters)
    ))
for i, (b, a) in enumerate(zip(befores, afters)):
    if b != a:
        raise SystemExit("free-page leak on run %d: before=%d after=%d" % (i, b, a))
print("PASS: free pages returned after %d loader attempts" % len(befores))
PY

if [ "$inject_status" -ne 0 ]; then
    echo "loader injection failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

echo "PASS: TanuX P3c i386 loader, argv, reject paths, fault recovery, free pages"
echo "----- serial -----"
cat "$SERIAL"
