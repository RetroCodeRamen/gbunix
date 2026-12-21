# P0/P1/P1b/P1c/P1d checkpoint results

## P1d status

Status: **PASS** — independent clean build and repeated QEMU shell checks
on Kitsune, 2026-12-21. Source implemented by Cursor and reviewed, corrected
and tested directly by the coordinator.

- Boot sector 512 bytes, stage2 2,048 bytes, kernel 13,506 bytes; floppy
  image 1,474,560 bytes. SHA-256:
  `bf630a61dc8adee265ef65ca1000806b83bb68d83dd56806b9eb6922179891c0`.
- `make -C x86 clean && make -C x86 test` passed twice after source corrections.
  Final qualification: real QEMU Pentium BIOS boot at 32 MiB, six E820 entries,
  PMM self-test, PIT/keyboard IRQ and breakpoint, VGA greeting, all six shell
  commands, unknown command, edited echo, Shift, Caps Lock, overflow discard
  and subsequent command, clear and repeated prompt. Actual VGA text-memory
  readback verified clear/help/prompt. No kernel success debug-exit.
- Separate QEMU test with COM1 absent verified VGA shell prompt.
- Corrected unused function build error; independent Shift keys and Caps Lock
  repeat handling; overlong line discarded through Enter; serial optional.
  Tightened test assertions to distinguish echoed input from command output.

| QEMU RAM | Free 4 KiB pages above 1 MiB (P1d) |
|---|---:|
| 16 MiB | 3808 |
| 32 MiB | 7904 |
| 64 MiB | 16096 |

The image is ready for the **owner's first removable-floppy boot test** on
IBM ThinkPad 380ED. No physical hardware or disk has been tested/written.
The OS has no disk driver or filesystem yet. Keep this image separate from
later development and do not install on the internal disk.

## P1c status

Status: **PASS** — independent clean build and repeated QEMU checks on
Kitsune, 2026-12-21. Stage1 512 bytes, stage2 2,048 bytes, kernel
11,810 bytes, floppy image 1,474,560 bytes. QEMU 32 MiB boot returned
SMOKE:OK (exit 33), including timer, keyboard and breakpoint. Six E820
entries and allocator self-test passed. The table above is from that run.

Coordinator corrected an unnecessary low-address BIOS data area
dereference rejected by GCC: the allocator already excludes all RAM below
1 MiB. Also validate E820 using 64-bit endpoints and clip valid intervals
to the 64 MiB managed window; retain rejection of malformed 64-bit wrap,
reserved overlaps and disabled usable records. Tests include the legitimate
reserved region ending at 4 GiB and high-address records. No physical disk
or hardware validation performed.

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

- No physical ThinkPad 380ED boot; QEMU shell gate passed, owner test pending
- No paging, processes, filesystem, or PC syscall ABI
- No GBC jump-table duplication
- QEMU success is not hardware validation
- Physical hardware and further IRQ/exception stress testing remain pending
- First physical floppy boot is now eligible; only the owner may perform it
