#!/bin/sh
# Focused QEMU regression for the PC-only pg pager. Boots G-Shell, pages
# packed /MANUAL.TXT with Space, Enter, b and q, then checks wrap at
# column 80 on the test-only fixture /usr/bin/pgwrap.txt
# (x86/tests/fixtures/pgwrap.txt), multi-file q, end of a short file, Unable to open, and
# keyboard stdin. Asserts the visible page from a VGA text dump. Pipes
# are not available yet, so this test uses packed files and typed stdin
# only. Writes only under x86/build. Does not touch physical disks or
# the network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/pager-serial.log"
QEMU_LOG="$BUILD/pager-qemu.log"
MONITOR="$BUILD/pager.mon"
VGA_FIRST="$BUILD/pager-first-vga.bin"
VGA_SPACE="$BUILD/pager-space-vga.bin"
VGA_ENTER="$BUILD/pager-enter-vga.bin"
VGA_BACK="$BUILD/pager-back-vga.bin"
VGA_MULTI="$BUILD/pager-multi-vga.bin"
VGA_NEXT="$BUILD/pager-next-vga.bin"
VGA_STDIN="$BUILD/pager-stdin-vga.bin"
VGA_WRAP="$BUILD/pager-wrap-vga.bin"
QEMU=${QEMU:-qemu-system-i386}

if [ ! -f "$IMG" ]; then
    echo "missing image: $IMG" >&2
    exit 1
fi

if ! command -v "$QEMU" >/dev/null 2>&1; then
    echo "missing emulator: $QEMU" >&2
    exit 1
fi

rm -f "$SERIAL" "$QEMU_LOG" "$MONITOR" "$VGA_FIRST" "$VGA_SPACE" \
    "$VGA_ENTER" "$VGA_BACK" "$VGA_MULTI" "$VGA_NEXT" "$VGA_STDIN" "$VGA_WRAP"

set +e
timeout -k 2 200 "$QEMU" \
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
python3 - "$MONITOR" "$SERIAL" "$VGA_FIRST" "$VGA_SPACE" "$VGA_ENTER" \
    "$VGA_BACK" "$VGA_MULTI" "$VGA_NEXT" "$VGA_STDIN" "$VGA_WRAP" <<'PY'
import os, socket, sys, time

(monitor, serial, vga_first, vga_space, vga_enter, vga_back,
 vga_multi, vga_next, vga_stdin, vga_wrap) = sys.argv[1:11]
GSH_PROMPT = "/usr/bin> "
MORE = "-- More -- ("
README_FIRST = "TanuX PC P3a read-only ramdisk."
MANUAL_FIRST = "TanuX PC manual (pre-1.0)"
# Test-only fixture x86/tests/fixtures/pgwrap.txt, packed at
# /usr/bin/pgwrap.txt so the user manual carries no test text.
WRAP_FILE = "/usr/bin/pgwrap.txt"
WRAP_FIRST = "pg wrap fixture (test only, not a manual page)"
WRAP_HEAD = "This packed wrap line is longer than eighty columns so the pager must split it a"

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

def prompt_count():
    return serial_text().count(GSH_PROMPT)

