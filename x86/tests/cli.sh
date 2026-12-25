#!/bin/sh
# Focused QEMU check for packed Game Boy command-line utilities.
# Checks ls columns, ls -l and ls into a file (C-053). Then it
# saves a script with the unchanged editor, runs it with sh, and
# requires that the script creates a file with echo and >, then
# sh /home/go prints exactly:
#   alpha one
#   alpha one
#   beta two
#   2 4 19
# so head -1 and tail -1 cannot ignore -N. Then it runs the
# packed uniq, cmp, sum, strings, basename, dirname, true and
# false programs against files and exact Game Boy strings.
# Then it runs the SDCC twins sdwc, sduniq and sdcmp plus
# sdargs alpha beta. Unchanged G-Shell resolves the factory name
# through shell_path, so argv[0] is /usr/bin/sdargs, matching
# Game Boy G-Shell. strings /motd.txt must reprint the four
# packed motd lines. Then it runs factory sdcp, sdfmt and sddata:
# sdcp /motd.txt /home/cp prints Copied. and a second copy of that
# destination prints Destination exists; same-path sdcp prints
# Same path; sdfmt prints the same formattest line; sddata prints Z.
# Then it runs factory fmtdemo, sdstream, streamdemo and readline:
# fmtdemo prints Value:-3276 then 65535 beef BEEF % !; sdstream
# prints SDCC stream OK after cd /home; streamdemo prints FILE I/O OK;
# readline prints Enter text: and You typed: hello, and Ctrl+D
# prints EOF. Writes only under x86/build. Does not touch physical disks
# or the network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/cli-serial.log"
QEMU_LOG="$BUILD/cli-qemu.log"
MONITOR="$BUILD/cli.mon"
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
timeout -k 2 600 "$QEMU" \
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
PYTHONPATH="$ROOT/tests" PYTHONDONTWRITEBYTECODE=1 python3 - "$MONITOR" "$SERIAL" <<'PY'
import socket, sys, time
from gsh_expect import ls_names

monitor, serial = sys.argv[1:3]
GSH_PROMPT = "/home> "
SCRIPT = (
    "echo alpha one > /home/t\n"
    "echo beta two >> /home/t\n"
    "grep alpha /home/t\n"
    "head -1 /home/t\n"
    "tail -1 /home/t\n"
    "wc /home/t\n"
)
FILE_TEXT = "alpha one\nbeta two\n"
UNIQ_TEXT = "aa\naa\nbb\n"


def gb_sum(data):
    crc = 0
    used = 0
    blks = 0
    for byte in data:
        crc = (crc >> 1) + (0x8000 if (crc & 1) else 0)
        crc = (crc + (byte & 0xFF)) & 0xFFFF
        used += 1
        if used == 512:
            blks += 1
            used = 0
    if used:
        blks += 1
    return "%05d%6d\n" % (crc, blks)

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

