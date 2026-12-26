# TanuX PC boot path

This is the P1/P1b/P1c/P1d/P2a/P2b/P2c/P2d/P2e/P2f/P3a/P3b/P3c/P3d/P3e/P3f/P3g BIOS boot sequence used by the current
`x86/` image. It is a QEMU i386 floppy image. It is not a UEFI loader and
it is not a claim that the IBM ThinkPad 380ED has been booted.

P1c allocator/E820, P1d interactive-shell, P2a paging, and P2b
descriptor/ring-3 terminal diagnostic verification passed; see RESULTS.md.
P2c returning privilege path, P2d disposable user context, P2e
kernel-internal user identity, P2f console descriptors, the P3a
read-only ramdisk, the P3b public `int 0x80` gate, the P3c i386
loader, and the P3d i386 C SDK are implemented and pending
coordinator qualification.

## Image layout

| Offset | Contents |
|---|---|
| LBA 0, bytes 0–511 | 16-bit BIOS boot sector with FAT12 BPB and `55 AA` |
| LBA 1–8 | Bounded real-mode stage2, loaded at physical `0x00008000` |
| LBA 9–184 | Flat 32-bit kernel load window, loaded at physical `0x00010000` |
| LBA 185 | Read-only ramdisk, loaded by stage2 at physical `0x00040000` |
| LBA 828–835 | Real-mode TanuX splash stage, loaded by stage2 at physical `0x00006000` |
| LBA 836–883 | Splash palette and RLE artwork, at most 24 KiB, loaded at `0x00010000` |
| LBA 884 | Unused on the normal image. Byte 0 `0xA5` disables power-off methods. Byte 1 `0x5A` is the only way to enable QEMU PM1a / isa-debug-exit |
| LBA 900–2879 | Save area for the user's files, zero on a new image. See [OVERLAY.md](OVERLAY.md) |

The image file is a 1.44 MiB raw floppy (`512 * 2880` bytes) built only
under `x86/build/`. The path remains `x86/build/gbunix.img`. Stage1 stays
exactly 512 bytes. Stage2 is capped at 8 sectors (4 KiB). The kernel load
window is 176 sectors (88 KiB; 160 until 2026-12-25). Kernel C files compile with `-Os`
so `kernel.bin` stays inside that window. The splash stage is capped
at 8 sectors.
The splash starts at LBA 828, and its payload is capped at 24 KiB. The
ramdisk is at most 320 KiB, so even a maximum ramdisk ends at LBA 824 and
does not overlap the splash. Only LBA 825–827 are left between them: the
kernel window cannot grow again unless the splash moves or the ramdisk
limit shrinks. The Makefile rejects a stage1 that is not 512 bytes, a
stage2 larger than 8 sectors, a kernel binary larger than 176 sectors, a
ramdisk larger than 320 KiB, splash code larger than 8 sectors, and
splash data larger than 24 KiB. It also checks that the image contains
those payloads at the LBA offsets above.

`x86/tools/mksplash.py` renders the one shared logo source,
`docs/assets/tanux-logo.png` (owner C-043, GUI-GUIDE rule 5), into the
indexed splash payload. Colours come from the PC token table
`x86/kernel/palette.h` (`--tokens`; the `TX_RGB_` lines). The
converter scales the logo into a 288×118 box. It turns the logo's
light field into the cream token, its copper strokes into the copper
token and its dark navy strokes into the navy token (owner answer
OQ-12, 2026-12-24: the splash ring and wordmark are navy; before that
the PC drew them in the ink/forest token). Coverage comes
from luminance and is snapped to none, half or full so the RLE stays
small. The logo is placed on a 320×200 cream canvas with
`PRESS ANY KEY` in navy beneath it. Pixels are quantized to a 16-entry
palette and packed as simple count/color RLE. That palette is cream,
copper, navy, deep navy, then cream–copper and cream–navy blends,
copper–navy, dark copper, copper tint and navy tint.
`x86/assets/tanux-logo.png` is an owner-placed copy of the same logo;
the build reads only `docs/assets/tanux-logo.png`.

Splash payload, little-endian:

