# TanuX PC architecture — P1/P1b/P1c/P1d/P2a/P2b/P2c/P2d/P2e/P2f/P3a/P3b/P3c/P3d/P3e/P3f/P3g/P3h foundation

Native 32-bit i386 kernel, independently BIOS-bootable, implemented in
freestanding C and x86 assembly. This layer is deliberately independent of
the GBC jump table, GBX loader, and cartridge memory map.

P1c allocator and E820 passed clean build and QEMU tests earlier. P1d adds
the first interactive shell. P2a adds classic i386 paging
groundwork (identity map, CR3, CR0.PG). P2b adds kernel-owned user
descriptors, a TSS with ring-0 stack, and one controlled ring-3 diagnostic
with a terminal kernel-return path. P2c adds a safe returning
privilege-changing interrupt path for that diagnostic, then still exits via
the P2b terminal probe. P2d adds one bounded disposable user context with
validated entry/stack ranges and cleanup on explicit exit or ring-3 fault.
P2e adds one kernel-internal process identity for that context: logical
PID 2, parent 1, session generation, ready/running/exited/faulted state,
and collect of unreaped status after pages are freed. P2f adds a bounded
4-slot console descriptor table owned by that identity generation:
stdin/stdout/stderr plus one closed slot, closed on exit or fault before
the identity becomes a zombie. P3a raises the kernel load window to 160
sectors, loads a read-only ramdisk through stage2, copies a validated
image above 1 MiB, and adds kernel-shell `ls` and `cat`. P3b adds the
first public `int 0x80` syscall gate, pointer-checked ramdisk I/O, and
a ring-3 ABI demo. P3c adds an architecture-tagged i386 executable
format, a ramdisk loader, and kernel-shell `run`. P3d adds an i386 C
SDK and packs `chello`, `echo`, and `cat` for `run`. P3e replaces the
single P2e identity with a five-slot process table and adds public
`getpid`, `spawn`, and `wait`. P3f builds unchanged G-Shell for i386
and runs it as PID 2, with the kernel shell retained as fallback.
P3g shows a real-mode TanuX boot splash before kernel diagnostics.
P3h synthesizes a read-only directory namespace and per-process CWD
over the packed ramdisk. P3i maps the Game Boy 20×18 console onto
VGA text, adds a process snapshot, and packs unchanged text/tile
apps. Measured P1d/P2a/P2b results are in RESULTS.md; later slices
await coordinator qualification.

## What exists now

- 16-bit BIOS boot sector and CHS floppy loader
- Real-mode TanuX splash: VGA mode 13h, brand palette, RLE artwork,
  press any key or COM1 byte, then restore text mode 03h
- Bounded real-mode stage2 with INT 15h E820 collection and INT 12h fallback
- Early flat protected-mode GDT (null, kernel code, kernel data), then P2b
  reload with user code/data and a single 386 TSS (SS0/ESP0)
- Kernel stack, BSS clear, C entry `kernel_main`, and `vga_init` clear of the conventional scrollback window
- VGA text console at `0xB8000`, 80×25, with clear, backspace, and a
  400-line scrollback ring (375 saved lines plus the live 25;
  64,000 bytes of cell storage at conventional `0x00090000`)
- Graphics canvas: Game Boy tiles and palettes (`canvas.c`) drawn 2× or
  3× on 640×480 through a driver (`vga12.c`, [DRIVERS.md](DRIVERS.md)).
  Text written meanwhile collects in a RAM copy of the text screen
- COM1 16550A diagnostics at `0x3F8`, 115200 8N1
- 256-entry protected-mode IDT and CPU exception stubs; one DPL=3 probe gate
  (armed only for the diagnostic) and a public DPL=3 `int 0x80` syscall gate
- Remapped 8259 PIC with spurious IRQ7/IRQ15 checks and correct EOI
- PIT channel 0 tick counter at 100 Hz (`uint32_t`, wraps)
- Interrupt-driven PS/2 keyboard, set-1 make codes, Shift/Caps, 32-entry queue
- PS/2 mouse on IRQ12 (`mouse.c`, [DRIVERS.md](DRIVERS.md)); keys and mouse
  together make the pointer events of `event.c`
