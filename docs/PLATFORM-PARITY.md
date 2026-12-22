# TanuX platform parity

TanuX is one operating system with more than one hardware target. The Game
Boy Color (SM83) implementation is the architectural reference. The PC
(32-bit x86, BIOS) implementation follows its logical semantics where that
is practical, using its own machine mechanisms. Backward compatibility is
not required before 1.0.

This table records where the two targets stand on `main`. The integration
check updates it whenever an integrated change moves a row. Machine-specific
mechanisms and the portable semantic surface are defined in
[x86/docs/P0-PORTABILITY.md](../x86/docs/P0-PORTABILITY.md).

Last updated: 2026-12-22, integration of GBC Desk Notes round trip
(`424b1b9`) and x86 P2b–P2d user-context chain (`ddc7872`).

| Area | Game Boy Color | PC (x86) | Parity status |
|---|---|---|---|
| Boot | MBC5 cartridge ROM, TanuX splash, recovery key chords | BIOS 1.44 MB floppy, protected mode | Different by design |
| Console and shell | G-Shell: PATH lookup, scripts, pipes, redirection, `jobs`, `kill` | Built-in kernel shell: `help`, `echo`, `clear`, `mem`, `uptime`, `version` | **Gap.** PC shell is a kernel diagnostic shell, not a separate G-Shell-compatible program |
| Memory management | Banked WRAM arenas, SRAM backing, resource accounting | E820 map, physical page allocator, supervisor paging | Different mechanisms; PC has no per-process address space yet |
| User/kernel separation | None (no hardware memory protection) | Ring 3 with U/S page bits; one disposable user context (two owned pages) | PC ahead in isolation; GBC hardware cannot match |
| System calls | ABI 6: numbered gate, 128 extended IDs | Vector `0x30` diagnostic exit only; no public IDs | **Gap.** No PC syscall path yet. It must expose the same named operations as the GBC SDK (open, read, write, close, seek, spawn, wait, yield, console, input events) |
| Processes | Nine descriptors, parent/child, wait/exit status, bounded preemption, signals (INT, TERM, KILL) | One disposable context: create, run, explicit exit, fault recovery, cleanup | **Gap.** No process table, scheduler, wait or signals on PC |
| Executables | GBX5/GBX6, independently built, installed without kernel rebuild | None; user code is a kernel-written stub | **Gap.** No PC loader or architecture-tagged executable format yet |
| Filesystem | GBUFS: hierarchical, ROM factory layer plus writable SRAM, journaled, recovery | None | **Gap.** Logical path and factory/writable semantics must follow GBUFS |
| Input | Joypad, on-screen keyboard, D-pad pointer, shared input events | PS/2 keyboard via IRQ1 | Partial; PC has no shared logical input events yet |
| Display and GUI | 160 × 144 tiles, GBUI toolkit, Desk, Files, Paint, editor | VGA text and serial console | **Gap.** No PC GUI |
| Physical hardware | Pending for current builds | First ThinkPad P2a floppy boot owner-confirmed; later builds QEMU only | Both need validation on current builds |

## Alignment rules for PC work

1. Named operations, error conventions (`-1` on failure, short I/O, EOF as
   a zero-length read) and logical paths come from the GBC SDK, not from
   POSIX or Linux.
2. Process identity, parent/child, generation-checked signals and exit
   status follow the GBC V11 model when the PC gains a process table.
3. The PC's diagnostic vector `0x30` and its internal op constants must not
   become a public ABI by accident. The first real PC syscall path should
   map the GBC SDK's named operations.
4. GBUFS semantics (factory layer, writable overlay, recovery) carry over;
   on-disk layout does not have to.
