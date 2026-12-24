#!/bin/sh
# Deterministic headless QEMU smoke test for the TanuX P2e floppy shell.
# Writes only under x86/build. Does not touch physical disks or the network.
# Terminates only the owned emulator after the serial transcript checks pass.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
# C-027f P4: kernel `version` line 2 comes from x86/MILESTONE.
PC_VERSION_LINE="PC $(cat "$ROOT/MILESTONE") experimental"; export PC_VERSION_LINE
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
SERIAL="$BUILD/serial.log"
QEMU_LOG="$BUILD/qemu.log"
MONITOR="$BUILD/qemu.mon"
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
timeout -k 2 60 "$QEMU" \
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
python3 "$ROOT/tests/inject-keys.py" "$MONITOR" "$SERIAL"
inject_status=$?
set -e

if [ -n "${qpid:-}" ] && kill -0 "$qpid" 2>/dev/null; then
    kill "$qpid" 2>/dev/null || true
    set +e
    wait "$qpid"
    status=$?
    set -e
else
    set +e
    wait "$qpid"
    status=$?
    set -e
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
        echo "----- serial -----" >&2
        cat "$SERIAL" >&2
        echo "----- qemu -----" >&2
        cat "$QEMU_LOG" >&2 || true
        exit 1
    fi
}

need "TanuX PC 32-bit i386"
need "boot: BIOS floppy -> protected mode"
need "gdt: early flat kernel code/data selectors 0x08/0x10"
need "stack: kernel C entry reached"
need "serial: COM1 16550A ready"
need "mmap: e820 entries "
need "pmm: free_pages "
need "pmm: selftest ok"
need "paging: identity map supervisor-only (no PSE/PAE)"
need "paging: cr3 0x"
need "overhead_pages "
need "paging: free_before "
need "free_after "
need "paging: selftest ok"
need "paging: CR0.PG enabled"
need "gdt: user selectors 0x1B/0x23 and TSS 0x28 loaded"
need "idt: 256 protected-mode gates loaded"
need "pic: remapped IRQ0-15 to 0x20-0x2F"
need "irq: PIT 100 Hz and PS/2 keyboard unmasked"
need "pit: ticks observed"
need "exc: raising breakpoint"
need "exc: breakpoint handled"
need "user: entering ring 3 probe"
need "user: returning service ok"
need "user: unknown op error ok"
need "user: ring3 resume confirmed"
need "user: trap returned to kernel"
need "user: probe ok (returning+terminal ring3 diagnostic only)"
need "uctx: memory owned"
need "uctx: invalid entry rejected"
need "uctx: invalid stack rejected"
need "uctx: explicit exit ok"
need "uctx: repeat cleanup ok"
need "uctx: fault recovered"
need "uctx: fault cleanup ok"
need "uctx: repeat cycles ok"
need "uctx: ok (bounded disposable user context only)"
need "vga-row0: TanuX PC 32-bit i386"
need "shell: ready"
need "tanux> "
need "commands: help echo clear mem uptime version ls cat run gsh reboot shutdown"
need "hello p2c"
need "mem: e820 entries "
need "mem: map available"
need "mem: free_pages "
need "uptime: ticks "
need "uint32 wrap"
need "TanuX $(cat "$ROOT/../VERSION")"
need "$PC_VERSION_LINE"
need "mem: paging on"
need "mem: page_tables "
need "mem: paging_overhead "
need "unknown command"
need "edit-ok"
need "UCASE1"

if grep -F -q "SMOKE:FAIL" "$SERIAL"; then
    echo "kernel reported SMOKE:FAIL" >&2
    cat "$SERIAL" >&2
    exit 1
fi

if [ "$inject_status" -ne 0 ]; then
    echo "shell keyboard injection failed" >&2
    cat "$SERIAL" >&2
    exit 1
fi

# Success no longer uses isa-debug-exit. Accept normal kill/timeout statuses
# after a complete transcript; reject the old smoke-fail exit (35).
if [ "$status" -eq 35 ]; then
    echo "QEMU exited with smoke-fail status $status" >&2
    cat "$QEMU_LOG" >&2 || true
    exit 1
fi

echo "PASS: TanuX P2e BIOS boot, paging, returning user probe, disposable context, allocator, IRQ path, interactive shell"
echo "qemu_status=$status"
echo "----- serial -----"
cat "$SERIAL"