def wait_prompt_increase(before, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if prompt_count() > before:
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
    full = []
    for r in range(25):
        row = "".join(chr(chars[r * 80 + c]) for c in range(80))
        full.append(row)
        rows.append(row.rstrip())
    return rows, full

def wait_dump(sock, path, pred, timeout, label):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        last = dump_vga(sock, path)
        if pred(last[0], last[1]):
            return last
        time.sleep(0.05)
    raise SystemExit("%s VGA wait failed: %r" % (label, last[0][:6] if last else None))

def require_page(rows, first, label, absent=None, keys="Space page, Enter line, b back, q quit"):
    text = "\n".join(rows)
    if MORE not in rows[24]:
        raise SystemExit("%s last VGA row missed pager status: %r" % (label, rows[24]))
    if keys not in rows[24]:
        raise SystemExit("%s status keys missing: %r" % (label, rows[24]))
    if first not in text:
        raise SystemExit("%s dump missed %r: %r" % (label, first, rows[:4]))
    if rows[0] != first:
        raise SystemExit("%s first VGA row is not %r: %r" % (label, first, rows[0]))
    if absent and absent in text:
        raise SystemExit("%s still showed %r" % (label, absent))

def require_wrap(rows, full, label):
    found = False
    for i, row in enumerate(full):
        if len(row) != 80:
            continue
        if not row.startswith("This packed wrap line"):
            continue
        if row != WRAP_HEAD:
            raise SystemExit("%s wrap row is not split at column 80: %r" % (label, row))
        if i + 1 >= len(rows) or "WRAP-TAIL" not in rows[i + 1]:
            raise SystemExit("%s wrap tail missing on the next row: %r" % (label, rows[i:i + 2]))
        found = True
        break
    if not found:
        raise SystemExit("%s did not split the long packed line at column 80: %r" % (label, rows))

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
    before = prompt_count()
    run_line(sock, "pg /MANUAL.TXT")
    first_rows, first_full = wait_dump(
        sock, vga_first,
        lambda rows, full: rows[0] == MANUAL_FIRST and MORE in rows[24],
        8.0, "first page")
    require_page(first_rows, MANUAL_FIRST, "first page")
    if "WRAP-TAIL" in "\n".join(first_rows):
        raise SystemExit("manual first page still carries pager test text")

    sendkey(sock, "spc")
    spaced_rows, _ = wait_dump(
        sock, vga_space,
        lambda rows, full: rows[0] != MANUAL_FIRST and MORE in rows[24],
        8.0, "after Space")
    require_page(spaced_rows, spaced_rows[0], "after Space", absent=MANUAL_FIRST)
    if spaced_rows[0] == first_rows[0]:
        raise SystemExit("Space did not change the visible page")
    space_top = spaced_rows[0]

    sendkey(sock, "ret")
    entered_rows, _ = wait_dump(
        sock, vga_enter,
        lambda rows, full: rows[0] != space_top and MORE in rows[24],
        8.0, "after Enter")
    require_page(entered_rows, entered_rows[0], "after Enter")
    if entered_rows[0] == space_top:
        raise SystemExit("Enter did not advance one line")
    if entered_rows[0] != spaced_rows[1]:
        raise SystemExit("Enter did not move the previous second row to the top: %r vs %r" % (entered_rows[0], spaced_rows[1]))

    sendkey(sock, "b")
    backed_rows, _ = wait_dump(
        sock, vga_back,
        lambda rows, full: rows[0] == space_top and MORE in rows[24],
        8.0, "after b")
    require_page(backed_rows, space_top, "after b")
    if backed_rows[:24] != spaced_rows[:24]:
        raise SystemExit("b did not restore the page after Space")

    sendkey(sock, "q")
    if not wait_prompt_increase(before, 8.0):
        raise SystemExit("q did not return to the G-Shell prompt")

    # Wrap at column 80 on the test-only fixture's first page.
    before = prompt_count()
    run_line(sock, "pg " + WRAP_FILE)
    wrap_rows, wrap_full = wait_dump(
        sock, vga_wrap,
        lambda rows, full: rows[0] == WRAP_FIRST and MORE in rows[24],
        8.0, "wrap fixture page")
    require_page(wrap_rows, WRAP_FIRST, "wrap fixture page")
    require_wrap(wrap_rows, wrap_full, "wrap fixture page")
    sendkey(sock, "q")
    if not wait_prompt_increase(before, 8.0):
        raise SystemExit("q on the wrap fixture did not return to the G-Shell prompt")

    before = prompt_count()
    run_line(sock, "pg /README.TXT")
    if not wait_prompt_increase(before, 8.0):
        raise SystemExit("end of a short last file did not return to G-Shell")

    before = prompt_count()
    run_line(sock, "pg /nope")
    if not wait_for("Unable to open", 8.0):
        raise SystemExit("missing file did not print Unable to open")
    if not wait_prompt_increase(before, 8.0):
        raise SystemExit("Unable to open did not return to G-Shell")
    before_status = prompt_count()
    run_line(sock, "status")
    if not wait_prompt_increase(before_status, 8.0):
        raise SystemExit("status did not return to G-Shell")
    blob = serial_text()
    idx = blob.rfind("> status")
    if idx < 0 or "2" not in blob[idx + len("> status"):]:
        raise SystemExit("Unable to open did not leave status 2")

    before = prompt_count()
    run_line(sock, "pg /README.TXT /MANUAL.TXT")
    multi_rows, _ = wait_dump(
        sock, vga_multi,
        lambda rows, full: rows[0] == README_FIRST and MORE in "\n".join(rows),
        8.0, "first of two files")
    if MANUAL_FIRST in "\n".join(multi_rows):
        raise SystemExit("second file opened before the first file was read")
    if "-- More -- (100%)" not in "\n".join(multi_rows):
        raise SystemExit("last screen of the first file missed the 100%% status: %r" % multi_rows)
    sendkey(sock, "q")
    if not wait_prompt_increase(before, 8.0):
        raise SystemExit("q on the first of two files did not return to G-Shell")
    after_q, _ = dump_vga(sock, vga_multi)
    if after_q[0] == MANUAL_FIRST:
        raise SystemExit("q opened the second file instead of returning to G-Shell")

    before = prompt_count()
    run_line(sock, "pg /README.TXT /MANUAL.TXT")
    wait_dump(
        sock, vga_multi,
        lambda rows, full: rows[0] == README_FIRST and MORE in "\n".join(rows),
        8.0, "first of two files again")
    sendkey(sock, "spc")
    next_rows, _ = wait_dump(
        sock, vga_next,
        lambda rows, full: rows[0] == MANUAL_FIRST and MORE in rows[24],
        8.0, "second file after Space")
    require_page(next_rows, MANUAL_FIRST, "second file after Space")
    sendkey(sock, "q")
    if not wait_prompt_increase(before, 8.0):
        raise SystemExit("q on the second file did not return to G-Shell")

    before = prompt_count()
    run_line(sock, "pg")
    type_text(sock, "stdin pager start")
    sendkey(sock, "ret")
    n = 1
    while n <= 24:
        type_text(sock, "stdin extra %02d" % n)
        sendkey(sock, "ret")
        n += 1
    sendkey(sock, "ctrl-d")
    stdin_rows, _ = wait_dump(
        sock, vga_stdin,
        lambda rows, full: rows[0] == "stdin pager start" and MORE in rows[24],
        8.0, "stdin page")
    require_page(stdin_rows, "stdin pager start", "stdin page",
                 keys="Space page, Enter line, q quit")
    if "b back" in stdin_rows[24]:
        raise SystemExit("stdin status offered b on unseekable input: %r" % stdin_rows[24])
    sendkey(sock, "q")
    if not wait_prompt_increase(before, 8.0):
        raise SystemExit("q after stdin paging did not return to G-Shell")
finally:
    sock.close()

print("PASS: pg pages files and stdin with Space, Enter, b and q")
PY
status=$?
set -e
if [ "$status" -ne 0 ]; then
    echo "pager QEMU session failed" >&2
    cat "$QEMU_LOG" >&2 || true
    cat "$SERIAL" >&2 || true
    exit 1
fi

if ! grep -F -q "G-Shell ready." "$SERIAL"; then
    echo "serial log missing G-Shell ready." >&2
    cat "$SERIAL" >&2
    exit 1
fi
