#!/bin/sh
# Focused QEMU regression for the TanuX P4b writable RAM overlay.
# Boots the floppy, drives G-Shell, and checks create, append, read-back,
# rename, delete, mkdir/rmdir, ramdisk whiteout, ENOSPC at the bound,
# copy, filecopy, an sh script write, edit save, and Ctrl+D cancel. Writes only under
# x86/build. Does not touch physical disks or the network. QEMU is not
# ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
# C-027f P4: kernel `version` line 2 comes from x86/MILESTONE.
PC_VERSION_LINE="PC $(cat "$ROOT/MILESTONE") experimental"; export PC_VERSION_LINE
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/writefs-serial.log"
QEMU_LOG="$BUILD/writefs-qemu.log"
MONITOR="$BUILD/writefs.mon"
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
timeout -k 2 300 "$QEMU" \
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
PYTHONPATH="$ROOT/tests" PYTHONDONTWRITEBYTECODE=1 python3 - "$MONITOR" "$SERIAL" "$ROOT/rootfs/motd.txt" <<'PY'
import socket, sys, time
from gsh_expect import ls_names

monitor, serial, motd_path = sys.argv[1:4]
# C-052: the current directory. Set again before each directory change.
GSH_PROMPT = "/home> "
motd = open(motd_path, "r", encoding="utf-8", newline="").read()
motd_size = len(motd.encode("utf-8"))
motd_lines = [line for line in motd.splitlines() if line]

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
        elif ch == ">":
            sendkey(sock, "shift-dot")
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
        blob = serial_text()
        marker = "> " + cmd + "\n"
        found = blob.rfind(marker)
        if found >= 0 and GSH_PROMPT in blob[found + len(marker):]:
            return output_after(cmd)
        time.sleep(0.05)
    raise SystemExit("G-Shell prompt missing after %r" % cmd)

def require_ok(cmd, timeout, needles=(), banned=()):
    run_line(sock, cmd)
    rest = wait_prompt_after(cmd, timeout)
    if rest is None:
        raise SystemExit("%r was not reprinted" % cmd)
    for needle in needles:
        if needle not in rest:
            raise SystemExit("%r missed %r in %r" % (cmd, needle, rest))
    for needle in banned:
        if needle in rest:
            raise SystemExit("%r unexpectedly contained %r" % (cmd, needle))
    return rest

def bound_count(rest, label, want):
    marker = "ovfill: enospc"
    found = rest.find(marker)
    if found < 0:
        raise SystemExit("%s missed %r in %r" % (label, marker, rest))
    tail = rest[found + len(marker):]
    count = None
    for line in tail.splitlines():
        line = line.strip()
        if line.isdigit():
            count = int(line)
            break
    if count != want:
        raise SystemExit("%s printed %r, expected %d" % (label, count, want))
    return count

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
if not wait_for("gsh: free_before ", 2.0):
    raise SystemExit("gsh free_before missing")

