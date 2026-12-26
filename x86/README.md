# TanuX PC — native i386 development

Development worktree: v11-auto-x86-roadmap-10 (P3f G-Shell on the P3e foundation).
Base qualified P2b commit: a6b2504. Qualified P2a reference: 681153e.
Qualified P1d reference: 539ebcc.
Initial qualified GBC reference: c5c32b9. The GBC ABI extension is in a
separate worktree and must not be overwritten. See docs/PORTABILITY-PC-DOCK.md
and docs/ABI.md.

TanuX is the shared project identity; this tree is the native 32-bit PC edition. Historical GB/UNIX identifiers are preserved.
The floppy image path stays `x86/build/gbunix.img` for this checkpoint.

## Implementation slice: P0/P1/P2a/P2b/P2c/P2d/P2e/P2f/P3a/P3b/P3c/P3d/P3e/P3f/P3g/P3h/P3i/P4b

Build a native 32-bit BIOS-bootable PC foundation, initially for QEMU i386,
with the IBM ThinkPad 380ED as the eventual physical target. Use freestanding
C and x86 assembly; do not implement a host OS simulation. Use existing
GCC/binutils if appropriate, verify generated 32-bit code and avoid host libc.
If a cross compiler is necessary, report rather than silently installing it.

Acceptance:
- Repeatable make/build command producing a bootable image confined to x86/.
- BIOS boot in QEMU, protected-mode entry, valid GDT, stack and C kernel entry.
- VGA text greeting and serial diagnostic log; deterministic headless smoke test.
- P1b: protected-mode IDT, remapped 8259 PIC, PIT ticks, interrupt-driven
  PS/2 keyboard with a bounded queue, and a breakpoint exception path.
- P1c: bounded BIOS INT 15h E820 map in real-mode stage2, INT 12h
  fallback, and a checked physical page allocator. P1c tests passed.
- P1d: interactive keyboard-driven shell on the 1.44 MB BIOS floppy image in
  QEMU (independent clean build and shell verification passed).
- P2a: classic i386 paging groundwork — PMM-backed page directory/tables,
  explicit identity-map policy (kernel, boot map, stack, VGA, managed RAM),
  page zero unmapped where safe, no PSE/PAE or `invlpg` assumptions, CR3
  load and CR0.PG enable, bounded page-map selftest, deterministic QEMU
  16/32/64 MiB overhead/no-leak checks; preserve PIT/keyboard/VGA/serial/
  shell and P1d coverage.
- P2b: kernel-owned user descriptors and TSS with valid ring-0 stack;
  controlled single ring-3 diagnostic on isolated user pages only; intentional
  trap/return with register/stack checks; focused QEMU userprobe regression;
  shell continuity. Not complete process isolation, scheduling, or a general
  syscall ABI; no arbitrary app loader.
- P2c: safe returning privilege-changing interrupt path for one controlled
  ring-3 diagnostic; save/restore user selectors, GP regs, flags and hardware
  frame; deterministic returning test service (no pointer args, no public
  syscall numbering); unknown diagnostic op returns explicit error; user stub
  exits via the existing terminal probe; gate scoped to armed diagnostic;
  supervisor-only kernel maps; no page leak; focused QEMU ring3-return and
  register/error checks. Retain P2b terminal path. Pending coordinator
  qualification.
- P2d: one bounded disposable user context; owned code/stack pages;
  validated entry and stack ranges; lifetime from create through explicit
  exit or ring-3 fault; cleanup that revokes user bits and frees pages;
  memory-ownership, live second-create reject, sequential second-context
  isolation, kernel-read fault, relaunch-after-fault, and repeat-cleanup
  checks; focused QEMU `userctx` regression; shell continuity. No public
  syscall IDs, general ABI, scheduler, or loader. Pending coordinator
  qualification.
- P2e: one kernel-internal process identity for that context; logical
  PID 2, parent PID 1, session generation, ready/running/exited/faulted
  state; pages freed immediately on exit or fault; identity retained until
  matching collect; unreaped create rejected; focused QEMU `userident`
  regression; shell continuity. No public ABI, process table, waitpid
  from user, scheduler, or loader. Pending coordinator qualification.
- P2f: one bounded kernel-internal 4-slot console descriptor table for
  that identity; fd 0 stdin, fd 1 stdout, fd 2 stderr, fd 3 closed;
  owned by PID+generation; live token write; close on exit/fault before
  zombie; fresh table after collect; focused QEMU `userfd` regression;
  shell continuity. No public ABI, filesystem, files, waitpid from user,
  blocking stdin, scheduler, or loader. Pending coordinator qualification.
