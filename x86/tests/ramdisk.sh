#!/bin/sh
# Focused QEMU regression for the TanuX P3a read-only ramdisk.
# Proves directory listing, cat contents, CRC rejection of a deliberately
# corrupted image built only under x86/build, and free-page accounting.
# Writes only under x86/build. Does not touch physical disks or the network.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
# C-027f P4: kernel `version` line 2 comes from x86/MILESTONE.
PC_VERSION_LINE="PC $(cat "$ROOT/MILESTONE") experimental"; export PC_VERSION_LINE
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
BAD_IMG="$BUILD/gbunix-ramdisk-crc.img"
SERIAL="$BUILD/ramdisk-serial.log"
QEMU_LOG="$BUILD/ramdisk-qemu.log"
MONITOR="$BUILD/ramdisk.mon"
BAD_SERIAL="$BUILD/ramdisk-crc-serial.log"
BAD_QEMU_LOG="$BUILD/ramdisk-crc-qemu.log"
BAD_MONITOR="$BUILD/ramdisk-crc.mon"
QEMU=${QEMU:-qemu-system-i386}
RAMDISK_LBA=169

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

# Deliberately corrupt one payload byte after the header/directory.
# The corrupted image stays under x86/build.
python3 - "$IMG" "$BAD_IMG" "$RAMDISK_LBA" <<'PY'
import pathlib, sys
src, dst, lba = sys.argv[1], sys.argv[2], int(sys.argv[3])
data = bytearray(pathlib.Path(src).read_bytes())
off = lba * 512
if data[off:off+4] != b"TRD1":
    raise SystemExit("ramdisk magic missing at LBA %d" % lba)
# Header is 32 bytes; directory entries are 32 bytes each. File count is
# little-endian at header offset 6 so extra packed user files stay covered.
file_count = data[off + 6] | (data[off + 7] << 8)
payload = off + 32 + file_count * 32
data[payload] ^= 0xFF
pathlib.Path(dst).write_bytes(data)
PY

boot_qemu() {
    img=$1
    serial=$2
    qemu_log=$3
    monitor=$4

    rm -f "$serial" "$qemu_log" "$monitor"
    set +e
    timeout -k 2 55 "$QEMU" \
        -machine pc \
        -cpu pentium \
        -m 32 \
        -drive file="$img",format=raw,if=floppy \
        -boot a \
        -display none \
        -serial file:"$serial" \
        -monitor unix:"$monitor",server,nowait \
        -no-reboot \
        -no-shutdown \
        -device isa-debug-exit,iobase=0xf4,iosize=0x04 \
        >"$qemu_log" 2>&1 &
    qpid=$!
    set -e
}

stop_qemu() {
    if [ -n "${qpid:-}" ] && kill -0 "$qpid" 2>/dev/null; then
        kill "$qpid" 2>/dev/null || true
        wait "$qpid" 2>/dev/null || true
    fi
    qpid=""
}

cleanup() {
    stop_qemu
    rm -f "$MONITOR" "$BAD_MONITOR"
}
trap cleanup EXIT

boot_qemu "$IMG" "$SERIAL" "$QEMU_LOG" "$MONITOR"

set +e
python3 "$ROOT/tests/leave_gsh.py" "$MONITOR" "$SERIAL"
leave_status=$?
python3 - "$MONITOR" "$SERIAL" <<'PY'
import socket, sys, time

monitor, serial = sys.argv[1], sys.argv[2]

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

need_boot = (
    "ramdisk: free_before ",
    "ramdisk: conventional ",
    "ramdisk: files ",
    "ramdisk: pages ",
    "ramdisk: free_after ",
    "ramdisk: ok",
    "shell: ready",
    "tanux> ",
)
for item in need_boot:
    if not wait(item, 14.0):
        raise SystemExit("missing before shell inject: %r" % item)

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
        elif ch == ".":
            sendkey("dot")
        elif "a" <= ch <= "z":
            sendkey(ch)
        elif "A" <= ch <= "Z":
            sendkey("shift-%s" % ch.lower())
        elif "0" <= ch <= "9":
            sendkey(ch)
        else:
            raise SystemExit("unsupported inject char %r" % ch)

def run_line(line):
    type_text(line)
    sendkey("ret")

try:
    run_line("ls")
    if not wait("README.TXT ", 4.0):
        raise SystemExit("ls did not list README.TXT")
    if not wait("motd.txt ", 4.0):
        raise SystemExit("ls did not list motd.txt")
    run_line("cat README.TXT")
    if not wait("TanuX PC P3a read-only ramdisk.", 4.0):
        raise SystemExit("cat README.TXT missed file contents")
    run_line("cat motd.txt")
    if not wait("Welcome to TanuX PC.", 4.0):
        raise SystemExit("cat motd.txt missed file contents")
    run_line("version")
    if not wait(__import__("os").environ["PC_VERSION_LINE"], 4.0):
        raise SystemExit("missing PC milestone version after ramdisk commands")
    print("PASS: ramdisk ls/cat")
finally:
    sock.close()
PY
inject_status=$?
if [ "$leave_status" -ne 0 ]; then
    inject_status=$leave_status
fi
set -e
stop_qemu
rm -f "$MONITOR"

