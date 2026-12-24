#!/bin/sh
# Focused QEMU regression for TanuX P3f G-Shell on the PC build.
# Boots the floppy image, waits for the G-Shell prompt, lists the empty
# /home start directory, then cd / and lists the root (no packed
# programs, C-006b), cats motd.txt, runs echo and chello as child programs,
# checks an unknown command, checks overlay rm/restore of motd.txt, and requires
# exit to return to the kernel shell. Command results are matched
# only in serial text after each command. Writes only under
# x86/build. Does not touch physical disks or the network. QEMU is
# not ThinkPad validation.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
# C-027f P4: kernel `version` line 2 comes from x86/MILESTONE.
PC_VERSION_LINE="PC $(cat "$ROOT/MILESTONE") experimental"; export PC_VERSION_LINE
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/gsh-serial.log"
QEMU_LOG="$BUILD/gsh-qemu.log"
MONITOR="$BUILD/gsh.mon"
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
timeout -k 2 100 "$QEMU" \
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
python3 "$ROOT/tests/inject-keys.py" "$MONITOR" "$SERIAL" gsh "$ROOT/rootfs/motd.txt"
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
need "/> "
need "G-Shell closed."
need "gsh: exit status 0"
need "gsh: fallback to kernel shell"
need "shell: ready"
need "tanux> "
need "$PC_VERSION_LINE"

# Command results must come from text after each G-Shell reprint.
# Boot already prints motd.txt, and readline echoes typed commands, so
# a whole-log search for Welcome/child-echo can pass when those steps fail.
if ! python3 "$ROOT/tests/inject-keys.py" verify-gsh "$SERIAL" "$ROOT/rootfs/motd.txt"; then
    echo "post-command G-Shell serial checks failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if grep -F -q "exc: fatal" "$SERIAL"; then
    echo "kernel faulted during G-Shell test" >&2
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
    echo "G-Shell keyboard injection failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

echo "PASS: TanuX P3f G-Shell prompt, ls, cat, echo/chello children, unknown command, overlay rm/restore, exit to kernel shell"
echo "----- serial -----"
cat "$SERIAL"