- P3a: raise the kernel load window to at most 160 sectors through stage2
  (stage2 at most 8 sectors); pack `x86/rootfs/` into a documented
  read-only ramdisk at a fixed LBA after the kernel; stage2 INT 13h load
  into conventional memory (at most 320 KiB); kernel magic/CRC validation,
  copy above 1 MiB into PMM-owned pages, and disable with a clear message
  on bad magic or CRC while still reaching the shell; kernel builtins
  `ls` and `cat`; ship `README.TXT` and `motd.txt`; focused QEMU
  `ramdisk.sh` for listing, cat, CRC reject, and free-page accounting.
  `version` reports `TanuX PC P3a`. No public syscall ABI, i386 loader,
  or G-Shell launch in this slice. Pending coordinator qualification.
- P3b: first public x86 syscall gate at `int 0x80` (DPL 3); EAX call
  number, EBX/ECX/EDX args, EAX result, negative errors; `exit`,
  `read`, `write`, read-only ramdisk `open`, `close`, and `readdir`;
  user pointer/length checks against owned pages; P2f table grown to
  8 BSS slots; blocking line-buffered stdin; focused QEMU
  `syscall.sh`. `version` may report `TanuX PC P3b`. Vector `0x30`
  and P2c–P2f tests stay. No i386 loader or G-Shell launch. Pending
  coordinator qualification.
- P3c: architecture-tagged i386 GBX container, ramdisk loader,
  host-built `hello`/`fault` packed into the rootfs, kernel-shell
  `run NAME [ARGS]`, argc/argv on the user stack, SM83 GBX reject,
  focused QEMU `loader.sh`. `version` may report `TanuX PC P3c`.
  G-Shell is not launched. Pending coordinator qualification.
- P3d: i386 C SDK under `x86/sdk/` with crt0, P3b syscall stubs, a
  `gbunix.h`-compatible library, and a freestanding libc subset;
  unchanged `chello`/`echo`/`cat` sources compiled with include-path
  shims and packed into the ramdisk; focused QEMU `sdkapps.sh` for
  exact output and free-page restore. `version` may report
  `TanuX PC P3d`. G-Shell is not launched. Pending coordinator
  qualification.
- P3e: four-slot BSS process table; public `getpid`, `spawn(path, argv)`,
  and `wait(pid)`; child runs to completion while the parent waits;
  console descriptors 0–2; SDK mappings of G-Shell spawn/wait/getpid;
  packed `spawn` and `nest`; focused QEMU `spawn.sh`. `version` may
  report `TanuX PC P3e`. G-Shell is not launched. Pending coordinator
  qualification.
- P3f: unchanged `c_sdk/sdcc/gsh.c` built with the i386 SDK and packed
  as `gsh`; public console, path, process, and read-only filesystem
  calls used by G-Shell; boot runs `/gsh` as PID 2 after diagnostics;
  missing, unloadable, faulted, or exited G-Shell prints why and falls
  back to the kernel shell. Focused QEMU `gsh.sh`. `version` may report
  `TanuX PC P3f`. Pending coordinator qualification.
- P3g: real-mode TanuX boot splash before kernel diagnostics and
  G-Shell; VGA mode 13h, palette from the C-043 tokens in
  `x86/kernel/palette.h`, the shared `docs/assets/tanux-logo.png`
  (2026-12-24; the old `x86/assets/tanux-logo.png` was removed), `PRESS ANY KEY`,
  INT 16h or COM1 continue, restore text mode 03h. Focused QEMU
  `splash.sh`; token console and splash palette: `palette.sh`.
  `version` may report `TanuX PC P3g`. ThinkPad 380ED mode 13h is
  expected to work and is not yet physically validated. Pending
  coordinator qualification.
- P3h: synthesized read-only directories over the packed ramdisk,
  per-process CWD, path-accurate `open`/`resolve`, and child CWD
  inheritance. Focused QEMU `dirs.sh`. `version` may report
  `TanuX PC P3h`. Pending coordinator qualification.
- P3i: G-Shell prompt `/usr/bin> ` (now the current directory, such as
  `/home> `, C-052), Game Boy console API on VGA,
  process snapshot, and packed text/tile apps from unchanged
  `c_sdk/sdcc` sources. Focused QEMU `textapps.sh`.
  Pending coordinator qualification.