def editor_type(sock, text):
    # C-042b: the shared editor takes typed characters. Enter is a newline.
    for line in text.splitlines():
        run_line(sock, line)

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
    listing = require_ok("ls /usr/bin", 8.0)
    rest = ls_names(listing, "ls /usr/bin")
    for name in (
        "grep", "head", "tail", "wc", "uniq", "cmp", "sum",
        "strings", "basename", "dirname", "true", "false",
        "sdwc", "sdcmp", "sduniq", "sdargs", "sdcp", "sdfmt", "sddata",
        "fmtdemo", "readline", "sdstream", "streamdemo",
    ):
        if name not in rest:
            raise SystemExit("ls /usr/bin missed packed %s: %r" % (name, rest))

    # C-053: ls -l, and ls into a file, give one name per line.
    names = ls_names(require_ok("ls /", 6.0), "ls /")
    one_per_line = "".join(name + "\n" for name in names)
    rest = require_ok("ls -l /", 6.0)
    if rest.replace("\r", "") != one_per_line:
        raise SystemExit("ls -l / output %r != %r" % (rest, one_per_line))
    rest = require_ok("ls / > /home/lsr", 6.0)
    if rest:
        raise SystemExit("redirected ls / printed on the console: %r" % rest)
    # G-Shell cat adds one newline after the file.
    rest = require_ok("cat /home/lsr", 6.0)
    if rest.replace("\r", "") != one_per_line + "\n":
        raise SystemExit("redirected ls / wrote %r != %r" % (rest, one_per_line))

    run_line(sock, "edit /home/go")
    if not wait_for("> edit /home/go\n", 6.0):
        raise SystemExit("edit was not reprinted")
    time.sleep(0.5)
    editor_type(sock, SCRIPT)
    sendkey(sock, "ctrl")
    if not wait_for("Saved.", 8.0):
        raise SystemExit("editor did not save the CLI script")
    wait_prompt_after("edit /home/go", 8.0)

    rest = require_ok("cat /home/go", 6.0)
    blob = (rest or "").replace("\r", "")
    missing = [line for line in SCRIPT.splitlines() if line not in blob]
    if missing:
        raise SystemExit("saved script missed %r in %r" % (missing, rest))

    rest = require_ok("sh /home/go", 20.0, banned=("sh: command failed", "sh: bad line"))
    if rest is None:
        raise SystemExit("sh /home/go produced no output")
    blob = rest.replace("\r", "")
    expect = "alpha one\nalpha one\nbeta two\n2 4 19\n"
    if blob != expect:
        raise SystemExit("sh /home/go output %r != %r" % (blob, expect))
    if blob.count("alpha one") != 2 or blob.count("beta two") != 1:
        raise SystemExit("head -1 / tail -1 line counts were not exact: %r" % blob)

    rest = require_ok("cat /home/t", 6.0)
    if rest is None or FILE_TEXT not in rest.replace("\r", ""):
        raise SystemExit("script did not create /home/t: %r" % rest)

    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "0" not in lines:
        raise SystemExit("status after sh was not 0: %r" % rest)

    require_ok("echo aa > /home/u", 6.0)
    require_ok("echo aa >> /home/u", 6.0)
    require_ok("echo bb >> /home/u", 6.0)
    rest = require_ok("cat /home/u", 6.0)
    if rest is None or UNIQ_TEXT not in rest.replace("\r", ""):
        raise SystemExit("did not create /home/u: %r" % rest)

    rest = require_ok("uniq /home/u", 6.0)
    if rest is None or rest.replace("\r", "") != "aa\nbb\n":
        raise SystemExit("uniq /home/u output %r != 'aa\\nbb\\n'" % rest)

    rest = require_ok("uniq -c /home/u", 6.0)
    if rest is None or rest.replace("\r", "") != "2 aa\n1 bb\n":
        raise SystemExit("uniq -c /home/u output %r != '2 aa\\n1 bb\\n'" % rest)

    require_ok("uniq -c", 6.0)
    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "2" not in lines:
        raise SystemExit("status after uniq -c was not 2: %r" % rest)

    rest = require_ok("cmp /home/t /home/t", 6.0)
    if rest is None or rest.replace("\r", "") != "Files are identical\n":
        raise SystemExit("cmp identical files output %r != 'Files are identical\\n'" % rest)

    rest = require_ok("cmp /home/t /home/u", 6.0)
    if rest is None or rest.replace("\r", "") != "Differ at byte 1\n":
        raise SystemExit("cmp differing files output %r != 'Differ at byte 1\\n'" % rest)
    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "1" not in lines:
        raise SystemExit("status after differing cmp was not 1: %r" % rest)

    rest = require_ok("sum /home/t", 6.0)
    expect_sum = gb_sum(FILE_TEXT.encode("ascii"))
    if rest is None or rest.replace("\r", "") != expect_sum:
        raise SystemExit("sum /home/t output %r != %r" % (rest, expect_sum))

    rest = require_ok("strings /motd.txt", 6.0)
    expect_strings = (
        "Welcome to TanuX PC.\n"
        "Overlay writes stay in RAM and vanish on reboot.\n"
        "Type pg /MANUAL.TXT for the manual.\n"
        "hwtest tests this PC.\n"
    )
    if rest is None or rest.replace("\r", "") != expect_strings:
        raise SystemExit("strings /motd.txt output %r != %r" % (rest, expect_strings))

    rest = require_ok("basename /motd.txt", 6.0)
    if rest is None or rest.replace("\r", "") != "motd.txt\n":
        raise SystemExit("basename /motd.txt output %r != 'motd.txt\\n'" % rest)

    rest = require_ok("dirname /home/t", 6.0)
    if rest is None or rest.replace("\r", "") != "/home\n":
        raise SystemExit("dirname /home/t output %r != '/home\\n'" % rest)

    require_ok("true", 4.0)
    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "0" not in lines:
        raise SystemExit("status after true was not 0: %r" % rest)

    require_ok("false", 4.0)
    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "1" not in lines:
        raise SystemExit("status after false was not 1: %r" % rest)

    rest = require_ok("sdwc /home/t", 6.0)
    if rest is None or rest.replace("\r", "") != "2 4 19\n":
        raise SystemExit("sdwc /home/t output %r != '2 4 19\\n'" % rest)

    rest = require_ok("sduniq /home/u", 6.0)
    if rest is None or rest.replace("\r", "") != "aa\nbb\n":
        raise SystemExit("sduniq /home/u output %r != 'aa\\nbb\\n'" % rest)

    rest = require_ok("sduniq -c /home/u", 6.0)
    if rest is None or rest.replace("\r", "") != "2 aa\n1 bb\n":
        raise SystemExit("sduniq -c /home/u output %r != '2 aa\\n1 bb\\n'" % rest)

    rest = require_ok("sdcmp /home/t /home/t", 6.0)
    if rest is None or rest.replace("\r", "") != "Files are identical\n":
        raise SystemExit("sdcmp identical files output %r != 'Files are identical\\n'" % rest)

    rest = require_ok("sdcmp /home/t /home/u", 6.0)
    if rest is None or rest.replace("\r", "") != "Differ at byte 1\n":
        raise SystemExit("sdcmp differing files output %r != 'Differ at byte 1\\n'" % rest)
    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "1" not in lines:
        raise SystemExit("status after differing sdcmp was not 1: %r" % rest)

    rest = require_ok("sdargs alpha beta", 6.0)
    if rest is None or rest.replace("\r", "") != "3\n/usr/bin/sdargs\nalpha\nbeta\n":
        raise SystemExit("sdargs alpha beta output %r != '3\\n/usr/bin/sdargs\\nalpha\\nbeta\\n'" % rest)

    rest = require_ok("sdcp", 6.0)
    if rest is None or rest.replace("\r", "") != "sdcp SRC DST\n":
        raise SystemExit("sdcp usage output %r != 'sdcp SRC DST\\n'" % rest)
    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "2" not in lines:
        raise SystemExit("status after sdcp usage was not 2: %r" % rest)

    rest = require_ok("sdcp /motd.txt /home/cp", 8.0)
    if rest is None or rest.replace("\r", "") != "Copied.\n":
        raise SystemExit("sdcp /motd.txt /home/cp output %r != 'Copied.\\n'" % rest)
    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "0" not in lines:
        raise SystemExit("status after sdcp copy was not 0: %r" % rest)

    rest = require_ok("cat /home/cp", 6.0)
    expect_motd = (
        "Welcome to TanuX PC.\n"
        "Overlay writes stay in RAM and vanish on reboot.\n"
        "Type pg /MANUAL.TXT for the manual.\n"
        "hwtest tests this PC.\n"
    )
    if rest is None or expect_motd not in rest.replace("\r", ""):
        raise SystemExit("sdcp copy missed motd bytes: %r" % rest)

    rest = require_ok("sdcp /motd.txt /home/cp", 8.0)
    if rest is None or rest.replace("\r", "") != "Destination exists\n":
        raise SystemExit("sdcp existing dest output %r != 'Destination exists\\n'" % rest)
    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "2" not in lines:
        raise SystemExit("status after Destination exists was not 2: %r" % rest)

    rest = require_ok("sdcp /home/cp /home/cp", 6.0)
    if rest is None or rest.replace("\r", "") != "Same path\n":
        raise SystemExit("sdcp same path output %r != 'Same path\\n'" % rest)
    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "2" not in lines:
        raise SystemExit("status after Same path was not 2: %r" % rest)

    rest = require_ok("sdfmt", 6.0)
    if rest is None or rest.replace("\r", "") != "C -32768 65535 BEEF % !\n":
        raise SystemExit("sdfmt output %r != 'C -32768 65535 BEEF %% !\\n'" % rest)
    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "0" not in lines:
        raise SystemExit("status after sdfmt was not 0: %r" % rest)

    rest = require_ok("sddata", 6.0)
    if rest is None or rest.replace("\r", "") != "Z\n":
        raise SystemExit("sddata output %r != 'Z\\n'" % rest)
    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "0" not in lines:
        raise SystemExit("status after sddata was not 0: %r" % rest)

    rest = require_ok("fmtdemo", 6.0)
    if rest is None or rest.replace("\r", "") != "Value:-3276\n65535 beef BEEF % !\n":
        raise SystemExit("fmtdemo output %r != 'Value:-3276\\n65535 beef BEEF %% !\\n'" % rest)
    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "0" not in lines:
        raise SystemExit("status after fmtdemo was not 0: %r" % rest)

    require_ok("cd /home", 4.0)
    rest = require_ok("sdstream", 8.0)
    if rest is None or rest.replace("\r", "") != "SDCC stream OK\n":
        raise SystemExit("sdstream output %r != 'SDCC stream OK\\n'" % rest)
    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "0" not in lines:
        raise SystemExit("status after sdstream was not 0: %r" % rest)

    rest = require_ok("streamdemo", 8.0)
    if rest is None or rest.replace("\r", "") != "FILE I/O OK\n":
        raise SystemExit("streamdemo output %r != 'FILE I/O OK\\n'" % rest)
    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "0" not in lines:
        raise SystemExit("status after streamdemo was not 0: %r" % rest)

    run_line(sock, "readline")
    if not wait_for("Enter text:", 6.0):
        raise SystemExit("readline did not print Enter text:")
    type_text(sock, "hello")
    sendkey(sock, "ret")
    rest = wait_prompt_after("readline", 8.0)
    if rest is None or "You typed: hello" not in rest.replace("\r", ""):
        raise SystemExit("readline missed You typed: hello in %r" % rest)
    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "0" not in lines:
        raise SystemExit("status after readline was not 0: %r" % rest)

    enter_before = serial_text().count("Enter text:")
    run_line(sock, "readline")
    deadline = time.time() + 6.0
    while time.time() < deadline and serial_text().count("Enter text:") <= enter_before:
        time.sleep(0.05)
    if serial_text().count("Enter text:") <= enter_before:
        raise SystemExit("second readline did not print Enter text:")
    sendkey(sock, "ctrl-d")
    rest = wait_prompt_after("readline", 8.0)
    blob = (rest or "").replace("\r", "")
    if rest is None or "EOF" not in blob:
        raise SystemExit("readline Ctrl+D missed EOF in %r" % rest)
    if "You typed:" in blob:
        raise SystemExit("readline Ctrl+D unexpectedly printed typed text: %r" % rest)
    rest = require_ok("status", 4.0)
    lines = [line.strip() for line in (rest or "").splitlines() if line.strip()]
    if "0" not in lines:
        raise SystemExit("status after readline EOF was not 0: %r" % rest)
finally:
    sock.close()

print("PASS: packed CLI utilities matched Game Boy strings and statuses")
PY
status=$?
set -e

if [ ! -s "$SERIAL" ]; then
    echo "QEMU produced no serial log" >&2
    echo "----- qemu -----" >&2
    cat "$QEMU_LOG" >&2 || true
    exit 1
fi

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if [ "$status" -ne 0 ]; then
    echo "CLI keyboard injection failed" >&2
    echo "----- serial -----" >&2
    cat "$SERIAL" >&2
    echo "----- qemu -----" >&2
    cat "$QEMU_LOG" >&2 || true
    exit "$status"
fi

echo "PASS: make cli-test"
