# TanuX native developer SDK

This guide is current for TanuX 0.7.4.x (formerly GB/UNIX; the C header is still called `gbunix.h`). The same application sources also build for the PC edition through its SDK shim: see [SDK on the PC](../x86/docs/SDK-X86.md) and the [contract](../docs/contract/CONTRACT.md) for what is shared. Sections below marked with an older version record when a feature arrived.

Use [gbui.h](sdcc/gbui.h) for standard full-screen application windows, bounded menu items, small modal dialogs, text entry and the [GBUI SDK guide](../docs/GBUI.md); [guidemo.c](sdcc/guidemo.c) is an independently compiled example. The lower-level [ui.h](sdcc/ui.h) retains reusable labels, buttons, pointer session and a 38-byte absolute-path picker. Use [input.h](sdcc/input.h) and [mouse.h](sdcc/mouse.h) for shared foreground input; see the [input contract](../docs/INPUT.md).

The SDK builds SM83 machine code for the Game Boy Color, not host executables or interpreted scripts. See the [ABI](../docs/ABI.md), [architecture](../docs/ARCHITECTURE.md), [memory map](../docs/MEMORY.md) and [historical SDK notes](SDK-HISTORY.md).

## Build and install

Use Python 3, cpp and the dependencies in requirements.txt. For SDCC, use a GBDK toolchain with the SM83 target and sdar. From the repository root:

```sh
python -m pip install -r c_sdk/requirements.txt
python c_sdk/app_sdk.py examples apps
python c_sdk/build_apps.py
python c_sdk/build_sdcc_apps.py --sdcc /path/to/sdcc
python build.py
python -m tools.make_demo_save
python -m tools.make_demo_save --full
```

Compile an independent native application with SDCC:

```c
#include <stdio.h>
int main(void) {
    puts("Hello, TanuX!");
    return 0;
}
```

Save as hello.c and run:

```sh
python c_sdk/sdcc_build.py hello.c hello.gbx --sdcc /path/to/sdcc
python -m tools.save_tool import dist/gbunix-0.7.4.2-demo.sav hello.gbx myhello new.sav --local-bin
python -m tools.save_tool check new.sav
```

Back up existing SRAM and close the emulator before installing a save. Boot with the new save and run myhello. Use --argv for main(int argc,char **argv). Arguments are split on spaces; shell command input is limited to 37 characters. No general quote parsing yet. The --argv startup and sdcc/shell_args.h obtain the launch name and raw argument text only through gb_startup_arg(which,buf) (gbunix.h, jump slot 312F). It copies a stable per-process value into a static 38-byte arena buffer, and the value does not change when the process yields or spawns. No SDK startup code reads kernel WRAM, PIDs or banks. Call gb_startup_arg directly from a non-argv program with your own static buffer (not a stack local; SDCC locals live in CF00–CFFF and are rejected).

## Executable profiles and resource rules

GBX5 images, system-call ABI 6 (development; header byte 14 = 6, stamped by the SDK packers): ordinary native flag 0, compact SDCC flag 1, prelinked pair flag 2, cooperative group leader flag 3. SDCC uses --sdcccall 0 and a compact relocatable image in a bank-local extent in D000–DFFF, with no general heap. Keep large buffers static, and reserve headroom in the 256-byte active stack for kernel calls and interrupts. Size path buffers `GB_PATH_MAX+1` and take other user-visible limits from the SDK header, never a literal 37, 38 or 160: see [shared limits](../docs/contract/SHARED-LIMITS.md) (contract C-044, C-056). For leaders use process_sdk.pack_leader; see ABI and tests for examples. No MMU or isolation from kernel memory.

Use memory.h with mem_info(MEM_STACK_PEAK) for estimated global depth in bytes and mem_info(MEM_STACK_HEADROOM) for the current margin after guard and IRQ allowance. Budget for all nested calls and additional pushes. See [stack contract and measurement](../docs/STACK-SAFETY.md).

