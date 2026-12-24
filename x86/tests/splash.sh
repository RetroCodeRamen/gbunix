#!/bin/sh
# Focused QEMU check for the TanuX PC real-mode boot splash.
# Boots the floppy, dumps the VGA surface while the splash waits, asserts
# a 320x200-equivalent graphics frame with the brand colors (cream, copper
# and navy read from x86/kernel/palette.h), sends one key,
# then requires text mode and the G-Shell or kernel-shell prompt.
# Writes only under x86/build. Does not touch physical disks or the network.
# QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/splash-serial.log"
QEMU_LOG="$BUILD/splash-qemu.log"
MONITOR="$BUILD/splash.mon"
DUMP="$BUILD/splash.ppm"
TEXT_DUMP="$BUILD/splash-text.ppm"
VGA_DUMP="$BUILD/splash-vga.bin"
QEMU=${QEMU:-qemu-system-i386}

if [ ! -f "$IMG" ]; then
    echo "missing image: $IMG" >&2
    exit 1
fi

if ! command -v "$QEMU" >/dev/null 2>&1; then
    echo "missing emulator: $QEMU" >&2
    exit 1
fi

rm -f "$SERIAL" "$QEMU_LOG" "$MONITOR" "$DUMP" "$TEXT_DUMP" "$VGA_DUMP"

set +e
timeout -k 2 50 "$QEMU" \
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
python3 - "$MONITOR" "$SERIAL" "$DUMP" "$TEXT_DUMP" "$VGA_DUMP" "$ROOT/kernel/palette.h" <<'PY'
import os
import re
import socket
import sys
import time

monitor, serial, dump, text_dump, vga_dump, header = sys.argv[1:7]

# Brand colours come from the PC palette-token table (C-043,
# docs/contract/GUI-GUIDE.md section 3), the same TX_RGB_ lines that
# x86/tools/mksplash.py and x86/tests/palette.sh read.
rgb = {}
with open(header, "r", encoding="ascii") as fh:
    for m in re.finditer(r"^\s*#\s*define\s+TX_RGB_([A-Z0-9_]+)\s+0[xX]([0-9A-Fa-f]{6})[uU]?\b",
                         fh.read(), re.M):
        v = int(m.group(2), 16)
        rgb[m.group(1)] = ((v >> 16) & 0xFF, (v >> 8) & 0xFF, v & 0xFF)
for token in ("CREAM", "COPPER", "NAVY"):
    if token not in rgb:
        raise SystemExit("palette.h lacks TX_RGB_%s" % token)
CREAM = rgb["CREAM"]
COPPER = rgb["COPPER"]
# Ring and wordmark use the navy token (owner answer OQ-12, 2026-12-24;
# intended owner change from the earlier ink/forest ring).
NAVY = rgb["NAVY"]
# Deep navy is mksplash.py palette entry 3: navy mixed 40% toward black.
DEEP = tuple(int(round(c * 0.6)) for c in NAVY)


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


def send_monitor(sock, command):
    sock.sendall((command + "\n").encode("ascii"))
    time.sleep(0.15)


