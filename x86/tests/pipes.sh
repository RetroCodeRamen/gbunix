#!/bin/sh
# Focused QEMU check for pipes, streamtest and gbtop with several jobs.
# sdstream (unchanged streamtest.c) passes. G-Shell pipelines give exact
# output: ls | sort, cat | sort with both redirects, echo | wc, ls | pg and
# cat FILE | pg. A long file passes the 64-byte pipe whole; a consumer that
# stops early ends the pipeline (docs/STREAMS.md); a producer without a
# terminal reads end of input. /usr/bin/cat prints the whole manual. gbtop
# lists two running topworker jobs. Writes only under x86/build. Does not
# touch physical disks or the network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/pipes-serial.log"
QEMU_LOG="$BUILD/pipes-qemu.log"
MONITOR="$BUILD/pipes.mon"
VGA="$BUILD/pipes-vga.bin"
QEMU=${QEMU:-qemu-system-i386}

if [ ! -f "$IMG" ]; then
    echo "missing image: $IMG" >&2
    exit 1
fi

if ! command -v "$QEMU" >/dev/null 2>&1; then
    echo "missing emulator: $QEMU" >&2
    exit 1
fi

rm -f "$SERIAL" "$QEMU_LOG" "$MONITOR" "$VGA"

set +e
timeout -k 2 240 "$QEMU" \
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
python3 - "$MONITOR" "$SERIAL" "$VGA" "$ROOT/rootfs" <<'PY'
import os, re, socket, sys, time

monitor, serial, vga, rootfs = sys.argv[1:5]
PROMPT = "/home> "
MORE = "-- More -- ("
KEYS = {" ": "spc", "/": "slash", ".": "dot", "-": "minus",
        "|": "shift-backslash", "<": "shift-comma", ">": "shift-dot",
        "&": "shift-7"}

def rootfile(name):
    with open(os.path.join(rootfs, name), encoding="ascii", newline="") as fh:
        return fh.read()

manual = rootfile("MANUAL.TXT")
motd = rootfile("motd.txt")

