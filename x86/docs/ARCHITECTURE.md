# GB/UNIX PC architecture — P1 foundation

Native 32-bit i386 kernel, independently BIOS-bootable, implemented in
freestanding C and x86 assembly. This layer is deliberately independent of
the GBC jump table, GBX loader, and cartridge memory map.

## What exists now

- 16-bit BIOS boot sector and CHS floppy loader
- Flat protected-mode GDT (null, kernel code, kernel data)
- Kernel stack, BSS clear, and C entry `kernel_main`
- VGA text console at `0xB8000`, 80×25
- COM1 16550A diagnostics at `0x3F8`, 115200 8N1
- Repeatable `make -C x86` image build
- Headless QEMU smoke test

The kernel is linked as ELF32 i386 and converted to a flat binary. Host
libc is not linked. Compiler builtins that GCC may still emit are provided
locally (`memcpy`, `memset`, `memmove`, `memcmp`, `strlen`).

## Memory map used by this slice

| Range | Use |
|---|---|
| `0x00007C00` | Boot sector |
| `0x00010000` | Kernel text/rodata/data/BSS |
| after BSS | 16 KiB kernel stack |
| `0x00090000` | Temporary protected-mode stack used only by the boot trampoline |
| `0x000B8000` | VGA text buffer |
| `0x3F8`–`0x3FF` | COM1 |

No paging is enabled. Addresses above are physical.

## Privilege and isolation

The CPU stays in ring 0. There is no user mode, no syscall gate, and no
process table. Those belong to later P2 work. The current GBC ABI uses a
fixed SM83 jump table; that mechanism is not reused here.

## Next hardware, not in this checkpoint

P1 still needs keyboard, PIC remapping, PIT timer, and a physical
allocator before the portable core can host files or processes. P2 adds
paging, ring-3 programs, descriptors, and a scalable filesystem whose
logical namespace can later import GBUFS without inheriting cartridge
geometry.

## Portability rule

Source-level SDK contracts and logical names are the portable surface.
Calling sequences, executable containers, display geometry, and banked
handheld memory are machine-specific. See [P0-PORTABILITY.md](P0-PORTABILITY.md).
SM83 GBX binaries do not run natively on i386.
