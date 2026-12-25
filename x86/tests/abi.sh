#!/bin/sh
# Focused host checks, first two for integration fixes (2026-12-24). No QEMU.
# 1. i386 cdecl: in x86/kernel/sched_switch.S, sched_enter_user must not
#    read %ecx or %edx after a call without writing it first, because
#    the callee may clobber both. A small line checker walks the routine;
#    it is first run on the old buggy sequence (entry kept in %edx across
#    call user_sched_esp) and must reject it, so the checker itself is
#    tested.
# 2. PC gfx.h shim (C-050 / C-051, provisional): build/gfxshim.elf must
#    exist (Makefile compiles x86/tests/gfxshim.c with -Werror and links
#    it against the SDK library), and the GFX_PAL_* tokens must be valid
#    Game Boy row-palette slots 0-7.
# 3. Unchanged c_sdk cfile.c and cblock.c must compile and link against
#    the PC SDK, including malloc. They are not run and not packed:
#    their open flags need a c_sdk change first (docs/PARITY-NOTES.md).
# Writes nothing. Does not touch physical disks or the network.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"

for name in gfxshim cfile cblock; do
    if [ ! -f "$BUILD/$name.elf" ]; then
        echo "missing build output: $BUILD/$name.elf" >&2
        exit 1
    fi
done

python3 - "$ROOT" <<'PY'
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1])
CLOBBER = {"ecx", "edx"}
ALIAS = {"ecx": "ecx", "cx": "ecx", "cl": "ecx", "ch": "ecx",
         "edx": "edx", "dx": "edx", "dl": "edx", "dh": "edx"}


def routine(text, name):
    lines = re.sub(r"/\*.*?\*/", "", text, flags=re.S).splitlines()
    out = []
    inside = False
    for raw in lines:
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if re.match(r"^[A-Za-z_.][\w.]*:$", line):
            if inside:
                break
            inside = line[:-1] == name
            continue
        if inside and not line.startswith("."):
            out.append(line)
    if not out:
        raise SystemExit("routine %s not found" % name)
    return out


def regs(operand):
    return [ALIAS[r] for r in re.findall(r"%([a-z]+)", operand) if r in ALIAS]


def check(body, label):
    clobbered = set()
    for ins in body:
        parts = ins.split(None, 1)
        op = parts[0]
        ops = [o.strip() for o in re.split(r",(?![^(]*\))", parts[1])] if len(parts) > 1 else []
        if op == "call":
            clobbered |= CLOBBER
            continue
        reads, writes = [], []
        if op.startswith("pop"):
            for o in ops:
                (writes if o.startswith("%") else reads).extend(regs(o))
        elif op.startswith("push"):
            for o in ops:
                reads.extend(regs(o))
        elif op.startswith("xor") and len(ops) == 2 and ops[0] == ops[1]:
            writes.extend(regs(ops[1]))
        elif ops:
            for o in ops[:-1]:
                reads.extend(regs(o))
            dest = ops[-1]
            if dest.startswith("%"):
                if not op.startswith("mov"):
                    reads.extend(regs(dest))
                writes.extend(regs(dest))
            else:
                reads.extend(regs(dest))
        for r in reads:
            if r in clobbered:
                return "%s: %%%s read after a call in '%s'" % (label, r, ins)
        clobbered -= set(writes)
    return None


old = """sched_enter_user:
    call    user_sched_entry
    movl    %eax, %edx
    call    user_sched_esp
    pushl   $0x23
    pushl   %eax
    pushfl
    orl     $0x200, (%esp)
    pushl   $0x1B
    pushl   %edx
    iret
"""
if check(routine(old, "sched_enter_user"), "old") is None:
    raise SystemExit("checker failed to reject the old sched_enter_user sequence")

src = (root / "kernel" / "sched_switch.S").read_text(encoding="ascii")
err = check(routine(src, "sched_enter_user"), "sched_switch.S")
if err:
    raise SystemExit("cdecl: " + err)
print("abi: sched_enter_user keeps no caller-clobbered register across a call")

gfx = (root / "sdk" / "include" / "gfx.h").read_text(encoding="ascii")
want = ("GFX_PAL_MOUNTAIN", "GFX_PAL_NAVY", "GFX_PAL_COPPER")
for name in want:
    m = re.search(r"^\s*#\s*define\s+%s\s+(\d+)\b" % name, gfx, re.M)
    if not m:
        raise SystemExit("gfx.h lacks %s" % name)
    if int(m.group(1)) > 7:
        raise SystemExit("%s=%s is not a row palette 0-7" % (name, m.group(1)))
if not re.search(r"\bgfx_area\s*\(", gfx):
    raise SystemExit("gfx.h lacks gfx_area")
print("abi: gfx.h has %s and gfx_area; gfxshim.elf linked" % ", ".join(want))
PY

echo "abi-test passed"
