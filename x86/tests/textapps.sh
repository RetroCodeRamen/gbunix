#!/bin/sh
# Focused QEMU regression for TanuX PC text and tile applications built
# from unchanged c_sdk/sdcc sources. From G-Shell, run ls, pwd, sort,
# args, sdhello, formattest, termdemo and gbtop. Assert exact console
# output. For gbtop, dump VGA text, require gsh and gbtop in the process
# list, quit with Esc (GBC B), and return to the G-Shell prompt.
# Writes only under x86/build. Does not touch physical disks or the
# network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/textapps-serial.log"
QEMU_LOG="$BUILD/textapps-qemu.log"
MONITOR="$BUILD/textapps.mon"
VGA_DUMP="$BUILD/textapps-gbtop-vga.bin"
QEMU=${QEMU:-qemu-system-i386}

if [ ! -f "$IMG" ]; then
    echo "missing image: $IMG" >&2
    exit 1
fi

if ! command -v "$QEMU" >/dev/null 2>&1; then
    echo "missing emulator: $QEMU" >&2
    exit 1
fi

rm -f "$SERIAL" "$QEMU_LOG" "$MONITOR" "$VGA_DUMP"

set +e
timeout -k 2 140 "$QEMU" \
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
PYTHONPATH="$ROOT/tests" PYTHONDONTWRITEBYTECODE=1 python3 - "$MONITOR" "$SERIAL" "$VGA_DUMP" "$ROOT/rootfs/motd.txt" <<'PY'
import os, socket, sys, time
from gsh_expect import ls_layout

monitor, serial, vga_dump, motd_path = sys.argv[1:5]
GSH_PROMPT = "/home> "
GSH_PROMPT_OLD = "G-Shell  /"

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
        elif ch == "-":
            sendkey(sock, "minus")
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
        rest = output_after(cmd)
        blob = serial_text()
        marker = "> " + cmd + "\n"
        found = blob.rfind(marker)
        if found >= 0 and GSH_PROMPT in blob[found + len(marker):]:
            return output_after(cmd)
        time.sleep(0.05)
    raise SystemExit("G-Shell prompt missing after %r" % cmd)

def exact_output(rest, expect, label):
    if rest != expect:
        raise SystemExit("%s output %r != %r" % (label, rest, expect))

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
if GSH_PROMPT_OLD in serial_text():
    raise SystemExit("G-Shell prompt still contains the old title-bar label")