- Checked physical page allocator for verified usable pages above 1 MiB
- Classic 4 KiB i386 paging: PMM-backed page directory/tables, identity map,
  supervisor by default, CR3 load and CR0.PG enable (no PSE/PAE, no `invlpg`)
- P2b/P2c/P2d: temporary user U/S bits on two isolated pages only
- Controlled ring-3 diagnostic: returning service + terminal trap to kernel
- One disposable user context: owned pages, range checks, exit/fault cleanup
- One kernel-internal user identity: PID 2, generation, parent 1, collect
- One kernel-internal 4-slot console descriptor table for that identity
- Interactive shell with `tanux> ` prompt mirrored on VGA and COM1
- Read-only ramdisk: stage2 INT 13h load, kernel CRC/magic validation,
  PMM copy above 1 MiB, shell `ls` and `cat`
- Repeatable `make -C x86` image build
- Headless QEMU smoke test with monitor `sendkey` command injection
- Headless QEMU 16/32/64 MiB free-page and paging-overhead comparison
- Focused QEMU user-probe, returning-path, user-context, identity,
  descriptor, ramdisk, and public-syscall regressions

The kernel is linked as ELF32 i386 and converted to a flat binary. Host
libc is not linked. Compiler builtins that GCC may still emit are provided
locally (`memcpy`, `memset`, `memmove`, `memcmp`, `strlen`).

Linker flags request a non-executable stack (`-z noexecstack`) and the
kernel linker script uses separate R-E and RW load segments.

## Memory map used by this slice

| Range | Use |
|---|---|
| `0x00005000` | Stage2 E820/INT 12h boot map block |
| `0x00005400` | Stage2 ramdisk boot-info block |
| `0x00005420` | Stage2 APM / power boot block |
| `0x00006000` | Splash stage, at most 8 sectors; later the real-mode power-off stub |
| `0x00007C00` | Stage1 boot sector |
| `0x00008000` | Stage2 real-mode stub, at most 8 sectors |
| `0x00010000` | Splash payload during the splash; later kernel text/rodata/data/BSS, IDT, queues, allocator bitmaps |
| `0x00040000` | Conventional ramdisk load, at most 320 KiB; later two floppy track buffers at `0x00040000` and `0x00044000` |
| `0x00090000`–`0x0009F9FF` | VGA scrollback cells, 64,000 bytes; not PMM-owned |
| after BSS | 16 KiB C kernel stack; P3e also keeps a 4 KiB boot TSS trap stack and one 4 KiB BSS trap stack per process slot |
| `0x0009F000` | Temporary protected-mode stack used only by the boot trampoline; later inside the scrollback window |
| `0x000A0000`–`0x000AFFFF` | VGA graphics window: mode 13h during the splash, mode 12h while the graphics canvas shows |
| `0x000B8000` | VGA text buffer |
| `0x3F8`–`0x3FF` | COM1 |
| I/O `0x20`/`0x21`, `0xA0`/`0xA1` | 8259 PIC |
| I/O `0x40`/`0x43` | PIT |
| I/O `0x60`/`0x64` | PS/2 keyboard and mouse |

Physical addresses above are unchanged. After P2a enables paging, the
mapped ranges are identity-mapped (VA == PA). Unmapped pages fault.

## P2a paging policy

Paging uses only classic 80386 4 KiB pages. CR4 is untouched. PDE/PTE `PS`
stays clear. TLB coherence uses a CR3 load at enable time; the code does
not assume 486 `invlpg`.

Page directory and page tables are allocated from the checked PMM and
zeroed before use. Overhead is exactly `1 + page_table_count` frames and
is reported on the serial log.

Identity-mapped, present, writable, supervisor by default (`U/S=0`):

1. Boot memory-map page at `BOOT_MMAP_ADDR` (`0x5000`)
2. Kernel image through stack (`_kernel_start` .. `_kernel_end`, page-rounded)
3. VGA text page at `0xB8000` and graphics window at `0xA0000` (64 KiB)
4. Conventional ramdisk window at `0x00040000` (not PMM-owned)
5. VGA scrollback window at `0x00090000` (64,000 bytes, not PMM-owned)
6. Every PMM-managed page in the 1 MiB–64 MiB window (allocator access)

Left not-present where safe:

- Page frame 0 (NULL trap)
- Other low memory not listed above (IVT/BDA, stage1/stage2, trampoline)

