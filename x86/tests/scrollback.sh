#!/bin/sh
# Focused QEMU regression for TanuX PC console scrollback and G-Shell
# history. Boots G-Shell, fills the 25-line VGA screen, walks Shift+PageUp
# until the boot greeting is visible, dumps VGA text after a 12-row
# Shift+PageUp, requires the earlier /usr/bin/ls -l /usr/bin name ovfill plus
# the SCROLL marker, then Shift+PageDown and a typed key return to the
# live bottom. Backspace must erase a typed character. Up and Alt+Up
# recall a command. Esc+Up, Backspace+Up and Shift+Up each look back
# one line and must show the ls name that sat just above the live
# screen, with SCROLL on the last row. gbtop still
# draws GBTOP and the process list. Writes only under x86/build. Does
# not touch physical disks or the network. QEMU is not ThinkPad
# validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/scrollback-serial.log"
QEMU_LOG="$BUILD/scrollback-qemu.log"
MONITOR="$BUILD/scrollback.mon"
VGA_LIVE="$BUILD/scrollback-live-vga.bin"
VGA_BACK="$BUILD/scrollback-back-vga.bin"
VGA_HOME="$BUILD/scrollback-home-vga.bin"
VGA_TOP="$BUILD/scrollback-gbtop-vga.bin"
QEMU=${QEMU:-qemu-system-i386}

if [ ! -f "$IMG" ]; then
    echo "missing image: $IMG" >&2
    exit 1
fi

if ! command -v "$QEMU" >/dev/null 2>&1; then
    echo "missing emulator: $QEMU" >&2
    exit 1
fi

rm -f "$SERIAL" "$QEMU_LOG" "$MONITOR" "$VGA_LIVE" "$VGA_BACK" "$VGA_HOME" "$VGA_TOP"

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
python3 - "$MONITOR" "$SERIAL" "$VGA_LIVE" "$VGA_BACK" "$VGA_HOME" "$VGA_TOP" <<'PY'
import os, socket, sys, time

monitor, serial, vga_live, vga_back, vga_home, vga_top = sys.argv[1:7]
GSH_PROMPT = "/home> "
SBHIST_REPRINT = "\n> echo sbhist\n"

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

def dump_vga(sock, path):
    if os.path.exists(path):
        os.unlink(path)
    sock.sendall(('pmemsave 0xb8000 4000 "%s"\n' % path).encode("ascii"))
    deadline = time.time() + 3.0
    while time.time() < deadline:
        if os.path.exists(path) and os.path.getsize(path) == 4000:
            break
        time.sleep(0.05)
    else:
        raise SystemExit("no VGA text dump at %s" % path)
    with open(path, "rb") as fh:
        raw = fh.read()
    chars = raw[::2]
    rows = []
    for r in range(25):
        rows.append("".join(chr(chars[r * 80 + c]) for c in range(80)).rstrip())
    return rows

