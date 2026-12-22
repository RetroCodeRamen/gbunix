#!/bin/sh
# Boot the TanuX P2f floppy in QEMU at 16/32/64 MiB and require distinct
# E820-derived free-page counts plus exact paging overhead with no leaks.
# Writes only under x86/build. Kills the owned emulator after paging lines;
# does not drive the interactive shell.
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

boot_and_measure() {
    mem=$1
    serial="$BUILD/serial-m${mem}.log"
    qemu_log="$BUILD/qemu-m${mem}.log"
    monitor="$BUILD/qemu-m${mem}.mon"

    rm -f "$serial" "$qemu_log" "$monitor"

    set +e
    timeout -k 2 30 "$QEMU" \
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
    python3 - "$monitor" "$serial" <<'PY'
import socket, sys, time
monitor, path = sys.argv[1], sys.argv[2]

def text():
    try:
        return open(path, "r", encoding="utf-8", errors="replace").read()
    except FileNotFoundError:
        return ""

def wait_for(needle, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if needle in text():
            return True
        time.sleep(0.05)
    return False

def connect_monitor(sock_path, timeout):
    deadline = time.time() + timeout
    last_err = None
    while time.time() < deadline:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.connect(sock_path)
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

if "TanuX splash: continue" not in text():
    if not wait_for("TanuX splash: waiting for key", 8.0):
        raise SystemExit("splash did not wait for a key")
    sock = connect_monitor(monitor, 4.0)
    try:
        sock.sendall(b"sendkey spc 30\n")
        time.sleep(0.08)
    finally:
        sock.close()
    if not wait_for("TanuX splash: continue", 4.0):
        raise SystemExit("splash did not continue after key")

deadline = time.time() + 10.0
need = (
    "mmap: e820 entries ",
    "pmm: free_pages ",
    "pmm: selftest ok",
    "paging: selftest ok",
    "paging: CR0.PG enabled",
)
while time.time() < deadline:
    blob = text()
    if all(item in blob for item in need):
        raise SystemExit(0)
    time.sleep(0.05)
raise SystemExit("kernel did not report E820/allocator/paging lines")
PY
    wait_status=$?
    kill "$qpid" 2>/dev/null || true
    wait "$qpid" 2>/dev/null || true
    set -e
    rm -f "$monitor"

    if [ "$wait_status" -ne 0 ]; then
        echo "QEMU -m $mem did not report memory/paging discovery" >&2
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

    python3 - "$serial" "$mem" <<'PY'
import sys, re
text = open(sys.argv[1], "r", encoding="utf-8", errors="replace").read()
mem = sys.argv[2]

def one(pattern, label):
    match = re.search(pattern, text)
    if not match:
        raise SystemExit("missing %s at -m %s" % (label, mem))
    return int(match.group(1))

# First pmm free_pages line is pre-paging (post PMM selftest reprint matches).
pmm_pages = one(r"pmm: free_pages ([0-9]+) max_phys", "pmm free_pages")
tables = one(r"paging: cr3 0x[0-9a-f]+ tables ([0-9]+) overhead_pages", "tables")
overhead = one(r"overhead_pages ([0-9]+)", "overhead")
before = one(r"paging: free_before ([0-9]+) free_after", "free_before")
after = one(r"free_after ([0-9]+)", "free_after")

if overhead != 1 + tables:
    raise SystemExit(
        "overhead != 1+tables at -m %s: overhead=%s tables=%s"
        % (mem, overhead, tables)
    )
if before != pmm_pages:
    raise SystemExit(
        "free_before != pmm free_pages at -m %s: before=%s pmm=%s"
        % (mem, before, pmm_pages)
    )
if after + overhead != before:
    raise SystemExit(
        "paging leak/mismatch at -m %s: before=%s after=%s overhead=%s"
        % (mem, before, after, overhead)
    )
if tables <= 0 or overhead <= 0:
    raise SystemExit("non-positive paging overhead at -m %s" % mem)

# Final post-selftest free_pages must match free_after (no leak).
final_pages = [
    int(m.group(1))
    for m in re.finditer(r"^pmm: free_pages ([0-9]+)$", text, re.M)
]
if not final_pages:
    raise SystemExit("missing post-paging pmm free_pages line at -m %s" % mem)
if final_pages[-1] != after:
    raise SystemExit(
        "post-paging free_pages leak at -m %s: line=%s after=%s"
        % (mem, final_pages[-1], after)
    )

print("%s %s %s %s" % (after, before, overhead, tables))
PY
}

measure16=$(boot_and_measure 16)
measure32=$(boot_and_measure 32)
measure64=$(boot_and_measure 64)

pages16=$(echo "$measure16" | awk '{print $1}')
pages32=$(echo "$measure32" | awk '{print $1}')
pages64=$(echo "$measure64" | awk '{print $1}')
before16=$(echo "$measure16" | awk '{print $2}')
before32=$(echo "$measure32" | awk '{print $2}')
before64=$(echo "$measure64" | awk '{print $2}')
over16=$(echo "$measure16" | awk '{print $3}')
over32=$(echo "$measure32" | awk '{print $3}')
over64=$(echo "$measure64" | awk '{print $3}')
tables16=$(echo "$measure16" | awk '{print $4}')
tables32=$(echo "$measure32" | awk '{print $4}')
tables64=$(echo "$measure64" | awk '{print $4}')

if [ "$pages16" -le 0 ] || [ "$pages32" -le 0 ] || [ "$pages64" -le 0 ]; then
    echo "expected nonzero free-page counts after paging" >&2
    exit 1
fi

if [ "$before16" -eq "$before32" ] || [ "$before32" -eq "$before64" ] || [ "$before16" -eq "$before64" ]; then
    echo "pre-paging free-page counts were not distinct: 16=$before16 32=$before32 64=$before64" >&2
    exit 1
fi

if [ "$before16" -ge "$before32" ] || [ "$before32" -ge "$before64" ]; then
    echo "pre-paging free-page counts did not increase with RAM: 16=$before16 32=$before32 64=$before64" >&2
    exit 1
fi

if [ "$pages16" -ge "$pages32" ] || [ "$pages32" -ge "$pages64" ]; then
    echo "post-paging free-page counts did not increase with RAM: 16=$pages16 32=$pages32 64=$pages64" >&2
    exit 1
fi

if [ "$tables16" -ge "$tables32" ] || [ "$tables32" -ge "$tables64" ]; then
    echo "page-table counts did not increase with RAM: 16=$tables16 32=$tables32 64=$tables64" >&2
    exit 1
fi

if [ "$over16" -ge "$over32" ] || [ "$over32" -ge "$over64" ]; then
    echo "paging overhead did not increase with RAM: 16=$over16 32=$over32 64=$over64" >&2
    exit 1
fi

echo "PASS: TanuX P2f paging overhead 16MiB=pages:$pages16/before:$before16/overhead:$over16/tables:$tables16 32MiB=pages:$pages32/before:$before32/overhead:$over32/tables:$tables32 64MiB=pages:$pages64/before:$before64/overhead:$over64/tables:$tables64"
