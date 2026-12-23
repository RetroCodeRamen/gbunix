#!/bin/sh
# Focused QEMU regression for TanuX PC power control, kernel-shell gsh,
# and help. Shutdown from G-Shell must run the shutdown hooks and make
# QEMU exit with a power-off status, without a second splash. Reboot
# from G-Shell, Ctrl+Alt+Del, and kernel-shell reboot must run the
# hooks and show the boot splash again. Kernel-shell shutdown must
# work. The safe-to-turn-off fallback appears when a test-only boot
# flag disables power-off methods. After G-Shell exit, kernel-shell
# gsh returns to the /usr/bin> prompt, echo must run, and a second
# exit reprints the return hint. Up/Down at the G-Shell prompt recall
# history, `clear` keeps that history, Down restores the unfinished
# draft, Ctrl+C leaves the session running, and Ctrl+D at the prompt
# closes G-Shell. Writes only under x86/build.
# QEMU is not ThinkPad validation. Does not touch physical disks.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
QEMU=${QEMU:-qemu-system-i386}
FLAG_LBA=756

if [ ! -f "$IMG" ]; then
    echo "missing image: $IMG" >&2
    exit 1
fi

if ! command -v "$QEMU" >/dev/null 2>&1; then
    echo "missing emulator: $QEMU" >&2
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "missing python3" >&2
    exit 1
fi

