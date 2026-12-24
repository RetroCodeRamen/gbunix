#!/bin/sh
# Focused check for the PC palette-token rendition (C-043,
# docs/contract/GUI-GUIDE.md section 3).
# 1. Host checks: every guide token is in x86/kernel/palette.h with the
#    guide's reference value, VGA indices are valid, term.c / vga.c use
#    token attributes instead of raw ones, the splash is built from the
#    shared docs/assets/tanux-logo.png, and build/splash.dat starts its
#    palette with the cream, copper and navy tokens (navy ring, OQ-12).
# 2. QEMU: boots the floppy, passes the splash, waits for the G-Shell or
#    kernel-shell prompt, dumps the VGA text picture and requires a cream
#    field with ink text (not grey on black).
# Writes only under x86/build. Does not touch physical disks or the
# network. QEMU is not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
REPO=$(CDPATH= cd -- "$ROOT/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SPLASH_DAT="$BUILD/splash.dat"
SERIAL="$BUILD/palette-serial.log"
QEMU_LOG="$BUILD/palette-qemu.log"
MONITOR="$BUILD/palette.mon"
DUMP="$BUILD/palette-text.ppm"
QEMU=${QEMU:-qemu-system-i386}

for f in "$IMG" "$SPLASH_DAT"; do
    if [ ! -f "$f" ]; then
        echo "missing build output: $f" >&2
        exit 1
    fi
done

python3 - "$REPO" "$ROOT" "$SPLASH_DAT" <<'PY'
import pathlib
import re
import struct
import sys

repo, root, splash_dat = (pathlib.Path(p) for p in sys.argv[1:4])
guide = (repo / "docs" / "contract" / "GUI-GUIDE.md").read_text(encoding="utf-8")
header = (root / "kernel" / "palette.h").read_text(encoding="ascii")
term_c = (root / "kernel" / "term.c").read_text(encoding="ascii")
vga_c = (root / "kernel" / "vga.c").read_text(encoding="ascii")
makefile = (root / "Makefile").read_text(encoding="utf-8")

# Deliberately tuned PC values, token -> 0xRRGGBB. Empty: the PC uses the
# guide's reference rendering. A tuned value must be recorded here and in
# x86/docs/PLATFORM-DIFFERENCES.md.
TUNED = {}

start = guide.find("**Palette tokens**")
end = guide.find("A platform may tune", start)
if start < 0 or end < 0:
    raise SystemExit("GUI-GUIDE.md palette token table not found")
guide_tokens = {}
for line in guide[start:end].splitlines():
    if not line.startswith("| `"):
        continue
    cols = line.split("|")
    names = re.findall(r"`([a-z-]+)`", cols[1])
    values = re.findall(r"`#([0-9A-Fa-f]{6})`", cols[2])
    if len(names) != len(values) or not names:
        raise SystemExit("cannot pair guide token row: %r" % line)
    for name, value in zip(names, values):
        guide_tokens[name] = int(value, 16)
if len(guide_tokens) < 9:
    raise SystemExit("guide token table too short: %r" % sorted(guide_tokens))

# Source checks match C tokens with flexible spacing, so reformatting a
# file (spaces, alignment, line breaks, comments after a define) does not
# break them; only a real change of meaning does.
TOKEN_RE = r"^\s*#\s*define\s+TX_RGB_([A-Z0-9_]+)\s+0[xX]([0-9A-Fa-f]{6})[uU]?\b"
rgb = {}
for m in re.finditer(TOKEN_RE, header, re.M):
    rgb[m.group(1)] = int(m.group(2), 16)
for name, value in sorted(guide_tokens.items()):
    macro = name.upper().replace("-", "_")
    if macro not in rgb:
        raise SystemExit("palette.h lacks TX_RGB_%s for guide token %s" % (macro, name))
    want = TUNED.get(name, value)
    if rgb[macro] != want:
        raise SystemExit("TX_RGB_%s is %06X, expected %06X" % (macro, rgb[macro], want))

vga = {}
for m in re.finditer(r"^\s*#\s*define\s+TX_VGA_([A-Z0-9_]+)\s+([^\s/]+)", header, re.M):
    vga[m.group(1)] = m.group(2)
idx = {}
for name, text in vga.items():
    if name == "COLORS":
        continue
    m = re.fullmatch(r"\(?([0-9]+)[uU]?\)?", text)
    if m is None:
        if not text.startswith("TX_VGA_"):
            raise SystemExit("TX_VGA_%s is neither an index nor an alias: %s" % (name, text))
        continue
    n = int(m.group(1))
    if not 0 <= n <= 15:
        raise SystemExit("TX_VGA_%s index %d outside 0-15" % (name, n))
    if n in idx.values():
        raise SystemExit("TX_VGA_%s reuses VGA index %d" % (name, n))
    idx[name] = n
if sorted(idx.values()) != list(range(16)):
    raise SystemExit("TX_VGA_ indices do not cover 0-15 exactly: %r" % sorted(idx.values()))
for token in ("CREAM", "INK", "COPPER", "NAVY", "BORDER_LIGHT", "BORDER_DARK",
              "ACCENT_PAINT", "ACCENT_TASKS"):
    if token not in idx:
        raise SystemExit("token %s has no VGA text index" % token)
    if not re.search(r"\[\s*TX_VGA_%s\s*\]\s*=\s*TX_RGB_%s\b" % (token, token), vga_c):
        raise SystemExit("vga.c DAC table does not load TX_RGB_%s" % token)
if idx["CREAM"] != 0 or idx["INK"] != 7:
    raise SystemExit("cream must be VGA index 0 and ink 7 so attribute 0x07 is ink on cream")

def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)

