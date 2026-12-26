#!/bin/sh
# Focused QEMU regression for TanuX P3e spawn/wait.
# A packed test program spawns echo and cat, waits for each, checks exit
# statuses, proves the parent resumes with its own PID/ESP/registers
# after wait, enforces the nested spawn depth limit, recovers a faulting
# child as status 255, reaps a grandchild left by a faulting child, and
# requires free pages and free slots to return to the pre-run baseline.
# Writes only under x86/build. Does not touch physical disks or the
# network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
# C-027f P4: kernel `version` line 2 comes from x86/MILESTONE.
PC_VERSION_LINE="PC $(cat "$ROOT/MILESTONE") experimental"; export PC_VERSION_LINE
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/spawn-serial.log"
QEMU_LOG="$BUILD/spawn-qemu.log"
MONITOR="$BUILD/spawn.mon"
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
timeout -k 2 100 "$QEMU" \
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
    if not wait("spawn ", 4.0):
        raise SystemExit("ls did not list spawn")
    if not wait("nest ", 4.0):
        raise SystemExit("ls did not list nest")
    if not wait("orphan ", 4.0):
        raise SystemExit("ls did not list orphan")
    before_count = text().count("loader: free_before ")
    run_line("run spawn")
    if not wait("loader: entering spawn", 6.0):
        raise SystemExit("missing loader enter for spawn")
    deadline = time.time() + 20.0
    while time.time() < deadline:
        if text().count("loader: free_after ") > before_count:
            break
        time.sleep(0.05)
    else:
        raise SystemExit("missing free_after after run spawn")
    before = last_before()
    after = last_free()
    if before is None or after is None or before != after:
        raise SystemExit("free pages did not return after run spawn: before=%s after=%s" % (
            before, after
        ))
    blob = text()
    start = blob.rfind("loader: entering spawn\n")
    if start < 0:
        raise SystemExit("missing spawn enter marker")
    start += len("loader: entering spawn\n")
    end = blob.find("loader: exit status ", start)
    if end < 0:
        raise SystemExit("missing exit status after spawn")
    got = blob[start:end]
    if "p3e\n" not in got:
        raise SystemExit("echo child did not print p3e")
    if MOTD not in got:
        raise SystemExit("cat child did not print motd.txt")
    if "spawn: echo status 0" not in got:
        raise SystemExit("echo wait status was not 0")
    if "spawn: cat status 0" not in got:
        raise SystemExit("cat wait status was not 0")
    if "nest: depth rejected -3" not in got:
        raise SystemExit("nested spawn depth limit was not enforced as SPAWN_NODESC (-3)")
    if "spawn: nest status 0" not in got:
        raise SystemExit("nest wait status was not 0")
    if "spawn: fault status 255" not in got:
        raise SystemExit("faulting child did not return status 255")
    if "orphan: spawn " not in got:
        raise SystemExit("orphan child did not spawn a grandchild")
    if "spawn: orphan status 255" not in got:
        raise SystemExit("faulting child that spawned a grandchild did not return 255")
    if "spawn: slots ok" not in got:
        raise SystemExit("free process-table slots did not return after orphan fault")
    pid_m = re.search(r"spawn: pid ([0-9]+)", got)
    if pid_m is None:
        raise SystemExit("spawn program did not print its PID")
    spawn_pid = pid_m.group(1)
    spawn_resumes = re.findall(
        r"spawn: parent resume pid ([0-9]+) esp 0x([0-9a-f]+) ebx 0x([0-9a-f]+) esi 0x([0-9a-f]+) edi 0x([0-9a-f]+) ebp 0x([0-9a-f]+)",
        got,
    )
    if len(spawn_resumes) < 9:
        raise SystemExit("spawn parent did not prove resume after wait")
    for pid, esp, ebx, esi, edi, ebp in spawn_resumes:
        if pid != spawn_pid:
            raise SystemExit("spawn wait resumed as pid %s, expected %s" % (pid, spawn_pid))
        if esp == "0" or ebx == "" or esi == "" or edi == "" or ebp == "":
            raise SystemExit("spawn wait resume printed empty registers")
    nest_resumes = re.findall(
        r"nest: parent resume pid ([0-9]+) esp 0x([0-9a-f]+) ebx 0x([0-9a-f]+) esi 0x([0-9a-f]+) edi 0x([0-9a-f]+) ebp 0x([0-9a-f]+)",
        got,
    )
    # Five slots: spawn and four nests. The deepest one is refused, and
    # the three above it each resume from a wait.
    if len(nest_resumes) != 3:
        raise SystemExit("nested spawn parent resumes were %d, expected 3" % len(nest_resumes))
    for pid, esp, ebx, esi, edi, ebp in nest_resumes:
        if pid == spawn_pid or int(pid) < 2:
            raise SystemExit("nested wait resumed as the wrong parent pid %s" % pid)
        if esp == "0":
            raise SystemExit("nested wait resume printed ESP 0")
    if "spawn: parent resume failed" in got or "nest: parent resume failed" in got:
        raise SystemExit("parent resume check failed after wait")
    if "spawn: ok" not in got:
        raise SystemExit("spawn program did not report ok")
    if "loader: exit status 0" not in blob[blob.rfind("loader: entering spawn"):]:
        raise SystemExit("spawn program did not exit 0")
    run_line("version")
    if not wait(__import__("os").environ["PC_VERSION_LINE"], 4.0):
        raise SystemExit("missing PC milestone version after spawn checks")
    run_line("help")
    if not wait("commands: help echo clear mem uptime version ls cat run gsh reboot shutdown", 4.0):
        raise SystemExit("shell continuity help failed")
    if not wait("tanux> ", 2.0):
        raise SystemExit("prompt missing after help")
    print("PASS: spawn/wait echo+cat, parent resume, depth limit, fault status, orphan reap, free pages")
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
need "spawn "
need "p3e"
need "Welcome to TanuX PC."
need "spawn: echo status 0"
need "spawn: cat status 0"
need "spawn: parent resume pid "
need "nest: parent resume pid "
need "nest: depth rejected -3"
need "spawn: nest status 0"
need "spawn: fault status 255"
need "orphan: spawn "
need "spawn: orphan status 255"
need "spawn: slots ok"
need "spawn: ok"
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
    echo "kernel faulted during spawn test" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "loader: cleanup failed" "$SERIAL"; then
    echo "loader cleanup failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

