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

Last updated: 2026-12-24 (evening check), integration of the Game Boy chain
at `88cb0f4` (whole-file `cat`, keyboard-first text entry, navy splash,
prompt that follows `cd`, `ls` columns, `pg`, `reboot`, `shutdown`) and the
PC chain at `c3aaab4` (the same shared G-Shell, `ls` and `cat`, navy splash,
clean root listing, `/home` start, `hwtest`). PC results are from QEMU unless
the Physical hardware row says otherwise.

| Area | Game Boy Color | PC (x86) on `main` | Parity status |
|---|---|---|---|
| Boot | MBC5 cartridge ROM, TanuX start screen, recovery key chords | BIOS 1.44 MB floppy, protected mode | Different by design |
| Console and shell | G-Shell: PATH lookup, scripts, pipes, redirection, `jobs`, `kill`; the title shows the current directory (C-052), `ls` in columns (C-053), whole-file `cat` (C-041), and the `pg`, `reboot` and `shutdown` programs (C-054b, C-055b) | The same `c_sdk/sdcc/gsh.c` G-Shell as PID 2, with `jobs` and `kill`; the kernel shell stays as fallback (`gsh` relaunches). Starts in `/home`; the prompt shows the current directory; same `ls` columns and whole-file `cat`. 400-line VGA scrollback, `pg` pager, `reboot`/`shutdown`; `gb_console_size` (80 × 25, 400 kept) and `gb_key_char` in the `gbunix.h` shim | **Partial.** Same shell source; PC has no pipes yet (`sh: command failed`) and shows each command twice (contract C-038x). `pg`, `reboot` and `shutdown` are still separate sources: the PC packs `x86/user/pg.c`, `reboot.c` and `shutdown.c`, not the shared ones |
| Memory management | Banked WRAM arenas, SRAM backing, resource accounting | E820 map, physical page allocator, supervisor paging; one fixed user window switched among runnable processes | Different mechanisms; PC has no private address space per process yet |
| User/kernel separation | None (no hardware memory protection) | Ring 3 with U/S page bits; user pointers checked by the syscall gate; ring-3 faults recovered (status 255) | PC ahead in isolation; GBC hardware cannot match |
| System calls | ABI 6: numbered gate, 128 extended IDs | `int 0x80` ABI v0 (calls 0–56; 53–56 are `display_info`, `input_info`, `store_info`, `console_size`) behind an i386 SDK that exposes the GBC SDK's named operations; `0x30` stays diagnostic | **Partial.** Same names, PC-only numbers (rule 3). Mailbox IPC (`send`/`recv`) returns `-1` |
| Processes | Nine descriptors, parent/child, wait/exit status, bounded preemption, signals (INT, TERM, KILL) | Four-slot process table: spawn, wait, generation-checked `proc_signal` (INT, TERM, KILL; 128 + n statuses), PIT round-robin at 100 Hz, per-process CWD | **Partial.** Same model (rule 2). 4 slots vs 9; no terminal ownership, so any child of kernel PID 1 may signal any user process; Ctrl+C is recorded but not delivered to foreground jobs |
| Executables | GBX5/GBX6, independently built, installed without kernel rebuild | Architecture-tagged i386 executables from the packed floppy ramdisk; shared `c_sdk` apps built unchanged, including `grep`, `head`, `tail` and `wc` | Partial; fixed link base, no relocation; SM83 GBX is rejected |
| Filesystem | GBUFS: hierarchical, ROM factory layer plus writable SRAM, journaled, recovery | Read-only packed ramdisk (factory layer) plus a writable RAM overlay with directories, `restore` and `gb_replace_if`; `/etc` with factory `screen.conf`, `input.conf` and `store.conf` (C-039) | **Partial.** Same factory/overlay semantics (rule 4); programs are listed only in `/usr/bin`, as on the Game Boy (C-006b); PC writes are lost on reboot until floppy write-back (0.8); `store.conf` `mode=fast`/`live` is read but both keep writes in RAM |
| Input | Joypad, on-screen keyboard, D-pad pointer, shared input events | PS/2 keyboard mapped to the pad (owner 2026-12-23: Enter = A, Esc = B, lone Ctrl = Start, lone Alt = Select); Backspace deletes at prompts; input set `keyboard` from `/etc/input.conf`; typed characters through `gb_key_char` | Partial; no mouse or pointer on the PC yet. Typed text entry in shared apps is common source (C-042b); the GBC `gb_key_char` returns -1 until the keyboard dock. PC gap: Ctrl or Alt with a letter that has no chord still types the letter |
| Display and GUI | 160 × 144 tiles, GBUI toolkit with text area and character picker; Desk and Files report Notes and Paint save results; graphical Notes editor (`notes`; `edit` stays); File tools can create a blank picture; title-bar Close dismisses notices; palette tokens (C-050), content-area query (C-051), navy splash | VGA text 80 × 25, ink on cream from the C-043 palette-token table (`x86/kernel/palette.h`); splash renders the shared navy logo; the Game Boy 20 × 18 cell console is mapped onto it for text apps such as GBTop; `/etc/screen.conf` scale 2 or 3 is read but there is no canvas to scale | **Gap.** No PC graphics canvas, Desk, Files or Notes yet. The PC shim has the C-050 palette tokens `gbtop` uses; its provisional `gfx_area` selectors differ from the shared C-051 ones (0–3 are X, Y, W, H in cells, not W, H in pixels, then COLS, ROWS) and must change before an app that uses it is packed |
| Documentation | `docs/USER-MANUAL.md` with a full command reference, now including Notes | `x86/docs/USER-MANUAL.md`, also on the floppy as `MANUAL.TXT` (`pg MANUAL.TXT`) | Aligned |
| Version label | `VERSION` is `0.7.4.2+dev`; builds are `gbunix-0.7.4.2+dev*`; banner `TanuX 0.7.4.2+dev` | Kernel-shell `version` prints `TanuX 0.7.4.2+dev` and `PC P4c2i experimental` from `x86/MILESTONE` (the code also has P4c2j–P4c2n and P4c2d) | **Partial.** Shared number since `v0.7.4.1`; the Game Boy About Desk card still says `GB/UNIX 0.7.4`. Contract OQ-6 still reads as pending the owner |
| Physical hardware | Pending for current builds | ThinkPad 380ED: P2a and P4b3c (`a7c8104`) floppies owner-confirmed; P4c1–P4c2n QEMU only. `hwtest` is on the floppy for the next hardware run | Both need validation on current builds |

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