def serial_text():
    try:
        with open(serial, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except FileNotFoundError:
        return ""

def wait_until(test, timeout, what):
    deadline = time.time() + timeout
    while time.time() < deadline:
        got = test()
        if got:
            return got
        time.sleep(0.05)
    raise SystemExit("timeout: %s; serial ends %r" % (what, serial_text()[-400:]))

def wait_for(needle, timeout):
    wait_until(lambda: needle in serial_text(), timeout, repr(needle))

def connect():
    def attempt():
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.connect(monitor)
        except OSError:
            sock.close()
            return None
        sock.settimeout(2.0)
        try:
            sock.recv(4096)
        except socket.timeout:
            pass
        return sock
    return wait_until(attempt, 4.0, "monitor socket")

def sendkey(key):
    sock.sendall(("sendkey %s 30\n" % key).encode("ascii"))
    time.sleep(0.08)

def start(cmd):
    """Type CMD; returns where its output starts in the serial log."""
    at = len(serial_text())
    for ch in cmd:
        if ch in KEYS:
            sendkey(KEYS[ch])
        elif "A" <= ch <= "Z":
            sendkey("shift-" + ch.lower())
        elif ch.isascii() and ch.isalnum():
            sendkey(ch)
        else:
            raise SystemExit("unsupported inject char %r" % ch)
    sendkey("ret")
    marker = "\n> %s\n" % cmd
    wait_until(lambda: marker in serial_text()[at:], 6.0, "reprint of %r" % cmd)
    return serial_text().index(marker, at) + len(marker)

def finish(at, timeout=15.0):
    """Output from AT to the next prompt at the end of the log."""
    def done():
        got = serial_text()[at:]
        if not got.endswith(PROMPT):
            return False
        time.sleep(0.1) # the manual also names the prompt in a sentence
        return serial_text()[at:] == got
    wait_until(done, timeout, "prompt")
    return serial_text()[at:-len(PROMPT)]

def run(cmd, timeout=15.0):
    return finish(start(cmd), timeout)

def expect(cmd, want, timeout=15.0, status="0"):
    got = run(cmd, timeout)
    if got != want:
        raise SystemExit("%r printed %r, not %r" % (cmd, got[-300:], want[-300:]))
    got = run("status")
    if got != status + "\n":
        raise SystemExit("status after %r is %r, not %s" % (cmd, got, status))

def by_lines(text):
    return "".join(sorted(text.splitlines(True)))

def counts(text):
    return "%d %d %d\n" % (text.count("\n"), len(text.split()), len(text))

def dump_vga():
    if os.path.exists(vga):
        os.unlink(vga)
    sock.sendall(('pmemsave 0xb8000 4000 "%s"\n' % vga).encode("ascii"))
    wait_until(lambda: os.path.exists(vga) and os.path.getsize(vga) == 4000,
               3.0, "VGA dump")
    with open(vga, "rb") as fh:
        chars = fh.read()[::2]
    return ["".join(map(chr, chars[r * 80:r * 80 + 80])) for r in range(25)]

def wait_page(first, what):
    def test():
        rows = [row.rstrip() for row in dump_vga()]
        return rows if rows[0] == first and MORE in rows[24] else None
    return wait_until(test, 10.0, what)

wait_for("TanuX splash: waiting for key", 8.0)
sock = connect()
sendkey("spc")
wait_for("TanuX splash: continue", 4.0)
wait_for("G-Shell ready.", 18.0)
wait_for(PROMPT, 6.0)

try:
    expect("sdstream", "SDCC stream OK\n")

    # /usr/bin/cat FILE prints a long file completely.
    expect("/usr/bin/cat /MANUAL.TXT", manual, 60.0)

    # Pipelines typed in G-Shell.
    names = run("ls -l /")
    if by_lines(names) == names or names.count("\n") < 4:
        raise SystemExit("ls -l / cannot show that sort works: %r" % names)
    expect("ls -l / | sort", by_lines(names))
    expect("ls /usr/bin | sort", by_lines(run("ls /usr/bin")))
    expect("echo hello world | wc", "1 2 12\n") # docs/STREAMS.md
    expect("sort</motd.txt|uniq>/home/o", "")
    expect("cat /home/o", by_lines(motd) + "\n") # cat -v adds one line feed
    expect("cat /motd.txt | wc >> /home/o", "")
    expect("cat /home/o", by_lines(motd) + counts(motd) + "\n")

    # Every byte of a long file passes the 64-byte pipe.
    expect("cat /MANUAL.TXT | wc", counts(manual), 60.0)

    # The consumer stops early: the producer ends (141, not reported).
    expect("cat /MANUAL.TXT | head -1", manual.splitlines(True)[0])
    # Its own failure is reported, and so is the producer's.
    expect("cat /MANUAL.TXT | pg", "Out of memory\n", status="1")
    expect("cat /nope | wc", "0 0 0\n", status="2")
    # A producer does not own the terminal: end of input at once.
    expect("cat | wc", "0 0 0\n")
    # No second pipe.
    expect("cat /motd.txt | wc | wc", "sh: command failed\n", status="2")

    # ls | pg pages, and the end of input returns to the shell.
    names = run("ls -l /usr/bin").splitlines()
    at = start("ls -l /usr/bin | pg")
    for page in range((len(names) - 1) // 24):
        rows = wait_page(names[page * 24], "ls | pg page %d" % (page + 1))
        if rows[:24] != names[page * 24:page * 24 + 24]:
            raise SystemExit("ls | pg page %d is %r" % (page + 1, rows))
        sendkey("spc")
    if not finish(at).endswith("\n".join(names[-3:]) + "\n\n"):
        raise SystemExit("ls | pg did not end with the last names")

    # cat FILE | pg, with q before the end.
    text = "".join(manual.splitlines(True)[:60])
    expect("head -60 /MANUAL.TXT > /home/m", "")
    at = start("cat /home/m | pg")
    lines = text.splitlines()
    rows = wait_page(lines[0], "cat FILE | pg")
    if rows[:24] != lines[:24]:
        raise SystemExit("cat FILE | pg shows %r" % rows)
    sendkey("spc")
    wait_page(lines[24], "second page of cat FILE | pg")
    sendkey("q")
    finish(at)
    expect("jobs", "")

    # gbtop shows several running programs.
    pids = []
    for _ in range(2):
        got = run("topworker &")
        found = re.fullmatch(r"(\d+) started\n", got)
        if not found:
            raise SystemExit("topworker & printed %r" % got)
        pids.append(found.group(1))
    if run("jobs") != "".join("%s running\n" % pid for pid in pids):
        raise SystemExit("jobs does not list both topworkers")
    at = start("gbtop")
    def two_workers():
        rows = [row[:40:2] for row in dump_vga()[:18]]
        table = [row for row in rows[6:10] if row.strip()]
        shown = [row[15:].strip() for row in table]
        return rows if shown == ["gsh", "topwo", "topwo", "gbtop"] else None
    rows = wait_until(two_workers, 10.0, "gbtop with two topworkers")
    if not rows[0].startswith("GBTOP") or rows[1][15:20] != "04/05":
        raise SystemExit("gbtop header is %r" % rows[:2])
    for row, pid in zip(rows[7:9], pids):
        if int(row[1:6]) != int(pid) or row[7] not in "SL": # ready, sleeping
            raise SystemExit("gbtop does not show PID %s running: %r" % (pid, row))
    sendkey("esc")
    if "Monitor closed." not in finish(at):
        raise SystemExit("gbtop did not close")
    for pid in pids:
        run("kill " + pid)
        run("wait " + pid)
        if run("status") != "137\n":
            raise SystemExit("topworker %s did not end with 137" % pid)
    expect("jobs", "")
finally:
    sock.close()

print("PASS: sdstream, whole-file cat, pipelines, pg on a pipe, gbtop with jobs")
PY
status=$?
set -e
if [ "$status" -ne 0 ]; then
    echo "pipes QEMU session failed" >&2
    cat "$QEMU_LOG" >&2 || true
    exit 1
fi

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    exit 1
fi

echo "PASS: TanuX PC pipes, streamtest and gbtop jobs"
