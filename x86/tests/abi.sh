#!/bin/sh
# Focused host checks, first two for integration fixes (2026-12-24). No QEMU.
# 1. i386 cdecl: in x86/kernel/sched_switch.S, sched_enter_user must not
#    read %ecx or %edx after a call without writing it first, because
#    the callee may clobber both. A small line checker walks the routine;
#    it is first run on the old buggy sequence (entry kept in %edx across
#    call user_sched_esp) and must reject it, so the checker itself is
#    tested.
# 2. PC gfx.h (C-050, C-051): every GFX_* constant must equal the shared
#    c_sdk/sdcc/gfx.h, and build/gfxshim.elf must exist (Makefile compiles
#    x86/tests/gfxshim.c with -Werror and links it with the SDK library).
#    hwtest checks the values gfx_area returns. The constants of input.h
#    (C-033), ui.h and gbui.h (C-022) must equal c_sdk/sdcc in the same way.
# 3. Unchanged c_sdk cfile.c, cblock.c and paint.c must compile and link
#    against the PC SDK. They are not run and not packed: the first two
#    need a c_sdk change first (docs/PARITY-NOTES.md), paint is a later
#    step.
# 4. Limits (C-044, C-056): the PC SDK constants must agree with the
#    kernel's own limits, and keep the rules of
#    docs/contract/SHARED-LIMITS.md and x86/docs/PLATFORM-DIFFERENCES.md,
#    "Shared limits". A larger header value without the kernel change
#    fails here.
# Writes nothing. Does not touch physical disks or the network.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD="$ROOT/build"

for name in gfxshim cfile cblock paint; do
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

def constants(path, names=r"GFX_[A-Z_]+"):
    text = path.read_text(encoding="utf-8")
    found = dict(re.findall(r"^#define\s+(%s)\s+(\w+)" % names, text, re.M))
    found.pop("GFX_H", None)
    def value(name):
        return int(found[name]) if found[name].isdigit() else value(found[name])
    return {name: value(name) for name in found}


shared = constants(root.parent / "c_sdk" / "sdcc" / "gfx.h")
pc = constants(root / "sdk" / "include" / "gfx.h")
if not {"GFX_AREA_W", "GFX_AREA_ROWS", "GFX_PAL_NAVY", "GFX_TILE"} <= set(shared):
    raise SystemExit("cannot read the shared gfx.h: %r" % sorted(shared))
if pc != shared:
    raise SystemExit("PC gfx.h differs from c_sdk/sdcc/gfx.h: %r"
                     % sorted(set(pc.items()) ^ set(shared.items())))
print("abi: %d gfx.h constants equal the shared header; gfxshim.elf linked" % len(pc))

INPUT = r"GB_(?:INPUT|POINTER|KEY)_[A-Z_]+"
shared = constants(root.parent / "c_sdk" / "sdcc" / "input.h", INPUT)
pc = constants(root / "sdk" / "include" / "input.h", INPUT)
if not {"GB_INPUT_POINTER", "GB_POINTER_MENU", "GB_KEY_CANCEL"} <= set(shared):
    raise SystemExit("cannot read the shared input.h: %r" % sorted(shared))
if pc != shared:
    raise SystemExit("PC input.h differs from c_sdk/sdcc/input.h: %r"
                     % sorted(set(pc.items()) ^ set(shared.items())))
print("abi: %d input.h constants equal the shared header" % len(pc))


def gbui_constants(folder):
    """The UI_ and GBUI_ values as written, without the C-056 limits, which
    each edition may choose."""
    text = "".join((folder / name).read_text(encoding="utf-8")
                   for name in ("ui.h", "gbui.h"))
    found = dict(re.findall(r"^#define\s+((?:UI|GBUI)_[A-Z_]+)\s+(\S+)", text, re.M))
    for name in ("GBUI_PREVIEW_MAX", "UI_PICKER_PAGES"):
        found.pop(name, None)
    return found


