#!/bin/sh
# Boot the TanuX P1d floppy in QEMU at 16/32/64 MiB and require distinct
# E820-derived free-page counts. Writes only under x86/build. Kills the
# owned emulator after allocator lines; does not drive the interactive shell.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"
IMG="$BUILD/gbunix.img"
QEMU=${QEMU:-qemu-system-i386}

if [ ! -f "$IMG" ]; then
    echo "missing image: $IMG" >&2
    exit 1
fi

if ! command -v "$QEMU" >/dev/null 2>&1; then
    echo "missing emulator: $QEMU" >&2
    exit 1
fi

boot_and_count() {
    mem=$1
    serial="$BUILD/serial-m${mem}.log"
    qemu_log="$BUILD/qemu-m${mem}.log"
    monitor="$BUILD/qemu-m${mem}.mon"

    rm -f "$serial" "$qemu_log" "$monitor"

    set +e
    timeout -k 2 12 "$QEMU" \
        -machine pc \
        -cpu pentium \
        -m "$mem" \
        -drive file="$IMG",format=raw,if=floppy \
        -boot a \
        -display none \
        -serial file:"$serial" \
        -monitor unix:"$monitor",server,nowait \
        -no-reboot \
        -no-shutdown \
        >"$qemu_log" 2>&1 &
    qpid=$!
    set -e

    set +e
    python3 - "$serial" <<'PY'
import sys, time
path = sys.argv[1]
deadline = time.time() + 10.0
need = ("mmap: e820 entries ", "pmm: free_pages ", "pmm: selftest ok")
while time.time() < deadline:
    try:
        text = open(path, "r", encoding="utf-8", errors="replace").read()
    except FileNotFoundError:
        text = ""
    if all(item in text for item in need):
        raise SystemExit(0)
    time.sleep(0.05)
raise SystemExit("kernel did not report E820/allocator lines")
PY
    wait_status=$?
    kill "$qpid" 2>/dev/null || true
    wait "$qpid" 2>/dev/null || true
    set -e
    rm -f "$monitor"

    if [ "$wait_status" -ne 0 ]; then
        echo "QEMU -m $mem did not report memory discovery" >&2
        cat "$serial" >&2 || true
        cat "$qemu_log" >&2 || true
        exit 1
    fi

    if grep -F -q "mmap: e820 unavailable" "$serial"; then
        echo "QEMU -m $mem fell back from E820" >&2
        cat "$serial" >&2
        exit 1
    fi
    if grep -F -q "SMOKE:FAIL" "$serial"; then
        echo "kernel reported SMOKE:FAIL at -m $mem" >&2
        cat "$serial" >&2
        exit 1
    fi

    pages=$(python3 - "$serial" <<'PY'
import sys, re
text = open(sys.argv[1], "r", encoding="utf-8", errors="replace").read()
match = re.search(r"pmm: free_pages ([0-9]+)", text)
if not match:
    raise SystemExit("missing free_pages count")
print(match.group(1))
PY
)
    echo "$pages"
}

pages16=$(boot_and_count 16)
pages32=$(boot_and_count 32)
pages64=$(boot_and_count 64)

if [ "$pages16" -le 0 ] || [ "$pages32" -le 0 ] || [ "$pages64" -le 0 ]; then
    echo "expected nonzero free-page counts" >&2
    exit 1
fi

if [ "$pages16" -eq "$pages32" ] || [ "$pages32" -eq "$pages64" ] || [ "$pages16" -eq "$pages64" ]; then
    echo "free-page counts were not distinct: 16=$pages16 32=$pages32 64=$pages64" >&2
    exit 1
fi

if [ "$pages16" -ge "$pages32" ] || [ "$pages32" -ge "$pages64" ]; then
    echo "free-page counts did not increase with RAM: 16=$pages16 32=$pages32 64=$pages64" >&2
    exit 1
fi

echo "PASS: TanuX P1d E820 free pages 16MiB=$pages16 32MiB=$pages32 64MiB=$pages64"