run_case() {
    name=$1
    img=$2
    reboot_flag=$3
    shutdown_flag=$4
    serial="$BUILD/power-${name}-serial.log"
    qemu_log="$BUILD/power-${name}-qemu.log"
    # Unix socket paths must stay under 108 bytes. Keep the monitor
    # basename shorter than writefs.mon, which already boots here.
    monitor="$BUILD/power.mon"

    rm -f "$serial" "$qemu_log" "$monitor"
    set +e
    timeout -k 2 120 "$QEMU" \
        -machine pc \
        -cpu pentium \
        -m 32 \
        -drive file="$img",format=raw,if=floppy \
        -boot a \
        -display none \
        -serial file:"$serial" \
        -monitor unix:"$monitor",server,nowait \
        $reboot_flag \
        $shutdown_flag \
        -device isa-debug-exit,iobase=0xf4,iosize=0x04 \
        >"$qemu_log" 2>&1 &
    qpid=$!
    set -e

    set +e
    python3 - "$monitor" "$serial" "$name" "$qpid" <<'PY'
import os, socket, sys, time

monitor, serial, name, qpid_s = sys.argv[1:5]
qpid = int(qpid_s)
GSH_PROMPT = "/usr/bin> "
HELP = "commands: help echo clear mem uptime version ls cat run gsh reboot shutdown"
SAFE = "It's now safe to turn off your computer."
HINT = "Type gsh to return to G-Shell, or shutdown / reboot."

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

def wait_count(needle, count, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if serial_text().count(needle) >= count:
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
        elif ch == "-":
            sendkey(sock, "minus")
        elif "a" <= ch <= "z":
            sendkey(sock, ch)
        else:
            raise SystemExit("unsupported inject char %r" % ch)

def run_line(sock, text):
    type_text(sock, text)
    sendkey(sock, "ret")

def qemu_alive():
    try:
        os.kill(qpid, 0)
        return True
    except OSError:
        return False

def wait_qemu_exit(timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not qemu_alive():
            return True
        time.sleep(0.05)
    return False

def boot_to_gsh():
    if not wait_for("TanuX splash: waiting for key", 8.0):
        raise SystemExit("%s: splash did not wait" % name)
    sock = connect_monitor(4.0)
    try:
        sendkey(sock, "spc")
    finally:
        sock.close()
    if not wait_for("TanuX splash: continue", 4.0):
        raise SystemExit("%s: splash did not continue" % name)
    if not wait_for("G-Shell ready.", 18.0):
        raise SystemExit("%s: G-Shell ready missing" % name)
    if not wait_for(GSH_PROMPT, 6.0):
        raise SystemExit("%s: G-Shell prompt missing" % name)

def leave_gsh():
    sock = connect_monitor(4.0)
    try:
        run_line(sock, "exit")
    finally:
        sock.close()
    if not wait_for("G-Shell closed.", 6.0):
        raise SystemExit("%s: G-Shell did not close" % name)
    if not wait_for("shell: ready", 6.0):
        raise SystemExit("%s: kernel shell missing after exit" % name)
    if not wait_for(HINT, 4.0):
        raise SystemExit("%s: kernel-shell return hint missing" % name)
    if not wait_for("tanux> ", 4.0):
        raise SystemExit("%s: tanux prompt missing" % name)

boot_to_gsh()

if name == "gsh-shutdown":
    sock = connect_monitor(4.0)
    try:
        run_line(sock, "shutdown")
    finally:
        sock.close()
    if not wait_for("power: shutdown hooks done", 8.0):
        raise SystemExit("shutdown hooks line missing")
    if not wait_qemu_exit(8.0):
        raise SystemExit("QEMU did not exit after G-Shell shutdown")
    blob = serial_text()
    hooks_at = blob.find("power: shutdown hooks done")
    if hooks_at < 0 or "TanuX splash: waiting for key" in blob[hooks_at:]:
        raise SystemExit("shutdown rebooted instead of powering off")
    if SAFE in blob[hooks_at:]:
        raise SystemExit("shutdown used the safe-to-turn-off fallback")
    print("PASS: G-Shell shutdown runs hooks and QEMU exits")

elif name == "gsh-reboot":
    sock = connect_monitor(4.0)
    try:
        run_line(sock, "reboot")
    finally:
        sock.close()
    if not wait_for("power: shutdown hooks done", 8.0):
        raise SystemExit("reboot hooks line missing")
    if not wait_count("TanuX splash: waiting for key", 2, 12.0):
        raise SystemExit("reboot did not show the boot splash again")
    print("PASS: G-Shell reboot shows the boot splash again")

elif name == "cad":
    sock = connect_monitor(4.0)
    try:
        sendkey(sock, "ctrl-alt-delete")
    finally:
        sock.close()
    if not wait_for("power: shutdown hooks done", 8.0):
        raise SystemExit("Ctrl+Alt+Del hooks line missing")
    if not wait_count("TanuX splash: waiting for key", 2, 12.0):
        raise SystemExit("Ctrl+Alt+Del did not reboot to the splash")
    print("PASS: Ctrl+Alt+Del reboots")

elif name == "ksh-reboot":
    leave_gsh()
    sock = connect_monitor(4.0)
    try:
        run_line(sock, "reboot")
    finally:
        sock.close()
    if not wait_for("power: shutdown hooks done", 8.0):
        raise SystemExit("kernel-shell reboot hooks line missing")
    if not wait_count("TanuX splash: waiting for key", 2, 12.0):
        raise SystemExit("kernel-shell reboot did not show the splash")
    print("PASS: kernel-shell reboot works")

elif name == "ksh-shutdown":
    leave_gsh()
    sock = connect_monitor(4.0)
    try:
        run_line(sock, "shutdown")
    finally:
        sock.close()
    if not wait_for("power: shutdown hooks done", 8.0):
        raise SystemExit("kernel-shell shutdown hooks line missing")
    if not wait_qemu_exit(8.0):
        raise SystemExit("QEMU did not exit after kernel-shell shutdown")
    blob = serial_text()
    hooks_at = blob.find("power: shutdown hooks done")
    if hooks_at < 0 or "TanuX splash: waiting for key" in blob[hooks_at:]:
        raise SystemExit("kernel-shell shutdown rebooted instead of powering off")
    if SAFE in blob[hooks_at:]:
        raise SystemExit("kernel-shell shutdown used the safe-to-turn-off fallback")
    print("PASS: kernel-shell shutdown works")

elif name == "fallback":
    sock = connect_monitor(4.0)
    try:
        run_line(sock, "shutdown")
    finally:
        sock.close()
    if not wait_for("power: shutdown hooks done", 8.0):
        raise SystemExit("fallback shutdown hooks line missing")
    if not wait_for(SAFE, 8.0):
        raise SystemExit("safe-to-turn-off fallback missing")
    if not qemu_alive():
        raise SystemExit("fallback halted but QEMU already exited")
    print("PASS: safe-to-turn-off fallback appears")

elif name == "gsh-relaunch":
    leave_gsh()
    sock = connect_monitor(4.0)
    try:
        run_line(sock, "help")
        if not wait_for(HELP, 4.0):
            raise SystemExit("kernel-shell help missed the full command list")
        run_line(sock, "gsh")
    finally:
        sock.close()
    if not wait_count("G-Shell ready.", 2, 8.0):
        raise SystemExit("gsh command did not relaunch G-Shell")
    blob = serial_text()
    first = blob.find("G-Shell ready.")
    second = blob.find("G-Shell ready.", first + 1) if first >= 0 else -1
    if second < 0 or GSH_PROMPT not in blob[second:]:
        deadline = time.time() + 6.0
        while time.time() < deadline:
            blob = serial_text()
            first = blob.find("G-Shell ready.")
            second = blob.find("G-Shell ready.", first + 1) if first >= 0 else -1
            if second >= 0 and GSH_PROMPT in blob[second:]:
                break
            time.sleep(0.05)
        else:
            raise SystemExit("/usr/bin> prompt missing after gsh relaunch")
    sock = connect_monitor(4.0)
    try:
        run_line(sock, "echo relaunched")
    finally:
        sock.close()
    if not wait_for("> echo relaunched", 6.0):
        raise SystemExit("G-Shell did not submit echo after relaunch")
    deadline = time.time() + 6.0
    echoed = False
    while time.time() < deadline:
        blob = serial_text()
        marker = blob.rfind("> echo relaunched\n")
        if marker >= 0 and "\nrelaunched\n" in blob[marker:]:
            echoed = True
            break
        time.sleep(0.05)
    if not echoed:
        raise SystemExit("echo relaunched did not run after gsh relaunch")
    if not wait_for(GSH_PROMPT, 4.0):
        raise SystemExit("/usr/bin> missing after relaunched echo")
    sock = connect_monitor(4.0)
    try:
        run_line(sock, "exit")
    finally:
        sock.close()
    if not wait_count("G-Shell closed.", 2, 6.0):
        raise SystemExit("relaunched G-Shell did not close")
    if not wait_count(HINT, 2, 4.0):
        raise SystemExit("kernel-shell return hint missing after relaunched G-Shell exit")
    print("PASS: exit, gsh, /usr/bin> returns; help lists commands")

elif name == "gsh-history":
    def wait_reprint(cmd, count, timeout):
        # Leading newline matches the G-Shell reprint, not the readline
        # echo after /usr/bin>. One typed command already contains
        # "> cmd" twice without that prefix.
        needle = "\n> %s\n" % cmd
        if not wait_count(needle, count, timeout):
            raise SystemExit("%s: missing reprint %r x%d" % (name, cmd, count))

    def wait_output_line(cmd, line, count, timeout):
        deadline = time.time() + timeout
        needle = "\n> %s\n" % cmd
        while time.time() < deadline:
            blob = serial_text()
            found = 0
            start = 0
            while True:
                at = blob.find(needle, start)
                if at < 0:
                    break
                rest = blob[at + len(needle):]
                nxt = rest.find("\n/usr/bin> ")
                # Keep the newline that ends the last output line; the
                # following prompt starts after it.
                chunk = rest if nxt < 0 else rest[:nxt + 1]
                if ("\n%s\n" % line) in ("\n" + chunk):
                    found += 1
                start = at + len(needle)
            if found >= count:
                return
            time.sleep(0.05)
        raise SystemExit("%s: %r did not run %d time(s)" % (name, cmd, count))

    sock = connect_monitor(4.0)
    try:
        run_line(sock, "echo histone")
        wait_reprint("echo histone", 1, 6.0)
        wait_output_line("echo histone", "histone", 1, 6.0)
        sendkey(sock, "up")
        time.sleep(0.2)
        sendkey(sock, "down")
        time.sleep(0.2)
        run_line(sock, "echo downok")
        wait_reprint("echo downok", 1, 6.0)
        wait_output_line("echo downok", "downok", 1, 6.0)
        sendkey(sock, "up")
        time.sleep(0.2)
        sendkey(sock, "ret")
        wait_reprint("echo downok", 2, 6.0)
        wait_output_line("echo downok", "downok", 2, 6.0)
        run_line(sock, "clear")
        wait_reprint("clear", 1, 6.0)
        sendkey(sock, "up")
        time.sleep(0.2)
        sendkey(sock, "ret")
        wait_reprint("clear", 2, 6.0)
        sendkey(sock, "ctrl-c")
        time.sleep(0.2)
        run_line(sock, "echo stillok")
        wait_reprint("echo stillok", 1, 6.0)
        wait_output_line("echo stillok", "stillok", 1, 6.0)
        sendkey(sock, "ctrl-d")
    finally:
        sock.close()
    if not wait_for("G-Shell closed.", 6.0):
        raise SystemExit("Ctrl+D at the G-Shell prompt did not close G-Shell")
    if not wait_for("shell: ready", 6.0):
        raise SystemExit("kernel shell missing after Ctrl+D")
    if not wait_for(HINT, 4.0):
        raise SystemExit("kernel-shell return hint missing after Ctrl+D")
    blob = serial_text()
    if blob.count("\n> echo histone\n") < 1:
        raise SystemExit("history lost the first echo command")
    if "G-Shell closed." not in blob[blob.find("echo stillok"):]:
        raise SystemExit("Ctrl+C closed G-Shell")
    print("PASS: Up/Down history, clear keeps history, Ctrl+D exits")

else:
    raise SystemExit("unknown power case %r" % name)
PY
    inject_status=$?
    set -e

    qemu_status=0
    qemu_was_alive=0
    if [ -n "${qpid:-}" ]; then
        if kill -0 "$qpid" 2>/dev/null; then
            qemu_was_alive=1
            kill "$qpid" 2>/dev/null || true
            wait "$qpid" 2>/dev/null || true
        else
            set +e
            wait "$qpid"
            qemu_status=$?
            set -e
        fi
    fi
    qpid=""
    rm -f "$monitor"

    if [ "$inject_status" -ne 0 ]; then
        echo "power case $name failed" >&2
        cat "$serial" >&2 || true
        cat "$qemu_log" >&2 || true
        exit 1
    fi
    if [ "$name" = "gsh-shutdown" ] || [ "$name" = "ksh-shutdown" ]; then
        if [ "$qemu_was_alive" -ne 0 ]; then
            echo "power case $name: QEMU was still running after shutdown" >&2
            cat "$serial" >&2 || true
            cat "$qemu_log" >&2 || true
            exit 1
        fi
        if [ "$qemu_status" -ne 0 ] && [ "$qemu_status" -ne 1 ]; then
            echo "power case $name: QEMU exit $qemu_status is not a power-off" >&2
            cat "$serial" >&2 || true
            cat "$qemu_log" >&2 || true
            exit 1
        fi
        if ! grep -q "power: shutdown hooks done" "$serial"; then
            echo "power case $name: shutdown hooks line missing from serial" >&2
            cat "$serial" >&2 || true
            exit 1
        fi
        if awk 'seen { if ($0 ~ /TanuX splash: waiting for key/) found=1 } /power: shutdown hooks done/ { seen=1 } END { exit found ? 0 : 1 }' "$serial"; then
            echo "power case $name: guest rebooted after shutdown hooks" >&2
            cat "$serial" >&2 || true
            exit 1
        fi
    fi
}

# Test-only LBA 756 byte 1 = 0x5A enables QEMU PM1a / isa-debug-exit.
# Shutdown cases use -no-reboot so a reset does not look like power-off.
QEMUIMG="$BUILD/gbunix-qemu-power.img"
python3 - "$IMG" "$QEMUIMG" "$FLAG_LBA" <<'PY'
import pathlib, sys
src, dst, lba = sys.argv[1], sys.argv[2], int(sys.argv[3])
data = bytearray(pathlib.Path(src).read_bytes())
data[lba * 512 + 1] = 0x5A
pathlib.Path(dst).write_bytes(data)
PY
run_case gsh-shutdown "$QEMUIMG" "-no-reboot" ""
run_case ksh-shutdown "$QEMUIMG" "-no-reboot" ""

# Reboot cases omit -no-reboot so the guest can start again.
run_case gsh-reboot "$IMG" "" "-no-shutdown"
run_case cad "$IMG" "" "-no-shutdown"
run_case ksh-reboot "$IMG" "" "-no-shutdown"
run_case gsh-relaunch "$IMG" "-no-reboot" "-no-shutdown"
run_case gsh-history "$IMG" "-no-reboot" "-no-shutdown"

# Test-only boot flag at LBA 756 disables power-off methods.
NOPOWER="$BUILD/gbunix-nopower.img"
python3 - "$IMG" "$NOPOWER" "$FLAG_LBA" <<'PY'
import pathlib, sys
src, dst, lba = sys.argv[1], sys.argv[2], int(sys.argv[3])
data = bytearray(pathlib.Path(src).read_bytes())
data[lba * 512] = 0xA5
pathlib.Path(dst).write_bytes(data)
PY
run_case fallback "$NOPOWER" "-no-reboot" "-no-shutdown"

echo "PASS: power, reboot, Ctrl+Alt+Del, gsh relaunch, help, history, fallback"
