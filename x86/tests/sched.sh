#!/bin/sh
# Focused QEMU check for PIT round-robin scheduling.
# Two CPU-bound children of packed `sched` must both make progress
# before either finishes, a sleeping child must wake after its requested
# PIT ticks, a lone sleeper with nothing else runnable must resume, a
# parent waiting on that lone sleeper must collect it, a faulting
# non-root parent must cancel its live child without wait, and free
# pages plus held slots must return to the pre-run baseline.
# Writes only under x86/build. Does not touch physical disks or the
# network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
# C-027f P4: kernel `version` line 2 comes from x86/MILESTONE.
PC_VERSION_LINE="PC $(cat "$ROOT/MILESTONE") experimental"; export PC_VERSION_LINE
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/sched-serial.log"
QEMU_LOG="$BUILD/sched-qemu.log"
MONITOR="$BUILD/sched.mon"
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
timeout -k 2 180 "$QEMU" \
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

try:
    run_line("ls")
    if not wait("sched ", 4.0):
        raise SystemExit("ls did not list sched")
    before_count = text().count("loader: free_before ")
    run_line("run sched")
    if not wait("loader: entering sched", 6.0):
        raise SystemExit("missing loader enter for sched")
    deadline = time.time() + 50.0
    while time.time() < deadline:
        if text().count("loader: free_after ") > before_count:
            break
        time.sleep(0.05)
    else:
        raise SystemExit("missing free_after after run sched")
    blob = text()
    start = blob.rfind("loader: entering sched\n")
    if start < 0:
        raise SystemExit("missing sched enter marker")
    start += len("loader: entering sched\n")
    end = blob.find("loader: exit status ", start)
    if end < 0:
        raise SystemExit("missing exit status after sched")
    got = blob[start:end]
    befores = [int(x) for x in re.findall(r"loader: free_before ([0-9]+)", blob)]
    afters = [int(x) for x in re.findall(r"loader: free_after ([0-9]+)", blob)]
    if not befores or not afters or befores[-1] != afters[-1]:
        raise SystemExit("free pages did not return after run sched")
    if "sched: started " not in got:
        raise SystemExit("parent did not start the three children")
    a_steps = [int(x) for x in re.findall(r"sched: A ([0-9]+)", got)]
    b_steps = [int(x) for x in re.findall(r"sched: B ([0-9]+)", got)]
    if a_steps != list(range(1, 13)) or b_steps != list(range(1, 13)):
        raise SystemExit("CPU-bound children did not both finish 12 steps")
    a1 = got.find("sched: A 1\n")
    b1 = got.find("sched: B 1\n")
    a12 = got.find("sched: A 12\n")
    b12 = got.find("sched: B 12\n")
    if min(a1, b1, a12, b12) < 0:
        raise SystemExit("missing spinner progress lines")
    if not ((a1 < b12) and (b1 < a12)):
        raise SystemExit("CPU-bound children did not make overlapping progress")
    wakes = [int(x) for x in re.findall(r"sched: sleep woke ([0-9]+)", got)]
    if len(wakes) < 2:
        raise SystemExit("expected a concurrent sleeper wake and a wait-on-sleeper wake")
    for waited in wakes:
        if waited < 20 or waited > 60:
            raise SystemExit("sleeping child woke after %d ticks, expected 20..60" % waited)
    if "sched: waited" not in got:
        raise SystemExit("parent did not resume after waiting on a lone sleeper")
    if "sched: I live" not in got:
        raise SystemExit("faulting parent child did not start")
    if "sched: fault child reaped" not in got:
        raise SystemExit("faulting parent did not cancel its live child")
    if "sched: slots ok" not in got:
        raise SystemExit("held slot count did not return after sched")
    if "sched: ok" not in got:
        raise SystemExit("sched parent did not report ok")
    if "loader: exit status 0" not in blob[blob.rfind("loader: entering sched"):]:
        raise SystemExit("sched program did not exit 0")
    before_count = text().count("loader: free_before ")
    enter_count = text().count("loader: entering sched")
    run_line("run sched S")
    deadline = time.time() + 6.0
    while time.time() < deadline:
        if text().count("loader: entering sched") > enter_count:
            break
        time.sleep(0.05)
    else:
        raise SystemExit("missing loader enter for lone sched S")
    deadline = time.time() + 20.0
    while time.time() < deadline:
        if text().count("loader: free_after ") > before_count:
            break
        time.sleep(0.05)
    else:
        raise SystemExit("missing free_after after run sched S")
    blob = text()
    start = blob.rfind("loader: entering sched\n")
    if start < 0:
        raise SystemExit("missing lone sleeper enter marker")
    start += len("loader: entering sched\n")
    end = blob.find("loader: exit status ", start)
    if end < 0:
        raise SystemExit("missing exit status after lone sched S")
    lone = blob[start:end]
    befores = [int(x) for x in re.findall(r"loader: free_before ([0-9]+)", blob)]
    afters = [int(x) for x in re.findall(r"loader: free_after ([0-9]+)", blob)]
    if not befores or not afters or befores[-1] != afters[-1]:
        raise SystemExit("free pages did not return after run sched S")
    lone_woke = re.search(r"sched: sleep woke ([0-9]+)", lone)
    if lone_woke is None:
        raise SystemExit("lone sleeper did not report a wake")
    waited = int(lone_woke.group(1))
    if waited < 20 or waited > 60:
        raise SystemExit("lone sleeper woke after %d ticks, expected 20..60" % waited)
    if "loader: exit status 0" not in blob[blob.rfind("loader: entering sched"):]:
        raise SystemExit("lone sched S did not exit 0")
    run_line("version")
    if not wait(__import__("os").environ["PC_VERSION_LINE"], 4.0):
        raise SystemExit("missing PC milestone version after sched checks")
    print("PASS: two CPU-bound children overlap, sleepers wake, lone sleeper resumes, faulting parent cancels child, slots and free pages return")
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
need "sched "
need "sched: A 1"
need "sched: B 1"
need "sched: A 12"
need "sched: B 12"
need "sched: sleep woke "
need "sched: waited"
need "sched: I live"
need "sched: fault child reaped"
need "sched: slots ok"
need "sched: ok"
need "loader: exit status 0"
need "shell: ready"
need "$PC_VERSION_LINE"

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "exc: fatal" "$SERIAL"; then
    echo "kernel faulted during sched test" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "loader: cleanup failed" "$SERIAL"; then
    echo "loader cleanup failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if [ "$inject_status" -ne 0 ]; then
    echo "sched injection failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

echo "PASS: TanuX PC PIT round-robin, overlapping CPU-bound progress, timed sleep, lone sleeper resume, faulting parent cancels child, slots and free pages"
echo "----- serial -----"
cat "$SERIAL"