- P4b: writable RAM overlay on the read-only ramdisk, G-Shell
  `rm`/`rename`/`mkdir`, and packed `edit`/`copy`/`filecopy`/`sh`.
  Focused QEMU `writefs.sh`. Pending coordinator qualification.
- P4f3: fast floppy mode. A clean shutdown or reboot saves changed files
  to the boot floppy and the next boot loads them. Focused QEMU
  `persist.sh`. Pending coordinator qualification.
- Pipes: `A | B` in G-Shell and `sh` as in `docs/STREAMS.md`, and packed
  `topworker`. Focused QEMU `pipes.sh`. Pending coordinator qualification.
- Clear architecture and boot documentation, including how to reproduce.
- Prefer existing toolchain and 32-bit legacy BIOS hardware; no UEFI dependency.
- No writes to physical disks; image files only.
- Do not claim physical ThinkPad validation from QEMU.

## Compatibility

Audit shared SDK semantics, types, errors, process and file behavior; identify
the boundary between platform-independent semantic IDs and machine-specific
calling sequences. Do not freeze the current GBC jump-table addresses or
duplicate the evolving ABI registry. Keep the initial PC boot layer independent
of the final ABI implementation. Source portability comes before GBX
compatibility; do not pretend SM83 binaries run natively on i386.

## Parity with the Game Boy edition

Every application source in `c_sdk/sdcc/`, as of 2026-12-25. The PC builds
these files unchanged (C-002). Libraries and headers are not listed. The
`c_sdk/ports/` and `c_sdk/examples/` programs, and more detail, are in
[docs/PARITY-NOTES.md](docs/PARITY-NOTES.md).

**Running** means packed on the floppy and usable. **Not applicable** means
a diagnostic for Game Boy hardware. **Remaining** means still to do.

| Source | Program | PC status |
|---|---|---|
| `args.c` | `sdargs` | Running |
| `cat.c` | `cat` | Running |
| `copy.c` | `sdcp` | Running, also packed as `copy` |
| `desk.c` | `desk` | Running. Everything in its menus opens |
| `diagdisk.c` | `diagdisk` | Not applicable: SD card diagnostic |
| `diagfs.c` | `diagfs` | Not applicable: helper of the Game Boy hardware tests |
| `diagpeer.c` | `diagpeer` | Not applicable: helper of the Game Boy hardware tests |
| `diagsram.c` | `diagsram` | Not applicable: cartridge mapper and SRAM diagnostic |
| `echo.c` | `echo` | Running |
| `edit.c` | `edit` | Running |
| `filecopy.c` | `filecopy` | Running |
| `fileops.c` | `fileops` | Running; started by Files |
| `files.c` | `files` | Running; Places in Desk. There is no `/proc` yet, so Processes shows `Unavailable` |
| `fileview.c` | `fileview` | Running; started by Files. **Remaining**: Run for PC programs, which needs a change in this source |
| `formattest.c` | `sdfmt` | Running |
| `gbtop.c` | `gbtop` | Running; Tasks in Desk |
| `gbtop_worker.c` | `topworker` | Running |
| `gsh.c` | `gsh` | Running |
| `guidemo.c` | `guidemo` | Running |
| `hello.c` | `sdhello` | Running |
| `hwtest.c` | `hwtest` | Not applicable: tests Game Boy hardware. The PC has its own `hwtest` (C-100) |
| `initialized.c` | `sddata` | Running |
| `install.c` | `install` | **Remaining**: needs `gb_publish` |
| `ls.c` | `ls` | Running |
| `notes.c` | `notes` | Running |
| `notesmenu.c` | `notesmenu` | Running; started by Notes |
| `paint.c` | `paint` | Running |
| `pg.c` | `pg` | **Remaining**: the PC still has its own `pg` |
| `procdemo.c` | `procdemo` | **Remaining**: packed, but the PC has no mailbox calls yet |
| `proc_peer.c` | `proc_peer` | **Remaining**: packed, but expects the Game Boy PIDs |
| `proc_root.c` | `proc_root` | **Remaining**: packed, but expects to be PID 1 |
| `pwd.c` | `pwd` | Running |
| `reboot.c` | `reboot` | **Remaining**: the PC still has its own `reboot` |
| `recovery.c` | `recovery` | **Remaining** |
| `sh.c` | `sh` | Running |
| `shutdown.c` | `shutdown` | **Remaining**: the PC still has its own `shutdown` |
| `sort.c` | `sort` | Running |
| `storcheck.c` | `storcheck` | Not applicable: traces cartridge SRAM and SD storage |
| `streamtest.c` | `sdstream` | Running |
| `termdemo.c` | `termdemo` | Running |
| `tracepool.c` | `tracepool` | Not applicable: helper of the Game Boy hardware tests |
| `ports/sum.c` | `sum` | Running |