if [ ! -f "$SERIAL" ]; then
    echo "QEMU produced no serial log" >&2
    cat "$QEMU_LOG" >&2 || true
    exit 1
fi

need() {
    log=$1
    needle=$2
    if ! grep -F -q "$needle" "$log"; then
        echo "serial log missing: $needle" >&2
        cat "$log" >&2
        exit 1
    fi
}

need "$SERIAL" "ramdisk: ok"
need "$SERIAL" "README.TXT "
need "$SERIAL" "motd.txt "
need "$SERIAL" "TanuX PC P3a read-only ramdisk."
need "$SERIAL" "Welcome to TanuX PC."
need "$SERIAL" "$PC_VERSION_LINE"
need "$SERIAL" "shell: ready"

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "ramdisk: disabled" "$SERIAL"; then
    echo "good ramdisk image was disabled" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if [ "$inject_status" -ne 0 ]; then
    echo "ramdisk injection failed" >&2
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

before = one(r"ramdisk: free_before ([0-9]+)", "free_before")
pages = one(r"ramdisk: pages ([0-9]+)", "pages")
after = one(r"ramdisk: free_after ([0-9]+)", "free_after")
if pages <= 0:
    raise SystemExit("ramdisk allocated no pages")
if after + pages != before:
    raise SystemExit(
        "ramdisk free-page accounting mismatch: before=%d pages=%d after=%d"
        % (before, pages, after)
    )
print("PASS: ramdisk free-page accounting before=%d pages=%d after=%d" % (
    before, pages, after
))
PY

boot_qemu "$BAD_IMG" "$BAD_SERIAL" "$BAD_QEMU_LOG" "$BAD_MONITOR"

set +e
python3 "$ROOT/tests/leave_gsh.py" "$BAD_MONITOR" "$BAD_SERIAL"
leave_status=$?
python3 - "$BAD_MONITOR" "$BAD_SERIAL" <<'PY'
import socket, sys, time

monitor, serial = sys.argv[1], sys.argv[2]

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

need_boot = (
    "ramdisk: crc mismatch",
    "ramdisk: disabled",
    "shell: ready",
    "tanux> ",
)
for item in need_boot:
    if not wait(item, 14.0):
        raise SystemExit("missing on CRC reject boot: %r" % item)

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

def run_line(line):
    for ch in line:
        if ch == " ":
            sendkey("spc")
        else:
            sendkey(ch)
    sendkey("ret")

try:
    run_line("ls")
    if not wait("ls: ramdisk unavailable", 4.0):
        raise SystemExit("ls did not report unavailable ramdisk after CRC reject")
    run_line("version")
    if not wait(__import__("os").environ["PC_VERSION_LINE"], 4.0):
        raise SystemExit("shell did not continue after CRC reject")
    print("PASS: CRC reject still reaches the shell")
finally:
    sock.close()
PY
bad_status=$?
if [ "$leave_status" -ne 0 ]; then
    bad_status=$leave_status
fi
set -e
stop_qemu
rm -f "$BAD_MONITOR"

if [ ! -f "$BAD_SERIAL" ]; then
    echo "QEMU produced no CRC serial log" >&2
    cat "$BAD_QEMU_LOG" >&2 || true
    exit 1
fi

need "$BAD_SERIAL" "ramdisk: crc mismatch"
need "$BAD_SERIAL" "ramdisk: disabled"
need "$BAD_SERIAL" "shell: ready"
need "$BAD_SERIAL" "ls: ramdisk unavailable"
need "$BAD_SERIAL" "$PC_VERSION_LINE"

if grep -F -q "SMOKE:FAIL" "$BAD_SERIAL"; then
    echo "CRC reject boot reported SMOKE:FAIL" >&2
    cat "$BAD_SERIAL" >&2
    exit 1
fi

if grep -F -q "ramdisk: ok" "$BAD_SERIAL"; then
    echo "corrupted ramdisk was accepted" >&2
    cat "$BAD_SERIAL" >&2
    exit 1
fi

if [ "$bad_status" -ne 0 ]; then
    echo "CRC reject injection failed" >&2
    cat "$BAD_SERIAL" >&2
    exit 1
fi

python3 - "$BAD_SERIAL" <<'PY'
import re, sys
text = open(sys.argv[1], "r", encoding="utf-8", errors="replace").read()

def one(pattern, label):
    match = re.search(pattern, text)
    if not match:
        raise SystemExit("missing %s on CRC boot" % label)
    return int(match.group(1))

before = one(r"ramdisk: free_before ([0-9]+)", "free_before")
pages = one(r"ramdisk: pages ([0-9]+)", "pages")
after = one(r"ramdisk: free_after ([0-9]+)", "free_after")
if pages != 0:
    raise SystemExit("CRC reject kept ramdisk pages: %d" % pages)
if after != before:
    raise SystemExit(
        "CRC reject changed free pages: before=%d after=%d" % (before, after)
    )
print("PASS: CRC reject left free-page count unchanged")
PY

echo "PASS: TanuX P3a ramdisk listing, cat, CRC reject, free-page accounting"
echo "----- serial -----"
cat "$SERIAL"
echo "----- crc serial -----"
cat "$BAD_SERIAL"
