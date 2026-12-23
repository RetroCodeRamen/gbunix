#!/bin/sh
# Focused QEMU regression for the TanuX P3d i386 C SDK apps.
# Runs packed chello, echo, and cat from the ramdisk. Each program's
# console output must be exact, and free pages must return to the
# pre-run baseline. Writes only under x86/build. Does not touch
# physical disks or the network.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
# C-027f P4: kernel `version` line 2 comes from x86/MILESTONE.
PC_VERSION_LINE="PC $(cat "$ROOT/MILESTONE") experimental"; export PC_VERSION_LINE
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/sdkapps-serial.log"
QEMU_LOG="$BUILD/sdkapps-qemu.log"
MONITOR="$BUILD/sdkapps.mon"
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
python3 - "$MONITOR" "$SERIAL" "$ROOT/rootfs/motd.txt" <<'PY'
import re, socket, sys, time

monitor, serial, motd_path = sys.argv[1], sys.argv[2], sys.argv[3]
MOTD = open(motd_path, "r", encoding="utf-8", newline="").read()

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

def app_output(name):
    blob = text()
    marker = "loader: entering %s\n" % name
    start = blob.rfind(marker)
    if start < 0:
        return None
    start += len(marker)
    end = blob.find("loader: exit status ", start)
    if end < 0:
        return None
    return blob[start:end]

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
        elif ch == ".":
            sendkey("dot")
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

def require_run(cmd, name, expected, timeout=6.0):
    before_count = text().count("loader: free_before ")
    run_line(cmd)
    if not wait("loader: entering %s" % name, timeout):
        raise SystemExit("missing loader enter after %r" % cmd)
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
    got = app_output(name)
    if got != expected:
        raise SystemExit("inexact output after %r: got %r expected %r" % (
            cmd, got, expected
        ))
    if "loader: exit status 0" not in text()[text().rfind("loader: entering %s" % name):]:
        raise SystemExit("%s did not exit 0" % name)

try:
    run_line("ls")
    if not wait("chello ", 4.0):
        raise SystemExit("ls did not list chello")
    if not wait("echo ", 4.0):
        raise SystemExit("ls did not list echo")
    if not wait("cat ", 4.0):
        raise SystemExit("ls did not list cat")
    require_run("run chello", "chello", "Hello from C!\n")
    require_run("run echo a b c", "echo", "a b c\n")
    require_run("run cat motd.txt", "cat", MOTD)
    run_line("version")
    if not wait(__import__("os").environ["PC_VERSION_LINE"], 4.0):
        raise SystemExit("missing PC milestone version after SDK apps")
    run_line("help")
    if not wait("commands: help echo clear mem uptime version ls cat run gsh reboot shutdown", 4.0):
        raise SystemExit("shell continuity help failed")
    if not wait("tanux> ", 2.0):
        raise SystemExit("prompt missing after help")
    print("PASS: SDK apps exact output + free pages")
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
need "chello "
need "echo "
need "cat "
need "Hello from C!"
need "a b c"
need "Welcome to TanuX PC."
need "loader: exit status 0"
need "shell: ready"
need "$PC_VERSION_LINE"
need "commands: help echo clear mem uptime version ls cat run gsh reboot shutdown"

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "exc: fatal" "$SERIAL"; then
    echo "kernel faulted during SDK app test" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "loader: cleanup failed" "$SERIAL"; then
    echo "loader cleanup failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "loader: fault recovered" "$SERIAL"; then
    echo "SDK app faulted" >&2
    cat "$SERIAL" >&2
    exit 1
fi

python3 - "$SERIAL" "$ROOT/rootfs/motd.txt" <<'PY'
import re, sys
text = open(sys.argv[1], "r", encoding="utf-8", errors="replace").read()
motd = open(sys.argv[2], "r", encoding="utf-8", newline="").read()
befores = [int(x) for x in re.findall(r"loader: free_before ([0-9]+)", text)]
afters = [int(x) for x in re.findall(r"loader: free_after ([0-9]+)", text)]
if len(befores) < 3 or len(befores) != len(afters):
    raise SystemExit("expected matched free_before/free_after pairs, got %d/%d" % (
        len(befores), len(afters)
    ))
for i, (b, a) in enumerate(zip(befores, afters)):
    if b != a:
        raise SystemExit("free-page leak on run %d: before=%d after=%d" % (i, b, a))

def block(name, expected):
    marker = "loader: entering %s\n" % name
    start = text.rfind(marker)
    if start < 0:
        raise SystemExit("missing enter marker for %s" % name)
    start += len(marker)
    end = text.find("loader: exit status ", start)
    if end < 0:
        raise SystemExit("missing exit status after %s" % name)
    got = text[start:end]
    if got != expected:
        raise SystemExit("inexact %s output: %r" % (name, got))

block("chello", "Hello from C!\n")
block("echo", "a b c\n")
block("cat", motd)
print("PASS: free pages returned after %d SDK app runs" % len(befores))
PY

if [ "$inject_status" -ne 0 ]; then
    echo "SDK app injection failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

echo "PASS: TanuX P3d i386 SDK chello/echo/cat, exact output, free pages"
echo "----- serial -----"
cat "$SERIAL"