| Offset | Field |
|---|---|
| 0 | magic `TXS1` (`0x31535854`) |
| 4 | palette entry count |
| 6 | width, 320 |
| 8 | height, 200 |
| 10 | reserved |
| 12 | RLE byte count |
| 16 | palette, 3 bytes RGB per entry |
| then | RLE pairs `(count, color)`, count 1–255, terminated by count 0 |

These ranges do not overlap:

| Range | Use |
|---|---|
| `0x00000500` | Boot drive byte left by stage1 for stage2 |
| `0x00005000`–`0x0000531F` | Stage2 boot memory-map block |
| `0x00005400`–`0x00005413` | Stage2 ramdisk boot-info block |
| `0x00005420`–`0x0000543B` | Stage2 APM / power boot block |
| `0x00006000`–`0x00006FFF` | Splash stage, at most 8 sectors |
| `0x00007C00`–`0x00007DFF` | Stage1 boot sector; real-mode stack grows down from `0x7C00` |
| `0x00008000`–`0x00008FFF` | Stage2, at most 8 sectors |
| `0x00010000`–`0x00023FFF` | Splash payload during the splash; later kernel load window, 80 KiB |
| `0x00040000`–`0x0008FFFF` | Ramdisk conventional load, at most 320 KiB |
| `0x00090000`–`0x0009F9FF` | VGA 400-line scrollback cells, 64,000 bytes, after kernel entry |
| `0x0009F000` | Temporary protected-mode stack used only by the stage2 trampoline; later inside the scrollback window |

## Real-mode stage1

BIOS loads the first sector to `0x7C00` and jumps there with the boot
drive in `DL`. The boot sector:

1. Sets real-mode `DS/SS/SP`.
2. Prints `TanuX PC boot` with BIOS teletype.
3. Reads the 8 stage2 sectors from LBA 1 to `0x00008000`, one sector at a
   time with INT 13h AH=02h. LBA is converted to CHS for 18 sectors/track
   and 2 heads. Failed reads reset the drive and retry twice.
4. Far-jumps to stage2 at `0x0000:0x8000`.

The floppy CHS conversion, FAT12 BPB, and greeting are unchanged from P1
except that kernel and ramdisk loads moved into stage2.

## Real-mode splash (P3g)

Owner direction on 2026-12-22 asks the PC build to show the TanuX boot
splash with press any key, matching the Game Boy splash, before kernel
diagnostics and before G-Shell. The Game Boy splash sources are not
edited.

Stage1 still loads only stage2 and still prints `TanuX PC boot` in the
BIOS text mode. Stage2 then loads the splash stage from LBA 828 and the
RLE payload from LBA 836, and far-calls the splash while the CPU is
still in real mode:

1. Sets VGA mode 13h (320×200, 256 colors) with INT 10h.
2. Programs the DAC through INT 10h AX=`1012h` from the packed palette:
   token cream `F3EEDB`, copper `A55B2A`, navy `0B3F56`, deep navy, plus
   blends (6 bits per channel).
3. Decodes the RLE artwork into the mode 13h framebuffer at `0xA0000`.
4. Prints `TanuX splash: waiting for key` on COM1 when the UART is present,
   after the frame is on screen and the wait loop is about to start.
5. Waits with INT 16h AH=`01h`/`00h` or a received COM1 byte, so a
   keyboard, a serial console, or a headless QEMU harness can continue.
6. Restores VGA text mode 03h with INT 10h, prints
   `TanuX splash: continue` on COM1, and far-returns to stage2.

The splash key or serial byte is consumed by the splash. Stage2 then
continues the retained E820, kernel, ramdisk, A20, and protected-mode
path. The splash payload at `0x00010000` is overwritten when the kernel
window is loaded.

ThinkPad 380ED VGA mode 13h is expected to work on that machine's
standard VGA, but it is not yet physically validated. QEMU success is
not ThinkPad validation.

## Real-mode stage2 and E820

Stage2 is required because a validated INT 15h E820 walk does not fit in
the remaining 512-byte stage1. P3a also uses stage2 to load the larger
kernel window and the ramdisk. After the splash returns, stage2:

1. Clears and fills a boot memory-map block at `0x00005000`.
2. Walks INT 15h EAX=`0xE820` with EDX=`SMAP`, ECX=24, ES:DI pointing at
   the next 24-byte slot. At most 32 records are stored.
