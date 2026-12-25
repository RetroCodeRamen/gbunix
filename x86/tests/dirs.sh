#!/bin/sh
# Focused QEMU regression for TanuX P3h directory, CWD, and path semantics.
# Boots the floppy image, drives G-Shell over serial with inject-keys.py,
# and requires pwd/ls/cd/cat/mkdir results plus kernel-shell packed listing
# and free-page restore after fallback. C-009c / C-006b: G-Shell starts
# in /home, `ls /` lists no packed program, `ls /usr/bin` still does,
# `cd /etc; ls` lists the three .conf files and bare `cd` returns to
# /home. `/echo x` prints `Command not found` (status 2) while
# `/usr/bin/echo x` runs: /NAME is no launch alias (C-006b).
# C-052: every prompt must show the directory the test is in,
# also one longer than the old 20-character title limit, and a path over
# 28 characters as "..." plus its last 25. C-053: ls output must
# match the column layout. Writes only under x86/build.
# Does not touch physical disks or the network. QEMU is not ThinkPad
# validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
# C-027f P4: kernel `version` line 2 comes from x86/MILESTONE.
PC_VERSION_LINE="PC $(cat "$ROOT/MILESTONE") experimental"; export PC_VERSION_LINE
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/dirs-serial.log"
QEMU_LOG="$BUILD/dirs-qemu.log"
MONITOR="$BUILD/dirs.mon"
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
python3 "$ROOT/tests/inject-keys.py" "$MONITOR" "$SERIAL" dirs "$ROOT/rootfs/motd.txt"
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
need "gsh: free_before "
need "G-Shell ready."
need "/home> "
need "/etc> "
need "/usr/bin> "
need "G-Shell closed."
need "gsh: exit status 0"
need "gsh: fallback to kernel shell"
need "gsh: free_after "
need "shell: ready"
need "tanux> "
need "$PC_VERSION_LINE"

if ! python3 "$ROOT/tests/inject-keys.py" verify-dirs "$SERIAL" "$ROOT/rootfs/motd.txt"; then
    echo "post-command directory serial checks failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "exc: fatal" "$SERIAL"; then
    echo "kernel faulted during directory test" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "G-Shell  /" "$SERIAL"; then
    echo "G-Shell prompt still contains the old title-bar label" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "gsh: missing" "$SERIAL"; then
    echo "packed gsh was missing" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "gsh: load failed" "$SERIAL"; then
    echo "gsh failed to load" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if [ "$inject_status" -ne 0 ]; then
    echo "directory keyboard injection failed" >&2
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
        "free pages did not return after G-Shell fallback: before=%d after=%d"
        % (before, after)
    )
print("PASS: G-Shell free-page restore before=%d after=%d" % (before, after))
PY

echo "PASS: TanuX P3h directories, /home start, ls / without programs, /etc, bare cd, CWD, path-accurate open, child inheritance, mkdir/rmdir, fallback"
echo "----- serial -----"
cat "$SERIAL"
