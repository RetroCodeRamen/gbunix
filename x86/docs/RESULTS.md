# P0/P1/P1b/P1c checkpoint results

## P1c status

Status: **PASS** — independent clean build and repeated QEMU checks on
Kitsune, 2026-12-21. Stage1 512 bytes, stage2 2,048 bytes, kernel
11,810 bytes, floppy image 1,474,560 bytes. QEMU 32 MiB boot returned
SMOKE:OK (exit 33), including timer, keyboard and breakpoint. Six E820
entries and allocator self-test passed.

| QEMU RAM | Free 4 KiB pages above 1 MiB |
|---|---:|
| 16 MiB | 3808 |
| 32 MiB | 7904 |
| 64 MiB | 16096 |

Coordinator corrected an unnecessary low-address BIOS data area
dereference rejected by GCC: the allocator already excludes all RAM below
1 MiB. Also validate E820 using 64-bit endpoints and clip valid intervals
to the 64 MiB managed window; retain rejection of malformed 64-bit wrap,
reserved overlaps and disabled usable records. Tests include the legitimate
reserved region ending at 4 GiB and high-address records. No physical disk
or hardware validation performed.

Manual commands for the coordinator:

```sh
make -C x86
make -C x86 test
```

Interactive review, if wanted:

```sh
qemu-system-i386 -machine pc -cpu pentium -m 32 \
  -drive file=x86/build/gbunix.img,format=raw,if=floppy -boot a \
  -serial stdio
```

## P1b status

Status: **PASS** — clean build and repeated headless QEMU smoke test
verified on Kitsune, 2026-12-21. Cursor implemented the source; the
project coordinator ran the build and tests independently.

- Freestanding GCC i386 build produced the 1,474,560-byte floppy image.
- Boot sector: 512 bytes, valid signature; kernel ELF32 Intel 80386.
- Kernel binary: 8,546 bytes (P1 baseline: 1,997 bytes).
- Kernel ELF load segments are R-E and RW; no GNU-stack or RWX warnings.
- QEMU Pentium, 32 MiB: actual BIOS boot, TanuX greeting, IDT, PIC,
  PIT timer ticks, keyboard IRQ injection of a and b, handled breakpoint,
  VGA row-0 readback, and SMOKE:OK; expected QEMU exit status 33.

## Prior P1 measured results

The following records the earlier P1 checkpoint only. It is not a P1b
verification.

Status then: PASS — native i386 build and headless QEMU BIOS boot
verified on Kitsune, 2026-12-21. Cursor wrote the implementation; the
project coordinator ran the tests after Cursor could not invoke its shell.

- Compiler: existing GCC in freestanding 32-bit i386 mode; no packages installed.
- Boot sector: 512 bytes; signature verified.
- Kernel binary: 1,997 bytes; ELF32 Intel 80386.
- Floppy image: 1,474,560 bytes.
- QEMU ISA debug exit status: 33 (expected success).
- Serial transcript: protected mode, GDT selectors, C entry, COM1, VGA
  row-0 readback, SMOKE:OK.
- Linker warnings at that time: missing GNU-stack note and RWX load
  segment. P1b build resolved these warnings.

## Limitations already known

- No physical ThinkPad 380ED boot
- No paging, processes, filesystem, interactive shell, or PC syscall ABI
- No GBC jump-table duplication
- QEMU success is not hardware validation
- Physical hardware and further IRQ/exception stress testing remain pending
- First physical floppy boot waits until an interactive shell works in QEMU