3. Rejects the map on a first-call carry, missing `SMAP` signature,
   record size below 20 or above 24, a continuation value that does not
   change, or more than 32 records. A later carry after at least one valid
   record is treated as end-of-list, which some BIOSes use.
4. On E820 failure, records INT 12h conventional memory in KiB and marks
   the block as fallback. It does **not** invent RAM above 1 MiB and does
   **not** use the QEMU `-m` value as a free-memory size.
5. Detects APM with INT 15h AX=`5300h` and records the 32-bit
   protected-mode interface when AX=`5303h` succeeds. Writes the power
   boot block at `0x00005420`. Reads LBA 884 for the test-only
   methods-disabled and QEMU-methods flags. See [POWER.md](POWER.md).
6. Loads the 176-sector kernel window from LBA 9 to `0x00010000`. A
   kernel read failure prints `kernel disk error` and halts.
7. Loads the ramdisk from LBA 185 to `0x00040000`, using the header
   `image_bytes` field to decide the sector count, capped at 320 KiB.
   A ramdisk read failure leaves the boot-info status unavailable; boot
   continues.
8. Writes the ramdisk boot-info block at `0x00005400`.
9. Enables A20 with port `0x92`, then the keyboard-controller method.
10. Loads a three-entry GDT, sets `CR0.PE`, far-jumps to 32-bit code, sets
    a temporary stack at `0x0009F000`, and jumps to `0x00010000`.

Boot map block at `0x00005000` (little-endian):

| Offset | Field |
|---|---|
| 0 | magic `PMM1` (`0x314D4D50`) |
| 4 | flags: bit0 E820 valid, bit1 INT 12h fallback |
| 8 | E820 entry count |
| 12 | INT 12h conventional KiB, or 0 |
| 16 | stored entry size, always 24 |
| 32 | up to 32 entries of 24 bytes |

## Protected-mode kernel entry

`kernel/entry.S` reloads its own GDT, installs selectors `0x08` (code) and
`0x10` (data), sets the linker-provided stack, clears BSS, and calls
`kernel_main`. Interrupts stay disabled until the IDT, remapped PIC, PIT,
and keyboard driver are ready. Early VGA and COM1 prints, including the
scrollback drop of pending Shift keys, leave that interrupt flag
unchanged. BSS clear does not touch the boot map at
`0x00005000`.

`kernel_main` copies and re-validates that map, records the stage2 APM
power block, initializes the physical
page allocator, runs confined allocator self-tests, then builds the P2a
identity page tables from PMM frames, loads CR3, enables CR0.PG, and runs
the paging self-test. It then reloads the GDT with user descriptors and a
TSS (P2b), continues the P1b IDT/PIC/PIT/keyboard/breakpoint path,
checks that VGA row 0 still holds `TanuX PC 32-bit i386`, prints the
APM status lines (see [POWER.md](POWER.md)), and runs
the controlled ring-3 user probe (P2c returning service then P2b terminal
exit), runs one disposable user context with a kernel-internal identity
and console descriptor table (PID 2 owns fds 0/1/2, live stdout token,
invalid fd/direction reject, ring-3 stdout write then USER exit, close on
exit before collect, zombie write reject, generation, parent 1, live
query, explicit exit status 0 retained after page free, unreaped create
reject, stale-generation collect reject, matching collect, later
generation with a fresh table, fault close then collect, validated
entry/stack, live second-create reject, sequential second context,
null-read and kernel-read faults, relaunch after fault, repeat cleanup),
validates and copies the ramdisk, runs the P3b public syscall demo when
the ramdisk is valid, and finally enters the interactive shell. Bad
ramdisk magic or CRC disables the ramdisk with a clear message, skips
the syscall demo, and still reaches the shell. The normal shell path does
not write the QEMU isa-debug-exit success code; early boot failures still
report `SMOKE:FAIL` and exit the emulator for fast harness failure.

## Interactive shell (P1d retained, version P3f)

After boot diagnostics, P3f tries to run packed G-Shell as PID 2. If
that program is missing, fails to load, faults, or exits, the kernel
prints why, then prints `shell: ready` and the prompt `tanux> ` on VGA
and on COM1 when available. If G-Shell actually started and then
exited, the kernel also prints
`Type gsh to return to G-Shell, or shutdown / reboot.` before that
prompt. If G-Shell never started, that hint is omitted. Input is
interrupt-driven PS/2; idle waits use `sti; hlt` so IRQ0/IRQ1 still
drain into kernel state.

