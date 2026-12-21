# TanuX PC architecture — P1/P1b foundation

Native 32-bit i386 kernel, independently BIOS-bootable, implemented in
freestanding C and x86 assembly. This layer is deliberately independent of
the GBC jump table, GBX loader, and cartridge memory map.

## What exists now

- 16-bit BIOS boot sector and CHS floppy loader
- Flat protected-mode GDT (null, kernel code, kernel data)
- Kernel stack, BSS clear, and C entry `kernel_main`
- VGA text console at `0xB8000`, 80×25
- COM1 16550A diagnostics at `0x3F8`, 115200 8N1
- 256-entry protected-mode IDT and CPU exception stubs
- Remapped 8259 PIC with spurious IRQ7/IRQ15 checks and correct EOI
- PIT channel 0 tick counter at 100 Hz
- Interrupt-driven PS/2 keyboard, set-1 make codes, 32-entry bounded queue
- Repeatable `make -C x86` image build
- Headless QEMU smoke test with timer wait and keyboard injection

The kernel is linked as ELF32 i386 and converted to a flat binary. Host
libc is not linked. Compiler builtins that GCC may still emit are provided
locally (`memcpy`, `memset`, `memmove`, `memcmp`, `strlen`).

Linker flags now request a non-executable stack (`-z noexecstack`) and the
kernel linker script uses separate R-E and RW load segments. Those changes
address the earlier GNU-stack and RWX-segment warnings without enabling
paging yet.

## Memory map used by this slice

| Range | Use |
|---|---|
| `0x00007C00` | Boot sector |
| `0x00010000` | Kernel text/rodata/data/BSS, IDT, queues |
| after BSS | 16 KiB kernel stack |
| `0x00090000` | Temporary protected-mode stack used only by the boot trampoline |
| `0x000B8000` | VGA text buffer |
| `0x3F8`–`0x3FF` | COM1 |
| I/O `0x20`/`0x21`, `0xA0`/`0xA1` | 8259 PIC |
| I/O `0x40`/`0x43` | PIT |
| I/O `0x60`/`0x64` | PS/2 keyboard |

No paging is enabled. Addresses above are physical.

## Interrupts

CPU exceptions 0–31 use dedicated stubs. Vectors that push an error code
are 8, 10–14, 17, 21, 29 and 30. Unexpected exceptions print a short
serial/VGA diagnostic and halt. The smoke path arms vector 3, executes
`int3`, and requires the handler to return.

Hardware IRQs are remapped away from the exception vectors. IRQ handlers
only update kernel state: the PIT increments a tick counter, and the
keyboard enqueues translated make codes. The C mainline prints those
events. Unused IRQs are still acknowledged. A full keyboard queue drops
the newest character and increments a drop counter.

## Privilege and isolation

The CPU stays in ring 0. There is no user mode, no syscall gate, and no
process table. Those belong to later P2 work. The current GBC ABI uses a
fixed SM83 jump table; that mechanism is not reused here.

## Allocator deferred

A checked physical allocator is not in this slice. The boot sector does
not yet collect a BIOS memory map (INT 12h conventional size or INT 15h
E820). Hard-coding QEMU `-m 32` as free RAM would be unsafe on the
ThinkPad 380ED and could overlap the BIOS, VGA hole, or EBDA. The next
allocator step is:

1. Collect a bounded E820 map in real mode, or a conservative conventional
   fallback if E820 is unavailable.
2. Pass that map to the protected-mode kernel.
3. Reserve boot, kernel, stack, VGA and other occupied ranges.
4. Only then hand out checked physical pages.

## Next hardware, not in this checkpoint

P1 still needs that memory-map probe and allocator before the portable
core can host files or processes. P2 adds paging, ring-3 programs,
descriptors, and a scalable filesystem whose logical namespace can later
import GBUFS without inheriting cartridge geometry.

## Portability rule

Source-level SDK contracts and logical names are the portable surface.
Calling sequences, executable containers, display geometry, and banked
handheld memory are machine-specific. See [P0-PORTABILITY.md](P0-PORTABILITY.md).
SM83 GBX binaries do not run natively on i386.
