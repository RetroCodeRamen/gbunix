#!/bin/sh
# Deterministic headless QEMU smoke test for the P1 BIOS image.
# Writes only under x86/build. Does not touch physical disks.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/serial.log"
QEMU_LOG="$BUILD/qemu.log"
QEMU=${QEMU:-qemu-system-i386}

if [ ! -f "$IMG" ]; then
    echo "missing image: $IMG" >&2
    exit 1
fi

if ! command -v "$QEMU" >/dev/null 2>&1; then
    echo "missing emulator: $QEMU" >&2
    exit 1
fi

rm -f "$SERIAL" "$QEMU_LOG"

set +e
timeout -k 2 12 "$QEMU" \
    -machine pc \
    -cpu pentium \
    -m 32 \
    -drive file="$IMG",format=raw,if=floppy \
    -boot a \
    -display none \
    -serial file:"$SERIAL" \
    -monitor none \
    -no-reboot \
    -no-shutdown \
    -device isa-debug-exit,iobase=0xf4,iosize=0x04 \
    >"$QEMU_LOG" 2>&1
status=$?
set -e

# isa-debug-exit status is (value << 1) | 1. Success writes 0x10 -> 33.
# timeout returns 124 if the debug-exit device is unavailable; accept that
# only when the serial transcript is complete.

if [ ! -f "$SERIAL" ]; then
    echo "QEMU produced no serial log" >&2
    cat "$QEMU_LOG" >&2 || true
    exit 1
fi

need() {
    if ! grep -F -q "$1" "$SERIAL"; then
        echo "serial log missing: $1" >&2
        echo "----- serial -----" >&2
        cat "$SERIAL" >&2
        echo "----- qemu -----" >&2
        cat "$QEMU_LOG" >&2 || true
        exit 1
    fi
}

need "GB/UNIX PC 32-bit i386"
need "boot: BIOS floppy -> protected mode"
need "gdt: flat kernel code/data selectors 0x08/0x10"
need "stack: kernel C entry reached"
need "serial: COM1 16550A ready"
need "vga-row0: GB/UNIX PC 32-bit i386"
need "SMOKE:OK"

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if [ "$status" -ne 33 ] && [ "$status" -ne 0 ] && [ "$status" -ne 124 ]; then
    echo "unexpected QEMU exit status $status" >&2
    cat "$QEMU_LOG" >&2 || true
    exit 1
fi

echo "PASS: x86 P1 BIOS boot, protected-mode C entry, VGA and serial smoke"
echo "qemu_status=$status"
echo "----- serial -----"
cat "$SERIAL"
