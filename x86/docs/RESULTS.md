# P0/P1 checkpoint results

Status: PASS — native i386 build and headless QEMU BIOS boot verified on Kitsune, 2026-12-21. Cursor wrote the implementation; the project coordinator ran the tests after Cursor could not invoke its shell.

## Verified checks

- `make -C x86` produces `x86/build/gbunix.img`
- Kernel ELF is ELF32 i386
- Boot sector is 512 bytes with `55 AA`
- Headless `qemu-system-i386` BIOS-boots the floppy image
- Serial transcript contains protected-mode, GDT, C-entry, COM1, VGA row-0
  readback, and `SMOKE:OK`

## Measured results

- Compiler: existing GCC in freestanding 32-bit i386 mode; no packages installed.
- Boot sector: 512 bytes; signature verified.
- Kernel binary: 1,997 bytes; ELF32 Intel 80386.
- Floppy image: 1,474,560 bytes.
- QEMU ISA debug exit status: 33 (expected success).
- Serial transcript: protected mode, GDT selectors, C entry, COM1, VGA row-0 readback, SMOKE:OK.
- Linker warnings: missing GNU-stack note and RWX load segment; review before introducing memory protection.

## Limitations already known

- No physical ThinkPad 380ED boot
- No keyboard, PIC, PIT, paging, allocator, processes, or filesystem
- No PC syscall ABI and no GBC jump-table duplication
- QEMU success is not hardware validation