python3 - "$SERIAL" "$ROOT/rootfs/motd.txt" <<'PY'
import re, sys
text = open(sys.argv[1], "r", encoding="utf-8", errors="replace").read()
motd = open(sys.argv[2], "r", encoding="utf-8", newline="").read()
befores = [int(x) for x in re.findall(r"loader: free_before ([0-9]+)", text)]
afters = [int(x) for x in re.findall(r"loader: free_after ([0-9]+)", text)]
if len(befores) < 1 or len(befores) != len(afters):
    raise SystemExit("expected matched free_before/free_after pairs, got %d/%d" % (
        len(befores), len(afters)
    ))
for i, (b, a) in enumerate(zip(befores, afters)):
    if b != a:
        raise SystemExit("free-page leak on run %d: before=%d after=%d" % (i, b, a))
start = text.rfind("loader: entering spawn\n")
if start < 0:
    raise SystemExit("missing enter marker for spawn")
start += len("loader: entering spawn\n")
end = text.find("loader: exit status ", start)
if end < 0:
    raise SystemExit("missing exit status after spawn")
got = text[start:end]
if "p3e\n" not in got or motd not in got:
    raise SystemExit("spawn child output missing")
if "spawn: fault status 255" not in got or "nest: depth rejected -3" not in got:
    raise SystemExit("spawn status/depth checks missing")
if "spawn: orphan status 255" not in got or "spawn: slots ok" not in got:
    raise SystemExit("orphan grandchild reap/slot checks missing")
pid_m = re.search(r"spawn: pid ([0-9]+)", got)
if pid_m is None:
    raise SystemExit("spawn program did not print its PID")
spawn_pid = pid_m.group(1)
spawn_resumes = re.findall(
    r"spawn: parent resume pid ([0-9]+) esp 0x([0-9a-f]+)",
    got,
)
if len(spawn_resumes) < 9:
    raise SystemExit("parent resume after wait was not proved")
for pid, esp in spawn_resumes:
    if pid != spawn_pid or esp == "0":
        raise SystemExit("spawn wait resumed as pid %s esp %s" % (pid, esp))
nest_resumes = re.findall(r"nest: parent resume pid ([0-9]+) esp 0x([0-9a-f]+)", got)
if len(nest_resumes) != 3:
    raise SystemExit("nested parent resumes were %d, expected 3" % len(nest_resumes))
for pid, esp in nest_resumes:
    if pid == spawn_pid or int(pid) < 2 or esp == "0":
        raise SystemExit("nested wait resumed as pid %s esp %s" % (pid, esp))
if "spawn: parent resume failed" in got or "nest: parent resume failed" in got:
    raise SystemExit("parent resume check failed after wait")
print("PASS: free pages returned after %d spawn run(s)" % len(befores))
PY

if [ "$inject_status" -ne 0 ]; then
    echo "spawn injection failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

echo "PASS: TanuX P3e spawn/wait, echo/cat statuses, parent resume, depth limit, fault status, orphan reap, free pages"
echo "----- serial -----"
cat "$SERIAL"
