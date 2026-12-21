# P0/P1/P1b checkpoint results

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

Manual commands:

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
- No BIOS memory map and no physical page allocator yet
- No paging, processes, filesystem, or PC syscall ABI
- No GBC jump-table duplication
- QEMU success is not hardware validation
- Physical hardware and further IRQ/exception stress testing remain pending