The experimental Python C compiler is separate from SDCC. It uses pycparser and emits native SM83 instructions; its integer model is 16-bit modular arithmetic with unsigned relational comparisons, static locals, restricted syntax and no recursion. Use equality to -1 for errors. Its open uses the SDCC flag values (contract C-019) but takes only O_RDONLY (0), O_WRONLY|O_CREAT (5) and O_RDWR|O_CREAT (6); anything else, including the old create value 1, returns -1. Call truncate to replace a file; access modes are not enforced. See SDK-HISTORY.md for exact subset limitations and examples; prefer SDCC for new ordinary C applications.

## Files and devices

SDCC unistd.h provides open/read/write/close/seek/truncate and the raw kernel calls. Raw descriptors are 0–3; libc disk descriptors are 3–6. Test negative returns before using counts; handle short I/O and always close handles. File offsets are bounded and seeks cannot extend EOF. Filename components are at most 11 bytes; ordinary files at most 65,520 bytes. GBUFS v10 has 112 writable records and 47-byte inline files. Query storage_capacity() and storage_used(); actual block capacity depends on cartridge detection.

Use gb_replace(path, data, len) for a complete 0–224 byte write or creation. To detect changes, call gb_replace_if(path, data, len, original, original_len) with the original bytes or GB_ABSENT for a new file. The editor uses this API. Both calls require the 30F9 kernel slot. Check [return values and guarantees](../docs/DURABILITY.md) before reporting success.

File IDs are opaque. Use gb_raw_canwrite() rather than record-number assumptions; writable character devices are not regular files. /dev/null and /dev/zero discard writes; zero reads never reach EOF. Bound device reads. Live /proc nodes and /rom factory view are read-only; ordinary factory-backed paths (including all 59 GBX resources) can be edited. gb_raw_openwrite(path,0) preserves or copies up contents, and mode 1 atomically truncates. gb_raw_create preserves existing content. A raw read-open descriptor for factory bytes cannot be written. gb_unlink, gb_rename, gb_rmdir and gb_restore mutate ordinary namespace entries with a clean journal and appropriate terminal/descriptor ownership. gb_publish(temp,target) journals replacement of a writable or factory target, including a tombstoned original, with all descriptors closed and no active stream/background route. Ordinary writes use AA inline redo, AB bounded block-delta redo (up to 224 modified bytes per commit), or AC staged block promotion/append. A larger write, including a 255-byte raw request, may leave a committed prefix after reset. Use bounded replacement or staged publication for complete file updates. The verified factory-only recovery program may call gb_recovery_reboot() for a non-destructive reboot; ordinary applications are refused.

## Other native services

- stdio.h: partial streams and formatting, not a complete hosted C environment.
- process.h: cooperative spawn, foreground spawn, waitpid, yield, sleep and byte mailboxes; no interrupt-driven preemption. Bound each work unit and yield between units. PIDs are logical 15-bit identities, not bank numbers, and need not be small or consecutive. Walk them with proc_next(after), starting at 0. Admission is variable: spawn returns SPAWN_NODESC (-3) when the descriptor table is full and SPAWN_NOMEM (-4) when no executable bank is free. proc_info(0,PROC_SYS_CAPACITY) reports this build's descriptor storage limit. Collect each child once with waitpid; its zombie holds no bank. Keep PROC_GENERATION with each retained PID and use proc_kill_gen(pid,generation) for delayed termination. The checked entry requires v0.6.5.8.2.6 or a kernel providing 30F6. See [process contracts](../docs/SCHEDULER.md).
- memory.h: allocate/read/write/free banked workspace; banks 2–5 are shared between executables (lowest first) and leases (highest first), never both at once. mem_info(MEM_BANK_OWNER+b) returns the owning PID. Transfer buffers must be in the app arena, counts <=255, and offsets bounded to a 4096-byte bank.
- gbunix.h: console, key, init, color, ROM-reader and session calls. Do not manipulate bank registers directly. G-Shell is a native flag-3 program, not a kernel component.

## System-call IDs and the portable contract (ABI 6)