P2b/P2c/P2d may temporarily set `U/S=1` on exactly two isolated pages (and
the covering PDE): first the P2c probe pair, later the P2d context pair.
The two uses are sequential. Kernel PTEs keep `U/S=0`. User bits are
revoked after each diagnostic or context cleanup.
Unallocated and paging-structure frames cannot receive user permissions.
Page frame 0 stays not-present.

`paging_selftest` checks CR0.PG, CR3, page-zero absence, kernel/VGA/boot/
directory presence and identity, a post-enable alloc/write/free with no
leak, and `free_after + overhead == free_before`.

## Interrupts

CPU exceptions 0–31 use dedicated stubs. Vectors that push an error code
are 8, 10–14, 17, 21, 29 and 30. Unexpected exceptions print a short
serial/VGA diagnostic and halt. The boot path arms vector 3, executes
`int3`, and requires the handler to return before entering the shell.

Hardware IRQs are remapped away from the exception vectors. IRQ handlers
only update kernel state: the PIT increments a tick counter, and the
keyboard enqueues translated make codes. The shell mainline consumes the
queue and idles with `hlt` while interrupts remain enabled. Unused IRQs
are still acknowledged. A full keyboard queue drops the newest character
and increments a drop counter.

Common ISR path: `pusha`, record frame pointer, save DS/ES/FS/GS, switch
to kernel data, call `isr_dispatch`, restore selectors, `popa`, discard
vector/error, `iret`. Selector save/restore is required for
privilege-changing returns to ring 3 (hardware `iret` restores CS/SS/ESP/
EFLAGS only).

## Shell

`shell_run` never returns. Built-ins are `help`, `echo`, `clear`, `mem`,
`uptime`, `version`, `ls`, `cat`, `run`, `gsh`, `reboot`, and `shutdown`.
Output always appears on VGA and mirrors to COM1 when present. `mem`
reports whether the validated E820 map is available, the live free-page
count from the allocator, and paging status (on/off, table count, overhead).
`uptime` prints `pit_ticks()` and documents uint32 wrap at 100 Hz. `version`
prints `TanuX PC P3h`. `help` prints
`commands: help echo clear mem uptime version ls cat run gsh reboot shutdown`.
`ls` prints ramdisk names and sizes. `cat NAME` prints at most 1024 bytes.
`run NAME [ARGS]` loads an i386 GBX image from the ramdisk. `gsh`
reloads packed G-Shell. `reboot` and `shutdown` enter the kernel power
path in [POWER.md](POWER.md). On entry after G-Shell exits, the kernel
prints `Type gsh to return to G-Shell, or shutdown / reboot.`
Line editing supports Backspace, a 72-byte buffer
(71 printable characters plus terminator) with overflow discard through Enter,
and repeated prompts.

## Privilege and isolation (P2b/P2c/P2d)

P2b installs kernel-owned descriptors and one tightly scoped ring-3 probe:

| Selector | Role |
|---|---|
| `0x08` / `0x10` | Kernel code / data (unchanged) |
| `0x1B` / `0x23` | User code / data (DPL 3, RPL 3) |
| `0x28` | Available 386 TSS with `SS0=0x10` and a dedicated ESP0 stack |

Paging remains identity-mapped. Kernel, VGA, boot-map, page-directory, and
ordinary managed frames stay supervisor (`U/S=0`). The probe temporarily
marks exactly two PMM pages user-accessible (PTE and covering PDE `U/S=1`),
runs a tiny stub at CPL=3 with IF clear, and uses vector `0x30` through a
DPL=3 interrupt gate that is armed only for this diagnostic.

### P2c returning path

While armed, `int 0x30` may:

1. **Returning service** — internal diagnostic op in EAX (integer token in
   EBX only; no pointer arguments). The known op returns a fixed result in
   EAX; any other non-terminal op returns explicit `USER_DIAG_ERR_UNKNOWN`.
   GP registers (except the result in EAX), user DS/ES/FS/GS, flags, and the
   hardware frame are restored; `iret` resumes ring 3. A user-page counter
   incremented after each successful resume proves actual ring-3 return.
2. **Terminal exit** — EAX=`USER_PROBE_MAGIC` (`'USER'`). Verifies the
   interrupt frame, prior returning checks, and counter, then resumes in
   kernel via the existing P2b continuation (not an `iret` to user). The
   gate is restored to DPL0; an unarmed trap is fatal.