def wait_prompt_after(marker, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        blob = serial_text()
        found = blob.rfind(marker)
        if found >= 0 and GSH_PROMPT in blob[found + len(marker):]:
            return True
        time.sleep(0.05)
    return False

def require_half_screen_back(rows, live, label):
    # Packed /usr/bin/ls -l /usr/bin prints 68 one-per-line names (pgwrap.txt,
    # the pager test fixture, sits after pg). G-Shell also reprints
    # `> /usr/bin/ls -l /usr/bin` under the typed command. After that listing the
    # live screen starts at sdargs (name 45). Shift+PageUp moves 12
    # rows, so the look-back starts at name 33 (ovfill) and still shows
    # later names such as pwd. The boot greeting is still required by
    # the walk-back above, not by this dump.
    text = "\n".join(rows)
    if "SCROLL" not in text:
        raise SystemExit("%s dump missed SCROLL marker: %r" % (label, rows[-1:]))
    if rows == live:
        raise SystemExit("%s did not change the VGA text dump" % label)
    if rows[0] != "ovfill":
        raise SystemExit("%s did not reveal the earlier ls name ovfill: %r" % (label, rows[0]))
    if "pwd" not in rows:
        raise SystemExit("%s dump missed earlier ls names: %r" % (label, rows[:6]))
    if rows[0] == live[0]:
        raise SystemExit("%s stayed on the live first row: %r" % (label, rows[0]))

def without_scroll(row):
    if row.endswith("SCROLL"):
        return row[:-6].rstrip()
    return row

def require_one_line_back(rows, live, label):
    # /usr/bin/ls -l /usr/bin prints 68 one-per-line names. After that listing the
    # live screen holds names 45-68 plus the prompt, so a one-line look-back
    # reveals name 44 (screen) and never a startup line. SCROLL overlays the
    # last look-back row; dump_vga rstrip()s, so strip that marker before
    # comparing the shifted live row.
    text = "\n".join(rows)
    if "SCROLL" not in text:
        raise SystemExit("%s dump missed SCROLL marker: %r" % (label, rows[-1:]))
    if rows == live:
        raise SystemExit("%s did not change the VGA text dump" % label)
    if rows[0] != "screen":
        raise SystemExit("%s did not reveal the earlier ls name screen: %r" % (label, rows[0]))
    if rows[1:24] != live[:23]:
        raise SystemExit("%s did not shift the live rows by one: %r" % (label, rows[:3]))
    if without_scroll(rows[24]) != live[23]:
        raise SystemExit("%s last row is not the previous live row: %r" % (label, rows[24]))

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
    run_line(sock, "/usr/bin/ls -l /usr/bin")
    if not wait_prompt_after("> /usr/bin/ls -l /usr/bin\n", 8.0):
        raise SystemExit("G-Shell prompt missing after /usr/bin/ls -l /usr/bin")
    time.sleep(0.2)

    live_rows = dump_vga(sock, vga_live)
    live_text = "\n".join(live_rows)
    if "SCROLL" in live_text:
        raise SystemExit("SCROLL marker visible on the live bottom")
    if "G-Shell ready." in live_text:
        raise SystemExit("screen was not filled; G-Shell ready. still on live VGA")
    if not live_rows[24].startswith("/home>"):
        raise SystemExit("live prompt is not on the last VGA row: %r" % live_rows[24])
    if live_rows[0] != "sdargs":
        raise SystemExit("live screen after 68 ls names did not start at sdargs: %r" % live_rows[0])

    # A 32-line buffer would already have dropped the boot greeting.
    # Walk back until that greeting reappears, which needs well over
    # one VGA screen of saved lines.
    walked = False
    walk_rows = live_rows
    for _ in range(40):
        sendkey(sock, "shift-pgup")
        time.sleep(0.15)
        walk_rows = dump_vga(sock, vga_back)
        walk_text = "\n".join(walk_rows)
        if "TanuX PC 32-bit i386" in walk_text:
            if "SCROLL" not in walk_text:
                raise SystemExit("walk-back dump missed SCROLL marker")
            walked = True
            break
        if walk_rows == live_rows:
            raise SystemExit("Shift+PageUp walk did not leave the live dump")
    if not walked:
        raise SystemExit("could not walk back to the boot greeting: %r" % walk_rows[:4])
    sendkey(sock, "x")
    time.sleep(0.2)
    sendkey(sock, "backspace")
    time.sleep(0.2)
    after_walk = dump_vga(sock, vga_home)
    if after_walk != live_rows:
        raise SystemExit("key after walk-back did not restore the live dump: %r" % after_walk[24])

    sendkey(sock, "shift-pgup")
    time.sleep(0.25)
    back_rows = dump_vga(sock, vga_back)
    require_half_screen_back(back_rows, live_rows, "Shift+PageUp")

    sendkey(sock, "shift-pgdn")
    time.sleep(0.25)
    pgdn_rows = dump_vga(sock, vga_home)
    if "SCROLL" in "\n".join(pgdn_rows):
        raise SystemExit("Shift+PageDown left the SCROLL marker on screen")
    if pgdn_rows != live_rows:
        raise SystemExit("Shift+PageDown did not restore the live VGA dump")

    sendkey(sock, "shift-up")
    time.sleep(0.2)
    up_rows = dump_vga(sock, vga_back)
    require_one_line_back(up_rows, live_rows, "Shift+Up")
    sendkey(sock, "shift-down")
    time.sleep(0.2)
    down_rows = dump_vga(sock, vga_home)
    if "SCROLL" in "\n".join(down_rows):
        raise SystemExit("Shift+Down left the SCROLL marker on screen")
    if down_rows != live_rows:
        raise SystemExit("Shift+Down did not restore the live VGA dump")

    sendkey(sock, "shift-pgup")
    time.sleep(0.25)
    back_rows = dump_vga(sock, vga_back)
    require_half_screen_back(back_rows, live_rows, "second Shift+PageUp")

    sendkey(sock, "a")
    time.sleep(0.2)
    home_rows = dump_vga(sock, vga_home)
    home_text = "\n".join(home_rows)
    if "SCROLL" in home_text:
        raise SystemExit("typed key did not return to the live bottom")
    if home_rows[:24] != live_rows[:24]:
        raise SystemExit("live VGA rows were not restored after a key: %r" % home_rows[:3])
    if not home_rows[24].startswith("/home>") or not home_rows[24].endswith("a"):
        raise SystemExit("typed a is missing from the restored prompt: %r" % home_rows[24])

    sendkey(sock, "backspace")
    time.sleep(0.2)
    bs_rows = dump_vga(sock, vga_home)
    if bs_rows != live_rows:
        raise SystemExit("Backspace did not erase the typed a: %r" % bs_rows[24])

    sendkey(sock, "esc-up")
    time.sleep(0.25)
    esc_rows = dump_vga(sock, vga_back)
    require_one_line_back(esc_rows, live_rows, "Esc+Up")
    sendkey(sock, "x")
    time.sleep(0.2)
    sendkey(sock, "backspace")
    time.sleep(0.2)
    after_esc = dump_vga(sock, vga_home)
    if "SCROLL" in "\n".join(after_esc):
        raise SystemExit("key after Esc+Up did not return to the live bottom")
    if after_esc != live_rows:
        raise SystemExit("Esc+Up look-back left the prompt dirty: %r" % after_esc[24])

    sendkey(sock, "backspace-up")
    time.sleep(0.25)
    bsup_rows = dump_vga(sock, vga_back)
    require_one_line_back(bsup_rows, live_rows, "Backspace+Up")
    sendkey(sock, "x")
    time.sleep(0.2)
    sendkey(sock, "backspace")
    time.sleep(0.2)
    after_bsup = dump_vga(sock, vga_home)
    if after_bsup != live_rows:
        raise SystemExit("Backspace+Up erased a character or left look-back: %r" % after_bsup[24])

    run_line(sock, "echo sbhist")
    if not wait_for(SBHIST_REPRINT, 6.0):
        raise SystemExit("echo sbhist was not reprinted")
    if not wait_prompt_after(SBHIST_REPRINT, 6.0):
        raise SystemExit("G-Shell prompt missing after echo sbhist")
    reprints = serial_text().count(SBHIST_REPRINT)
    outputs = serial_text().count("\nsbhist\n")
    if reprints < 1 or outputs < 1:
        raise SystemExit("echo sbhist produced no G-Shell reprint or output")
    # C-011b: on the screen the command shows once, after its prompt. The
    # serial log cannot erase, so it has the typed line and the reprint.
    time.sleep(0.2)
    once = ["/home> echo sbhist", "sbhist", "/home>"]
    rows = dump_vga(sock, vga_home)
    if rows[22:] != once or sum("echo sbhist" in r for r in rows) != 1:
        raise SystemExit("command does not show exactly once: %r" % rows[18:])

    sendkey(sock, "up")
    time.sleep(0.2)
    sendkey(sock, "ret")
    deadline = time.time() + 6.0
    while time.time() < deadline:
        if serial_text().count(SBHIST_REPRINT) >= reprints + 1:
            break
        time.sleep(0.05)
    else:
        raise SystemExit("Up did not recall echo sbhist")
    if not wait_prompt_after(SBHIST_REPRINT, 6.0):
        raise SystemExit("G-Shell prompt missing after Up recall")
    if serial_text().count("\nsbhist\n") < outputs + 1:
        raise SystemExit("recalled echo sbhist produced no second output line")
    time.sleep(0.2)
    rows = dump_vga(sock, vga_home)
    if rows[20:] != once[:2] + once:
        raise SystemExit("recalled command does not show exactly once: %r" % rows[18:])
    # An empty line still moves to a new prompt line.
    sendkey(sock, "ret")
    time.sleep(0.3)
    rows = dump_vga(sock, vga_home)
    if rows[19:] != once[:2] + once + ["/home>"]:
        raise SystemExit("empty line went wrong: %r" % rows[18:])

    reprints = serial_text().count(SBHIST_REPRINT)
    outputs = serial_text().count("\nsbhist\n")
    sendkey(sock, "alt-up")
    time.sleep(0.2)
    sendkey(sock, "ret")
    deadline = time.time() + 6.0
    while time.time() < deadline:
        if serial_text().count(SBHIST_REPRINT) >= reprints + 1:
            break
        time.sleep(0.05)
    else:
        raise SystemExit("Alt+Up did not recall echo sbhist")
    if serial_text().count("\nsbhist\n") < outputs + 1:
        raise SystemExit("Alt+Up recall produced no extra sbhist output")
    if not wait_prompt_after(SBHIST_REPRINT, 6.0):
        raise SystemExit("G-Shell prompt missing after Alt+Up recall")

    run_line(sock, "gbtop")
    if not wait_for("\n> gbtop\n", 6.0):
        raise SystemExit("gbtop was not reprinted")
    time.sleep(0.8)
    dump_vga(sock, vga_top)
    with open(vga_top, "rb") as fh:
        raw = fh.read()
    cells = raw[::2]
    gb_rows = []
    for r in range(18):
        gb_rows.append("".join(chr(cells[r * 80 + c * 2]) for c in range(20)).rstrip())
    gb_text = "\n".join(gb_rows)
    if "GBTOP" not in gb_text:
        raise SystemExit("gbtop VGA dump missed GBTOP: %r" % gb_rows[:3])
    if "gsh" not in gb_text or "gbtop" not in gb_text:
        raise SystemExit("gbtop process list missed gsh or gbtop: %r" % gb_rows)
    if "SCROLL" in "\n".join(dump_vga(sock, vga_top)):
        raise SystemExit("SCROLL marker appeared while gbtop owned the screen")
    sendkey(sock, "esc")
    if not wait_for("Monitor closed.", 6.0):
        raise SystemExit("gbtop did not quit with Esc/B")
    if not wait_for(GSH_PROMPT, 6.0):
        raise SystemExit("G-Shell prompt missing after gbtop")

    run_line(sock, "exit")
    if not wait_for("G-Shell closed.", 6.0):
        raise SystemExit("G-Shell did not close")
    print("PASS: VGA scrollback, live return, history recall, gbtop draw")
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
need "sbhist"
need "Monitor closed."
need "G-Shell closed."
need "gsh: fallback to kernel shell"

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "exc: fatal" "$SERIAL"; then
    echo "kernel faulted during scrollback test" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if [ "$inject_status" -ne 0 ]; then
    echo "scrollback keyboard injection failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

echo "PASS: TanuX PC scrollback, history, and gbtop VGA"
echo "----- serial -----"
cat "$SERIAL"
