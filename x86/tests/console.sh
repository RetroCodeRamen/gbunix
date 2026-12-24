#!/bin/sh
# Focused QEMU regression for the shared console calls the Game Boy
# chain added for G-Shell whole-file cat (contract C-039) and typed
# keys (C-042). Boots the floppy image, drives G-Shell, and requires:
#   - PC-only conprobe to print gb_console_size COLS 80, ROWS 25,
#     KEPT 400 and 0 for an unknown field;
#   - gb_key_char to return 97, 90, 8 (Backspace) and 13 (Enter) for
#     typed a, Z, Backspace, Enter, with no extra codes;
#   - G-Shell cat of a 16-line file over 608 bytes: when the compiled
#     x86/build/apps/gsh.c calls gb_console_size (Game Boy C-039
#     source), the whole file with no `Output limit`; with the older
#     shared source, the 608-byte cut and `Output limit`.
# Writes only under x86/build. Does not touch physical disks or the
# network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
PC_VERSION_LINE="PC $(cat "$ROOT/MILESTONE") experimental"; export PC_VERSION_LINE
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/console-serial.log"
QEMU_LOG="$BUILD/console-qemu.log"
MONITOR="$BUILD/console.mon"
MANUAL="$ROOT/rootfs/MANUAL.TXT"
GSH_SRC="$BUILD/apps/gsh.c"
QEMU=${QEMU:-qemu-system-i386}

if [ ! -f "$IMG" ]; then
    echo "missing image: $IMG" >&2
    exit 1
fi

if [ ! -f "$GSH_SRC" ]; then
    echo "missing compiled G-Shell copy: $GSH_SRC" >&2
    exit 1
fi

if ! command -v "$QEMU" >/dev/null 2>&1; then
    echo "missing emulator: $QEMU" >&2
    exit 1
fi

if grep -F -q "gb_console_size" "$GSH_SRC"; then
    WHOLE_CAT=1
    echo "console-test: G-Shell source calls gb_console_size; expecting whole-file cat"
else
    WHOLE_CAT=0
    echo "console-test: G-Shell source predates C-039 cat; expecting the 608-byte cut"
fi
export WHOLE_CAT

rm -f "$SERIAL" "$QEMU_LOG" "$MONITOR"

set +e
timeout -k 2 150 "$QEMU" \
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
python3 - "$MONITOR" "$SERIAL" "$MANUAL" <<'PY'
import os, socket, sys, time

monitor, serial, manual = sys.argv[1:4]
GSH_PROMPT = "/usr/bin> "
WHOLE_CAT = os.environ["WHOLE_CAT"] == "1"
PROBE = "cols 80\nrows 25\nkept 400\nbad 0\nkeys\n"
KEYS = "key 97\nkey 90\nkey 8\nkey 13\n"

with open(manual, "r", encoding="ascii") as fh:
    manual_lines = fh.read().split("\n")
big_lines = manual_lines[:16]
big_text = "\n".join(big_lines) + "\n"
if len(big_text) <= 608:
    raise SystemExit("head -16 of MANUAL.TXT is only %d bytes; need > 608" % len(big_text))
big_last = big_lines[-1]

def serial_text():
    try:
        with open(serial, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read().replace("\r", "")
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
    # gb_console_size and gb_key_char through the PC shim.
    run_line(sock, "conprobe")
    marker = "> conprobe\n"
    deadline = time.time() + 8.0
    while time.time() < deadline:
        blob = serial_text()
        found = blob.rfind(marker)
        if found >= 0 and "keys\n" in blob[found:]:
            break
        time.sleep(0.05)
    else:
        raise SystemExit("conprobe did not print its size lines: %r" % serial_text()[-400:])
    sendkey(sock, "a")
    sendkey(sock, "shift-z")
    sendkey(sock, "backspace")
    time.sleep(0.2)
    sendkey(sock, "ret")
    rest = wait_prompt_after("conprobe", 8.0)
    if rest != PROBE + KEYS:
        raise SystemExit("conprobe output %r != %r" % (rest, PROBE + KEYS))
    rest = require_ok("status", 4.0)
    if rest != "0\n":
        raise SystemExit("conprobe status %r != '0\\n'" % rest)

    # G-Shell cat of a file over 608 bytes (C-039).
    require_ok("head -16 /MANUAL.TXT > /home/big", 8.0,
               banned=("sh: command failed", "Cannot launch"))
    rest = require_ok("cat /home/big", 8.0, banned=("open failed", "read failed"))
    if WHOLE_CAT:
        if "Output limit" in rest:
            raise SystemExit("C-039 G-Shell cat still printed Output limit: %r" % rest[-200:])
        if not rest.startswith(big_text):
            raise SystemExit("C-039 G-Shell cat did not print the whole file: %r" % rest[-200:])
    else:
        if "Output limit" not in rest:
            raise SystemExit("pre-C-039 G-Shell cat did not print Output limit: %r" % rest[-200:])
        if not rest.startswith(big_text[:608]):
            raise SystemExit("pre-C-039 G-Shell cat did not print the first 608 bytes")
        if big_last in rest:
            raise SystemExit("pre-C-039 G-Shell cat printed past 608 bytes")
    run_line(sock, "exit")
    if not wait_for("G-Shell closed.", 6.0):
        raise SystemExit("G-Shell closed. missing after exit")
    if not wait_for("tanux> ", 6.0):
        raise SystemExit("kernel shell prompt missing")
    run_line(sock, "version")
    if not wait_for(os.environ["PC_VERSION_LINE"], 4.0):
        raise SystemExit("version did not report the PC milestone line")
finally:
    sock.close()
print("PASS: gb_console_size, gb_key_char, and G-Shell cat over 608 bytes")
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

need "G-Shell ready."
need "/usr/bin> "
need "cols 80"
need "rows 25"
need "kept 400"
need "key 13"
need "G-Shell closed."
need "$PC_VERSION_LINE"

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "exc: fatal" "$SERIAL"; then
    echo "kernel faulted during console test" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if [ "$inject_status" -ne 0 ]; then
    echo "console keyboard injection failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

echo "PASS: TanuX PC console size, typed keys and G-Shell cat"
echo "----- serial -----"
cat "$SERIAL"