Ops are internal diagnostic constants only — not a stable public syscall
numbering or ABI commitment. No process scheduler, no arbitrary user loader,
no page leak after revoke/free.

This is **not** complete process isolation, scheduling, a general syscall
ABI, or an application loader. Vector `0x30` exists only for this
diagnostic. The GBC SM83 jump table is not reused here.

### P2d disposable user context

After the P2c probe returns and frees its pages, the kernel creates one
bounded user context:

- Exactly two PMM pages are allocated and marked user-accessible: code and
  stack. The context owns those pages until cleanup.
- Entry EIP must lie in `[code, code+4096)`. Stack ESP must lie in
  `(stack, stack+4096]`. Kernel, VGA, page-zero, stack-page-as-entry, and
  other out-of-range values are rejected.
- The kernel writes a tiny in-page stub; this is not a loader. There is no
  executable format, relocation, or file path.
- Ring-3 entry reuses the P2b/P2c `iret` path with IF clear. Explicit exit
  is the existing `USER` magic on the armed `0x30` gate. That gate is still
  not a public syscall number or ABI.
- A ring-3 CPU exception resumes the kernel instead of panicking, then
  cleanup revokes `U/S`, frees both pages, and restores the free-page
  count. The demo covers a null read and a supervisor kernel-page read.
- Cleanup is idempotent and always attempts both owned pages. The demo
  repeats create/run/cleanup, then creates a sequential second context
  after the first is fully revoked. Only one context may exist at a time;
  a live second create is rejected.
- While a context is live, kernel, VGA, boot-map, and page-directory
  mappings stay supervisor and page frame 0 stays not-present. After
  cleanup, retired pages lose `U/S` unless immediately re-owned by the
  next sequential context.

P2d is still not a process table, scheduler, general syscall ABI, or
application loader.

### P2e kernel-internal user identity

The P2d context now carries one process record in BSS (at most 64 static
bytes). This is not a process table and not a public ABI.

- The kernel/session is parent PID 1. The user context is logical PID 2.
  PID 2 is not a page address.
- Create stamps a generation that never repeats in this session. If the
  32-bit stamp would exhaust, create is refused.
- State is ready, running, exited, or faulted. Explicit `USER` exit
  records status 0. A recovered ring-3 fault records internal status 255,
  which is not a public signal.
- On exit or fault the two user pages are freed immediately. A zombie
  holds no executable memory. PID, generation, parent, state and exit
  status remain queryable until kernel collect.
- Collect requires matching PID and generation. A stale generation, a
  missing identity, and a still-live context are rejected.
- While the identity is unreaped, create fails and does not replace PID 2
  or the generation. After collect, sequential relaunch may reuse PID 2
  with the next generation.

P2e still has one user identity only. There is no waitpid from user, no
scheduler, and no public syscall numbering.

### P2f kernel-internal console descriptors

The P2e identity now owns one 4-slot descriptor table in BSS (at most 32
static bytes). This is not a public ABI, filesystem, or open-by-path
interface.

- On create the table is installed for PID 2 and the current generation:
  fd 0 stdin console read, fd 1 stdout console write, fd 2 stderr console
  write, fd 3 closed. Descriptors belong to the identity generation, not
  to a page address.
- While the identity is live, a kernel-internal write of one bounded
  integer token to fd 1 or fd 2 emits that token on VGA and serial. A
  write to fd 0, a read from fd 1 or fd 2, access to fd 3 or any other
  invalid fd, and a missing identity are rejected and emit nothing.
- Stdin read while live returns 0 (EOF). Blocking keyboard input from the
  identity is out of scope.
- A ring-3 stub may request the same stdout write through the existing
  armed `0x30` diagnostic gate using integer tokens only, then take the
  existing `USER` exit. That gate remains diagnostic-only and is not a
  public syscall ID.
- On exit or fault every descriptor is closed immediately before the
  identity becomes a zombie. Matching GBC lifetime, the zombie holds no
  executable memory and no descriptors. Zombie query shows zero open
  descriptors; write or read against the unreaped identity fails and
  does not emit.