sock = connect_monitor(4.0)
try:
    require_ok("mkdir /home/w", 4.0, banned=("mkdir failed",))
    require_ok("copy /motd.txt /home/w/a", 8.0, needles=("Copied.",))
    rest = require_ok("cat /home/w/a", 6.0)
    for line in motd_lines:
        if line not in rest:
            raise SystemExit("created copy missed %r" % line)

    require_ok("cat /motd.txt >> /home/w/a", 8.0, banned=("sh: command failed",))
    rest = require_ok("cat /home/w/a", 6.0)
    for line in motd_lines:
        if rest.count(line) < 2:
            raise SystemExit("append did not repeat %r" % line)

    require_ok("rename /home/w/a b", 4.0, banned=("rename failed",))
    rest = require_ok("ls /home/w", 4.0)
    if ls_names(rest, "ls /home/w") != ["b"]:
        raise SystemExit("rename did not publish b: %r" % rest)
    require_ok("rm /home/w/b", 4.0, banned=("rm failed",))
    require_ok("rmdir /home/w", 4.0, banned=("rmdir failed",))

    require_ok("rm /motd.txt", 4.0, banned=("rm failed",))
    rest = require_ok("ls /", 4.0)
    names = ls_names(rest, "ls / after rm")
    if "README.TXT" not in names:
        raise SystemExit("ls / after rm lost README.TXT: %r" % rest)
    if "motd.txt" in names:
        raise SystemExit("whiteout did not hide ramdisk motd.txt")
    rest = require_ok("cat /motd.txt", 4.0)
    if "open failed" not in rest:
        raise SystemExit("cat of whiteout motd did not fail")
    require_ok("restore /motd.txt", 4.0, banned=("failed",))
    rest = require_ok("cat /motd.txt", 6.0)
    for line in motd_lines:
        if line not in rest:
            raise SystemExit("restore missed %r" % line)

    require_ok("copy /motd.txt /zz", 8.0, needles=("Copied.",))
    require_ok("cat /README.TXT > /MANUAL.TXT", 8.0, banned=("sh: command failed",))
    # C-009c: G-Shell starts in /home, so name / explicitly.
    rest = require_ok("/usr/bin/ls -l /", 6.0)
    exact_output(
        rest,
        "home/\nusr/\netc/\nboot/\nMANUAL.TXT\nREADME.TXT\nmotd.txt\nzz\n",
        "packed ls after factory copy-up",
    )
    rest = require_ok("ls /", 4.0)
    names = ls_names(rest, "ls / after copy-up")
    if "MANUAL.TXT" not in names or "README.TXT" not in names:
        raise SystemExit("G-Shell ls / missed factory names after copy-up: %r" % rest)
    if "motd.txt" not in names or "zz" not in names:
        raise SystemExit("G-Shell ls / missed motd.txt or overlay zz: %r" % rest)
    require_ok("restore /MANUAL.TXT", 4.0, banned=("failed",))
    require_ok("rm /usr/bin/cat", 4.0, banned=("rm failed",))
    require_ok("copy /motd.txt /usr/bin/cat", 8.0, needles=("Copied.",))
    # C-006b: programs are listed under /usr/bin only, never at /.
    rest = require_ok("ls /", 4.0)
    if "cat" in ls_names(rest, "ls / after cat copy-up"):
        raise SystemExit("G-Shell ls / listed program cat: %r" % rest)
    rest = require_ok("ls /usr/bin", 8.0)
    if ls_names(rest, "ls /usr/bin after cat copy-up").count("cat") != 1:
        raise SystemExit("G-Shell ls /usr/bin missed copied-up cat: %r" % rest)
    # ls prints no sizes (C-053), so wc checks the overlay size.
    rest = require_ok("wc /usr/bin/cat", 6.0)
    exact_output(
        rest,
        "%d %d %d\n" % (motd.count("\n"), len(motd.split()), motd_size),
        "wc of copied-up cat",
    )
    rest = require_ok("/usr/bin/ls -l /usr/bin", 8.0)
    exact_output(
        rest,
        "args\nbadarch\nbadhdr\nbasename\ncat\nchello\ncmp\nconprobe\ncopy\ndesk\ndirname\necho\nedit\n"
        "false\nfault\nfilecopy\nfileops\nfiles\nfileview\nfmtdemo\nformattest\ngbtop\ngrep\ngsh\nguidemo\nhead\nhello\nhwtest\ninput\njobloop\nls\nnest\nnotes\nnotesmenu\n"
        "orphan\novfill\npaint\npg\npgwrap.txt\nproc_peer\nproc_root\nprocdemo\npwd\nreadline\nreboot\nsched\nscreen\nsdargs\n"
        "sdcmp\nsdcp\nsddata\nsdfmt\nsdhello\nsdstream\nsduniq\nsdwc\nsh\nshutdown\nsm83gbx\nsort\nspawn\nstore\n"
        "streamdemo\nstrings\nsum\ntail\ntermdemo\ntoobig\ntopworker\ntrue\nuniq\nwc\n",
        "packed ls /usr/bin after program copy-up",
    )
    rest = require_ok("/usr/bin/cat /motd.txt", 6.0, needles=("Cannot launch",))
    for line in motd_lines:
        if line in rest:
            raise SystemExit("replaced /usr/bin/cat still ran packed cat: %r" % rest)
    require_ok("restore /usr/bin/cat", 4.0, banned=("failed",))
    rest = require_ok("/usr/bin/cat /motd.txt", 6.0)
    for line in motd_lines:
        if line not in rest:
            raise SystemExit("restored packed cat missed %r" % line)

    # Overlay-only /usr/bin child. Packed IDs now run past the old
    # overlay base 64, so G-Shell ls must still see this name.
    require_ok("copy /motd.txt /usr/bin/ovname", 8.0, needles=("Copied.",))
    rest = require_ok("ls /usr/bin", 8.0)
    if "ovname" not in ls_names(rest, "ls /usr/bin with ovname"):
        raise SystemExit("G-Shell ls /usr/bin missed overlay ovname: %r" % rest)
    require_ok("rm /usr/bin/ovname", 4.0, banned=("rm failed",))

    require_ok("copy /motd.txt /usr/local/bin/chello", 8.0, needles=("Copied.",))
    rest = require_ok("chello", 6.0, needles=("Cannot launch",), banned=("Hello from C!",))
    require_ok("rm /usr/local/bin/chello", 4.0, banned=("rm failed",))
    require_ok("chello", 6.0, needles=("Hello from C!",))

    require_ok("rm /usr/bin/echo", 4.0, banned=("rm failed",))
    rest = require_ok("ls /usr/bin", 8.0)
    if "echo" in ls_names(rest, "ls /usr/bin after rm echo"):
        raise SystemExit("G-Shell ls /usr/bin still listed whiteout echo: %r" % rest)
    rest = require_ok("/usr/bin/echo gone", 4.0, needles=("Command not found",))
    if "gone" in rest:
        raise SystemExit("whiteout /usr/bin/echo still launched: %r" % rest)
    require_ok("restore /usr/bin/echo", 4.0, banned=("failed",))
    require_ok("/usr/bin/echo back", 4.0, needles=("back",))

    require_ok("ovfill copyup", 6.0, needles=("copyup ready",))
    require_ok("/usr/bin/echo stillok", 4.0, needles=("stillok",))
    require_ok("restore /usr/bin/echo", 4.0, banned=("failed",))
    require_ok("ovfill raw", 40.0, needles=("raw ok",), banned=("raw failed",))

    require_ok("rm /zz", 4.0, banned=("rm failed",))

    rest = require_ok("ovfill", 20.0, needles=("ovfill: enospc",))
    if "bound missed" in rest:
        raise SystemExit("ovfill missed the overlay bound")
    bound_count(rest, "ovfill", 128)
    rest = require_ok("ovfill bytes", 40.0, needles=("ovfill: enospc",))
    if "bound missed" in rest:
        raise SystemExit("ovfill missed the overlay data bound")
    bound_count(rest, "ovfill bytes", 1048576)

    run_line(sock, "filecopy /motd.txt")
    if not wait_for("> filecopy /motd.txt\n", 6.0):
        raise SystemExit("filecopy was not reprinted")
    if not wait_for("Copy to:", 4.0):
        raise SystemExit("filecopy prompt missing")
    type_text(sock, "/home/fc")
    sendkey(sock, "ret")
    # The dialogs are GBUI windows, as on the Game Boy: click Copy, then OK.
    # From the centre (80, 72) to (60, 84), three counts per canvas pixel;
    # both buttons are there.
    time.sleep(1.0)
    sock.sendall(b"mouse_move -60 36\n")
    time.sleep(0.3)
    for _ in range(2):
        sock.sendall(b"mouse_button 1\n")
        time.sleep(0.1)
        sock.sendall(b"mouse_button 0\n")
        time.sleep(1.0)
    wait_prompt_after("filecopy /motd.txt", 10.0)
    rest = require_ok("cat /home/fc", 6.0)
    for line in motd_lines:
        if line not in rest:
            raise SystemExit("filecopy dest missed %r" % line)

    require_ok("ovfill script", 6.0, needles=("script ready",))
    require_ok("sh /home/s", 8.0, banned=("sh: command failed",))
    rest = require_ok("cat /home/sout", 6.0)
    for line in motd_lines:
        if line not in rest:
            raise SystemExit("sh script dest missed %r" % line)

    require_ok("copy /motd.txt /home/ed", 8.0, needles=("Copied.",))
    run_line(sock, "edit /home/ed")
    if not wait_for("> edit /home/ed\n", 6.0):
        raise SystemExit("edit was not reprinted")
    time.sleep(0.5)
    sendkey(sock, "ctrl")
    if not wait_for("Saved.", 6.0):
        raise SystemExit("one Ctrl tap in the editor did not save")
    wait_prompt_after("edit /home/ed", 6.0)
    rest = require_ok("cat /home/ed", 6.0)
    if rest is None or not rest.startswith(motd):
        raise SystemExit("one Ctrl tap inserted into the editor: %r" % rest)
    run_line(sock, "edit /home/ed")
    if not wait_for("> edit /home/ed\n", 6.0):
        raise SystemExit("second edit was not reprinted")
    time.sleep(0.5)
    sendkey(sock, "a")
    time.sleep(0.2)
    sendkey(sock, "ctrl")
    if not wait_for("Saved.", 6.0):
        raise SystemExit("edit did not save")
    wait_prompt_after("edit /home/ed", 6.0)
    rest = require_ok("cat /home/ed", 6.0)
    want = "a" + motd
    if rest is None or not rest.startswith(want):
        raise SystemExit("edit save missed exact bytes: %r" % rest)
    tail = rest[len(want):]
    if tail not in ("", "\n", "\n\n"):
        raise SystemExit("edit save extra bytes: %r" % rest)
    if "open failed" in rest:
        raise SystemExit("edit save left /home/ed unreadable")
    run_line(sock, "edit /home/ed")
    if not wait_for("> edit /home/ed\n", 6.0):
        raise SystemExit("cancel edit was not reprinted")
    time.sleep(0.5)
    sendkey(sock, "ctrl-d")
    if not wait_for("Cancelled.", 6.0):
        raise SystemExit("Ctrl+D in the editor did not print Cancelled.")
    wait_prompt_after("edit /home/ed", 6.0)
    rest = require_ok("cat /home/ed", 6.0)
    if rest is None or not rest.startswith(want):
        raise SystemExit("Ctrl+D cancel changed the editor file: %r" % rest)

    require_ok("mkdir /home/d", 4.0, banned=("mkdir failed",))
    GSH_PROMPT = "/home/d> "
    require_ok("cd /home/d", 4.0, banned=("cd failed",))
    GSH_PROMPT = "/home/e> "
    require_ok("rename /home/d e", 4.0, banned=("rename failed",))
    rest = require_ok("pwd", 4.0)
    if rest is None or "/home/e" not in rest.splitlines():
        raise SystemExit("directory rename left a stale CWD: %r" % rest)
    GSH_PROMPT = "/> "
    require_ok("cd /", 4.0, banned=("cd failed",))
    require_ok("rmdir /home/e", 4.0, banned=("rmdir failed",))
    require_ok("rmdir /usr/local/bin", 4.0, banned=("rmdir failed",))
    rest = require_ok("ls /usr/local", 4.0)
    if rest is not None and "bin/" in rest:
        raise SystemExit("empty factory /usr/local/bin stayed visible: %r" % rest)
    require_ok("restore /usr/local/bin", 4.0, banned=("failed",))
    rest = require_ok("ls /usr/local", 4.0)
    if rest is None or "bin/" not in rest:
        raise SystemExit("restore did not reveal /usr/local/bin: %r" % rest)

    require_ok("rename /usr/local loc", 4.0, banned=("rename failed",))
    rest = require_ok("ls /usr/local", 4.0, needles=("ls failed",))
    rest = require_ok("ls /usr/loc", 4.0)
    if rest is None or "bin/" not in rest:
        raise SystemExit("renamed factory /usr/loc lost bin/: %r" % rest)
    require_ok("mkdir /usr/local", 4.0, banned=("mkdir failed",))
    rest = require_ok("ls /usr/local", 4.0)
    if rest is not None and "bin/" in rest:
        raise SystemExit("reused /usr/local listed ghost factory bin/: %r" % rest)
    rest = require_ok("ls /usr/local/bin", 4.0, needles=("ls failed",))
    require_ok("copy /motd.txt /usr/local/keep", 8.0, needles=("Copied.",))
    require_ok("copy /motd.txt /usr/loc/moved", 8.0, needles=("Copied.",))
    rest = require_ok("restore /usr/local", 4.0, needles=("restore failed",))
    rest = require_ok("cat /usr/local/keep", 6.0)
    for line in motd_lines:
        if line not in rest:
            raise SystemExit("failed restore deleted reused /usr/local/keep: %r" % rest)
    rest = require_ok("cat /usr/loc/moved", 6.0)
    for line in motd_lines:
        if line not in rest:
            raise SystemExit("failed restore moved /usr/loc/moved: %r" % rest)
    rest = require_ok("ls /usr", 4.0)
    if rest is None or "loc/" not in rest:
        raise SystemExit("failed restore dropped renamed factory /usr/loc: %r" % rest)
    require_ok("rm /usr/local/keep", 4.0, banned=("rm failed",))
    require_ok("rmdir /usr/local", 4.0, banned=("rmdir failed",))
    require_ok("restore /usr/local", 4.0, banned=("failed",))
    rest = require_ok("cat /usr/local/moved", 6.0)
    for line in motd_lines:
        if line not in rest:
            raise SystemExit("restore did not rebind /usr/loc/moved: %r" % rest)
    require_ok("rm /usr/local/moved", 4.0, banned=("rm failed",))

    require_ok("rmdir /usr/local/bin", 4.0, banned=("rmdir failed",))
    require_ok("copy /motd.txt /usr/local/bin", 8.0, needles=("Copied.",))
    require_ok("restore /usr/local/bin", 4.0, needles=("restore failed",))
    rest = require_ok("cat /usr/local/bin", 6.0)
    for line in motd_lines:
        if line not in rest:
            raise SystemExit("failed restore deleted reused /usr/local/bin file: %r" % rest)
    require_ok("rm /usr/local/bin", 4.0, banned=("rm failed",))
    require_ok("restore /usr/local/bin", 4.0, banned=("failed",))

    rest = require_ok("ovfill clean", 24.0, needles=("cleaned",))
    if "leftover" in rest:
        raise SystemExit("ovfill clean left overlay entries")
    run_line(sock, "exit")
    if not wait_for("G-Shell closed.", 6.0):
        raise SystemExit("G-Shell did not close")
    if not wait_for("gsh: free_after ", 4.0):
        raise SystemExit("gsh free_after missing")
    if not wait_for("shell: ready", 6.0):
        raise SystemExit("kernel shell fallback missing")
    if not wait_for("tanux> ", 4.0):
        raise SystemExit("kernel shell prompt missing")
    run_line(sock, "version")
    if not wait_for(__import__("os").environ["PC_VERSION_LINE"], 4.0):
        raise SystemExit("version did not report the PC milestone line")
    print("PASS: overlay create/append/rename/delete, whiteout, ENOSPC, copy/filecopy/sh/edit/cancel")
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
need "Copied."
need "Cannot launch"
need "Command not found"
need "copyup ready"
need "raw ok"
need "ovfill: enospc"
need "script ready"
need "Saved."
need "gsh: free_after "
need "shell: ready"
need "$PC_VERSION_LINE"

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "exc: fatal" "$SERIAL"; then
    echo "kernel faulted during overlay test" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if [ "$inject_status" -ne 0 ]; then
    echo "overlay keyboard injection failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

python3 - "$SERIAL" <<'PY'
import re, sys
text = open(sys.argv[1], "r", encoding="utf-8", errors="replace").read()

def one(pattern, label):
    match = re.search(pattern, text)
    if not match:
        raise SystemExit("missing %s" % label)
    return int(match.group(1))

before = one(r"gsh: free_before ([0-9]+)", "gsh free_before")
after = one(r"gsh: free_after ([0-9]+)", "gsh free_after")
if after != before:
    raise SystemExit(
        "free pages did not return after overlay cleanup: before=%d after=%d"
        % (before, after)
    )
print("PASS: overlay free-page restore before=%d after=%d" % (before, after))
PY

echo "PASS: TanuX P4b writable RAM overlay, copy, filecopy, sh, edit"
echo "----- serial -----"
cat "$SERIAL"
