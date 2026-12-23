# TanuX platform parity

TanuX is one operating system with more than one hardware target. The Game
Boy Color (SM83) implementation is the architectural reference. The PC
(32-bit x86, BIOS) implementation follows its logical semantics where that
is practical, using its own machine mechanisms. Backward compatibility is
not required before 1.0.

This table records where the two targets stand on `main`. The integration
check updates it whenever an integrated change moves a row. Machine-specific
mechanisms and the portable semantic surface are defined in
[x86/docs/P0-PORTABILITY.md](../x86/docs/P0-PORTABILITY.md). The shared
rules both builders follow are in
[docs/contract/CONTRACT.md](contract/CONTRACT.md).

Last updated: 2026-12-23, integration of GBC desktop round trips 3–7,
controls audit and contract adoption (`e4c8b3b`). The x86 P2e–P4c1 chain
(`75de401`) is qualified on its branch but not yet on `main` (see the
integration log), so the PC column still describes P2d.

| Area | Game Boy Color | PC (x86) on `main` | Parity status |
|---|---|---|---|
| Boot | MBC5 cartridge ROM, TanuX start screen, recovery key chords | BIOS 1.44 MB floppy, protected mode | Different by design |
| Console and shell | G-Shell: PATH lookup, scripts, pipes, redirection, `jobs`, `kill` | Built-in kernel shell: `help`, `echo`, `clear`, `mem`, `uptime`, `version` | **Gap.** PC shell on `main` is a kernel diagnostic shell; the pending x86 chain runs the shared G-Shell |
| Memory management | Banked WRAM arenas, SRAM backing, resource accounting | E820 map, physical page allocator, supervisor paging | Different mechanisms; PC has no per-process address space yet |
| User/kernel separation | None (no hardware memory protection) | Ring 3 with U/S page bits; one disposable user context (two owned pages) | PC ahead in isolation; GBC hardware cannot match |
| System calls | ABI 6: numbered gate, 128 extended IDs | Vector `0x30` diagnostic exit only; no public IDs | **Gap.** No PC syscall path on `main` yet. It must expose the same named operations as the GBC SDK |
| Processes | Nine descriptors, parent/child, wait/exit status, bounded preemption, signals (INT, TERM, KILL) | One disposable context: create, run, explicit exit, fault recovery, cleanup | **Gap.** No process table, scheduler, wait or signals on PC `main` |
| Executables | GBX5/GBX6, independently built, installed without kernel rebuild | None; user code is a kernel-written stub | **Gap.** No PC loader on `main` |
| Filesystem | GBUFS: hierarchical, ROM factory layer plus writable SRAM, journaled, recovery | None | **Gap.** Logical path and factory/writable semantics must follow GBUFS |
| Input | Joypad, on-screen keyboard, D-pad pointer, shared input events | PS/2 keyboard via IRQ1 | Partial; PC has no shared logical input events yet |
| Display and GUI | 160 × 144 tiles, GBUI toolkit; Desk and Files report Notes and Paint save results; File tools can create a blank picture; title-bar Close dismisses notices | VGA text and serial console | **Gap.** No PC GUI |
| Documentation | `docs/USER-MANUAL.md` refreshed with a full command reference | None on `main` | **Gap** until the x86 chain lands (it adds a PC manual) |
| Version label | Builds still named `gbunix-0.7.4*`; About Desk says GB/UNIX 0.7.4 | `version` prints `TanuX PC P2d` | **Out of step.** Owner chose shared `0.7.4.N` numbering with `v0.7.4.1` next (contract OQ-6); no `VERSION` file yet |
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
5. Shared application sources under `c_sdk/` are built by both targets. A PC
   change is qualified against the `c_sdk/` on `main`, not against an older
   copy on its branch.