- Collect still requires matching PID+generation. After collect,
  sequential relaunch installs a fresh table for the next generation and
  does not inherit the previous generation descriptor state. While
  unreaped, create fails and does not replace PID 2, generation, or
  descriptors.

P2f still has one user identity and console descriptors only. There are
no waitpid from user, no blocking stdin, and no public syscall numbering.
P3a adds a kernel-owned read-only ramdisk; those files are not opened
through the P2f descriptor table.

## Read-only ramdisk (P3a)

Owner direction on 2026-12-22 permits a later public x86 syscall
interface, i386 program loader, and read-only filesystem toward G-Shell.
This slice implements the ramdisk and kernel-shell inspection only.

- `x86/tools/mkramdisk.py` packs `x86/rootfs/` into a `TRD1` image with
  magic, version, file count, and fixed 32-byte directory entries
  (name up to 15 characters, offset, length, CRC32).
- The image sits at LBA 185, immediately after the 176-sector kernel
  window. Stage2 loads it with INT 13h to `0x00040000`, at most 320 KiB.
- After paging, the kernel validates magic, version, bounds, and CRC32.
  A bad image prints a clear `ramdisk:` message, disables the ramdisk,
  and still reaches the shell.
- A valid image is copied into PMM pages above 1 MiB. The kernel frees
  only pages it allocated for that copy.
- Format, boot-info layout, and limitations are in [RAMDISK.md](RAMDISK.md).

P3a is not a public syscall ABI, not a program loader, and not G-Shell.

## Public syscall gate (P3b)

Owner direction on 2026-12-22 permits a public x86 syscall interface,
an i386 program loader, and a read-only filesystem toward G-Shell.
This slice implements the first public gate and ramdisk file I/O.
The loader is still absent.

- IDT vector `0x80` is a DPL 3 interrupt gate. `EAX` is the call
  number, `EBX`/`ECX`/`EDX` are arguments, and `EAX` returns the
  result or a negative error. See [ABI-X86.md](ABI-X86.md).
- Calls are `exit`, `read`, `write`, `open` (read-only ramdisk),
  `close`, and `readdir`.
- Every user pointer and length is checked against the calling
  context's owned user pages. Kernel addresses, page zero, wraparound,
  and overlong lengths return `-EFAULT` without a kernel fault.
- The P2f descriptor table grows to 8 BSS slots. Public `read(0)` is a
  blocking line-buffered keyboard read. P2f diagnostic stdin remains
  EOF on the retained `0x30` path.
- After the ramdisk is ready, a ring-3 stub writes `hello`, opens and
  reads `motd.txt`, checks `-EBADF`/`-EFAULT`, and exits with status 7.
- Vector `0x30` and the P2c–P2f diagnostics stay in place.

P3b is not a program loader and does not launch G-Shell. The kernel
shell remains the fallback console.

## i386 program loader (P3c)

Owner direction on 2026-12-22 permits a public x86 syscall interface,
an i386 program loader, and a read-only filesystem toward G-Shell.
This slice implements the architecture-tagged loader.

- The executable header keeps the `GBX` magic and adds an architecture
  byte (`0x53` SM83, `0x86` i386), payload length, BSS size, and entry
  offset. See [ABI-X86.md](ABI-X86.md).
- `run NAME [ARGS]` reads `NAME` from the ramdisk, rejects SM83 GBX
  files, bad headers, the wrong architecture, and images whose
  payload+BSS exceed 64 KiB, then maps a valid image at `0x08000000`
  with a 16 KiB stack at `0x08010000`.
- The loader zero-fills BSS, places `argc`/`argv` on the user stack,
  and runs the program as PID 2. Exit or a recovered fault frees every
  page and closes descriptors.
- Host-built `hello` and `fault` programs, plus reject fixtures, are
  packed into the ramdisk by the Makefile.

P3c is not G-Shell. The kernel shell remains the fallback console.
There is still one user identity and no scheduler.

## i386 C SDK (P3d)

Owner direction on 2026-12-22 permits a public x86 syscall interface,
an i386 program loader, and a read-only filesystem toward G-Shell.
This slice adds the userspace SDK those pieces need.

- `x86/sdk/` provides crt0, `int 0x80` stubs, `gb_*` calls, and a
  freestanding libc subset. See [SDK-X86.md](SDK-X86.md).