| Command | Behavior |
|---|---|
| `help` | Lists built-in commands |
| `echo ...` | Prints the remainder of the line |
| `clear` | Clears the VGA text screen; serial gets a newline then a new prompt |
| `mem` | Reports E820/map availability, `pmm_free_count()`, and paging status |
| `uptime` | Reports PIT ticks at 100 Hz; counter is `uint32_t` and wraps |
| `version` | Prints two lines: `TanuX <VERSION>` and `PC <MILESTONE> experimental` (from `VERSION` and `x86/MILESTONE`) |
| `ls` | Lists ramdisk names and sizes when the ramdisk is valid |
| `cat NAME` | Prints at most 1024 bytes of a ramdisk file |
| `run NAME [ARGS]` | Loads and runs an i386 GBX image from the ramdisk |
| `gsh` | Reloads `/usr/bin/gsh` on the same loader path as boot, with the same `gsh:` failure messages |
| `reboot` | Runs the kernel shutdown path, then resets |
| `shutdown` | Runs the kernel shutdown path, then powers off or shows the safe-to-turn-off message |
| unknown | Prints `unknown command` |

`help` prints
`commands: help echo clear mem uptime version ls cat run gsh reboot shutdown`.

Editing: printable ASCII is echoed; Backspace deletes one buffered
character; Enter submits. The line buffer is 72 bytes; overflow prints
`shell: line too long`, discards all input through Enter, and re-prompts. Left/Right Shift
and Caps Lock provide uppercase and shifted US QWERTY punctuation.
E0-prefixed keys (arrows, etc.) are ignored. Non-US layouts are not
mapped.

## Reproduce

From the repository root of this worktree:

```sh
make -C x86
make -C x86 test
```

`make -C x86 test` runs the 32 MiB shell smoke test, a 16/32/64 MiB
memory/paging comparison, the focused user-probe continuity check, the
returning-path (`userreturn`) check, the disposable user-context
(`userctx`) check, the user-identity (`userident`) check, the
user-descriptor (`userfd`) check, the ramdisk (`ramdisk-test`)
check, the public syscall (`syscall-test`) check, the i386 loader
(`loader-test`) check, the i386 SDK app (`sdkapps-test`) check, the
spawn/wait (`spawn-test`) check, the G-Shell (`gsh-test`) check, and
the splash (`splash-test`) check, the directory (`dirs-test`) check,
the text-app (`textapps-test`) check, the overlay (`writefs-test`)
check, and the power (`power-test`) check. Existing harnesses send one QEMU
`sendkey` after `TanuX splash: waiting for key` so headless tests can
leave the splash; their retained assertions are unchanged.
Coordinator measurement is required before
RESULTS.md may record P2c, P2d, P2e, P2f, P3a, P3b, P3c, P3d, P3e or
P3f PASS.

Interactive QEMU, when a display is wanted:

```sh
qemu-system-i386 -machine pc -cpu pentium -m 32 \
  -drive file=x86/build/gbunix.img,format=raw,if=floppy -boot a \
  -serial stdio
```

The smoke test is headless: `-display none`, serial captured to
`x86/build/serial.log`. It starts QEMU with a local Unix-domain monitor
socket, leaves boot G-Shell with `exit` when that prompt appears, waits
until the kernel prints `shell: ready` and `tanux> `, then
injects commands (including Backspace, Shift, Caps Lock and overflow recovery) through
`sendkey`. Success requires the deterministic serial transcript: E820
entry count, allocator free-page count, `pmm: selftest ok`, paging
self-test and CR0.PG, GDT user/TSS install, PIT ticks, a handled breakpoint,
controlled user-probe returning-service and terminal-trap lines, disposable
user-context ownership/isolation/exit/fault/cleanup lines, user-identity
PID/generation/collect lines, console-descriptor lifecycle lines, VGA row-0
readback, shell command outputs (including `mem` paging lines), and repeated
prompts.
VGA text-memory readback verifies clear/help/prompt. The harness then
terminates only the owned emulator. There is no normal-shell debug-exit
command.