def wait_file(path, min_size, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if os.path.exists(path) and os.path.getsize(path) >= min_size:
            return True
        time.sleep(0.05)
    return False


def read_ppm(path):
    with open(path, "rb") as fh:
        data = fh.read()
    if not data.startswith(b"P6"):
        raise SystemExit("screendump is not a P6 PPM: %s" % path)
    # Skip magic and comments.
    idx = 2
    tokens = []
    while len(tokens) < 3:
        while idx < len(data) and data[idx] in b" \t\r\n":
            idx += 1
        if idx < len(data) and data[idx] == ord("#"):
            while idx < len(data) and data[idx] not in b"\n":
                idx += 1
            continue
        start = idx
        while idx < len(data) and data[idx] not in b" \t\r\n":
            idx += 1
        tokens.append(data[start:idx])
    width, height, maxval = (int(tok) for tok in tokens)
    idx += 1
    pixels = data[idx:]
    expect = width * height * 3
    if maxval != 255 or len(pixels) < expect:
        raise SystemExit("short or unsupported PPM %s: %dx%d max %d bytes %d" % (
            path, width, height, maxval, len(pixels)
        ))
    return width, height, pixels[:expect]


def close_to(pixel, target, tol=18):
    return all(abs(pixel[i] - target[i]) <= tol for i in range(3))


def analyze_splash(path):
    width, height, pixels = read_ppm(path)
    if width % 320 != 0 or height % 200 != 0:
        if not (width >= 320 and height >= 200 and width * 200 == height * 320):
            raise SystemExit(
                "splash dump is not 320x200-equivalent graphics: %dx%d" % (width, height)
            )
    scale_x = width / 320.0
    scale_y = height / 200.0
    colors = set()
    cream = copper = navy = deep = 0
    nonzero = 0
    step_x = max(1, int(scale_x))
    step_y = max(1, int(scale_y))
    for y in range(0, height, step_y):
        for x in range(0, width, step_x):
            off = (y * width + x) * 3
            pix = (pixels[off], pixels[off + 1], pixels[off + 2])
            colors.add(pix)
            if pix != (0, 0, 0):
                nonzero += 1
            if close_to(pix, CREAM, 20):
                cream += 1
            elif close_to(pix, COPPER, 22):
                copper += 1
            elif close_to(pix, NAVY, 22):
                navy += 1
            elif close_to(pix, DEEP, 18):
                deep += 1
    if len(colors) < 4 or nonzero < 200:
        raise SystemExit("splash frame looks blank: colors=%d nonzero=%d" % (
            len(colors), nonzero
        ))
    if cream < 80:
        raise SystemExit("splash frame missing cream field")
    if copper < 4:
        raise SystemExit("splash frame missing copper leaf color")
    if navy < 8:
        raise SystemExit("splash frame missing navy wordmark/ring color")
    if deep < 2 and navy < 8:
        raise SystemExit("splash frame missing deep navy")
    print(
        "PASS: splash graphics %dx%d cream=%d copper=%d navy=%d deep=%d colors=%d"
        % (width, height, cream, copper, navy, deep, len(colors))
    )


if not wait_for("TanuX splash: waiting for key", 10.0):
    raise SystemExit("serial log missing TanuX splash: waiting for key")
if "TanuX PC 32-bit i386" in serial_text():
    raise SystemExit("kernel diagnostics appeared before the splash wait")

sock = connect_monitor(6.0)
try:
    if os.path.exists(dump):
        os.unlink(dump)
    send_monitor(sock, 'screendump "%s"' % dump)
finally:
    sock.close()
if not wait_file(dump, 64, 4.0):
    raise SystemExit("no QEMU screendump while splash waited")
analyze_splash(dump)

sock = connect_monitor(4.0)
try:
    send_monitor(sock, "sendkey spc 30")
finally:
    sock.close()

if not wait_for("TanuX splash: continue", 6.0):
    raise SystemExit("serial log missing TanuX splash: continue")
if not wait_for("TanuX PC 32-bit i386", 8.0):
    raise SystemExit("kernel diagnostics missing after splash continue")
ready = wait_for("/usr/bin> ", 22.0) or wait_for("tanux> ", 8.0)
if not ready:
    raise SystemExit("neither G-Shell nor kernel shell prompt appeared")
if "G-Shell  /usr/bin>" in serial_text():
    raise SystemExit("G-Shell prompt still contains the old title-bar label")

sock = connect_monitor(4.0)
try:
    if os.path.exists(text_dump):
        os.unlink(text_dump)
    if os.path.exists(vga_dump):
        os.unlink(vga_dump)
    send_monitor(sock, 'screendump "%s"' % text_dump)
    send_monitor(sock, 'pmemsave 0xb8000 4000 "%s"' % vga_dump)
finally:
    sock.close()
if not wait_file(vga_dump, 4000, 4.0):
    raise SystemExit("no VGA text dump after splash")
with open(vga_dump, "rb") as fh:
    chars = fh.read()[::2]
if b"TanuX PC 32-bit i386" not in chars and b"G-Shell" not in chars and b"tanux>" not in chars:
    raise SystemExit("text-mode VGA memory missing boot/shell text after splash")
if os.path.exists(text_dump) and os.path.getsize(text_dump) >= 64:
    width, height, _pixels = read_ppm(text_dump)
    if width == 320 and height == 200:
        raise SystemExit("display stayed in 320x200 graphics after the splash key")
print("PASS: splash key returned text mode and a shell prompt")
PY
status=$?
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

need "TanuX splash: waiting for key"
need "TanuX splash: continue"

if [ "$status" -ne 0 ]; then
    echo "splash QEMU checks failed" >&2
    cat "$SERIAL" >&2
    cat "$QEMU_LOG" >&2 || true
    exit 1
fi

echo "PASS: TanuX PC splash graphics, key continue, text mode, shell prompt"
echo "----- serial -----"
cat "$SERIAL"