- Unchanged `c_sdk/examples/chello.c`, `c_sdk/sdcc/echo.c`, and
  `c_sdk/sdcc/cat.c` compile with PC include-path shims. `c_sdk/` is
  not edited. `c_sdk/sdcc/chello.c` is absent; the examples source is
  the closest equivalent.
- The Makefile packs `chello`, `echo`, and `cat` into the ramdisk.
  Kernel-shell `run` launches them through the P3c loader.
- `gb_raw_resolve` walks public `readdir`. Failure at the C boundary
  is `-1`.

P3d is not G-Shell. The kernel shell remains the fallback console.

## Process table, spawn, and wait (P3e)

Owner direction on 2026-12-22 permits a public x86 syscall interface,
an i386 program loader, and a read-only filesystem toward G-Shell.
This slice replaces the single P2e identity with a five-slot BSS
process table and adds `getpid`, `spawn`, and `wait`.

- User PIDs start at 2. Parent, generation, exit, and collect follow
  the GBC held-identity rules. Zombies hold no pages and no descriptors.
- `spawn(path, argv)` loads the effective i386 image as a child of the
  caller. Overlay replacements and whiteouts apply. Descriptors 0–2
  are console. The child is runnable at once unless it was staged.
- `wait(pid)` blocks the parent until that child exits or faults,
  then returns the status. Nested spawn uses the same table. The PIT
  round-robins runnable identities with quantum 2 ticks.
- Each process slot has a 4 KiB BSS kernel stack and a saved kernel
  ESP. Dispatch switches `tss.esp0` to the running slot so a nested
  child cannot overwrite another identity's iret or kernel frames.
  First dispatch clears EAX, ECX and EDX before ring 3. x87 state
  is not saved on a switch.
- The SDK maps G-Shell `getpid`, `spawn`, `spawn_fg`, and `waitpid`.
  See [PROCESS.md](PROCESS.md) and [ABI-X86.md](ABI-X86.md).

P3e is not G-Shell. The kernel shell remains the fallback console.

## G-Shell on the PC build (P3f)

Owner direction on 2026-12-22 permits a public x86 syscall interface,
an i386 loader, and a read-only filesystem toward G-Shell. This slice
builds unchanged `c_sdk/sdcc/gsh.c` with `x86/sdk` shims, packs `gsh`,
and runs it as PID 2 after diagnostics.

- Console session, readline, reset, pwd, and list are public `int 0x80`
  calls. The prompt is the current directory, such as `/home> `
  (C-052; P3f always showed `/usr/bin> `).
- G-Shell starts in `/home` (C-009c; P3f started at `/`). `ls` runs
  `/usr/bin/ls` on the live directory (C-053); `cat /motd.txt` uses path-accurate open/read/close.
- Bare commands search `/usr/local/bin` then `/usr/bin`. Resolve misses
  the empty local directory and launches `/usr/bin/NAME`.
- Write operations print `fs: read-only filesystem` and fail.
- If `gsh` is missing, fails to load, faults, or exits, the kernel
  prints why and starts the retained kernel shell.
- See [GSH.md](GSH.md), [ABI-X86.md](ABI-X86.md), and
  [SDK-X86.md](SDK-X86.md).

## Physical page allocator

The allocator is intentionally simple.

1. Stage2 stores a bounded E820 map, or an INT 12h fallback, at
   `0x00005000`.
2. The kernel copies that block, checks the `PMM1` magic, and re-validates
   entry count, record size, type, and 64-bit base+length overflow; valid out-of-window ranges are ignored or clipped.
3. A page is allocatable only when it is page-aligned, at least
   `0x00100000`, below the 64 MiB cap `0x04000000`, fully contained in an
   E820 type-1 usable range, and not overlapping any non-usable E820
   range.
4. Additional reservations cover IVT/BDA, EBDA through `0x9FFFF`, VGA/ROM
   `0xA0000`–`0xFFFFF`, the boot map block, stage1, stage2, the trampoline
   stack page, and the full kernel including BSS and stack.
5. If E820 is missing or invalid, the allocator reports conventional INT
   12h size when present and hands out **no** pages. It never treats the
   QEMU `-m` size as free RAM.

