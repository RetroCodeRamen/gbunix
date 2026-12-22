# TanuX PC architecture — P1/P1b/P1c/P1d/P2a foundation

Native 32-bit i386 kernel, independently BIOS-bootable, implemented in
freestanding C and x86 assembly. This layer is deliberately independent of
the GBC jump table, GBX loader, and cartridge memory map.

P1c allocator and E820 passed clean build and QEMU tests earlier. P1d adds
the first interactive keyboard shell. P2a adds classic i386 paging
groundwork (identity map, CR3, CR0.PG) without user mode or a scheduler.
Measured P1d and P2a results are recorded in RESULTS.md.

## What exists now

- 16-bit BIOS boot sector and CHS floppy loader
- Bounded real-mode stage2 with INT 15h E820 collection and INT 12h fallback
- Flat protected-mode GDT (null, kernel code, kernel data)
- Kernel stack, BSS clear, and C entry `kernel_main`
- VGA text console at `0xB8000`, 80×25, with clear and backspace
- COM1 16550A diagnostics at `0x3F8`, 115200 8N1
- 256-entry protected-mode IDT and CPU exception stubs
- Remapped 8259 PIC with spurious IRQ7/IRQ15 checks and correct EOI
- PIT channel 0 tick counter at 100 Hz (`uint32_t`, wraps)
- Interrupt-driven PS/2 keyboard, set-1 make codes, Shift/Caps, 32-entry queue
- Checked physical page allocator for verified usable pages above 1 MiB
- Classic 4 KiB i386 paging: PMM-backed page directory/tables, identity map,
  supervisor-only, CR3 load and CR0.PG enable (no PSE/PAE, no `invlpg`)
- Interactive shell with `tanux> ` prompt mirrored on VGA and COM1
- Repeatable `make -C x86` image build
- Headless QEMU smoke test with monitor `sendkey` command injection
- Headless QEMU 16/32/64 MiB free-page and paging-overhead comparison

The kernel is linked as ELF32 i386 and converted to a flat binary. Host
libc is not linked. Compiler builtins that GCC may still emit are provided
locally (`memcpy`, `memset`, `memmove`, `memcmp`, `strlen`).

Linker flags request a non-executable stack (`-z noexecstack`) and the
kernel linker script uses separate R-E and RW load segments.

## Memory map used by this slice

| Range | Use |
|---|---|
| `0x00005000` | Stage2 E820/INT 12h boot map block |
| `0x00007C00` | Stage1 boot sector |
| `0x00008000` | Stage2 real-mode stub, 4 sectors |
| `0x00010000` | Kernel text/rodata/data/BSS, IDT, queues, allocator bitmaps |
| after BSS | 16 KiB kernel stack |
| `0x00090000` | Temporary protected-mode stack used only by the boot trampoline |
| `0x000B8000` | VGA text buffer |
| `0x3F8`–`0x3FF` | COM1 |
| I/O `0x20`/`0x21`, `0xA0`/`0xA1` | 8259 PIC |
| I/O `0x40`/`0x43` | PIT |
| I/O `0x60`/`0x64` | PS/2 keyboard |

Physical addresses above are unchanged. After P2a enables paging, the
mapped ranges are identity-mapped (VA == PA). Unmapped pages fault.

## P2a paging policy

Paging uses only classic 80386 4 KiB pages. CR4 is untouched. PDE/PTE `PS`
stays clear. TLB coherence uses a CR3 load at enable time; the code does
not assume 486 `invlpg`.

Page directory and page tables are allocated from the checked PMM and
zeroed before use. Overhead is exactly `1 + page_table_count` frames and
is reported on the serial log.

Identity-mapped, present, writable, supervisor-only (`U/S=0`):

1. Boot memory-map page at `BOOT_MMAP_ADDR` (`0x5000`)
2. Kernel image through stack (`_kernel_start` .. `_kernel_end`, page-rounded)
3. VGA text page at `0xB8000`
4. Every PMM-managed page in the 1 MiB–64 MiB window (allocator access)

Left not-present where safe:

- Page frame 0 (NULL trap)
- Other low memory not listed above (IVT/BDA, stage1/stage2, trampoline)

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

## Shell

`shell_run` never returns. Built-ins are `help`, `echo`, `clear`, `mem`,
`uptime`, and `version`. Output always appears on VGA and mirrors to COM1 when present. `mem`
reports whether the validated E820 map is available, the live free-page
count from the allocator, and paging status (on/off, table count, overhead).
`uptime` prints `pit_ticks()` and documents uint32 wrap at 100 Hz. `version`
prints `TanuX PC P2a`. Line editing supports Backspace, a 72-byte buffer
(71 printable characters plus terminator) with overflow discard through Enter,
and repeated prompts. There is no shell exit/debug-exit command on the
normal path.

## Privilege and isolation

The CPU stays in ring 0. There is no user mode, no syscall gate, and no
process table. Those belong to later P2 work. P2a only installs supervisor
page tables. The current GBC ABI uses a fixed SM83 jump table; that
mechanism is not reused here.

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

## Next hardware, not in this checkpoint

Physical ThinkPad testing waits until the coordinator verifies the shell
in QEMU. Later P2 work still adds ring-3 programs, descriptors, and a
scalable filesystem whose logical namespace can later import GBUFS without
inheriting cartridge geometry. P2a does not add privilege rings, syscalls,
disk drivers, or physical hardware changes.

## Portability rule

Source-level SDK contracts and logical names are the portable surface.
Calling sequences, executable containers, display geometry, and banked
handheld memory are machine-specific. See [P0-PORTABILITY.md](P0-PORTABILITY.md).
SM83 GBX binaries do not run natively on i386.
