#!/bin/sh
# Focused QEMU check for PC job control and SIGKILL.
# A background jobloop runs while G-Shell accepts commands, jobs lists
# it, G-Shell `kill PID` ends a looping child with wait status 137, and
# held slots return to the pre-job baseline. After the first collect, three
# background jobs plus a foreground killer fill the 5-slot table, so one
# leaked identity cannot launch. The final jobs block must match the
# baseline. M4b `jobs` prints `PID done STATUS`.
# Writes only under x86/build. Does not touch physical disks or the
# network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/jobs-serial.log"
QEMU_LOG="$BUILD/jobs-qemu.log"
MONITOR="$BUILD/jobs.mon"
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
python3 - "$MONITOR" "$SERIAL" <<'PY'
import re, socket, sys, time

monitor, serial = sys.argv[1], sys.argv[2]
GSH_PROMPT = "/home> "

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
    raise SystemExit("monitor not ready: %s" % last_err)

if not wait("TanuX splash: waiting for key", 8.0):
    raise SystemExit("splash did not wait for a key")
splash = connect_monitor(4.0)
try:
    # Match every other G-Shell harness: keep the monitor client open
    # long enough for QEMU to read sendkey. Closing immediately dropped
    # the dismiss key and left the splash waiting.
    splash.sendall(b"sendkey spc 30\n")
    time.sleep(0.08)
finally:
    splash.close()
if not wait("TanuX splash: continue", 4.0):
    raise SystemExit("splash did not continue after key")

need_boot = (
    "user: probe ok (returning+terminal ring3 diagnostic only)",
    "uctx: ok (bounded disposable user context only)",
    "fd: ok (kernel-internal console descriptors only)",
    "ramdisk: ok",
    "syscall: ok (public int 0x80 ABI v0)",
    "G-Shell ready.",
    GSH_PROMPT,
)
for item in need_boot:
    if not wait(item, 18.0):
        raise SystemExit("missing before G-Shell inject: %r" % item)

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
        elif ch == "&":
            sendkey("shift-7")
        elif "a" <= ch <= "z":
            sendkey(ch)
        elif "0" <= ch <= "9":
            sendkey(ch)
        else:
            raise SystemExit("unsupported inject char %r" % ch)

def run_line(line):
    type_text(line)
    sendkey("ret")