The memory test boots the same image at `-m 16`, `-m 32`, and `-m 64`,
waits for allocator and paging lines, requires distinct increasing
pre-paging free-page counts, exact `free_after + overhead == free_before`
with `overhead == 1 + tables`, increasing table/overhead counts with RAM,
and matching post-selftest free-page lines (no leak).

## Limits

- QEMU shell, paging and controlled ring-3 diagnostic passed for P2b.
- P2c returning path is source-complete; coordinator QEMU qualification pending.
- P2d disposable user context is source-complete; coordinator QEMU
  qualification pending. Limitations: one live context, sequential reuse
  after cleanup, two pages, identity map, IF clear, no public syscall IDs,
  no scheduler, no loader, fault recovery is diagnostic-only and does not
  deliver signals or restart user code.
- P2e kernel-internal user identity is source-complete; coordinator QEMU
  qualification pending. Limitations: one user identity, no process table,
  no waitpid from user, generation stamp is session-local, fault status
  255 is internal only, QEMU is not ThinkPad validation.
- P2f kernel-internal console descriptors are source-complete; coordinator
  QEMU qualification pending. Limitations: one user identity, console
  descriptors only, no waitpid from user, no blocking stdin,
  QEMU is not ThinkPad validation.
- P3a read-only ramdisk is source-complete; coordinator QEMU
  qualification pending. See [RAMDISK.md](RAMDISK.md). Limitations:
  packed read-only files, no program loader, G-Shell is not launched,
  QEMU is not ThinkPad validation.
- P3b public `int 0x80` syscalls are source-complete; coordinator QEMU
  qualification pending. See [ABI-X86.md](ABI-X86.md). Limitations:
  two-page diagnostic window, one identity, QEMU is not ThinkPad
  validation.
- P3c i386 loader is source-complete; coordinator QEMU qualification
  pending. See [ABI-X86.md](ABI-X86.md). Limitations: fixed load base,
  64 KiB image plus 16 KiB stack, ramdisk basenames only, SM83 GBX
  rejected, G-Shell is not launched, QEMU is not ThinkPad validation.
- P3d i386 C SDK is source-complete; coordinator QEMU qualification
  pending. See [SDK-X86.md](SDK-X86.md). Limitations: simple apps
  only, read-only ramdisk names, no G-Shell launch, QEMU is not
  ThinkPad validation.
- P3e process table, spawn, and wait are source-complete; coordinator
  QEMU qualification pending. See [PROCESS.md](PROCESS.md).
  Limitations: five held identities, one mapped user window, 4 KiB
  kernel stacks, QEMU is not ThinkPad validation.
- P3f G-Shell launch is source-complete; coordinator QEMU qualification
  pending. See [GSH.md](GSH.md). Limitations: read-only ramdisk, no
  GBC tile console, QEMU is not ThinkPad validation.
- P3g TanuX boot splash is source-complete; coordinator QEMU
  qualification pending. Limitations: real-mode VGA mode 13h only,
  no timeout, ThinkPad 380ED mode 13h is expected to work and is not
  yet physically validated, QEMU is not ThinkPad validation.
- P3i Game Boy console mapping and packed text/tile apps are
  implemented in this worktree; coordinator clean-build and QEMU
  qualification remain pending. Focused check: `textapps-test`.
  `gbtop_worker` waits for P4c concurrent execution. QEMU is not
  ThinkPad validation.
- Physical ThinkPad validation remains an owner-only removable-media test.
- No physical floppy, hard disk, or ThinkPad write is performed here.
- P1c collects E820 in stage2 and offers a checked allocator for usable
  pages above 1 MiB, capped at 64 MiB. See [ARCHITECTURE.md](ARCHITECTURE.md).
- P2b/P2c/P2d/P2e/P2f add descriptors/TSS, one ring-3 diagnostic, one
  disposable user context, one kernel-internal identity, and console
  descriptors only — not a process table, scheduling, a general syscall
  ABI, or an app loader.
- P3a adds a read-only ramdisk loaded by stage2. It is not GBUFS, not a
  writable filesystem, and not a hard-disk driver.
- The ThinkPad 380ED remains the physical target. Per owner direction,
  wait until an interactive keyboard-driven shell works from the 1.44 MB
  floppy image in QEMU before the first hardware boot. Use removable floppy
  media; do not write to the internal drive. QEMU success is not physical
  validation.