`pmm_alloc` returns a physical page address or 0. `pmm_free` rejects null,
unaligned, out-of-range, reserved, and double frees. Allocation and free
only update in-kernel bitmaps; they do not write the returned page. The
self-test checks uniqueness, reserved addresses, invalid and double frees,
reuse, exhaustion, and synthetic malformed or overlapping maps.

The free-page count is deterministic for a given E820 map and reservation
set. Different QEMU `-m` values are expected to produce different counts
because the BIOS map changes. After P2a, the live free count is the
pre-paging count minus the exact page-table overhead.

## TanuX boot splash (P3g)

Owner direction on 2026-12-22 asks the PC build to show the TanuX boot
splash with press any key, matching the Game Boy splash. This slice
adds a real-mode splash stage; it does not change G-Shell, the kernel
console, or the Game Boy splash.

- Stage2 loads the splash from LBA 828 and the packed artwork from
  LBA 836 before E820, kernel load, or protected mode.
- The splash uses BIOS INT 10h mode 13h, a palette built from the
  cream, copper and navy tokens in `x86/kernel/palette.h`, and the one
  shared logo `docs/assets/tanux-logo.png` (ring, wordmark and
  `PRESS ANY KEY` drawn in navy, owner answer OQ-12 2026-12-24; earlier
  builds drew them in the ink/forest token).
- After the splash, `vga_init` loads the same token table into the VGA
  text DAC (identity attribute palette, blink off). The console is ink
  on cream, and Game Boy row palettes use token text colours
  (`x86/docs/PLATFORM-DIFFERENCES.md`, Palette tokens on the PC).
- Continue on INT 16h or a COM1 byte. Serial lines are
  `TanuX splash: waiting for key` and `TanuX splash: continue`.
- Mode 03h is restored before the retained kernel path.
- ThinkPad 380ED VGA mode 13h is expected to work and is not yet
  physically validated.
- See [BOOT.md](BOOT.md). `version` may report `TanuX PC P3g`.
- The splash, palette tokens and all PC GUI work follow the owner
  graphical contract, [GUI-GUIDE.md](../../docs/contract/GUI-GUIDE.md)
  with the mockups in `docs/contract/gui/` (owner C-043).

## Directories and CWD (P3h)

Owner direction on 2026-12-22 asks the PC build to follow GBC storage
and process path semantics without a new filesystem format. This slice
synthesizes a bounded read-only namespace over the packed files and
stores a CWD in each process-table slot.

- `/` contains `home`, `usr`, `etc`, `README.TXT`, `MANUAL.TXT` and
  `motd.txt`, and no programs. `/usr/bin` holds packed programs,
  reject fixtures and the pager test text `pgwrap.txt`. `/home` and
  `/usr/local/bin` are empty. `/etc` holds packed `input.conf`,
  `screen.conf` and `store.conf`. The kernel reads `input.conf` for
  the keyboard set, `screen.conf` for canvas-mode scale, and
  `store.conf` for floppy mode.
- G-Shell starts in `/home`, as on the Game Boy (C-009c). The kernel
  shell and its `run` children keep `/`. Kernel-shell `ls`/`cat` stay
  a flat packed-file view.
- `chdir`, `pwd`, `ls`, `open`, and resolve use the live CWD. A child
  inherits the parent CWD at spawn.
- CWD storage is at most 38 bytes per slot and 190 static BSS bytes.
- See [NS.md](NS.md). `version` may report `TanuX PC P3h`.

## Game Boy console and text apps (P3i)

Owner direction on 2026-12-22 asks the PC build to run the same TanuX
application sources. This slice maps the GBC 20×18 terminal onto VGA
text, adds process name/snapshot queries, and packs unchanged SDK
apps. The G-Shell prompt was `/usr/bin> ` in P3i and is now the current
directory (C-052). `gbtop_worker` is deferred
to P4c because it needs concurrent execution. See
[ABI-X86.md](ABI-X86.md) and [SDK-X86.md](SDK-X86.md).

## Writable RAM overlay (P4b)

Owner direction on 2026-12-22 asks the PC build to catch up with the
Game Boy edition by running the same TanuX application sources. This
slice adds a bounded RAM overlay on the immutable TRD1 image: create,
write, append, truncate, seek, rename, unlink, mkdir, rmdir, and the
GBC raw calls those apps use. Overlay data lives in PMM pages; a clean
shutdown or reboot saves it to the floppy. Packed `edit`, `copy`,
`filecopy`, and `sh` compile from unchanged `c_sdk/sdcc` sources. See [OVERLAY.md](OVERLAY.md).

