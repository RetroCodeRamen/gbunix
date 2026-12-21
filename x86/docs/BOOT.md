# TanuX PC boot path

This is the P1/P1b/P1c BIOS boot sequence used by the current `x86/` image.
It is a QEMU i386 floppy image. It is not a UEFI loader and it is not a
claim that the IBM ThinkPad 380ED has been booted.

P1c passed clean build and QEMU tests; see RESULTS.md.

## Image layout

| Offset | Contents |
|---|---|
| LBA 0, bytes 0–511 | 16-bit BIOS boot sector with FAT12 BPB and `55 AA` |
| LBA 1–4 | Bounded real-mode stage2, loaded at physical `0x00008000` |
| LBA 5–68 | Flat 32-bit kernel binary, loaded at physical `0x00010000` |

The image file is a 1.44 MiB raw floppy (`512 * 2880` bytes) built only
under `x86/build/`. The path remains `x86/build/gbunix.img`. Stage1 stays
exactly 512 bytes. Stage2 is capped at 4 sectors (2 KiB). The kernel load
window remains 64 sectors (32 KiB). The Makefile rejects a stage1 that is
not 512 bytes, a stage2 larger than 4 sectors, and a kernel binary larger
than 64 sectors. It also checks that the image contains those three
payloads at the LBA offsets above.

These ranges do not overlap:

| Range | Use |
|---|---|
| `0x00005000`–`0x0000531F` | Stage2 boot memory-map block |
| `0x00007C00`–`0x00007DFF` | Stage1 boot sector; real-mode stack grows down from `0x7C00` |
| `0x00008000`–`0x000087FF` | Stage2 |
| `0x00010000` | Kernel text/rodata/data/BSS and kernel stack |
| `0x00090000` | Temporary protected-mode stack used only by the stage2 trampoline |

## Real-mode stage1

BIOS loads the first sector to `0x7C00` and jumps there with the boot
drive in `DL`. The boot sector:

1. Sets real-mode `DS/SS/SP`.
2. Prints `TanuX PC boot` with BIOS teletype.
3. Reads the 4 stage2 sectors from LBA 1 to `0x00008000`, then the 64
   kernel sectors from LBA 5 to `0x00010000`, one sector at a time with
   INT 13h AH=02h. LBA is converted to CHS for 18 sectors/track and 2
   heads. Failed reads reset the drive and retry twice.
4. Far-jumps to stage2 at `0x0000:0x8000`.

The floppy CHS conversion, FAT12 BPB, and greeting are unchanged from P1
except for the extra stage2 load and the later kernel LBA.

## Real-mode stage2 and E820

Stage2 is required because a validated INT 15h E820 walk does not fit in
the remaining 512-byte stage1. Stage2:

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
5. Enables A20 with port `0x92`, then the keyboard-controller method.
6. Loads a three-entry GDT, sets `CR0.PE`, far-jumps to 32-bit code, sets
   a temporary stack at `0x00090000`, and jumps to `0x00010000`.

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
and keyboard driver are ready. BSS clear does not touch the boot map at
`0x00005000`.

`kernel_main` copies and re-validates that map, initializes the physical
page allocator, runs confined allocator self-tests, then continues the
P1b IDT/PIC/PIT/keyboard/breakpoint path.

P1b then:

1. Loads a 256-entry IDT of ring-0 interrupt gates.
2. Remaps the 8259 PIC pair so IRQ0–15 arrive as vectors `0x20`–`0x2F`.
3. Programs PIT channel 0 for 100 Hz and unmasks IRQ0 and IRQ1.
4. Enables interrupts, waits for timer ticks, then waits for injected keys.

## Reproduce

From the repository root of this worktree:

```sh
make -C x86
make -C x86 test
```

`make -C x86 test` runs the 32 MiB smoke test and a 16/32/64 MiB memory
count comparison. Those commands have not been run for P1c in this
handoff.

Interactive QEMU, when a display is wanted:

```sh
qemu-system-i386 -machine pc -cpu pentium -m 32 \
  -drive file=x86/build/gbunix.img,format=raw,if=floppy -boot a \
  -serial stdio
```

The smoke test is headless: `-display none`, serial captured to
`x86/build/serial.log`. It starts QEMU with a local Unix-domain monitor
socket, waits until the kernel prints `kbd: wait`, then injects `sendkey a`
and `sendkey b`. Success requires the deterministic serial transcript,
including E820 entry count, allocator free-page count, `pmm: selftest ok`,
PIT ticks, the two keys, a handled breakpoint, VGA row-0 readback, and
`SMOKE:OK`.

The memory test boots the same image at `-m 16`, `-m 32`, and `-m 64`,
waits for the allocator lines, and requires three distinct free-page
counts that increase with RAM size.

## Limits

- QEMU is the only intended machine for this checkpoint.
- No physical floppy, hard disk, or ThinkPad write is performed.
- P1c collects E820 in stage2 and offers a checked allocator for usable
  pages above 1 MiB, capped at 64 MiB. See [ARCHITECTURE.md](ARCHITECTURE.md).
- Paging is still later P1/P2 work.
- The ThinkPad 380ED remains the physical target. Per owner direction,
  wait until an interactive keyboard-driven shell works from the 1.44 MB
  floppy image in QEMU before the first hardware boot. Use removable floppy
  media; do not write to the internal drive. QEMU success is not physical
  validation.