term_code = strip_comments(term_c)
vga_code = strip_comments(vga_c)
for pattern, where, text in (
    (r"\bvga_fill\s*\(\s*(0[xX][0-9A-Fa-f]+|[0-9]+)", "term.c", term_code),
    (r"\b0[xX]0?7[uU]?\s*,\s*0[xX]0?[fF][uU]?\b", "term.c", term_code),
    (r"#\s*define\s+VGA_(TITLE_|MARK_)?ATTR\s+\(?\s*(0[xX][0-9A-Fa-f]+|[0-9]+)", "vga.c", vga_code),
):
    if re.search(pattern, text):
        raise SystemExit("%s still uses a raw VGA attribute (%s)" % (where, pattern))
for pattern, label, where, text in (
    (r"\bTX_ATTR_TEXT\b", "TX_ATTR_TEXT", "term.c", term_code),
    (r"\bTX_ATTR\s*\(\s*TX_VGA_INK\s*,\s*TX_VGA_CREAM\s*\)", "TX_ATTR(TX_VGA_INK, TX_VGA_CREAM)",
     "term.c", term_code),
    (r"\bTX_ATTR_TEXT\b", "TX_ATTR_TEXT", "vga.c", vga_code),
    (r"\bTX_ATTR_PILL\b", "TX_ATTR_PILL", "vga.c", vga_code),
    (r"\bvga_palette_init\s*\(\s*(void)?\s*\)\s*;", "a vga_palette_init() call", "vga.c", vga_code),
):
    if not re.search(pattern, text):
        raise SystemExit("%s missing %s" % (where, label))

# Every logo path the Makefile names must be the shared docs/assets copy.
make_code = re.sub(r"#[^\n]*", " ", makefile)
logo_refs = re.findall(r"[^\s=:;'\"()]*tanux-logo\.png", make_code)
if not logo_refs:
    raise SystemExit("Makefile splash names no tanux-logo.png")
for ref in logo_refs:
    if not ref.endswith("docs/assets/tanux-logo.png"):
        raise SystemExit("Makefile names a logo other than docs/assets/tanux-logo.png: %s" % ref)
if not re.search(r"mksplash\.py[^\n]*--logo\s+\S", make_code):
    raise SystemExit("Makefile splash rule does not pass --logo to mksplash.py")
if not re.search(r"mksplash\.py[^\n]*--tokens\s+\S", make_code):
    raise SystemExit("Makefile splash does not pass the token table")

blob = splash_dat.read_bytes()
magic, count, width, height, _res, rle_len = struct.unpack_from("<IHHHHI", blob, 0)
if magic != 0x31535854 or width != 320 or height != 200:
    raise SystemExit("splash.dat header is not TXS1 320x200")
if count != 16:
    raise SystemExit("splash palette has %d entries, expected 16" % count)
payload = 16 + count * 3 + rle_len
if payload > 24 * 1024:
    raise SystemExit("splash payload exceeds 24 KiB")
if payload > len(blob):
    raise SystemExit("splash.dat is shorter than its header claims")