## Current tree

P0 audit: [docs/P0-PORTABILITY.md](docs/P0-PORTABILITY.md).
P1/P1b/P1c/P1d/P2a/P2b/P2c/P2d/P2e/P2f/P3a/P3b/P3c/P3d/P3e/P3f/P3g/P3h boot and architecture: [docs/BOOT.md](docs/BOOT.md),
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/RAMDISK.md](docs/RAMDISK.md),
[docs/ABI-X86.md](docs/ABI-X86.md), [docs/SDK-X86.md](docs/SDK-X86.md),
[docs/PROCESS.md](docs/PROCESS.md), [docs/GSH.md](docs/GSH.md),
[docs/NS.md](docs/NS.md), [docs/OVERLAY.md](docs/OVERLAY.md),
[docs/USER-MANUAL.md](docs/USER-MANUAL.md),
[docs/PLATFORM-DIFFERENCES.md](docs/PLATFORM-DIFFERENCES.md).
Measured checkpoint results: [docs/RESULTS.md](docs/RESULTS.md).
P1c, P1d, P2a and P2b clean build and QEMU tests passed. P2c, P2d, P2e,
P2f, P3a, P3b, P3c, P3d, P3e, P3f, P3g, P3h, P3i and P4b source are in this worktree and await coordinator qualification.
Physical hardware remains pending.

Build and smoke-test from this worktree root:

```sh
make -C x86
make -C x86 test
```

Focused P2b/P2c/P2d/P2e/P2f/P3a/P3b/P3c/P3d/P3e/P3f/P3g/P3h probe, context, identity, descriptors, ramdisk, syscalls, loader, SDK apps, spawn/wait, G-Shell, splash, directories + shell continuity:

```sh
make -C x86 userprobe
make -C x86 userreturn
make -C x86 userctx
make -C x86 userident
make -C x86 userfd
make -C x86 ramdisk-test
make -C x86 syscall-test
make -C x86 loader-test
make -C x86 sdkapps-test
make -C x86 spawn-test
make -C x86 gsh-test
make -C x86 splash-test
make -C x86 dirs-test
make -C x86 textapps-test
make -C x86 writefs-test
```

The image is `x86/build/gbunix.img`. The build uses installed `as`/`ld`/
`objcopy` and a freestanding i386 C compiler: `gcc -m32` when that works,
otherwise already-installed `clang` targeting `i386-unknown-none-elf`.
No packages are installed by the build. Keep the 32 MiB usable workstation
goal; do not add new mandatory heavy dependencies.

P1b passed the clean build and QEMU smoke test; see [results](docs/RESULTS.md).
P1c also passed the clean build, allocator self-test and QEMU 16/32/64 MiB
checks. QEMU success is not ThinkPad validation.

## First hardware checkpoint: floppy shell

Owner direction (2026-12-21): keep the initial x86 edition bootable from a
standard 1.44 MB BIOS floppy image. Delay the first physical IBM ThinkPad
380ED test until a usable keyboard-driven shell is accessible from the image
in QEMU. The shell must accept commands, display output and return to its
prompt; the first physical check is booting from removable media only. Do not
install to or modify the internal hard drive. BIOS memory detection and a
checked allocator are the P1c step; P1d is that first real interactive shell.
The QEMU shell PASS is recorded in RESULTS.md; the owner may now test the
1.44 MB image on removable media. Later desktop/storage expansion may introduce other boot media;
do not make them a prerequisite for this first checkpoint.

## Coordination

Cursor owns x86/ in this isolated worktree. Claude owns GBC work in
v11-gbc-desktop-integration. Changes proposed to shared SDK or docs outside x86/ must be
coordinated with the manager before editing. Do not touch the user's dirty main
checkout, other worktrees, or production disks. Keep builds self-contained,
avoid concurrent large suites on Kitsune, run focused tests for this checkpoint,
and commit only verified work locally. No push or merge until reviewed.