def wait_count(needle, n, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if text().count(needle) >= n:
            return True
        time.sleep(0.05)
    return False

def wait_prompt_after(marker, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        blob = text()
        found = blob.rfind(marker)
        if found >= 0 and GSH_PROMPT in blob[found + len(marker):]:
            return True
        time.sleep(0.05)
    return False

def started_pids(blob):
    return [match.group(1) for match in re.finditer(r"(?m)^(\d+) started$", blob)]

def latest_started_pid(blob):
    found = started_pids(blob)
    return found[-1] if found else None

JOBS_REPRINT = re.compile(r"(?m)^> jobs\n")
JOBS_LINE = re.compile(r"(?m)^\d+ (?:swapped(?: pending)?|running(?: pending)?|done \d+)$")

def jobs_reprints(blob):
    # Serial shows "/home> jobs\n> jobs\n": the typed echo, then the
    # G-Shell reprint. Only the line-start reprint delimits the output;
    # matching the echo would capture the reprint line as job output.
    return [m.end() for m in JOBS_REPRINT.finditer(blob)]

def jobs_output(blob, occurrence):
    ends = jobs_reprints(blob)
    if occurrence < 1 or len(ends) < occurrence:
        return None
    body = blob[ends[occurrence - 1]:]
    end = body.find(GSH_PROMPT)
    if end < 0:
        return None
    return body[:end]

def require_status_137(count, label):
    if not wait_count("> status\n137\n", count, 4.0):
        raise SystemExit("%s wait status after SIGKILL was not 137" % label)
    if not wait_prompt_after("> status\n137\n", 4.0):
        raise SystemExit("prompt missing after %s status" % label)

try:
    run_line("jobs")
    if not wait("> jobs\n", 4.0):
        raise SystemExit("jobs was not reprinted")
    if not wait_prompt_after("> jobs\n", 4.0):
        raise SystemExit("prompt missing after baseline jobs")
    baseline_jobs = jobs_output(text(), 1)
    if baseline_jobs is None:
        raise SystemExit("could not capture baseline jobs output")
    if JOBS_LINE.search(baseline_jobs):
        raise SystemExit("baseline jobs listed a held child: %r" % baseline_jobs)

    run_line("jobloop &")
    if not wait(" started", 6.0):
        raise SystemExit("background jobloop did not print N started")
    if not wait("jobloop: live", 6.0):
        raise SystemExit("background jobloop did not run")
    if not wait_prompt_after(" started", 6.0):
        raise SystemExit("prompt missing after jobloop &")

    pid = latest_started_pid(text())
    if not pid:
        raise SystemExit("could not parse background PID from N started")

    ticks_before_echo = text().count("jobloop: tick")
    run_line("echo jobsok")
    if not wait("jobsok", 4.0):
        raise SystemExit("G-Shell did not accept echo while jobloop ran")
    if not wait_prompt_after("jobsok", 4.0):
        raise SystemExit("prompt missing after echo jobsok")
    if not wait_count("jobloop: tick", ticks_before_echo + 1, 8.0):
        raise SystemExit("background jobloop stopped after G-Shell echo")

    jobs_before = text().count("> jobs\n")
    run_line("jobs")
    if not wait_count("> jobs\n", jobs_before + 1, 4.0):
        raise SystemExit("running jobs was not reprinted")
    if not wait("%s running" % pid, 4.0):
        raise SystemExit("jobs did not list background PID %s as running" % pid)
    if not wait_prompt_after("%s running" % pid, 4.0):
        raise SystemExit("prompt missing after jobs")

    run_line("kill %s" % pid)
    if not wait("> kill %s\n" % pid, 4.0):
        raise SystemExit("kill PID was not reprinted")
    if not wait_prompt_after("> kill %s\n" % pid, 6.0):
        raise SystemExit("prompt missing after kill PID")

    jobs_before = text().count("> jobs\n")
    run_line("jobs")
    if not wait_count("> jobs\n", jobs_before + 1, 4.0):
        raise SystemExit("done jobs was not reprinted")
    if not wait("%s done 137" % pid, 4.0):
        raise SystemExit("jobs did not list killed PID %s as done 137" % pid)
    if not wait_prompt_after("%s done 137" % pid, 4.0):
        raise SystemExit("prompt missing after done jobs")

    run_line("wait %s" % pid)
    if not wait("> wait %s\n" % pid, 4.0):
        raise SystemExit("wait PID was not reprinted")
    if not wait_prompt_after("> wait %s\n" % pid, 4.0):
        raise SystemExit("prompt missing after wait")

    run_line("status")
    require_status_137(1, "first")

    jobs_before = text().count("> jobs\n")
    run_line("jobs")
    if not wait_count("> jobs\n", jobs_before + 1, 4.0):
        raise SystemExit("post-collect jobs was not reprinted")
    if not wait_prompt_after("> jobs\n", 4.0):
        raise SystemExit("prompt missing after post-collect jobs")
    after = text()
    collected = jobs_output(after, len(jobs_reprints(after)))
    if collected is None:
        raise SystemExit("could not read jobs after first collect")
    if ("%s running" % pid) in collected or ("%s done" % pid) in collected:
        raise SystemExit("collected PID %s still listed by jobs" % pid)

    # Five held identities: G-Shell uses one. After collect, three
    # background jobs plus a foreground killer fill the table, so one
    # leaked slot cannot launch the killer.
    started_before = len(started_pids(text()))
    live_before = text().count("jobloop: live")
    run_line("jobloop &")
    if not wait_count(" started", started_before + 1, 6.0):
        raise SystemExit("first post-collect jobloop failed")
    if not wait_count("jobloop: live", live_before + 1, 6.0):
        raise SystemExit("first post-collect jobloop did not run")
    if not wait_prompt_after(" started", 6.0):
        raise SystemExit("prompt missing after first post-collect jobloop &")
    pids_after_first = started_pids(text())
    if len(pids_after_first) < started_before + 1:
        raise SystemExit("first post-collect jobloop PID missing")
    fill_a = pids_after_first[-1]

    run_line("jobloop &")
    if not wait_count(" started", started_before + 2, 6.0):
        raise SystemExit("second post-collect jobloop failed; a slot leaked")
    if not wait_count("jobloop: live", live_before + 2, 6.0):
        raise SystemExit("second post-collect jobloop did not run")
    if not wait_prompt_after(" started", 6.0):
        raise SystemExit("prompt missing after second post-collect jobloop &")
    pids_after_second = started_pids(text())
    if len(pids_after_second) < started_before + 2:
        raise SystemExit("second post-collect jobloop PID missing")
    fill_b = pids_after_second[-1]
    if fill_a == fill_b:
        raise SystemExit("post-collect jobloop PIDs were not distinct")

    run_line("jobloop &")
    if not wait_count(" started", started_before + 3, 6.0):
        raise SystemExit("third post-collect jobloop failed; a slot leaked")
    if not wait_count("jobloop: live", live_before + 3, 6.0):
        raise SystemExit("third post-collect jobloop did not run")
    if not wait_prompt_after(" started", 6.0):
        raise SystemExit("prompt missing after third post-collect jobloop &")
    pids_after_third = started_pids(text())
    if len(pids_after_third) < started_before + 3:
        raise SystemExit("third post-collect jobloop PID missing")
    fill_c = pids_after_third[-1]
    if fill_c in (fill_a, fill_b):
        raise SystemExit("post-collect jobloop PIDs were not distinct")

    killed_before = text().count("jobloop: killed")
    run_line("jobloop %s" % fill_a)
    if not wait_count("jobloop: killed", killed_before + 1, 6.0):
        raise SystemExit("table-fill killer did not launch; a slot leaked")
    if not wait_prompt_after("jobloop: killed", 6.0):
        raise SystemExit("prompt missing after table-fill jobloop PID")
    run_line("wait %s" % fill_a)
    if not wait_prompt_after("> wait %s\n" % fill_a, 4.0):
        raise SystemExit("prompt missing after table-fill wait")
    run_line("status")
    require_status_137(2, "table-fill")

    killed_before = text().count("jobloop: killed")
    run_line("jobloop %s" % fill_b)
    if not wait_count("jobloop: killed", killed_before + 1, 6.0):
        raise SystemExit("second post-collect looping child was not killed")
    if not wait_prompt_after("jobloop: killed", 6.0):
        raise SystemExit("prompt missing after second post-collect jobloop PID")
    run_line("wait %s" % fill_b)
    if not wait_prompt_after("> wait %s\n" % fill_b, 4.0):
        raise SystemExit("prompt missing after second post-collect wait")
    run_line("status")
    require_status_137(3, "second post-collect")

    killed_before = text().count("jobloop: killed")
    run_line("jobloop %s" % fill_c)
    if not wait_count("jobloop: killed", killed_before + 1, 6.0):
        raise SystemExit("third post-collect looping child was not killed")
    if not wait_prompt_after("jobloop: killed", 6.0):
        raise SystemExit("prompt missing after third post-collect jobloop PID")
    run_line("wait %s" % fill_c)
    if not wait_prompt_after("> wait %s\n" % fill_c, 4.0):
        raise SystemExit("prompt missing after third post-collect wait")
    run_line("status")
    require_status_137(4, "third post-collect")

    # C-004b, C-016c: G-Shell and four jobs fill the five slots. Every
    # further launch says so, starts nothing and gives status 2.
    fills = []
    for _ in range(4):
        before = len(started_pids(text()))
        run_line("jobloop &")
        if not wait_count(" started", before + 1, 10.0):
            raise SystemExit("could not fill the process table: %r" % fills)
        if not wait_prompt_after(" started", 10.0):
            raise SystemExit("prompt missing while filling the process table")
        fills.append(latest_started_pid(text()))
    for n, cmd in enumerate(("chello", "chello &"), 1):
        hellos = text().count("Hello from C!")
        run_line(cmd)
        if not wait_count("Process table full", n, 10.0):
            raise SystemExit("%s with a full table did not print Process table full" % cmd)
        if not wait_prompt_after("Process table full", 10.0):
            raise SystemExit("prompt missing after Process table full")
        if text().count("Hello from C!") != hellos:
            raise SystemExit("%s ran with a full table" % cmd)
    if "Cannot launch" in text():
        raise SystemExit("a full table still printed Cannot launch")
    for gone in fills:
        run_line("kill %s" % gone)
        if not wait_prompt_after("> kill %s\n" % gone, 10.0):
            raise SystemExit("prompt missing after kill of a table-full job")
        run_line("wait %s" % gone)
        if not wait_prompt_after("> wait %s\n" % gone, 10.0):
            raise SystemExit("prompt missing after wait of a table-full job")
    hellos = text().count("Hello from C!")
    run_line("chello")
    if not wait_count("Hello from C!", hellos + 1, 6.0):
        raise SystemExit("chello did not run after the table was freed")
    if not wait_prompt_after("Hello from C!", 6.0):
        raise SystemExit("prompt missing after chello")

    jobs_before = text().count("> jobs\n")
    run_line("jobs")
    if not wait_count("> jobs\n", jobs_before + 1, 4.0):
        raise SystemExit("final jobs was not reprinted")
    if not wait_prompt_after("> jobs\n", 4.0):
        raise SystemExit("prompt missing after final jobs")
    final_blob = text()
    final_jobs = jobs_output(final_blob, len(jobs_reprints(final_blob)))
    if final_jobs is None:
        raise SystemExit("could not read final jobs output")
    if final_jobs != baseline_jobs:
        raise SystemExit("final jobs %r did not match baseline %r" %
                         (final_jobs, baseline_jobs))
    for gone in (pid, fill_a, fill_b, fill_c):
        if ("%s running" % gone) in final_jobs or ("%s done" % gone) in final_jobs:
            raise SystemExit("collected PID %s still listed by final jobs" % gone)
finally:
    sock.close()
PY
inject_status=$?
set -e

if [ "$inject_status" -ne 0 ]; then
    echo "jobs keyboard injection failed" >&2
    cat "$SERIAL" >&2 || true
    cat "$QEMU_LOG" >&2 || true
    exit 1
fi

if grep -F -q "SMOKE:FAIL" "$SERIAL" 2>/dev/null; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

echo "jobs: ok"