# Floppy budget record (x86/docs/RESULTS.md): the payload lives in the
# 48-sector window LBA 836-883 of the 2,880-sector floppy.
print("MEASURE: splash RLE %d B, payload %d B of 24,576 B window (%d B free, %d sectors used of 48)"
      % (rle_len, payload, 24 * 1024 - payload, (payload + 511) // 512))
pal = [tuple(blob[16 + i * 3:19 + i * 3]) for i in range(count)]
def split(v):
    return ((v >> 16) & 0xFF, (v >> 8) & 0xFF, v & 0xFF)
# Entry 2 is the ring and wordmark token: navy since owner answer OQ-12
# (2026-12-24; intended change from ink).
for i, token in enumerate(("CREAM", "COPPER", "NAVY")):
    if pal[i] != split(rgb[token]):
        raise SystemExit("splash palette entry %d is %r, not token %s" % (i, pal[i], token))
print("PASS: palette tokens in palette.h, VGA indices, token attributes, shared logo, splash palette")
PY

if ! command -v "$QEMU" >/dev/null 2>&1; then
    echo "missing emulator: $QEMU" >&2
    exit 1
fi

rm -f "$SERIAL" "$QEMU_LOG" "$MONITOR" "$DUMP"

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
python3 - "$MONITOR" "$SERIAL" "$DUMP" "$ROOT/kernel/palette.h" <<'PY'
import os
import re
import socket
import sys
import time

monitor, serial, dump, header = sys.argv[1:5]

rgb = {}
with open(header, "r", encoding="ascii") as fh:
    for m in re.finditer(r"^#define\s+TX_RGB_([A-Z0-9_]+)\s+0x([0-9A-Fa-f]{6})u?\s*$", fh.read(), re.M):
        v = int(m.group(2), 16)
        rgb[m.group(1)] = ((v >> 16) & 0xFF, (v >> 8) & 0xFF, v & 0xFF)
CREAM = rgb["CREAM"]
INK = rgb["INK"]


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
    if maxval != 255 or len(pixels) < width * height * 3:
        raise SystemExit("short or unsupported PPM %s" % path)
    return width, height, pixels[:width * height * 3]


def close_to(pixel, target, tol):
    return all(abs(pixel[i] - target[i]) <= tol for i in range(3))


if not wait_for("TanuX splash: waiting for key", 10.0):
    raise SystemExit("serial log missing TanuX splash: waiting for key")
sock = connect_monitor(6.0)
try:
    send_monitor(sock, "sendkey spc 30")
finally:
    sock.close()
if not wait_for("TanuX splash: continue", 6.0):
    raise SystemExit("serial log missing TanuX splash: continue")
ready = wait_for("/usr/bin> ", 22.0) or wait_for("tanux> ", 8.0)
if not ready:
    raise SystemExit("neither G-Shell nor kernel shell prompt appeared")
time.sleep(0.5)

sock = connect_monitor(4.0)
try:
    if os.path.exists(dump):
        os.unlink(dump)
    send_monitor(sock, 'screendump "%s"' % dump)
finally:
    sock.close()
if not wait_file(dump, 64, 4.0):
    raise SystemExit("no QEMU screendump of the text console")
width, height, pixels = read_ppm(dump)
if width == 320 and height == 200:
    raise SystemExit("display stayed in 320x200 splash graphics")
total = width * height
cream = ink = black = grey = 0
for off in range(0, total * 3, 3):
    pix = (pixels[off], pixels[off + 1], pixels[off + 2])
    if close_to(pix, CREAM, 12):
        cream += 1
    elif close_to(pix, INK, 14):
        ink += 1
    elif close_to(pix, (0, 0, 0), 8):
        black += 1
    elif close_to(pix, (0xAA, 0xAA, 0xAA), 8):
        grey += 1
if cream * 2 < total:
    raise SystemExit("text console is not a cream field: cream=%d of %d (black=%d grey=%d)"
                     % (cream, total, black, grey))
if ink < 200:
    raise SystemExit("text console shows no ink text: ink=%d" % ink)
if black * 10 > total:
    raise SystemExit("text console still has a black field: black=%d of %d" % (black, total))
print("PASS: text console %dx%d cream=%d ink=%d black=%d grey=%d"
      % (width, height, cream, ink, black, grey))
PY
status=$?
set -e

if [ -n "${qpid:-}" ] && kill -0 "$qpid" 2>/dev/null; then
    kill "$qpid" 2>/dev/null || true
    wait "$qpid" 2>/dev/null || true
fi
qpid=""

if [ "$status" -ne 0 ]; then
    echo "palette QEMU checks failed" >&2
    cat "$SERIAL" >&2 || true
    cat "$QEMU_LOG" >&2 || true
    exit 1
fi

echo "PASS: TanuX PC palette tokens, shared splash logo, cream and ink console"
