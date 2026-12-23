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

Last updated: 2026-12-23 (second check), integration of the GBC graphical
Notes editor (`7a689e7`, `775e576`) and the x86 PC chain P2e–P4c2c
(`355877b`, `da80140`). The PC column now describes P4c2c. PC results are from QEMU unless the
Physical hardware row says otherwise.

| Area | Game Boy Color | PC (x86) on `main` | Parity status |
|---|---|---|---|
| Boot | MBC5 cartridge ROM, TanuX start screen, recovery key chords | BIOS 1.44 MB floppy, protected mode | Different by design |
| Console and shell | G-Shell: PATH lookup, scripts, pipes, redirection, `jobs`, `kill` | The same `c_sdk/sdcc/gsh.c` G-Shell as PID 2, with `jobs` and `kill`; the kernel shell stays as fallback (`gsh` relaunches). 400-line VGA scrollback, `pg` pager, `reboot`/`shutdown` | **Partial.** Same shell source; PC has no pipes yet (`sh: command failed`), starts in `/` not `/home`, and shows each command twice (contract C-038l) |
| Memory management | Banked WRAM arenas, SRAM backing, resource accounting | E820 map, physical page allocator, supervisor paging; one fixed user window switched among runnable processes | Different mechanisms; PC has no private address space per process yet |
| User/kernel separation | None (no hardware memory protection) | Ring 3 with U/S page bits; user pointers checked by the syscall gate; ring-3 faults recovered (status 255) | PC ahead in isolation; GBC hardware cannot match |
| System calls | ABI 6: numbered gate, 128 extended IDs | `int 0x80` ABI v0 (calls 0–52) behind an i386 SDK that exposes the GBC SDK's named operations; `0x30` stays diagnostic | **Partial.** Same names, PC-only numbers (rule 3). Mailbox IPC (`send`/`recv`) returns `-1` |
| Processes | Nine descriptors, parent/child, wait/exit status, bounded preemption, signals (INT, TERM, KILL) | Four-slot process table: spawn, wait, generation-checked `proc_signal` (INT, TERM, KILL; 128 + n statuses), PIT round-robin at 100 Hz, per-process CWD | **Partial.** Same model (rule 2). 4 slots vs 9; no terminal ownership, so any child of kernel PID 1 may signal any user process; Ctrl+C is recorded but not delivered to foreground jobs |
| Executables | GBX5/GBX6, independently built, installed without kernel rebuild | Architecture-tagged i386 executables from the packed floppy ramdisk; shared `c_sdk` apps built unchanged, including `grep`, `head`, `tail` and `wc` | Partial; fixed link base, no relocation; SM83 GBX is rejected |
| Filesystem | GBUFS: hierarchical, ROM factory layer plus writable SRAM, journaled, recovery | Read-only packed ramdisk (factory layer) plus a writable RAM overlay with directories, `restore` and `gb_replace_if` | **Partial.** Same factory/overlay semantics (rule 4); PC writes are lost on reboot until floppy write-back (0.8) |
| Input | Joypad, on-screen keyboard, D-pad pointer, shared input events | PS/2 keyboard mapped to the pad (owner 2026-12-23: Enter = A, Esc = B, lone Ctrl = Start, lone Alt = Select); Backspace deletes at prompts | Partial; no mouse or pointer on the PC yet |
| Display and GUI | 160 × 144 tiles, GBUI toolkit with text area and character picker; Desk and Files report Notes and Paint save results; graphical Notes editor (`notes`; `edit` stays); File tools can create a blank picture; title-bar Close dismisses notices | VGA text 80 × 25; the Game Boy 20 × 18 cell console is mapped onto it for text apps such as GBTop | **Gap.** No PC graphics canvas, Desk, Files or Notes yet |
| Documentation | `docs/USER-MANUAL.md` with a full command reference, now including Notes | `x86/docs/USER-MANUAL.md`, also on the floppy as `MANUAL.TXT` (`pg MANUAL.TXT`) | Aligned |
| Version label | Builds still named `gbunix-0.7.4*`; About Desk says GB/UNIX 0.7.4 | Kernel-shell `version` prints `TanuX PC P3h` (stale; the code is P4c2c) | **Out of step.** Owner chose shared `0.7.4.N` numbering with `v0.7.4.1` next (contract OQ-6); no `VERSION` file yet |
| Physical hardware | Pending for current builds | ThinkPad 380ED: P2a and P4b3c (`a7c8104`) floppies owner-confirmed; P4c1–P4c2c QEMU only | Both need validation on current builds |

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
