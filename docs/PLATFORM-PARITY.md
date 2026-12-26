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

Last updated: 2026-12-25 (evening), integration of the Game Boy chain at
`0a76922` (shared limit names in every packed file, `GB_REBOOT_CONFIRM`,
`TanuX` in the welcome line and editor, one set of `open` flags, GBUI geometry
from `gfx_area`) and the PC chain at `d279ee8` (pipes, Desk, Paint, Notes and Files,
floppy save at shutdown, Alt+Enter for the picker). PC results are from QEMU
unless the Physical hardware row says otherwise.

| Area | Game Boy Color | PC (x86) on `main` | Parity status |
|---|---|---|---|
| Boot | MBC5 cartridge ROM, TanuX start screen, recovery key chords | BIOS 1.44 MB floppy, protected mode | Different by design |
| Console and shell | G-Shell: PATH lookup, scripts, pipes, redirection, `jobs`, `kill`; the title shows the current directory (C-052), `ls` in columns (C-053), whole-file `cat` (C-041), and the `pg`, `reboot` and `shutdown` programs (C-054b, C-055b) | The same `c_sdk/sdcc/gsh.c` G-Shell as PID 2, with `jobs` and `kill`; the kernel shell stays as fallback (`gsh` relaunches). Starts in `/home`; the prompt shows the current directory; same `ls` columns and whole-file `cat`. 400-line VGA scrollback, `pg` pager, `reboot`/`shutdown`; `gb_console_size` (80 × 25, 400 kept) and `gb_key_char` in the `gbunix.h` shim | **Partial.** Same shell source; both have one two-stage pipe of 64 bytes, with status 141 for a writer whose reader ended (`docs/STREAMS.md`). A full process table now prints `Process table full` on both (C-016c), and the PC shows a submitted command once (C-011b). `pg`, `reboot` and `shutdown` are still separate sources: the PC packs `x86/user/pg.c`, `reboot.c` and `shutdown.c`, not the shared ones |
| Memory management | Banked WRAM arenas, SRAM backing, resource accounting | E820 map, physical page allocator, supervisor paging; one fixed user window switched among runnable processes | Different mechanisms; PC has no private address space per process yet |
| User/kernel separation | None (no hardware memory protection) | Ring 3 with U/S page bits; user pointers checked by the syscall gate; ring-3 faults recovered (status 255) | PC ahead in isolation; GBC hardware cannot match |
| System calls | ABI 6: numbered gate, 128 extended IDs | `int 0x80` ABI v0 (calls 0–60; 57–60 are `gfx_tiles`, `gfx_row`, `gfx_show` and `input_read`) behind an i386 SDK that exposes the GBC SDK's named operations; `0x30` stays diagnostic | **Partial.** Same names, PC-only numbers (rule 3). Mailbox IPC (`send`/`recv`) returns `-1` |
| Processes | Nine descriptors, parent/child, wait/exit status, bounded preemption, signals (INT, TERM, KILL) | Five-slot process table: spawn, wait, generation-checked `proc_signal` (INT, TERM, KILL; 128 + n statuses), PIT round-robin at 100 Hz, per-process CWD | **Partial.** Same model (rule 2). 5 slots vs 9; no terminal ownership, so any child of kernel PID 1 may signal any user process; Ctrl+C is recorded but not delivered to foreground jobs |
| Executables | GBX5/GBX6, independently built, installed without kernel rebuild | Architecture-tagged i386 executables from the packed floppy ramdisk; shared `c_sdk` apps built unchanged, including `grep`, `head`, `tail`, `wc`, the GBUI program `guidemo`, `topworker`, and `desk`, `paint`, `notes`, `notesmenu`, `files`, `fileview` and `fileops` | Partial; fixed link base, no relocation; SM83 GBX is rejected |
| Filesystem | GBUFS: hierarchical, ROM factory layer plus writable SRAM, journaled, recovery | Read-only packed ramdisk (factory layer) plus a writable RAM overlay with directories, `restore` and `gb_replace_if`; `/etc` with factory `screen.conf`, `input.conf` and `store.conf` (C-039); read-only `/boot` with `version` | **Partial.** Same factory/overlay semantics (rule 4); programs are listed only in `/usr/bin`, as on the Game Boy (C-006b); a clean `shutdown`, `reboot` or Ctrl+Alt+Del saves changed files to the boot floppy and the next start loads them (C-036e, fast mode); a power cut keeps the last saved copy and warns; a failed save names the reason and stops the shutdown. `mode=live` works as `fast` and says so; live mode and `sync` are for 0.8. The PC has no `/proc` |
| Input | Joypad, on-screen keyboard, D-pad pointer, shared input events | PS/2 keyboard mapped to the pad (owner 2026-12-23: Enter = A, Esc = B, lone Ctrl = Start, lone Alt = Select); Backspace deletes at prompts; input set `keyboard` from `/etc/input.conf`; typed characters through `gb_key_char`; PS/2 mouse and arrow-key pointer through `gb_input_read` (PAD and POINTER modes) and the unchanged shared `mouse.h` (C-033) | Partial; the PC has no TEXT mode, `gb_pointer` or `gb_keyboard_show` yet, and samples 50 times a second, not 60. Typed text entry in shared apps is common source (C-042c; Alt+Enter reaches the on-screen picker); Paint does not draw with the mouse; the GBC `gb_key_char` returns -1 until the keyboard dock |
| Display and GUI | 160 × 144 tiles, GBUI toolkit with text area and character picker; Desk and Files report Notes and Paint save results; graphical Notes editor (`notes`; `edit` stays); File tools can create a blank picture; title-bar Close dismisses notices; palette tokens (C-050), content-area query (C-051), navy splash | VGA text 80 × 25, ink on cream from the C-043 palette-token table (`x86/kernel/palette.h`); splash renders the shared navy logo; the Game Boy 20 × 18 cell console is mapped onto it for text apps such as GBTop; `gb_gfx_show` switches to 640 × 480 in 16 colours and draws the 160 × 144 canvas at `/etc/screen.conf` scale 2 or 3; the shared GBUI windows, menus, dialogs, prompt, text area, picker and file picker, and the shared Desk, Files, Paint and Notes, are built unchanged | **Partial.** Same GBUI source, C-050 palette tokens and C-051 `gfx_area` (`abi-test` compares the constants). Files offers no Run for PC programs, because `fileview.c` knows only Game Boy headers; whether apps keep their title row is open (OQ-14); palettes 3, 6 and 7 are approximated; text programs still use VGA text, not the canvas |
| Documentation | `docs/USER-MANUAL.md` with a full command reference, now including Notes | `x86/docs/USER-MANUAL.md`, also on the floppy as `MANUAL.TXT` (`pg MANUAL.TXT`) | Aligned |
| Version label | Builds are `gbunix-<VERSION>*`; banner, `ver` and `/boot/version` line 1 are `TanuX <VERSION>`; line 2 is `Game Boy Color alpha` | Kernel-shell `version` prints `TanuX <VERSION>` and `PC P4c2n experimental` from `x86/MILESTONE`; `/boot/version` has the same two lines | **Partial.** Shared number since `v0.7.4.1` (OQ-6). The Game Boy welcome line and editor title say `TanuX`; `x86/MILESTONE` still says P4c2n although the code has P4c3 (pipes), P4d3, P4e2 and P4f3 |
| Physical hardware | Pending for current builds | ThinkPad 380ED: P2a and P4b3c (`a7c8104`) floppies owner-confirmed; everything since P4c1 QEMU only, including graphics, the mouse, Desk and the floppy save. `hwtest` is on the floppy for the next hardware run | Both need validation on current builds |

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