## Power, G-Shell return, and PC keys

Owner direction on 2026-12-22 asks for reboot and shutdown as core
features, a kernel-shell `gsh` return path, and the revised PC key
mapping. Reboot, shutdown, Ctrl+Alt+Del, kernel-shell commands, and
ABI calls 50/51 share one shutdown path with a persistence hook list.
Its hook saves the RAM overlay to the boot floppy (`save.c`, `fdc.c`).
See [POWER.md](POWER.md) and [OVERLAY.md](OVERLAY.md). QEMU PM1a and isa-debug-exit run only when
the test-only QEMU methods flag is set. Owner mapping 2026-12-23:
Enter is A, Esc is B, a lone Ctrl tap is Start, a lone Alt tap is
Select, and Space types a space. At a text prompt Esc does not
submit and does not delete. `poll_key` returns rising edges
only. Packed `/usr/bin/reboot` and `/usr/bin/shutdown` let G-Shell
find those names on PATH.

## Console scrollback

Owner feedback from ThinkPad testing asked that long output such as a
full `ls` stay readable on the 25-line VGA screen. The text console
keeps 400 lines: the live 25 plus 375 earlier lines in a bounded
64,000-byte conventional window at `0x00090000`, after the ramdisk
load, so kernel BSS and stack stay below `0x00040000`.
Shift+PageUp/PageDown scroll half a screen;
Shift+Up/Down scroll one line. Esc or Backspace held with Up/Down
matches GBC B+Up/Down. While looking back, the last row shows
`SCROLL` and the hardware cursor is hidden. Any other key or new
output returns to the live bottom. Shift keys queued while a program
is printing are dropped on the next console write. Dropping those keys
must leave the interrupt flag unchanged: early boot prints run before
the IDT and PIC are ready, and some echo and shutdown prints run with
interrupts off. At a text prompt, Backspace deletes on release or the
first auto-repeat. If another key arrives while Backspace is still
held, the delayed delete is queued first. A release after auto-repeat
does not delete an extra character. A P4a text wait on the VGA console
applies Shift-scroll; tile mode still discards those keys. The GBC-cell
screen API locks scrollback and clears that state on entry and exit.
gbtop still draws the same 20×18 cells; the hardware cursor stays
hidden while that tile map is on. The live text console restores the
BIOS cursor-start scanline. `SCROLL` is painted over columns 74–79 of
the last look-back row. Runtime kernel BSS still sits after the loaded
kernel image; the 80 KiB floppy load window is unchanged because BSS
is zeroed at entry, not stored in `kernel.bin`. `vga_init` clears the
scrollback window because it is not kernel BSS. The linker still
asserts `_kernel_end <= 0x40000`. This step did not record a measured
`_kernel_end` remainder. The scrollback window assumes conventional
RAM through `0x0009F9FF`. QEMU is not ThinkPad validation.

## Next hardware, not in this checkpoint

Physical ThinkPad testing waits until the coordinator verifies the shell
in QEMU. Later work still adds real processes, an i386 program loader,
and a scalable filesystem whose logical namespace can later import GBUFS
without inheriting cartridge geometry. P3c adds a fixed-base i386
loader on the read-only ramdisk. P3d adds an i386 C SDK and three
simple packed applications. P3e adds a five-slot process table and
`spawn`/`wait`. P3f launches G-Shell on the read-only ramdisk and keeps
the kernel shell as fallback. P3h adds the synthesized read-only
directory view and per-process CWD. P3i maps the Game Boy console
API onto VGA text and packs unchanged SDK text/tile apps. P4b adds
a RAM overlay for writes. This slice adds a PIT preemptive scheduler
and M4a `proc_signal` with G-Shell `jobs`, `wait`, `kill`, and
`COMMAND &`.
It does not add a hard-disk driver, persistent filesystem, or
physical hardware changes.

## Portability rule

Source-level SDK contracts and logical names are the portable surface.
Calling sequences, executable containers, display geometry, and banked
handheld memory are machine-specific. See [P0-PORTABILITY.md](P0-PORTABILITY.md).
SM83 GBX binaries do not run natively on i386.