shared = gbui_constants(root.parent / "c_sdk" / "sdcc")
pc = gbui_constants(root / "sdk" / "include")
if not {"UI_ACTIVE", "GBUI_CANCEL", "GBUI_ENTER_TILE"} <= set(shared):
    raise SystemExit("cannot read the shared ui.h and gbui.h: %r" % sorted(shared))
if pc != shared:
    raise SystemExit("PC ui.h or gbui.h differs from c_sdk/sdcc: %r"
                     % sorted(set(pc.items()) ^ set(shared.items())))
print("abi: %d ui.h and gbui.h constants equal the shared headers" % len(pc))


def limits(*paths):
    """Look up plain-number and alias #defines in these files by name."""
    found = {}
    for path in paths:
        text = (root / path).read_text(encoding="utf-8")
        found.update(re.findall(r"^#define\s+(\w+)\s+(\w+)", text, re.M))

    def value(name):
        if name not in found:
            raise SystemExit("limit %s is not defined in %r" % (name, paths))
        number = re.fullmatch(r"(\d+)[uU]?", found[name])
        return int(number.group(1)) if number else value(found[name])
    return value


sdk = limits("sdk/include/gbunix.h", "sdk/include/unistd.h",
             "sdk/include/ui.h", "sdk/include/gbui.h")
kernel = limits("kernel/gshsvc.h", "kernel/syscall.h", "kernel/ns.h",
                "kernel/overlay.h", "kernel/user_ctx.h")
# SDK name, bytes the kernel adds for the NUL, kernel name
for name, extra, kname in (
        ("GB_LINE_MAX", 0, "CONSOLE_LINE_MAX"),
        ("GB_PATH_MAX", 1, "SYS_PATH_MAX"),
        ("GB_PATH_MAX", 1, "NS_PATH_MAX"),
        ("GB_PATH_MAX", 1, "OV_PATH_MAX"),
        ("GB_PATH_MAX", 1, "USER_CWD_BYTES"),
        ("GB_START_MAX", 1, "SYS_SPAWN_PATH_MAX"),
        ("GB_ARG_MAX", 0, "SYS_SPAWN_ARGV_MAX"),
        ("GB_NAME_MAX", 0, "OV_NAME_MAX"),
        ("GB_REPLACE_MAX", 0, "OV_REPLACE_MAX")):
    if sdk(name) + extra != kernel(kname):
        raise SystemExit("limits: %s is %d but kernel %s is %d"
                         % (name, sdk(name), kname, kernel(kname)))
for ok, rule in (
        (sdk("GB_START_MAX") == sdk("GB_PATH_MAX") == sdk("GB_LINE_MAX"),
         "GB_START_MAX, GB_PATH_MAX and GB_LINE_MAX must be equal"),
        (sdk("UI_PATH_MAX") == sdk("GB_PATH_MAX"),
         "UI_PATH_MAX must be GB_PATH_MAX"),
        (sdk("GB_PATH_MAX") <= 254, "GB_PATH_MAX must be at most 254"),
        (69 <= sdk("GBUI_PREVIEW_MAX") <= 255,
         "GBUI_PREVIEW_MAX must be 69 to 255"),
        (sdk("GB_TEXT_MAX") <= sdk("GB_REPLACE_MAX"),
         "GB_TEXT_MAX must not pass GB_REPLACE_MAX"),
        (sdk("SORT_LINES_MAX") <= 255, "SORT_LINES_MAX must be at most 255"),
        (sdk("GB_TEXT_LINE_MAX") < sdk("SORT_BYTES_MAX"),
         "GB_TEXT_LINE_MAX must be below SORT_BYTES_MAX"),
        (min(sdk("LS_MAX"), sdk("PG_STDIN_MAX"), sdk("UI_PICKER_PAGES")) > 0,
         "LS_MAX, PG_STDIN_MAX and UI_PICKER_PAGES must be positive")):
    if not ok:
        raise SystemExit("limits: " + rule)
print("abi: SDK limits agree with the kernel and keep the C-056 rules")
PY

echo "abi-test passed"