`c_sdk/syscalls.py` assigns every kernel service a stable logical ID; `gbsys.h` (generated, included by process.h) defines `GB_SYS_<NAME>` for all of them plus `GB_SYSCALL_ABI` and `GB_ENOSYS`. Existing SDK calls (IDs 0–105) still compile to the fixed direct slots at 3000 + 3×ID, unchanged. New services (IDs 107 and up, currently `sys_abi` and `sig_wait`) are ordinary C functions whose `gb.lib` stub loads the ID into A and jumps to the gate at 313E; the stub (5 bytes) is linked only into programs that call it. An ID the running kernel does not dispatch returns `GB_ENOSYS` (-38); use `sys_abi(SYS_ABI_LIMIT)` to check what a kernel provides. After changing the registry run `python -m c_sdk.syscalls --write`; `tools/verify_reference` and `tests/test_abi_gate` fail on stale generated files. The ID, name and C prototype are the portable contract for other targets (the planned native x86 SDK binds the same IDs); GBX images themselves are SM83 code and never run elsewhere. Raw register entries (class `raw`) are SM83 assembly only. Rebuild all factory programs with `python -m tools.rebuild_factory --sdcc PATH`. See [ABI](../docs/ABI.md) and [ABI expansion](../docs/ABI-EXPANSION.md).

## Validation

Run the modules in [tests/README.md](../tests/README.md) with the matching toolchain and PyBoy, by tier with `tools/test_profiles.py` ([tiered validation](../docs/TESTING.md)). Consult [PORTS.md](PORTS.md) for utility provenance. Physical cartridge validation remains outstanding. Compatibility is not frozen until 1.0.

### Supervised restart in 0.6.5.8.3

Use gb_init_switch(INIT_CAN_RESTART,0) to query permission. A zero result allows a configured restart request. Successful INIT_RESTART, INIT_REPLACE and INIT_RECOVER requests never return. Save data first. For replacement pass an absolute path in the active D000–DFFF arena. Only the ready init-selected group root can replace the shell or request recovery. See the [ABI](../docs/ABI.md) for child permissions and [init](../docs/INIT.md) for the reset limit. Programs calling this entry require the 30FC slot.

### Native streams in 0.6.5.9

For filters, read gb_getchar() into an int and test for a negative result before converting to a byte. Write through gb_putc() or libc character output. Direct screen writes bypass redirection. See [cat](sdcc/cat.c) for checked bulk writes and [sort](sdcc/sort.c) for a bounded text filter.

For launchers, see [streams.h](sdcc/streams.h) and [the runner](sdcc/sh.c). shell_args() returns a private copy that survives spawning; HL-based raw entry arguments must still be copied before spawning. For pipelines and redirection use spawn_stage(path,args,foreground), not ordinary spawn_fg or spawn_writer. A successful stream_bind copies the supplied raw descriptors and makes the staged children runnable atomically. Close your own handles and wait for both children. Always cancel and collect any unstarted children on setup failure. See [the ABI](../docs/ABI.md) and [stream limits](../docs/STREAMS.md).

### Short branches in the subset compiler

The host C subset compiler now selects two-byte SM83 JR forms for reachable symbolic JP targets and relocates calls and data pointers in each image. Tests can request compile_file(..., relax=False) to reproduce the original absolute encoding. The independent SDCC toolchain and GBX 4 header remain unchanged.

An array size in this compiler is a number or a sum of numbers, so `char line[GB_TEXT_LINE_MAX+1];` works. Other expressions are refused.

`GB_TEXT_LINE_MAX` is defined once, in [gblimits.h](sdcc/gblimits.h). Programs get it from `<unistd.h>` in both compilers, or from `gbunix.h` with SDCC. Do not include `gblimits.h` directly: the PC SDK does not have it.

## Graphics

Include [gfx.h](sdcc/gfx.h) for the four foreground graphics calls and the shared UI and bitmap routines. The SDCC library links the needed modules into the application. Use static row and tile buffers. [Graphics guide](../docs/GRAPHICS.md) covers ownership, the memory map and a minimal program. The [launcher](sdcc/desk.c) and [icon editor](sdcc/paint.c) are complete examples. Regenerate the landscape and icon header with `python -m tools.desk_art` before rebuilding if the artwork changes.