sock = connect_monitor(4.0)
try:
    # C-009c: G-Shell starts in /home, so a child pwd inherits /home.
    run_line(sock, "/usr/bin/pwd")
    rest = wait_prompt_after("/usr/bin/pwd", 6.0)
    exact_output(rest, "/home\n", "packed pwd")

    # C-053: ls -l prints one name per line, plain ls prints columns.
    run_line(sock, "/usr/bin/ls -l /")
    rest = wait_prompt_after("/usr/bin/ls -l /", 6.0)
    if rest is None:
        raise SystemExit("/usr/bin/ls -l / was not reprinted")
    expect_root = "home/\nusr/\netc/\nboot/\nMANUAL.TXT\nREADME.TXT\nmotd.txt\n"
    exact_output(rest, expect_root, "packed ls -l /")
    run_line(sock, "/usr/bin/ls /")
    rest = wait_prompt_after("/usr/bin/ls /", 6.0)
    exact_output(rest, ls_layout(expect_root.splitlines()), "packed ls /")

    run_line(sock, "/usr/bin/ls -l /usr/bin")
    rest = wait_prompt_after("/usr/bin/ls -l /usr/bin", 8.0)
    if rest is None:
        raise SystemExit("/usr/bin/ls -l /usr/bin was not reprinted")
    expect_bin = (
        "args\nbadarch\nbadhdr\nbasename\ncat\nchello\ncmp\nconprobe\ncopy\ndesk\ndirname\necho\nedit\n"
        "false\nfault\nfilecopy\nfileops\nfiles\nfileview\nfmtdemo\nformattest\ngbtop\ngrep\ngsh\nguidemo\nhead\nhello\nhwtest\ninput\njobloop\nls\nnest\nnotes\nnotesmenu\n"
        "orphan\novfill\npaint\npg\npgwrap.txt\nproc_peer\nproc_root\nprocdemo\npwd\nreadline\nreboot\nsched\nscreen\nsdargs\n"
        "sdcmp\nsdcp\nsddata\nsdfmt\nsdhello\nsdstream\nsduniq\nsdwc\nsh\nshutdown\nsm83gbx\nsort\nspawn\nstore\n"
        "streamdemo\nstrings\nsum\ntail\ntermdemo\ntoobig\ntopworker\ntrue\nuniq\nwc\n"
    )
    exact_output(rest, expect_bin, "packed ls -l /usr/bin")
    if "motd.txt" in rest:
        raise SystemExit("packed ls /usr/bin listed factory motd.txt")
    run_line(sock, "/usr/bin/ls /usr/bin")
    rest = wait_prompt_after("/usr/bin/ls /usr/bin", 8.0)
    exact_output(rest, ls_layout(expect_bin.splitlines()), "packed ls /usr/bin")

    run_line(sock, "/usr/bin/sort /motd.txt")
    rest = wait_prompt_after("/usr/bin/sort /motd.txt", 6.0)
    if rest is None:
        raise SystemExit("/usr/bin/sort /motd.txt was not reprinted")
    motd = open(motd_path, "r", encoding="utf-8", newline="").read()
    expect_sort = "".join(line + "\n" for line in sorted(motd.splitlines()))
    exact_output(rest, expect_sort, "sort /motd.txt")

    run_line(sock, "/usr/bin/args one two")
    rest = wait_prompt_after("/usr/bin/args one two", 6.0)
    if rest is None:
        raise SystemExit("/usr/bin/args one two was not reprinted")
    # spawn_fg copies the typed path into argv[0]; crt0 passes that word
    # through to main: the full path, not the basename.
    exact_output(rest, "3\n/usr/bin/args\none\ntwo\n", "args")

    run_line(sock, "sdhello")
    rest = wait_prompt_after("sdhello", 6.0)
    exact_output(rest, "Hello from SDCC!\n", "sdhello")

    run_line(sock, "formattest")
    rest = wait_prompt_after("formattest", 6.0)
    exact_output(rest, "C -32768 65535 BEEF % !\n", "formattest")

    run_line(sock, "termdemo")
    deadline = time.time() + 6.0
    while time.time() < deadline:
        if "\n> termdemo\n" in serial_text():
            break
        time.sleep(0.05)
    else:
        raise SystemExit("termdemo was not reprinted")
    time.sleep(0.4)
    sendkey(sock, "ret")
    time.sleep(0.3)
    sendkey(sock, "ret")
    time.sleep(0.3)
    sendkey(sock, "esc")
    if not wait_for("Menu closed.", 6.0):
        raise SystemExit("termdemo missed Menu closed.")
    if not wait_for(GSH_PROMPT, 6.0):
        raise SystemExit("G-Shell prompt missing after termdemo")

    run_line(sock, "gbtop")
    deadline = time.time() + 6.0
    while time.time() < deadline:
        if "\n> gbtop\n" in serial_text():
            break
        time.sleep(0.05)
    else:
        raise SystemExit("gbtop was not reprinted")
    time.sleep(0.8)
    if os.path.exists(vga_dump):
        os.unlink(vga_dump)
    sock.sendall(('pmemsave 0xb8000 4000 "%s"\n' % vga_dump).encode("ascii"))
    deadline = time.time() + 3.0
    while time.time() < deadline:
        if os.path.exists(vga_dump) and os.path.getsize(vga_dump) == 4000:
            break
        time.sleep(0.05)
    else:
        raise SystemExit("no VGA text dump while gbtop ran")
    with open(vga_dump, "rb") as fh:
        raw = fh.read()
    chars = raw[::2]
    rows = []
    for r in range(18):
        cells = []
        for c in range(20):
            cells.append(chr(chars[r * 80 + c * 2]))
        rows.append("".join(cells).rstrip())
    screen = "\n".join(rows)
    if "GBTOP" not in screen:
        raise SystemExit("gbtop VGA dump missed GBTOP: %r" % rows[:3])
    if "gsh" not in screen or "gbtop" not in screen:
        raise SystemExit("gbtop process list missed gsh or gbtop: %r" % rows)
    sendkey(sock, "esc")
    if not wait_for("Monitor closed.", 6.0):
        raise SystemExit("gbtop did not quit with Esc/B")
    if not wait_for(GSH_PROMPT, 6.0):
        raise SystemExit("G-Shell prompt missing after gbtop")

    run_line(sock, "exit")
    if not wait_for("G-Shell closed.", 6.0):
        raise SystemExit("G-Shell did not close")
    print("PASS: packed text apps, termdemo, gbtop VGA process list, B quit")
finally:
    sock.close()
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
need "Hello from SDCC!"
need "C -32768 65535 BEEF % !"
need "Menu closed."
need "Monitor closed."
need "G-Shell closed."
need "gsh: fallback to kernel shell"

if grep -F -q "G-Shell  /" "$SERIAL"; then
    echo "G-Shell prompt still contains the old title-bar label" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "exc: fatal" "$SERIAL"; then
    echo "kernel faulted during textapps test" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if [ "$inject_status" -ne 0 ]; then
    echo "textapps keyboard injection failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

echo "PASS: TanuX PC text apps, tile console, gbtop process list"
echo "----- serial -----"
cat "$SERIAL"
