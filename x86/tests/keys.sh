#!/bin/sh
# Focused QEMU check for the owner 2026-12-23 PC key mapping (C-012).
# Typed characters, Space, Enter (newline) and Backspace edit text in the
# shared editor (C-042b), Esc deletes there as B and does not
# submit a typed G-Shell line, a lone Ctrl tap is Start, a lone Alt tap
# is Select, Ctrl or Alt held with a key without a chord types nothing,
# Space types a space, Ctrl+C leaves the session running
# because SIGINT is not delivered yet, and Ctrl+D still ends input.
# Writes only under x86/build. Does not touch physical disks or the
# network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/keys-serial.log"
QEMU_LOG="$BUILD/keys-qemu.log"
MONITOR="$BUILD/keys.mon"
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
timeout -k 2 120 "$QEMU" \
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
python3 - "$MONITOR" "$SERIAL" "$ROOT/rootfs/motd.txt" <<'PY'
import socket, sys, time

monitor, serial, motd_path = sys.argv[1:4]
GSH_PROMPT = "/home> "
motd = open(motd_path, "r", encoding="utf-8", newline="").read()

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
        elif "a" <= ch <= "z":
            sendkey(sock, ch)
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

sock = connect_monitor(4.0)
try:
    require_ok("echo a b", 6.0, needles=("a b",))

    # C-042c: Ctrl or Alt held with a key that has no chord types nothing,
    # and with Enter it does not submit the line.
    type_text(sock, "echo x")
    for key in ("ctrl-s", "alt-q", "ctrl-5", "alt-spc", "ctrl-tab",
                "ctrl-ret", "alt-ret"):
        sendkey(sock, key)
    run_line(sock, "y")
    rest = wait_prompt_after("echo xy", 6.0)
    if rest != "xy\n":
        raise SystemExit("a Ctrl or Alt chord typed something: %r" % rest)

    before_partial = len(serial_text())
    type_text(sock, "echo keepln")
    if not wait_for("echo keepln", 4.0):
        raise SystemExit("partial G-Shell line was not echoed")
    typed = serial_text()
    if "> echo keepln\n" in typed[before_partial:]:
        raise SystemExit("partial G-Shell line submitted before Esc")
    sendkey(sock, "esc")
    time.sleep(1.0)
    after_esc = serial_text()
    if "G-Shell closed." in after_esc[before_partial:]:
        raise SystemExit("Esc closed G-Shell")
    if "> echo keepln\n" in after_esc[before_partial:]:
        raise SystemExit("Esc submitted the unfinished G-Shell line")
    if "\nkeepln\n" in after_esc[before_partial:]:
        raise SystemExit("Esc ran the unfinished G-Shell line")
    if "echo keepln" not in after_esc[before_partial:]:
        raise SystemExit("Esc removed the unfinished G-Shell line")
    sendkey(sock, "ret")
    rest = wait_prompt_after("echo keepln", 6.0)
    if rest is None or "keepln" not in rest:
        raise SystemExit("Esc changed the unfinished G-Shell line: %r" % rest)

    sendkey(sock, "ctrl-c")
    time.sleep(0.2)
    require_ok("echo stillok", 6.0, needles=("stillok",))

    require_ok("copy /motd.txt /home/k", 8.0, needles=("Copied.",))
    run_line(sock, "edit /home/k")
    if not wait_for("> edit /home/k\n", 6.0):
        raise SystemExit("edit was not reprinted")
    time.sleep(0.5)
    sendkey(sock, "a")
    time.sleep(0.2)
    sendkey(sock, "a")
    time.sleep(0.2)
    sendkey(sock, "esc")
    time.sleep(0.2)
    sendkey(sock, "ctrl")
    if not wait_for("Saved.", 6.0):
        raise SystemExit("Ctrl tap did not save the editor")
    wait_prompt_after("edit /home/k", 6.0)
    rest = require_ok("cat /home/k", 6.0)
    want_one = "a" + motd
    if rest is None or rest.startswith("aa") or not rest.startswith(want_one):
        raise SystemExit("Esc did not delete the second typed a: %r" % rest)

    run_line(sock, "edit /home/k")
    if not wait_for("> edit /home/k\n", 6.0):
        raise SystemExit("second edit was not reprinted")
    time.sleep(0.5)
    sendkey(sock, "a")
    time.sleep(0.2)
    sendkey(sock, "alt")
    time.sleep(0.2)
    sendkey(sock, "ctrl")
    if "Saved." not in (wait_prompt_after("edit /home/k", 6.0) or ""):
        raise SystemExit("editor did not save after a typed a and Alt")
    rest = require_ok("cat /home/k", 6.0)
    want = "a\na" + motd
    if rest is None or not rest.startswith(want):
        raise SystemExit("Alt tap did not insert a newline: %r" % rest)

    # C-042b: Enter types a newline and does not also press A, Space
    # types a space, and Backspace deletes one character.
    run_line(sock, "edit /home/k")
    time.sleep(0.5)
    for key in ("ret", "b", "spc", "c", "backspace"):
        sendkey(sock, key)
        time.sleep(0.2)
    sendkey(sock, "ctrl")
    if "Saved." not in (wait_prompt_after("edit /home/k", 6.0) or ""):
        raise SystemExit("editor did not save after Enter, b, Space, c, Backspace")
    rest = require_ok("cat /home/k", 6.0)
    want = "\nb " + want
    if rest is None or not rest.startswith(want):
        raise SystemExit("typed Enter, Space or Backspace went wrong: %r" % rest)

    run_line(sock, "edit /home/k")
    if not wait_for("> edit /home/k\n", 6.0):
        raise SystemExit("cancel edit was not reprinted")
    time.sleep(0.5)
    sendkey(sock, "z")
    time.sleep(0.2)
    sendkey(sock, "ctrl-d")
    if not wait_for("Cancelled.", 6.0):
        raise SystemExit("Ctrl+D in the editor did not print Cancelled.")
    wait_prompt_after("edit /home/k", 6.0)
    rest = require_ok("cat /home/k", 6.0)
    if rest is None or not rest.startswith(want):
        raise SystemExit("Ctrl+D cancel changed the editor file: %r" % rest)

    run_line(sock, "gbtop")
    if not wait_for("\n> gbtop\n", 6.0):
        raise SystemExit("gbtop was not reprinted")
    time.sleep(0.8)
    sendkey(sock, "ctrl")
    time.sleep(0.3)
    sendkey(sock, "alt")
    time.sleep(0.3)
    sendkey(sock, "esc")
    if not wait_for("Monitor closed.", 6.0):
        raise SystemExit("Esc did not quit gbtop as B")
    if not wait_for(GSH_PROMPT, 6.0):
        raise SystemExit("G-Shell prompt missing after gbtop")

    sendkey(sock, "ctrl-d")
finally:
    sock.close()
if not wait_for("G-Shell closed.", 6.0):
    raise SystemExit("Ctrl+D at the G-Shell prompt did not close G-Shell")
    print("PASS: Enter/A, Esc/B, lone Ctrl/Start, lone Alt/Select, Space, Ctrl+C session, Ctrl+D")
PY
inject_status=$?
set -e

if [ "$inject_status" -ne 0 ]; then
    echo "keys.py failed" >&2
    echo "---- serial ----" >&2
    cat "$SERIAL" >&2 || true
    echo "---- qemu ----" >&2
    cat "$QEMU_LOG" >&2 || true
    exit "$inject_status"
fi
