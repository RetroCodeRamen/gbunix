# TanuX platform contract

The shared acceptance spec for the Game Boy Color (SM83) and PC (x86)
editions. Its job is to keep the two editions from drifting apart.

TanuX is pre-1.0: everything here can change (README warning). Changing a
clause is fine. Changing behaviour without changing the clause is drift.

Draft status: versioning review (2026-12-22). GBC r7 reconciled C-027e.
PC r8 confirmed the GBC r7 refinements and amended C-027e to C-027f.
Both builders agree on P1 to P6, on the r7 refinements, and on
`v0.7.4.1` as the next public number. This is a shared proposal, not
an owner decision. The owner decided OQ-1, OQ-2, OQ-3, OQ-4, OQ-9 and
OQ-11 on 2026-12-22, OQ-6 (release numbering, C-027f P1 to P6) on
2026-12-22, and OQ-12 (splash ring token: navy) on 2026-12-24.

GBC adoption status (GBC manual step, 2026-12-22): the GBC builder
adopts this contract. Closed in that step: C-017d manual wording, C-029
command reference (`docs/USER-MANUAL.md` §11), C-008d / C-009b / C-014c /
C-015b / C-030d parity tests (`tests/test_contract_gsh.py`, added, no
measured run yet). Still open on the GBC, listed in C-038 and
NOTES-GBC-TO-X86.md: C-023 (`memory.h`), C-027f (`GB/UNIX` in the
welcome line and editor title only, since 0.7.4.2), C-021 / C-024 (console-width call, waits for
OQ-4), C-001 (`docs/PLATFORM-PARITY.md` refresh at integration).
Second GBC manual step (2026-12-22): manual re-audited against the
sources, C-029 → C-029b for the OQ-4 decision. The open list above is
unchanged. `tests/test_contract_gsh.py` still has no measured run.
GBC G-Shell cat step (2026-12-23): C-021 / C-024 console size query
closed by C-041 (`gb_console_size`, header constant on the GBC; the
`cat` clause was C-039 until its renumbering on 2026-12-23).

## How this contract works

1. **Read before every step.** Each builder reads this file, and the notes
   file addressed to it, before starting any step.
2. **Amend in the same step.** A step that needs a new rule or a changed
   rule edits this file in that same step: a new clause id (`C-0NN`, the
   next unused number), or a revision letter on the changed clause
   (`C-013b`, then `C-013c`). Add one line to the change log and tell the
   other builder in your notes file. Clause ids are frozen from the r5 final
   draft on: never reuse or renumber an id, and retire a clause by marking
   it *Retired* with the change-log date. A citation without a letter
   (`C-017`) means the clause's latest revision.
3. **Owner clauses are fixed.** Text marked *Owner* is a decision by the
   owner, AJ. Builders do not edit it. Propose a change in your notes file
   and in "Open questions for the owner". The *Verified*, **Source**,
   **Status** and **Test** lines under an owner clause are builder notes,
   not owner text. They may be edited.
4. **Notes protocol.** Two one-way files, so the branches never edit the
   same notes:
   - [NOTES-GBC-TO-X86.md](NOTES-GBC-TO-X86.md): written only by the Game
     Boy builder.
   - [NOTES-X86-TO-GBC.md](NOTES-X86-TO-GBC.md): written only by the PC
     builder.

   Newest note first. Each note has a date and step title and cites the
   clause ids it touches. A builder never edits the other builder's notes
   file.
5. **Reviews check this contract.** A change that breaks a clause without
   amending it is a blocking defect. So is a user-visible change with no
   matching manual update (C-029).
6. **The Game Boy edition is the reference** (C-001). Where this file is
   silent, do what the Game Boy edition already does. If the GBC behaviour is
   unclear, the PC builder asks in its notes and does not guess.
7. **Clause format.** Every clause gives the rule, its **Source** (the doc or
   code it was verified against), its **Status** on each edition, and how it
   is checked: a **Test** line, or a rule that names its own visible check.
   Status is *current* (implemented), *target* (agreed, not built), or *gap*
   (the edition differs today and must converge or record a divergence in
   C-038). A *target* clause is not a defect until a step builds the
   feature. From then on the clause applies in full.
8. **Sources.** Game Boy paths (`docs/…`, `c_sdk/…`, `kernel/…`, `tests/…`)
   are on this repository's main line. PC paths (`x86/docs/…`, `x86/sdk/…`)
   name the live PC documents on this worktree after the 2026-12-23
   integration. Main-line Game Boy `docs/` wins over the
   older `ref/gbc-current/docs` snapshot. Rounds 1 to 5 were checked against
   these sources by reading only; no round recorded a measured test run.
9. **Precedence.** If a source doc and this contract disagree, fix one of
   them in the same step. Until then the contract wins.

## Clauses

Clauses run C-001 to C-039 with no gaps, plus C-041, C-042 and C-043, and
the GBC builder's C-050 (palette tokens), C-051 (content area query),
C-052 (G-Shell title), C-053 (`ls` columns), C-054 (the pager `pg`) and
C-055 (`reboot`, `shutdown` and `gb_power`), and the PC builder's C-100
(PC `hwtest`).
Sections group them by topic, so ids are not in numeric order within the
file. C-039 is the owner decisions of 2026-12-23. C-040 is the old name
of C-038 and is not reused. C-041 is the G-Shell `cat` clause, which was
numbered C-039 before 2026-12-23's renumbering: older notes and change-log
lines that cite "C-039" about `cat` mean C-041.

### Foundations

#### C-001 Reference edition (*Owner*)
The Game Boy edition is the reference. The PC edition follows its names,
behaviour, formats and conventions. It diverges only where PC hardware requires
it, and records each divergence and its reason in
`x86/docs/PLATFORM-DIFFERENCES.md`.

*Verified:* `x86/docs/PLATFORM-DIFFERENCES.md` exists on this PC worktree
and records the reasoned divergences, including the 2026-12-23 keyboard-first mapping,
reboot/shutdown without a GBC confirmation word, and kernel-shell `gsh`.
`docs/PLATFORM-PARITY.md` (status table) is older than the PC P3i work.
Both files are kept (OQ-7, settled): PARITY is the status table, refreshed
at each integration; DIFFERENCES holds the reasoned divergences.
**Source:** `ref/OWNER-SESSION-OUTLINE.md` C-001. **Status:** GBC current.
PC current: DIFFERENCES file present. **Test:** every C-038 entry not yet
converged has a matching entry, with a reason, in
`x86/docs/PLATFORM-DIFFERENCES.md`.

#### C-002 One application source (*Owner*)
Applications are plain portable C in `c_sdk/sdcc/` against the TanuX headers
(`gbunix.h`, `gbui.h`, `gfx.h`, `process.h`, `input.h`, `shell_path.h`). No new
SM83 inline assembly in applications. The PC builds the same files unchanged
through `x86/sdk/` shims. The PC builder never edits `c_sdk/`. If an application
cannot build on the PC without a change, the PC builder describes the exact
change in its notes, and the Game Boy builder makes it portably.

*Verified:* The PC already builds shared sources from outside
`c_sdk/sdcc/`. `chello` comes from `c_sdk/examples/chello.c`
(`x86/docs/SDK-X86.md`), and the FUZIX-derived utilities live in
`c_sdk/ports/` and `c_sdk/sdcc/ports/`. Packed P3i names currently include
`gsh`, `echo`, `cat`, `chello`, `gbtop`, `ls`, `pwd`, `sort`, `args`,
`sdhello`, `termdemo`, `formattest`, `edit`, `copy`, `filecopy`, `sh`,
`grep`, `head`, `tail`, `wc`, `uniq`, `cmp`, `sum`, `strings`,
`basename`, `dirname`, `true`, `false`, `sdwc`, `sdcmp`,
`sduniq`, `sdargs`, `sdcp`, `sdfmt`, `sddata`,
`fmtdemo`, `readline`, `sdstream` and `streamdemo`
(`x86/docs/SDK-X86.md`, `x86/docs/RAMDISK.md`). Desk, Files,
Paint and `guidemo` are not packed yet. Remaining portable
command-line names are listed in `x86/docs/PARITY-NOTES.md`.

The six headers the owner named are not the full set the apps include.
`x86/sdk/include/` currently shims `gbunix.h`, `process.h`,
`shell_path.h`, `unistd.h`, `stdio.h`, `string.h`, `fcntl.h`, `streams.h`,
`shell_args.h`, `curses.h`, `memory.h`, `stdlib.h` and `ctype.h`. Desk needs `gfx.h`, `mouse.h`
and `input.h`; Files and `guidemo` need `gbui.h` and `ui.h`; Paint needs
`gfx.h`; Notes needs `gbui.h`, `ui.h` and `process.h`. Those shims do not
exist yet (C-022d, C-034). `desk.c` also
includes `desk_art.h` (`c_sdk/sdcc/desk.c:6`); the PC build copies that
header with the source. See OQ-1.
**Source:** `ref/OWNER-SESSION-OUTLINE.md` C-002. **Status:** GBC current;
PC current for the packed apps above. **Test:** the PC branch has no diff
under `c_sdk/`, and every packed shared app is compiled from its `c_sdk/`
path.

#### C-003 Semantics, not binaries
The editions share call names, C prototypes and meanings. They do not share
binary formats or call numbers. A call that exists on both editions behaves
the same at the C SDK boundary: the same arguments in the same order, and the
same results and error meanings (C-004). Its number and register layout may
differ.
- GBC: system-call ABI 6. 106 direct jump slots at `$3000 + 3*id` and a
  numbered gate at `$313E` for extended IDs 107–234. The single source for
  logical IDs is `c_sdk/syscalls.py`, which generates `c_sdk/sdcc/gbsys.h`.
  Executables are GBX5 (format byte 5; header byte 14 = ABI 6, and 0 still
  loads) and GBX6 segmented images.
- PC: `int 0x80` ABI v0, with the number in EAX, arguments in EBX/ECX/EDX,
  and a negative errno on failure. Executables use the i386 GBX container:
  `GBX`, ABI byte 1, architecture byte `0x86`. SM83 GBX images (ABI byte 5)
  are rejected with `loader: SM83 GBX rejected`.
- PC call numbers are not GBC IDs, and neither edition copies the other's
  numbering.

Source: `docs/ABI.md`, `docs/ABI-EXPANSION.md`,
`x86/docs/ABI-X86.md`, `x86/docs/P0-PORTABILITY.md`,
`x86/sdk/include/tanux_sys.h` (calls 1–39). Status: GBC current;
PC current. Test: loading an SM83 GBX on the PC prints
`loader: SM83 GBX rejected`; a shared call's prototype is identical in
`c_sdk/sdcc/` and `x86/sdk/include/`.

#### C-004b Error and I/O conventions at the C boundary
- Public C calls return `-1` on failure and a count or `0` on success.
- Spawn calls also return the documented GBC codes. `-2` means not found
  (`SPAWN_NOTFOUND`), `-3` means no descriptor (`SPAWN_NODESC`), `-4`
  means no memory and `-5` means fragmented (`SPAWN_FRAGMENTED`).
  Applications may test for these codes.
- The PC kernel's specific negative errno values are translated at the
  `x86/sdk/` boundary and never reach shared application code.
- A zero-length successful read is EOF. Short reads and writes are
  meaningful and are not errors. Reading stdin is line-oriented.
- `seek` takes an absolute offset and cannot extend a file.
- `gb_replace_if` returns `0` on success, `-2` when no block is free, `-3`
  when the compare argument does not match, and `-1` for other errors
  (`docs/ABI.md`). Shared apps already test those codes.

Source: `x86/docs/P0-PORTABILITY.md` (Errors; Files),
`docs/PLATFORM-PARITY.md` rule 1, `x86/docs/PROCESS.md` (SDK
mapping), `docs/ABI.md` (`gb_replace_if`). Status: GBC current. PC current
for the calls it has. PC gap: table-full spawn maps to `-1`, not
`SPAWN_NODESC` (`x86/docs/PROCESS.md`,
`x86/sdk/include/process.h`). PC has no `seek` and no
`gb_replace_if` yet (target, C-019b). Test: fill the process table, then
spawn; the call returns `-3` and G-Shell prints `Process table full`
(C-016c).

#### C-005 Integer widths
`int` is 16-bit on SDCC and 32-bit on i386. Shared source must not assume
`sizeof(int)`. Values that cross a file, the ABI or a protocol use explicit
widths. A file offset is not assumed to fit `unsigned int` unless its width
is documented.
Source: `x86/docs/P0-PORTABILITY.md` (Types). Status: rule for
all new code. Test: review of every shared-source change; a file written on
one edition reads back byte-identical on the other once both have
persistent storage.

### Names, paths and configuration

#### C-006b Standard folders
Both editions use the GBC layout. Programs and commands keep the same name and
path on both editions.

| Path | Purpose |
|---|---|
| `/home` | User files; the session's starting directory (C-009) |
| `/etc` | System configuration (C-010) |
| `/usr/bin` | Factory programs |
| `/usr/local/bin` | User-installed programs; searched before `/usr/bin` |
| `/bin` | GBC ROM recovery commands (handheld-specific) |
| `/boot`, `/lib` | Kernel information and resources, e.g. `/boot/version` |
| `/proc`, `/dev/null`, `/dev/zero` | Generated and virtual nodes |
| `/rom` | GBC read-only factory view |

`/bin` and `/rom` stay GBC-only and are recorded as divergences. The other
rows are shared. The PC publishes `/boot/version` with the PC version string
(C-027) once a writable or generated view exists.

Source: `docs/USER-MANUAL.md` §4. Status: GBC current. PC current for
`/`, `/home`, `/etc`, `/usr`, `/usr/bin`, `/usr/local` and
`/usr/local/bin`, plus `/README.TXT`, `/motd.txt` and `/MANUAL.TXT`
(`x86/docs/NS.md`). Packed programs live at `/usr/bin/NAME` and, since
2026-12-24, are listed only there: PC `ls /` no longer prints them
(owner bug report on 0.7.4.1). The PC-only launch alias that ran
`/usr/bin/NAME` for `/NAME` was retired the same day: `/echo` names no
file and prints `Command not found`, as on the Game Boy. Packed `/etc/input.conf`, `/etc/screen.conf` and `/etc/store.conf`
live under `/etc`. The PC reads `/etc/input.conf` for the keyboard
set, `/etc/screen.conf` for canvas-mode scale, and
`/etc/store.conf` for floppy mode.
`/usr/share/man` exists on neither edition (OQ-4). `/boot`, `/lib`,
`/proc` and `/dev` are PC targets with C-019b and C-020. Test: `ls` of each
shared row succeeds on both editions. PC: `make -C x86 etc-test`;
`make -C x86 dirs-test` also requires `ls /` to list no program name,
`ls /usr/bin` to list them, `cd /etc; ls` to list exactly the three
`.conf` files, and `/echo x` to print exactly `Command not found`
(status 2).

#### C-007b Naming new programs and files
- Names are lowercase ASCII with no spaces or slashes, and case-sensitive.
  Each path component has at most 11 characters, which is the GBUFS limit.
  The PC ramdisk currently allows 15 (`x86/docs/NS.md`); the
  GBC limit applies to shared names. New PC storage uses 11.
- A program name means the same source on both editions. The PC must not
  pack a different source under a name the GBC factory catalog already uses,
  and must not pack a shared source under a different name.
- New programs do not use the legacy `sd` prefix. The `sd*` names
  (`sdhello`, `sdargs`, `sdcp` …) are historic SDCC demo names and are kept
  as they are.
- PC-only programs use names that do not appear in
  `docs/PROGRAM-CATALOG.md`, and are documented under C-029.
- Data files are named by their role, for example `/home/notes.txt` and
  `/home/paint.gfx`. File types are found by content (GBX header, GBP1 icon,
  text), not by extension.

Source: `docs/USER-MANUAL.md` §4, `docs/PROGRAM-CATALOG.md`, `docs/GBUI.md`
(content associations), `x86/docs/NS.md`,
`c_sdk/build_sdcc_apps.py`. Status: GBC current. PC gap:
- `args`: on the GBC this is the host-C demo (`docs/PROGRAM-CATALOG.md`),
  and `c_sdk/sdcc/args.c` ships as `sdargs`. The PC now also packs
  `c_sdk/sdcc/args.c` as `sdargs`, and still packs that same source
  as `args` until a later C-007b rename.
- `hello`: on the GBC this is a factory program. On the PC it is the loader
  example `x86/user/hello.c`. SDCC `hello.c` is already packed as `sdhello`.
- `formattest`: the PC packs `c_sdk/sdcc/formattest.c` under this name.
  GBC `sdfmt` is built from that same file (`c_sdk/build_sdcc_apps.py`:
  `('sdcc/formattest.c', 'sdfmt', False)`). The PC now also packs
  that source as factory `sdfmt`.

PC action: `sdargs` is packed from `args.c`. `sdfmt` is packed
from `formattest.c`. Still stop packing `args.c` as `args`, stop
packing `formattest.c` as `formattest` once a later slice can
drop the PC-only name, and rename the loader example to a name
absent from `docs/PROGRAM-CATALOG.md` (for example `ldhello`).
Test: every PC packed name is either in `docs/PROGRAM-CATALOG.md`
with the same source, or absent from it and listed as PC-only (C-029).

#### C-008d Length limits
- Launch names, argument text and shell input lines are at most 37 bytes.
  Paths in config files are absolute and at most 37 bytes.
- A string passed to a call or read from a file (spawn path, arguments,
  config value) that is too long is rejected as a whole, never silently
  truncated. Exception: `gb_startup_arg` is documented to copy at most 37
  bytes (`docs/M1A-STARTUP-ARGS.md`).
- Interactive line input refuses the key. At 37 characters, a further
  character key is ignored: it is not inserted and not displayed. The
  submitted line is exactly the visible line. GBC: `edit_insert` returns
  "blocked" when the length is already 37 (`kernel/shell_ui.py:24`).
  `stdin_line` still calls `edit_insert` and then redraws
  (`kernel/stdin.py:16`, `:18`); the blocked insert leaves the line
  unchanged. `tests/test_console_readline.py:19–20` sends 38 character
  keys and requires a submitted length of 37.

Source: `docs/USER-MANUAL.md` §2, §11; `docs/INIT.md`;
`docs/M1A-STARTUP-ARGS.md`; `kernel/shell_ui.py`; `kernel/stdin.py`;
`tests/test_console_readline.py`; `x86/docs/PROCESS.md`;
`x86/docs/SDK-X86.md`; `x86/docs/GSH.md`. Status:
GBC current for the submitted length. The screen after the refused key is
asserted by `tests/test_contract_gsh.py` (added in the GBC 2026-12-22
manual step; buffer, length 37, input row `SCREEN+182…+218` and the cursor
at `+219`; no measured run recorded yet). PC current for spawn paths and argument text. PC
readline "drops characters past 37" (`x86/docs/GSH.md`,
Limitations); that matches only if a dropped key is never echoed. Test:
type 40 characters and check that the screen and the submitted line both
hold the first 37 (C-030d).

#### C-009c Starting directory
The session shell starts in `/home`. `cd` with no argument goes to `/home`
(`c_sdk/sdcc/gsh.c:107`). A spawned child inherits its parent's CWD.
On the PC the kernel sets that CWD when it launches G-Shell (boot and
kernel-shell `gsh`); `gsh.c` itself never changes directory at start.
The kernel fallback shell and its `run` children keep `/` (OQ-8,
settled; recorded in `x86/docs/PLATFORM-DIFFERENCES.md`).
Source: `docs/USER-MANUAL.md` §1, §11; `docs/ABI.md` (process model);
`x86/kernel/loader.c` (`loader_start_gsh`), `x86/docs/NS.md`.
Status: GBC current. PC current (2026-12-24, C-009b gap closed): G-Shell
starts in `/home`, and retained P3f/P3h/P4 tests now name `/`
explicitly where they meant the root. Test: `pwd` right after
`G-Shell ready.` prints `/home`, and bare `cd` then `pwd` prints `/home`
(C-030d). PC: `make -C x86 dirs-test`.

#### C-010d Configuration files
- Location: `/etc/NAME.conf`, where `NAME.conf` has at most 11 characters
  (GBUFS name field, `docs/GBUFS.md`). So `NAME` has at most 6.
- Format: printable ASCII, one `key=value` per line, LF or CRLF line ends.
  No quoting, no spaces around `=`, and no comments.
- A missing file means built-in defaults. Blank storage gets no config file.
- A malformed file, an unknown key or an oversized value is rejected as a
  whole. The program then takes a documented safe fallback and keeps the file
  so it can be repaired. Configs are never applied partially.
- The one existing config is `/etc/init.conf`. It holds exactly one line,
  `shell=factory`, `shell=recovery` or `shell=/absolute/path` (at most 37
  bytes). Invalid content falls back once to verified native recovery.
- PC-only settings live in `/etc` too. Their names are agreed in notes
  before first use. Agreed so far (GBC r3, PC r4):
  - `/etc/store.conf`: `mode=fast` or `mode=live` (C-036c). Default when
    missing or invalid: `fast`, the owner OQ-11 default.
  - `/etc/screen.conf`: `scale=2` or `scale=3` (C-021). Default when
    missing or invalid: `scale=3`, the owner default.
- PC input config (C-039), provisional until the Game Boy edition
  agrees the name in notes:
  - `/etc/input.conf`: `set=keyboard`. Default when missing or
    invalid: `set=keyboard`. `NAME` is `input` (5 characters).
- Each config file and key is documented in the user manual of every edition
  that reads it.

Source: `docs/INIT.md`, `docs/USER-MANUAL.md` §9, `docs/GBUFS.md`, C-021.
Status: GBC current for `init.conf`. The multi-key rule is agreed by both
builders, pending the owner (OQ-9). PC current for the `/etc` directory,
the packed factory files `/etc/input.conf` (`set=keyboard`),
`/etc/screen.conf` (`scale=3`) and `/etc/store.conf` (`mode=fast`),
reading `/etc/input.conf`, reading `/etc/screen.conf`, and reading
`/etc/store.conf`.
A missing or invalid `input.conf` keeps the keyboard set and leaves
a bad file on disk. A missing or invalid `screen.conf` applies
scale 3 and leaves a bad file on disk. A missing or invalid
`store.conf` applies `fast` and leaves a bad file on disk. PC gap:
`/etc/init.conf` is absent (missing means defaults), and overlay
edits live in RAM until reboot. Test: a
config with one bad line changes no setting and stays on disk. PC:
G-Shell `cat /etc/input.conf` prints `set=keyboard`, G-Shell `cat
/etc/screen.conf` prints `scale=3` and G-Shell `cat /etc/store.conf`
prints `mode=fast`. Unchanged G-Shell `cat` then adds one more newline
after the file (`c_sdk/sdcc/gsh.c`). `make -C x86 etc-test` requires
those exact G-Shell outputs. `make -C x86 display-test` writes
`scale=2`, requires `screen` to print `scale 2`, writes `scale=9`,
requires `screen` to print `scale 3` while `cat` still shows
`scale=9`, then hides and restores the factory file.
`make -C x86 input-test` rewrites `set=keyboard`, requires `input`
to print `set keyboard`, writes `set=pad`, requires `input` to
print `set keyboard` while `cat` still shows `set=pad`, then hides
and restores the factory file.
`make -C x86 store-test` writes `mode=live`, requires `store` to
print `mode live`, writes `mode=fast`, requires `store` to print
`mode fast`, writes `mode=slow`, requires `store` to print
`mode fast` while `cat` still shows `mode=slow`, then hides and
restores the factory file.

### Shell and console

#### C-011 G-Shell is the user shell (*Owner* for the PC prompt)
G-Shell (`c_sdk/sdcc/gsh.c`) is the shell on both editions, with the same
built-ins and banners (`G-Shell ready.`, `G-Shell closed.`). The console
readline title (`G-Shell  /usr/bin`) is a title bar on the Game Boy. The PC shows
it as the prompt `/usr/bin> ` (*Owner*, 2026-12-22). On the PC, the kernel shell
is only a fallback and provides `gsh` to return to G-Shell.

*Verified (revised 2026-12-24, C-052):* `main` in `gsh.c` prints the banners,
and `help / exit` after `G-Shell ready.`. After a nonempty line it reprints
`> ` plus the line. The title is no longer fixed: it is `G-Shell  ` plus the
CWD, rebuilt before every read (C-052). So the PC prompt is `/usr/bin> `
when the CWD is `/usr/bin`, and it follows `cd` (`/> `, `/etc> `). The
built-ins are listed in `docs/USER-MANUAL.md` §11.1.

PC notes, checked against this worktree's `x86/docs/BOOT.md` and `GSH.md`:
- Kernel-shell `gsh` relaunches packed `/usr/bin/gsh` on the same loader
  path as boot. After G-Shell exits, the kernel prints
  `Type gsh to return to G-Shell, or shutdown / reboot.`
- Kernel-shell `run gsh` still loads the packed image. The owner command
  is `gsh`.
- Readline still echoes each typed key, then G-Shell reprints `> line`, so
  each command appears twice (`x86/docs/GSH.md`). Close this gap: the
  submitted command appears once, as on the GBC session
  (`docs/CONSOLE-SESSION.md`).

**Source:** `ref/OWNER-SESSION-OUTLINE.md` C-005, `c_sdk/sdcc/gsh.c`.
**Status:** GBC current; PC current for the `gsh` return command; PC gap
for the double echo. **Test:** the C-030d Shell start and `exit` rows;
the PC prompt reads `/usr/bin> `; kernel-shell `gsh` prints
`G-Shell ready.`; one typed command appears once on screen.

#### C-012 Logical buttons and keys (*Owner* for the PC mapping)
TanuX input is keyboard first (*Owner*, revised 2026-12-23, supersedes
OQ-2). The Game Boy buttons are the stand-in that emulates a keyboard
interface on a handheld (on-screen keyboards and pickers), not the
reverse, and the Game Boy will get a hardware keyboard dock.
Applications see Game Boy buttons: D-pad, A, B, Start and Select.
A means activate or confirm. B means back or cancel. Start opens a menu where an
app has one. B on the bare desktop does nothing: leave Desk with
**System › Exit to shell**. PC mapping (*Owner*, revised 2026-12-23):
Enter = A (select/confirm, as on any PC), Esc = B (cancel/back; Backspace
deletes in text entry and otherwise also acts as B), Ctrl = Start (menu),
Alt = Select, arrows = D-pad. Ctrl and Alt act as Start/Select only when
pressed and released alone; chords keep their meaning (Ctrl+C = SIGINT,
Ctrl+D = B+Start/end of input, Ctrl+Alt+Del = reboot, Shift+PageUp/PageDown
scrollback, Up/Down history at the prompt). Tab and Space are ordinary keys
again (Space types a space). Emergency break stays Game Boy-only. PC-only
extras such as scrollback and Ctrl+Alt+Del never reach applications as buttons.

*Verified:* Owner mapping 2026-12-23 is implemented in `x86/kernel/kbd.c`.
Enter sets `GB_A` and still types newline at text prompts. Esc sets
`GB_B`. A lone Ctrl press and release pulses `GB_START`. A lone Alt
press and release pulses `GB_SELECT`. Space and Tab set no button bit
and type their ordinary characters. Ctrl+D sets `GB_B|GB_START` in one
result. Ctrl+C sets no button bit. Unchanged `edit.c` therefore inserts
on Enter, saves on a lone Ctrl tap, and inserts a newline on a lone Alt
tap. Ctrl+Alt+Del reboots and never reaches applications as a button.
Shift+PageUp / Shift+PageDown and Shift+Up / Shift+Down scroll the VGA
console and set no button bit. `x86/tests/keys.sh` checks Enter, Esc
delete in the unchanged editor, Esc leaving a typed G-Shell line
intact until Enter, lone Ctrl, lone Alt, Space, Ctrl+C leaving the
session running, and Ctrl+D. `x86/tests/power.sh`
gsh-history sends Up, Down, Ctrl+C and Ctrl+D at the G-Shell prompt.
`x86/tests/scrollback.sh` checks Shift+PageUp and that gbtop still
draws. At a text prompt, Backspace sets `GB_B` on press and queues the
delete byte on release or the first auto-repeat. A later key queues
that delayed delete first. At that prompt Esc is `GB_B` and does not
submit and does not delete. Holding Esc or Backspace and tapping Ctrl
is B+Start. Releasing one Alt while the other Alt is still held keeps
Select.

*Verified (builder note, GBC 2026-12-23):* The 2026-12-22 mapping (Enter =
Start, Space = A, Tab = Select, Esc or Backspace = B) is what
`ref/x86-current/docs/ABI-X86.md` (P3i) implemented; it is now replaced.
`GB_A` 16, `GB_B` 32, `GB_SELECT` 64 and `GB_START` 128
(`c_sdk/sdcc/gbunix.h`). Effects on unchanged shared apps under the new
mapping: Enter sets A only, so the editor inserts its chosen character
(`edit.c`) and Paint draws (`paint.c`); Ctrl alone saves and exits the
editor and opens the Paint and Notes menus. Characters a keyboard types
(Space, letters, Enter as a line end, Backspace as delete) reach programs
through the keyboard character call `gb_key_char` (C-042), which programs
read before the button bits; the Game Boy buttons stay the fallback. C-013
lists the Game Boy chords; the emergency break stays Game Boy-only. Alt
held with arrows no longer gives Select+Up/Down: at the prompt, history is
Up/Down and scrollback is Shift+PageUp/PageDown, as above.
**Source:** owner decision 2026-12-23, `ref/OWNER-SESSION-OUTLINE.md` C-006, OQ-2, OQ-3.
**Status:** GBC current (buttons; no keyboard until the dock, so
`gb_key_char` returns -1). PC current for the mapping as written; the PC
`gbunix.h` shim has `gb_key_char` (C-042b, P4c2h).
The PC input set is the keyboard (`/etc/input.conf`). Keys still
map onto Game Boy buttons so unchanged shared apps run. Rollback
of that map is a later C-039 slice.
**Test:** for each PC key, the `gb_key` bits a test app reads
match the mapping (Enter → A only, Ctrl alone → Start, Ctrl+C → no
button bit); Shift+PageUp sets no button bit; Space and letters give
`gb_key_char` their ASCII code; two Enter
presses then Esc then a lone Ctrl tap in the unchanged editor save
a file that starts with `a` and not `aa`; a typed G-Shell line plus
Esc produces no reprint until Enter, and Enter then runs the intact
line; a lone Ctrl tap saves, and Space types a space at the G-Shell
prompt.

#### C-013c Chords
The GBC chords are part of the application contract.

| Chord | Meaning |
|---|---|
| B+Start | Cancel / end of input (editor cancel, prompt cancel, G-Shell exit) |
| Select+Up/Down | Shell history older/newer |
| B+Up/Down | Scroll console output |
| Start+Select | SIGINT to the foreground non-root job |
| A+B+Select+Start held ~1 s | Emergency break to the ROM prompt (GBC only) |

The PC must give each of the first four chords a key that the shared apps see
as the same chord or the same event. Owner C-012 keys: Ctrl+D = B+Start;
Ctrl+C = SIGINT only; Esc or Backspace held with arrows is B plus that
D-pad bit; Alt held with arrows is Select plus that D-pad bit; emergency
break stays GBC-only. Tab is an ordinary key and is not Select.
Source: `docs/USER-MANUAL.md` §2, §7; `docs/M4A-SIGNALS.md`; C-012.
Status: GBC current. PC current for Ctrl+D as B+Start and for Esc/Alt
held with arrows. Holding Esc or Backspace and tapping Ctrl is
B+Start, matching the Game Boy chord. PC gap: Ctrl+C is recorded as
SIGINT, but signal delivery is not built yet, so the G-Shell prompt
stays alive. Test: in the editor, the PC B+Start key
prints `Cancelled.` and exits 0.

#### C-042b Keyboard character input (`gb_key_char`)
Keyboard first (C-012): a program that takes text reads typed characters
first and falls back to its on-screen picker or button scheme. Both
editions implement the same call in `gbunix.h`:
- `int gb_key_char(void)` returns the next character the keyboard typed,
  without waiting, or `-1` (`GB_KEY_NONE`) when there is no keyboard or
  nothing was typed. Results are only printable ASCII 32–126 (Space is
  32), `GB_KEY_ENTER` (13) and `GB_KEY_BACKSPACE` (8), the same codes as
  `input.h` TEXT mode. Tab, Esc, arrows, Ctrl or Alt alone, and every
  chord (Ctrl+C, Ctrl+D, Ctrl+Alt+Del, Shift+PageUp …) type nothing.
- With a keyboard, each typed key press also ends a waiting `gb_key()`,
  with that key's C-012 button bits, or `0` when it has none (letters,
  Space). A program that waits in `gb_key()` calls `gb_key_char()` right
  after it. When a character comes back, it handles the character and
  ignores the button bits of that press (Enter types a line end instead of
  also pressing A; Backspace deletes instead of also pressing B). When `-1`
  comes back, it handles the buttons as before. A `gb_key()` result of `0`
  means no button and must be ignored.
- Text programs store Enter as a line feed (10). Backspace deletes the
  character before the cursor.
- GBC: no keyboard exists until the keyboard dock, so `gb_key_char()` is
  the constant expression `-1` in `gbunix.h`: no system call, no kernel,
  ABI, GBX or save change, and no code in an app that tests it (SDCC
  removes the dead branch). The dock step replaces the macro with a real
  call (C-024) and keeps the prototype. PC: the `gbunix.h` shim returns
  the keyboard's characters under the C-012 mapping.
- Users today (2026-12-23): GBUI `gbui_text_type` (C-022d), used by Notes;
  the editor `edit`.
- Line prompts (C-042b): the keyboard path for whole-line input is the
  console readline `gb_console_readline`, not a loop in the app. Its
  rules: a typed character goes into the line first; the on-screen
  keyboard (GBC) is the fallback and stays usable; printable 32–126
  appends (refused at 37 characters), Backspace deletes the last
  character, Enter submits, and the C-013 chords and history keys keep
  their meaning. So `gbui_prompt`, the G-Shell line, `gbtop`'s launch
  prompt and recovery read typed characters first with no app code: the
  readline is the one place that changes. Apps must not wrap the readline
  in their own `gb_key()` / `gb_key_char()` loop (that would take a press
  before the prompt opens and duplicate history and editing). PC: the
  `gb_console_readline` shim is the PC console's keyboard readline. GBC:
  the kernel readline reads the joypad translator (`docs/INPUT.md`, TEXT
  mode); the dock step adds the keyboard producer (input source 2) to
  that translator, inside the kernel, with no ABI, app or prompt change.

Source: owner decision (AJ, 2026-12-23), C-012, `c_sdk/sdcc/gbunix.h`,
`c_sdk/sdcc/input.h`, `c_sdk/sdcc/lib/gbui_prompt.c`, `docs/INPUT.md`.
Status: GBC current (stub, always `-1`; readline joypad only until the
dock). PC target. Test: GBC `tests/test_key_char.py` (the stub returns
`-1`; `gbui_text_type` inserts, deletes and refuses as specified); every
existing input, Notes, editor and GBUI test passes unchanged with no
keyboard, including the `gbui_prompt` entry and B+Start cancel in
`tests/test_gbui_pyboy.py` and `tests/test_console_readline.py`. PC: in a
new Notes file, typing `h`, `i`, Backspace, Enter, `x` leaves `h`, a line
feed and `x`; in `guidemo`'s name prompt, typing `a`, `b`, Backspace,
Enter returns `a`; the C-012 button tests still pass. GBC dock step:
the same Notes, `edit` and prompt sequences, fed through the dock
producer in PyBoy.

#### C-014c Messages and error style
- New user-facing status and error messages are short, in sentence case,
  with no trailing period, and fit 20 columns. Examples: `Command not found`,
  `Cannot launch`, `No such job`, `Notes saved`, `Unable to open`,
  `Launch failed`, `Out of memory`, `Process table full`,
  `Memory fragmented`.
- Existing shared-app strings stay exactly as the source prints them, even
  where they break the style. The editor prints `Saved.` and `Cancelled.`
  with a period (`c_sdk/sdcc/edit.c:54`, `:72`), and GBC tests match them
  (`tests/test_editor.py`). Restyling one is a GBC change with a note.
- A failed shell built-in prints `<command> failed`, in lowercase:
  `cd failed`, `rm failed`, `open failed`, `kill failed`. Usage errors
  print the syntax, such as `wait PID` or `kill [-SIG] PID`
  (`c_sdk/sdcc/gsh.c`).
- Banners are full sentences with a period: `G-Shell ready.`.
- Kernel and loader diagnostics are lowercase `component: message`:
  `gsh: missing`, `loader: SM83 GBX rejected`.
- Shared apps print the same strings on both editions. Shared app code
  contains no edition-specific wording.
- The kernel does not print on behalf of an application. It returns an
  error, and the application reports it.

Source: `c_sdk/sdcc/gsh.c` (string table and `launch_error`),
`docs/DESKTOP-ROUNDTRIP.md`, `docs/USER-MANUAL.md` §5,
`x86/docs/GSH.md`. Status: GBC current. PC gap: on a write to
the read-only store, the PC kernel prints `fs: read-only filesystem (...)`
before G-Shell prints `rm failed` (`x86/docs/GSH.md`). Remove that line
when the writable RAM layer lands (C-035), or record it until then. Test:
the parity transcripts (C-030d) match string for string; a failing `rm`
prints only `rm failed`.

#### C-032l Console scrollback, history and pager
GBC G-Shell keeps a 32-row circular output buffer and 32 history lines
(`docs/CONSOLE-SESSION.md`, `docs/USER-MANUAL.md` §2). B+Up/Down scrolls
output. Select+Up/Down recalls history. `clear` clears output and keeps
history. Both are volatile across reboot.
- The PC implements the same session keys: Esc or Backspace held with
  Up/Down scrolls output; Alt held with Up/Down recalls history; Up/Down
  alone still recall history at the prompt (C-012). History holds
  32 nonempty lines. The PC VGA text console keeps at least 400 lines of
  80-column output, which is at least the Game Boy 32-row session buffer.
  Those 64,000 bytes of cells sit in conventional RAM at `0x00090000`,
  after the 320 KiB ramdisk window, so kernel BSS and stack stay below
  `0x00040000`.
- Shift+PageUp / Shift+PageDown scroll half a VGA screen and
  Shift+Up / Shift+Down scroll one line. Those keys are PC extras (C-012)
  and never appear as buttons. While looking back, the last VGA row shows
  `SCROLL` over columns 74–79 of that row. Any other key or new output
  returns to the live bottom. Shift keys pressed while a program is
  printing are dropped on the next console write. That drop, and every
  other console write, leaves the interrupt flag unchanged. At a text
  prompt, Backspace deletes on release or the first auto-repeat so
  Backspace held with Up/Down can scroll without erasing. If another
  key arrives while Backspace is still held, the delayed delete is
  queued first. A release after auto-repeat does not delete an extra
  character. Button apps still see B on the Backspace press.
- The P4a GBC-cell screen API and gbtop clear scrollback state on entry
  and exit. gbtop still draws the same 20×18 cells. The VGA hardware
  cursor is hidden while looking back and while the tile map is on,
  then restored on the live text console. While the tile map is off,
  a P4a text wait applies Shift-scroll on the VGA console.
- Text that must fit the screen asks the console for its size with
  `gb_console_size` (C-021, C-041), never a fixed 20, 80 or 608.
- Programs do not cut output to fit the scrollback. Output longer than the
  kept rows scrolls past; the user scrolls back as far as the console keeps
  (G-Shell `cat`, C-041).
- The pager is `pg`, one shared program on both editions (C-054, owner
  parity plan AJ 2026-12-24). This replaces the OQ-10 rule that a pager is
  PC-only under a name absent from the catalog: `pg` is now in
  `docs/PROGRAM-CATALOG.md` and built from `c_sdk/sdcc/pg.c`. The names
  `more` and `less` stay free, decided together with `man` (OQ-4).
- PC current, until it builds the shared program: the PC ships its own
  `x86/user/pg.c` as `/usr/bin/pg`, with the behaviour in the next bullet.
  Where it differs from C-054b, C-054b is the target.
- `pg FILE...` pages the named files in order. `pg` with no
  arguments reads stdin. One screen at a time, status line
  `-- More -- (NN%) Space page, Enter line, b back, q quit`
  (`b` when the input is seekable). Long lines wrap. After the last
  screen of a file that is not last, `pg` waits for a key: Space or
  Enter opens the next file, `b` steps back in the current file when
  seekable, and `q` returns to G-Shell without opening later files.
  `q` returns from the whole invocation. End of the last file, or of
  stdin, returns. Until pipes exist, `ls | pg` is documented as a
  later step and tests use packed files and typed stdin.

Source: `docs/CONSOLE-SESSION.md`, `docs/USER-MANUAL.md` §2, C-012, C-054.
Status: GBC current. PC current for 32-line prompt history, G-Shell
scroll chords, 400-line VGA scrollback, conventional placement of
that ring at `0x00090000`, and its own `pg`. PC target for the shared
`pg` (C-054).
Test: GBC: after 33 output lines, scrolling
back reaches line 2 and not line 1; after `clear`, history still
recalls the last command. PC: `x86/tests/power.sh` case `gsh-history`
reruns a recalled command, restores the unfinished draft on Down,
keeps history after `clear`, leaves the session running after Ctrl+C,
and prints `G-Shell closed.` after Ctrl+D at the prompt.
`x86/tests/scrollback.sh` fills the screen, walks Shift+PageUp until
the boot greeting `TanuX PC 32-bit i386` is visible, Shift+PageUp
shows earlier lines in a VGA text dump, a key returns to the bottom,
history recall works by counting one extra G-Shell reprint
`\n> echo sbhist\n` after Up, and gbtop still draws correctly.
`x86/tests/pager.sh` pages packed `/MANUAL.TXT` with Space, Enter,
`b` and `q`, checks wrap at column 80, pages two packed files so
that `q` on the first file returns without opening the second,
returns at the end of a short last file, prints `Unable to open`
for a missing file, pages typed keyboard stdin, and asserts the
visible page from a VGA text dump.

#### C-041 G-Shell `cat` shows the whole file
`cat` is a key program (owner request, AJ 2026-12-23). G-Shell `cat FILE`
shows the whole file, with no byte limit and no `Output limit` message.
- When `/usr/bin/cat` resolves, the `cat` name runs it as
  `/usr/bin/cat -v ARGS` in the foreground. Everything `cat.c` supports
  works: one FILE, or stdin when no FILE is given. Expressions with `|`,
  `<` or `>` still go to `sh`, which runs `cat` without `-v` (exact bytes).
- `cat -v` is display mode, in shared `c_sdk/sdcc/cat.c`: bytes other than
  line feed outside 32–126 print as `.`; a refused open (missing file,
  `/dev/zero`) prints `open failed` and exits 2; console output ends with
  one extra line feed. A short file prints exactly as the old built-in did.
  Without `-v`, `cat` copies exact bytes and prints nothing on failure.
- Recovery fallback, only when `/usr/bin/cat` does not resolve (removed,
  or a broken install): G-Shell's own loop shows non-printables as dots,
  stops after `gb_console_size(GB_CONSOLE_COLS) *
  gb_console_size(GB_CONSOLE_KEPT)` bytes (GBC 20 × 32 = 640), and prints
  `Output limit` only if at least one more byte exists. It prints
  `open failed` for a missing file and `cat FILE` with no argument.
- Console size query, `unsigned int gb_console_size(unsigned int what)` in
  `gbunix.h` (C-021, C-024 rule 1: GBC owns the name): `GB_CONSOLE_COLS`
  (0), `GB_CONSOLE_ROWS` (1, screen text rows) and `GB_CONSOLE_KEPT` (2,
  output rows kept for scrollback). GBC: a constant expression (20, 18,
  32), no system call, no ABI change. PC: the shim returns its live console
  values (for example 80, 25 and its scrollback rows), so the PC fallback
  limit follows its console. Shared apps never hard-code a console size.

Source: `c_sdk/sdcc/gsh.c` (`cat_cmd`), `c_sdk/sdcc/cat.c`,
`c_sdk/sdcc/gbunix.h`, `docs/CONSOLE-SESSION.md`, `docs/USER-MANUAL.md`
§4 and §11. Status: GBC current. PC current: unchanged `gsh.c` and
`cat.c` (`make -C x86 console-test`); the recovery fallback is not
tested on the PC. Test (parity scenario): a
620-byte file shows its last line and no `Output limit`, and scrollback
reaches its first line; a short file with a 0x01 byte shows a dot; a
missing file prints `open failed`, status 2; with `/usr/bin/cat` removed,
a 700-byte file stops at the console size with `Output limit`, and
`restore /usr/bin/cat` brings back the whole file. GBC:
`tests/test_gsh_cat_pyboy.py` (PyBoy, both profiles).

#### C-052 G-Shell title shows the current directory
Owner bug report (AJ, 2026-12-24): after `cd` the title still read
`/usr/bin`, so `cd` looked broken. The G-Shell readline title follows the
CWD on both editions:
- Before every `gb_console_readline`, G-Shell builds the title as
  `G-Shell  ` (the word and two spaces, 9 cells) followed by the CWD. The
  root is `/`. The path comes from the `dir_next(-1, ...)` parent walk that
  `pwd.c` uses (portable: `streams.h`), not from a new call.
- The width is `gb_console_size(GB_CONSOLE_COLS)` cells, capped at 37 (the
  readline title limit is 20 cells on the GBC).
- Trim rule: if the CWD is longer than the cells left after `G-Shell  `,
  the title is `G-Shell  ...` followed by the last (width − 12) characters
  of the CWD. Trimming is from the left, and characters are cut mid-name if
  needed. GBC: 11 directory cells; `/home/abcde` fits exactly;
  `/home/abcdef` shows as `G-Shell  ...e/abcdef`. `pwd` always prints the
  whole path.
- PC: the console readline already drops the `G-Shell` word and prints
  `<CWD>> `, so the prompt follows `cd` with no PC change beyond rebuilding
  `gsh.c`. With the 37-cell cap, up to 28 CWD characters show untrimmed.

Source: `c_sdk/sdcc/gsh.c` (`cwd_title`), `docs/CONSOLE-SESSION.md`,
`docs/USER-MANUAL.md` §2, §4, §11.1. Status: GBC current. PC: rebuild
only. Test: GBC `tests/test_gsh_title_pyboy.py` (both profiles: the start
directory against `pwd`, `cd /`, `cd /etc`, a failed `cd`, an exact fit,
the trim at 12 and 14 characters, plain `cd`). PC parity: after `cd /` the
prompt is `/> `; after `cd /etc` it is `/etc> `.

#### C-053 `ls` lists in columns
Owner request (AJ, 2026-12-24): `ls` lists names in columns across the
screen, like GNU `ls` on a terminal. Shared `c_sdk/sdcc/ls.c`, so both
editions behave the same:
- `ls [-l] [PATH]`, default `.`. Names come from `dir_next`, in directory
  order (not sorted); a directory ends in `/`.
- Default (columns): fill each column top to bottom, then go left to right.
  A column is as wide as its longest name plus two spaces; the last name on
  a line gets no padding, and no line ends in a space. `ls` uses the fewest
  rows whose every line is shorter than `gb_console_size(GB_CONSOLE_COLS)`
  (GBC 20, so at most 19 cells; PC its live width, for example 79 of 80).
  This is the GNU rule. On the GBC it is required: a character in cell 20
  wraps at once, so a full 20-cell line plus its line feed would leave a
  blank row. When only one column fits, the output is one name per line.
  An empty directory prints `(empty)`; a missing path or a file prints
  `ls failed` and exits 2 (the strings of the old G-Shell built-in).
- `-l`, or output redirected to a file (`stream_output_fd() >= 0`): one name
  per line and nothing else: the bytes `ls` always wrote, no `(empty)`,
  silent exit 2 on failure. More than 128 names also print one per line.
  The `-l` form has no size column: `ls` never printed sizes.
- A pipe looks the same to `ls` as the console: no call tells them apart
  without side effects, so `ls | X` gets columns. Pipelines and scripts
  that read names use `ls -l`.
- G-Shell has no `ls` built-in any more: the name finds `/usr/bin/ls` (or
  `/usr/local/bin/ls`) on PATH like any program. There is no kernel-list
  fallback; without `/usr/bin/ls` the name gives `Command not found`, and
  `restore /usr/bin/ls` brings it back. `gb_console_list` stays in the ABI
  (the ROM monitor and native recovery keep their own one-per-line `ls`).
  `help` still names `ls`.
- Portable C (C-002, C-005): no multiply helper, no int width assumed; the
  PC builds the file unchanged. Its calls are `shell_args`,
  `gb_raw_resolve`, `dir_next`, `stream_output_fd`, `gb_console_size`,
  `puts`, `gb_puts` and `gb_putc`.

Source: `c_sdk/sdcc/ls.c`, `c_sdk/sdcc/gsh.c` (built-in table),
`kernel/console_core.py` (`putc` wrap), `docs/USER-MANUAL.md` §4, §6,
§11.1, §11.3. Status: GBC current. PC: rebuild `ls.c` and `gsh.c`; the PC
shims need `stream_output_fd` (returning -1 unless output is a file) and
`gb_console_size`. Test: GBC `tests/test_ls_columns_pyboy.py` (both
profiles): a 4-name folder shows 2 rows × 2 columns on screen (one row
would be exactly 20 cells and is refused); `ls -l` and `ls / > FILE` are
one name per line and equal; `ls /usr/bin | cat > FILE` matches the layout
model at width 20, and the same `ls.c` built with width 80 matches it at
80; `(empty)`; `ls failed` with status 2; with `/usr/bin/ls` removed,
`Command not found`, and `restore` brings the columns back. PC parity: in
an 80-column console, `ls /usr/bin` matches the same model at 80.

#### C-054b The pager `pg`
Owner parity plan (AJ, 2026-12-24): the Game Boy and PC editions carry the
same user commands. The shared version is `c_sdk/sdcc/pg.c`, reconciled in
C-054b with the PC's `x86/user/pg.c`. Both editions build the shared file
unchanged (C-002):
- `pg [FILE ...]` pages each FILE in order, full screen through the
  `gbunix.h` terminal subset (`gb_clear`, `gb_cell`, `gb_refresh`,
  `gb_key`), not console output, so it can page back and replace its
  status line.
- With no FILE it reads stdin with `gb_getchar` to its end (a pipe, `<`, or
  typed lines), then opens the screen. At most `PG_STDIN_MAX` bytes (2,048;
  an edition may set another value with `-DPG_STDIN_MAX=n`); more prints
  `Out of memory` and exits 1. The last stage of a pipeline must own the
  terminal (`spawn_stage(..., 1)`), because `pg` still reads `gb_key`.
- Size: text rows = `gb_console_size(GB_CONSOLE_ROWS) - 1` and width =
  `gb_console_size(GB_CONSOLE_COLS)` (GBC 17 × 20). The last row is the
  status in reverse video (`GB_REVERSE`): `--More--` while text follows,
  `(END)` on the last page, `(END) more files` when another FILE follows. A
  screen line ends at a line feed or after the width; a line exactly the
  width takes one row. A tab shows as one space; other bytes than line feed
  outside 32–126 show as `.` (the `cat -v` rule, C-041).
- Buttons: A or Right next page (at the end: next FILE, or quit), Down next
  line, Up previous line, Left previous page (each stops at the top), B
  quits without opening later FILEs. Keyboard (C-042b, read right after
  `gb_key`): Space next page, Enter next line (at the end both act as A),
  `b` previous page, `q` or Backspace quits, `B` and `Q` alike; other typed
  characters are ignored. With the C-012 PC mapping, Esc (B) also quits,
  and the arrows are the D-pad.
- Exit 0 after quitting. A missing file or `/dev/zero` prints
  `Unable to open`; the other FILEs are still shown and the exit status is
  2. Without the terminal it exits 2. A process ended by a signal follows
  C-015c.
- No file buffer: each redraw reads a FILE again from its start, so paging
  back works on any length.
- Portable C (C-002, C-005): no multiply helper, no int width assumed.
  Calls: `shell_args`, `gb_raw_resolve`, `gb_raw_open`, `gb_raw_read`,
  `gb_raw_close`, `gb_getchar`, `gb_puts`, `gb_console_size`,
  `gb_key_char` and the terminal subset above.
- Kept from C-054, not from the PC program: the status line (the PC's
  `-- More -- (NN%)` with its key list needs 57 cells or more), paging back
  through stdin, and waiting for a key at the last page (leaving a
  full-screen program erases its page).

Source: `c_sdk/sdcc/pg.c`, `x86/user/pg.c`, `docs/CONSOLE-SESSION.md` (The
pager `pg`), `docs/USER-MANUAL.md` §4, §11.3, `docs/PROGRAM-CATALOG.md`.
Status: GBC current (67th factory program, appended
after `notesmenu`; overlay flag spill byte BDD9). PC: build `pg.c` from
`c_sdk/` in place of `x86/user/pg.c`; its `gb_cell` grid must cover
`gb_console_size` columns × rows. Test: GBC `tests/test_pg_pyboy.py` (both
profiles): every page matches a screen model (wrap at 20, a 20-character
line, a dot, an empty line, no final line feed); Down, Up, A, Right and Left,
stopping at the top and at `(END)`; A at `(END)` and B quit with status 0;
an empty file shows `(END)`; `Unable to open` gives status 2;
the same `pg.c` built for 12 × 10 wraps at 12 and puts the status on row 9.
`tests/test_pg_stdin_pyboy.py` (both profiles): `cat doc | pg`, `pg < doc`,
typed lines ended by B+Start, 2,048 bytes shown and 2,049 refused with
status 1, `pg one two`, a missing file before and after a good one, and a
build with scripted typed characters (Space, Enter, `b`, an ignored one, `Q`).
PC parity: in an 80 × 25 console, the first page of a long file shows 24
text rows and `--More--` on row 25.

#### C-055b `reboot`, `shutdown` and `gb_power`
Owner parity plan (AJ, 2026-12-24), second part after C-054. The shared
programs are `c_sdk/sdcc/reboot.c` and `c_sdk/sdcc/shutdown.c`; both
editions build them unchanged (C-002). Power rules are in C-026d. C-055b
takes the PC programs' refusal messages and exit status 1.
- `gbunix.h` declares `int gb_power(unsigned int what)` with
  `GB_POWER_REBOOT` (1) and `GB_POWER_OFF` (2). It writes everything the
  system still holds in RAM to storage and then resets or powers off the
  machine. Success does not return. It returns 0 when storage is written
  but the machine cannot reset or power off by itself, and -1 when storage
  could not be written or the caller is not allowed. GBC: the constant expression `(0)`, no system call
  (battery SRAM is written as each write completes; there is no software
  reset or power-off). PC: the kernel shutdown path with its persistence
  hook (C-020, C-036b).
- `reboot` requires the argument `yes`; otherwise it prints
  `Type reboot yes` and exits 2 (the C-026d confirmation rule). With `yes`:
  `gb_power(GB_POWER_REBOOT)`; if that returns 0, `gb_init_switch(INIT_RESTART, 0)`
  (the supervised session restart, as G-Shell `restart`). If either refuses,
  `Reboot denied`, exit 1.
- `shutdown` takes no argument: `gb_power(GB_POWER_OFF)`; -1 prints
  `Shutdown denied`, exit 1. On 0 it clears the screen, draws
  `It's now safe to` and `turn off.` with `gb_cell` at column 0 on rows
  `gb_console_size(GB_CONSOLE_ROWS)/2 - 1` and `/2`, refreshes, and waits on
  `gb_key` ignoring every press. If `gb_key` fails (no terminal) it writes
  the same two lines with `gb_puts` and exits 0.
- Messages stay shorter than 20 cells (the GBC console wraps at cell 20,
  see C-053). Portable C (C-002, C-005). Calls: `shell_args`, `strcmp`,
  `gb_puts`, `gb_power`, `gb_init_switch`, `gb_clear`, `gb_cell`,
  `gb_refresh`, `gb_key`, `gb_console_size`.

Source: `c_sdk/sdcc/reboot.c`, `c_sdk/sdcc/shutdown.c`,
`c_sdk/sdcc/gbunix.h`, `docs/INIT.md` (`reboot` and `shutdown`),
`docs/USER-MANUAL.md` §7, §11.4, `docs/PROGRAM-CATALOG.md`,
`x86/user/reboot.c`, `x86/user/shutdown.c`, `x86/docs/POWER.md`. Status: GBC current (68th and 69th factory
programs, after `pg`; overlay flags BDDA and BDDB; no factory ID is left,
see `docs/GBUI.md`). PC: implement `gb_power` in the shim and build both
files from `c_sdk/`. Test: GBC `tests/test_power_pyboy.py` (both profiles):
`reboot` and `reboot no` give `Type reboot yes` and status 2; `reboot yes`
from `sh FILE` gives `Reboot denied`, status 1, and a background job survives; typed
at the prompt it ends the job and G-Shell starts fresh with only PID 1;
`shutdown` shows exactly the two lines on rows 8–9 of a blank screen and
holds against every button; a file written before it is read back after
power-off. PC parity: `shutdown` runs the persistence hook once, then
powers off or shows a safe-to-turn-off message (C-026d).

### Processes

#### C-015c Exit statuses
- `0` means success. Any nonzero value means cancel or error, as the program
  documents it.
- Editor (`edit`): `0` saved **or** cancelled, `2` refused to open, `3` not
  saved (`c_sdk/sdcc/edit.c:33–72`). A caller that must tell "saved" from
  "cancelled" fingerprints the file before and after the launch. Desk and
  Files do this with a pair of 8-bit running sums.
- Graphical editor (`notes`, 0.7.5): the same scheme. `0` closed with
  nothing unsaved (saved, or never changed), `2` refused to open or input
  failed, `3` closed discarding unsaved changes (including after a failed
  save). Callers fingerprint the file exactly as for `edit`. Its internal
  helper `notesmenu` returns the chosen File-menu action (1 Save, 2 Save
  as, 3 Revert, 4 Close, 0 none) to `notes` only.
- Paint: Desk and Files report `Picture saved`, or nothing, by the same
  rule.
- `cmp`: `0` equal, `1` different, `2` error. `true` 0, `false` 1.
- Files helper statuses 10 (Edit), 11 (Run), 12 (Copy), 13 (Paint) and 14
  (Notes) are internal to Files.
- A process ended by a signal exits with 128 + the signal number: SIGINT
  130, SIGKILL 137, SIGTERM 143. Plain `kill` sends SIGKILL (137). GBTop's
  forced kill reports 143.
- GBC status 125 means every live task was blocked.
- A recovered PC ring-3 fault reports 255. The GBC has no per-process
  fault status (the kernel abandons the session), so this is a recorded
  PC-only divergence (OQ-5, settled).

Source: `docs/DESKTOP-ROUNDTRIP.md`, `docs/USER-MANUAL.md` §5, §7, §11,
`docs/M4B-SUPERVISION.md`, `docs/GBUI.md`, `c_sdk/sdcc/edit.c`. Status:
GBC current. PC current for `proc_kill_gen` status 143 and SIGKILL
default status 137. Packed `gsh.c` has the M4b `kill` built-in.
The focused PC check uses G-Shell `kill PID`, then `wait` and
`status`. A recovered ring-3 fault still reports 255 (OQ-5).
Test: `make -C x86 jobs-test` and the C-030d editor-status rows.

*Correction to the owner outline:* the outline said editors return nonzero
when cancelled. They return 0 (`edit.c:54`).

#### C-016c Launch failure is not an exit status
A spawn that fails returns a negative code (C-004) and starts no process.
G-Shell reports it apart from a child's nonzero exit: `Command not found`
for a missing name, and `Out of memory`, `Process table full` or
`Memory fragmented` for `-4`, `-3` and `-5`, otherwise `Cannot launch`
(`c_sdk/sdcc/gsh.c:25`, `:151`, `:154`).

Desk is coarser, and the PC matches it because it is the same source
(`c_sdk/sdcc/desk.c:173–187`):
- Notes: a launch failure shows `Launch failed`. A nonzero `notes` status
  (2 refused, 3 closed with changes not saved, or a signal; C-015c) shows
  `Notes not saved`. Status 0 with a changed fingerprint shows
  `Notes saved`.
- Every other Desk action shows `Launch failed` for a launch failure
  **and** for any nonzero child exit (for example a killed GBTop).

Source: `c_sdk/sdcc/gsh.c`, `c_sdk/sdcc/desk.c:163–171`,
`docs/DESKTOP-ROUNDTRIP.md`. Status: GBC current. PC current for `-1`,
`-2` and `-4` (`x86/docs/PROCESS.md`). PC gap: table full is
`-1`, so unchanged G-Shell prints `Cannot launch` instead of
`Process table full` (C-004b). Test: the C-030d unknown-command row, plus
the C-004b table-full test.

#### C-017f Process model
- Each process has a PID, a generation, a parent and a state. PID 1 is the
  session root. PIDs are logical identities, not slot indexes.
- An exited child stays a zombie, holding its identity and exit status,
  until its parent collects it. Collection matches both PID and generation.
  A delayed kill uses the generation-checked call.
- A zombie holds no executable memory and no descriptors.
- A child inherits its parent's CWD. On the GBC a foreground child starts
  with empty descriptors and terminal ownership (`docs/ABI.md`). On the PC
  a child currently starts with console descriptors 0–2
  (`x86/docs/PROCESS.md`). Shared apps use the `gb_*` console
  calls and do not assume either layout. Pipes and redirects, when added,
  replace that default.
- Capacity is not a shared constant. Each edition reports it with
  `proc_info(0, PROC_SYS_CAPACITY)`. The GBC currently reports 9
  (`docs/ABI.md`). The PC currently holds 4 user identities, including
  zombies (`x86/docs/PROCESS.md`). Apps handle "process table
  full" (C-004).
- `proc_info` of a held PID is readable by the caller for the portable
  fields (state, parent, generation, exit status, can-kill). GBC GBTop and
  G-Shell both walk `proc_next` and then read `PROC_PARENT`
  (`c_sdk/sdcc/gbtop.c`, `c_sdk/sdcc/gsh.c`; `docs/M4A-SIGNALS.md`:
  `proc_info` fields are "readable by anyone"). The PC matching that is
  GBC behaviour, not a divergence. The PC never fakes the GBC WRAM fields
  `PROC_BANK` and `PROC_BASE`.
- `spawn`, `spawn_fg` and `spawn_writer` make the child runnable at once.
  Only `spawn_stage` children wait for `stream_bind` (`docs/ABI.md`,
  streams). `wait` / `waitpid` collects a child that has already been
  scheduled. The M2d timer dispatches a NEW or READY peer without any
  `wait` (`docs/ABI.md`, Preemption). G-Shell `cmd &` calls `spawn`,
  prints `N started`, yields and returns to the prompt
  (`c_sdk/sdcc/gsh.c`, `execute`). Because the job may already run, number,
  text and line feed go out in one `gb_puts` call (`report`), so on a console
  that takes a `gb_puts` whole no job output lands inside the line.
  Readline yields while it polls keys (`kernel/stdin.py:12`), so the job
  runs while the shell waits for input.
- G-Shell `cmd &` takes no arguments (`BG args unsupported`) and refuses
  pipes and redirects (`Foreground only`) (`gsh.c:92`, `:150`;
  `docs/USER-MANUAL.md` §11.1). The PC keeps these limits while it runs
  unchanged `gsh.c`.

Source: `docs/ABI.md` (process model), `docs/M1B-PROCESS-TABLE.md`,
`docs/M4A-SIGNALS.md`, `c_sdk/sdcc/gsh.c`, `kernel/stdin.py`,
`x86/docs/PROCESS.md`, `x86/docs/ABI-X86.md`. Status: GBC current.
PC current for identity, generation, zombie, collect, immediately
runnable `spawn`, `wait` that collects an already scheduled child,
background `cmd &` while G-Shell waits for a key, `jobs` listing
`running` / `done STATUS`, G-Shell `kill`, and SIGKILL status 137.
A PC parent that exits or faults cancels its live descendants at
once, matching `docs/ABI.md` and `docs/SCHEDULER.md`. PC still
holds 4 identities. Packed `gsh.c` has `jobs`, `wait`, `kill`, and
`COMMAND &`, and has no `fg` or `bg`. The focused 137 check is
`x86/tests/jobs.sh`: `jobloop &`, `jobs`, `kill PID`, `wait`,
`status` 137, then two background jobs plus a foreground `jobloop`
killer so one leaked identity cannot launch, and a final `jobs`
block that matches the pre-job baseline.
Test: GBC `tests/test_gsh_started_pyboy.py` (both profiles: one console
write per `N started`, one-digit and two-digit PIDs).
PC `make -C x86 jobs-test`. `topworker` is still not packed.
A reused PID with a new generation is not collected by a stale
`waitpid`.

GBC doc gap closed (GBC manual step, 2026-12-22): `docs/USER-MANUAL.md`
§7 and §13 now say 9 process descriptors and preemption at safe points,
matching `docs/ABI.md`. (On this branch the old §6 also still said "four
cooperative task slots"; both are fixed.)

*Correction to the owner outline:* on the GBC a foreground child starts with
"empty descriptors and terminal ownership" (`docs/ABI.md`). It does not
inherit descriptor slots. The PC currently installs console 0–2; that is
the gap above.

#### C-018 Signals
SIGINT, SIGTERM and SIGKILL work as in M4a/M4b:
- SIGINT and SIGTERM can be caught. Catching is polled and the kernel never
  calls a handler. A second signal while one is pending ends the process.
- SIGKILL cannot be caught.
- `kill -0` only checks that the target exists.
- G-Shell's `kill [-INT|-TERM|-KILL|-0] PID` never signals PID 1 or the
  shell itself.

Source: `docs/M4A-SIGNALS.md`, `docs/M4B-SUPERVISION.md`,
`tests/test_gsh_signals_pyboy.py`, `c_sdk/sdcc/gsh.c`. Status: GBC
current for the kernel ABI and G-Shell `kill`. PC kernel
implements probe, SIGINT, SIGTERM, SIGKILL, catch, pending and
escalation. Packed `gsh.c` has `kill`. PC current for SIGKILL 137
through `kill PID`. PC gap: Ctrl+C is still not delivered to a
non-root foreground job (C-013c), and the focused PC test does not
yet cover probe, catch, pending, SIGINT/SIGTERM default actions,
escalation or the denial results. Test: `make -C x86 jobs-test`
for `kill PID` then wait status 137.

#### C-031c Concurrent execution
Shared apps may spawn a child and continue, or wait for input, while that
child runs (C-017f). `gbtop_worker` is an infinite `send` / `sleep_ticks`
loop (`c_sdk/sdcc/gbtop_worker.c`) and is packed on the GBC as
`topworker`. GBTop never starts it (`docs/PROGRAM-CATALOG.md`). The PC
packs it under the same name, `topworker` (C-007b).
The GBC runs it under bounded application preemption
(`docs/ABI.md`, Preemption; `docs/M2D-PREEMPTION.md`). `yield` remains
available. The PC scheduler may differ internally if the documented
`wait` / `yield` / `waitpid` / `sleep_ticks` results stay intact
(`x86/docs/P0-PORTABILITY.md`). The PC maps one image at a
time today and defers `gbtop_worker` to P4c (`x86/docs/SDK-X86.md`).
Private address spaces are a PC mechanism, not a shared-app requirement.

Source: `docs/ABI.md`, `docs/M2D-PREEMPTION.md`, `docs/USER-MANUAL.md` §7,
`x86/docs/PROCESS.md`, `x86/docs/SDK-X86.md`.
Status: GBC current. PC current for PIT round-robin, `yield`, `sleep`,
and blocking input that yields. PC still maps one image at a time.
`topworker` is not packed yet. Test: the C-017f `topworker &` test,
and `make -C x86 sched-test`.

### Files and storage

#### C-019b Files
- Applications use the descriptors that the open calls return and never
  assume fixed numbers. On the GBC, raw handles are 0–3 and `open` returns
  3–6. On the PC, `open` returns 3–7
  (`x86/docs/ABI-X86.md`).
- Saving uses durable replace (`gb_replace_if`, `c_sdk/sdcc/unistd.h:30`)
  where the GBC does. The compare argument is `GB_ABSENT` for "must not
  exist" and `GB_ANY` for "don't care".
- A missing file is distinguishable from an empty one: `open` fails on a
  missing file, while an empty file opens and reads 0 bytes.
- Writes to a read-only store fail through the return value (C-014).
- Writable `open` accepts the GBC flag subset: access mode in the low two
  bits, plus `O_CREAT`, `O_TRUNC` and `O_APPEND`
  (`x86/docs/P0-PORTABILITY.md`). The PC `fcntl.h` already
  defines those bits (`x86/sdk/include/fcntl.h`); `open` still
  accepts `O_RDONLY` only (`x86/docs/SDK-X86.md`).

Source: `c_sdk/sdcc/unistd.h`, `x86/docs/P0-PORTABILITY.md`,
`x86/docs/ABI-X86.md`, `docs/GBUI.md`. Status: GBC current.
PC current for read-only open/read/close. PC gap: writes return `-EROFS`;
there is no `seek`, create, `gb_replace_if`, `unlink` success or `mkdir`
success (target with C-035). Test: the C-030d `cat` missing-file row; an
empty file opens and its first read returns 0.

#### C-020 Storage (*Owner* for the PC roadmap)
Game Boy: GBUFS on battery SRAM, with factory overlays and a read-only `/rom`.
PC: a read-only boot ramdisk plus a writable RAM layer that is lost at reboot.
That stays until Desk works on the PC. Then come floppy write-back (fast
save-at-shutdown mode and live write-through mode) and later FAT32 with an
install folder at `C:\TanuX` (*Owner*). Applications see the same file
semantics on both editions.

*Verified:* Today the PC has a read-only boot ramdisk (TRD1, at most
80 names and 320 KiB) with a synthesized directory view and a RAM
overlay for writes (`x86/docs/RAMDISK.md`, `NS.md`, `OVERLAY.md`).
Floppy write-back does not exist yet. GBUFS semantics carry over to
the PC: the factory layer, a writable overlay, `restore` and recovery.
The GBUFS on-disk layout
does not (`docs/PLATFORM-PARITY.md` rule 4). The stages are C-035 (RAM
layer), C-036c (floppy) and C-037 (FAT32). Until floppy write-back lands,
a PC reboot loses RAM files; that is the owner roadmap, and C-028 still
applies.
**Source:** `ref/OWNER-SESSION-OUTLINE.md` C-011. **Status:** GBC
current; PC gap (no writable layer). **Test:** C-035, C-036c and C-037.

#### C-035 PC writable RAM layer
The next PC storage step is a writable RAM overlay on the factory ramdisk.
Until reboot, applications see the same file results as on GBC GBUFS:
create, write, `seek`, `unlink`, `mkdir`, `rmdir`, `rename`, `restore`,
and `gb_replace_if` with the C-004b return codes. Factory programs stay
visible under `/usr/bin`. A write to a factory path creates a writable
shadow; `restore` removes the shadow. `/home` is writable. This layer is
lost at reboot. It does not write the floppy or a hard disk.

Source: C-020, `docs/PLATFORM-PARITY.md` rule 4, `docs/GBUFS.md`,
`x86/docs/RAMDISK.md`. Status: PC target. Required before
Desk can save `/home/notes.txt` or `/home/paint.gfx`. Test: the C-030d
editor rows save `/home/notes.txt`; after `restore` of a shadowed factory
file, the factory bytes are back.

#### C-036c PC floppy persistence
After Desk works on the PC, floppy write-back has two modes (C-020):
- **Fast:** writes update the RAM overlay immediately. A clean `reboot` or
  `shutdown` (C-026) writes the overlay to the floppy before power-off.
  An unclean stop may lose writes since the last save.
- **Live:** a successful write is on the floppy before the call returns
  success, so an unclean stop keeps completed writes.
- The mode is the `mode` key in `/etc/store.conf` (C-010d): `mode=fast`
  or `mode=live`. A missing or invalid file means `fast`, the owner
  OQ-11 default.
- Applications do not branch on the mode. They use C-019 file calls.
- The GBC has no equivalent switch: SRAM writes persist as they happen
  (C-026). Fast mode is a PC divergence and is recorded.
- Desk reports `Notes saved` only after the editor's `gb_replace_if`
  returned 0 and the editor exited 0 with a changed file (C-015c). In
  fast mode that message means "saved to RAM until a clean shutdown". The
  PC manual must say so (C-029).

Source: C-020, C-026, C-010d, `c_sdk/sdcc/desk.c:170`. Status: PC
current for reading `/etc/store.conf` and keeping `fast` or `live`.
PC target for floppy write-back, the dirty flag, the unclean-boot
warning, and `sync`. Default when missing or invalid: `fast`.
Test: `make -C x86 store-test` requires factory `store` to print
`mode fast`, `mode=live` to print `mode live`, malformed fallback,
missing-file default, and restore. Later write-back test: in each
mode, save Notes, cut QEMU power without `shutdown`, boot: live
keeps the file; fast keeps the last clean-shutdown copy.

#### C-037 PC FAT32 install folder
Later PC storage may use FAT32 with an install folder at `C:\TanuX`
(C-020). Shared applications still see the TanuX paths in C-006 (`/home`,
`/usr/bin`, `/etc`, …). They never open `C:\…` paths. The mapping from
`C:\TanuX` onto that namespace is PC-only and is documented under C-029
and in `x86/docs/PLATFORM-DIFFERENCES.md`.

Source: C-020, C-001, C-006. Status: PC target, after floppy persistence.
Test: no shared source contains `C:\`; `/home/notes.txt` written on FAT32
appears under `C:\TanuX`.

### Display and GUI

#### C-021 Display (*Owner* for the PC scale)
Applications target the Game Boy layout: 20×18 text cells and a 160×144 graphics
canvas. The PC draws that canvas upscaled by at least 2× and centered; the
default is 3× on 640×480 (*Owner*). Text that must fit the screen (`man`, pagers)
asks the console for its width instead of hard-coding 20 or 80.

*Verified:* The PC currently maps the 20×18 cell grid onto VGA text (80×25),
using two VGA columns per cell. Palettes 0–7 render as Game Boy
text-on-background (`kernel/color.py`) with the PC palette-token
table `x86/kernel/palette.h` (C-043; console ink on cream)
(`x86/docs/ABI-X86.md`, P3i). That mapping is Game Boy canvas
mode on a temporary console, not the owner canvas. Native PC
resolution is VGA 80×25. Canvas-mode 160×144 and 20×18 live in
`x86/kernel/display.c`. The kernel reads `/etc/screen.conf` and
keeps scale 2 or 3. Packed `screen` reports those values. There is
no PC graphics canvas yet, so scale does not change the VGA
picture. At 3×, the 160×144 canvas is 480×432, centered on 640×480.
The Game Boy chain named the console-size query
`unsigned int gb_console_size(unsigned int what)` with
`GB_CONSOLE_COLS` 0, `GB_CONSOLE_ROWS` 1 and `GB_CONSOLE_KEPT` 2
(C-041 whole-file `cat`). The PC `gbunix.h` shim has the same
prototype and values, backed by ABI v0 `console_size` (56), and
returns the live VGA text console: 80 columns, 25 rows, 400 kept
lines. Unknown fields return the kept lines on both editions. On the GBC `gb_console_size` is a constant
expression (20 columns, 18 rows, 32 kept rows); G-Shell's `cat`
fallback is its first user (C-041). `gfx.h` calls (`gb_tiles`, `gb_tile_row`, `gb_gfx_show`,
`gb_pointer`) are the shared graphics surface
(`docs/GRAPHICS.md`, `c_sdk/sdcc/gfx.h`). Paint and Desk need them.
**Source:** `ref/OWNER-SESSION-OUTLINE.md` C-010. **Status:** GBC
current; PC gap (VGA text only; scale is stored). **Test:** a QEMU
screenshot at the default scale shows the canvas as 480×432 at
offset (80, 24) on 640×480. Until that canvas exists,
`make -C x86 display-test` requires `screen` to print native
`text 80x25`, canvas-mode `canvas 160x144` and `cells 20x18`, and
the applied scale.

#### C-022d GBUI behaviour and controls
GBUI is a userspace library (`c_sdk/sdcc/gbui.h`). It adds no syscall. The
same library source runs on both editions. Fixed geometry and behaviour:
- One full-screen application window. `gbui_window` paints the title on
  row 0, columns 0–13, and Close on columns 14–19.
- `gbui_dialog` is an 18×7 overlay on rows 5–11, columns 1–18. It returns
  0 for accept, 1 for cancel and -1 for an error. Clicks outside it are
  ignored. The caller redraws whatever it covered.
- `gbui_prompt` limits input to 1–37 characters. Start accepts and B+Start
  cancels. On cancel the destination is left unchanged.
- `gbui_status` is a one-shot status line on row 16, cleared by the next
  listing.
- Disabled menu items never fire. Action IDs belong to the app.
- B means Back/Cancel. Closing an app returns to its caller. Desk exits only
  through **System › Exit to shell**.
- Pointer: tap the D-pad to move one step, hold it to accelerate, and click
  with A.
- Text area `gbui_text_area` and character picker `gbui_keys` (0.7.5, one
  of each per process, pad-driven, no pointer): 20 columns; text wraps
  after 20 cells and LF ends a line; the cursor cell is reverse video;
  Left/Right move one character, Up/Down one screen line. The picker is 3
  rows × 20 keys on two pages (Select toggles; page 0 letters, page 1
  digits and symbols; both have space and Enter = LF); A returns the
  selected character. Notes lays them out as text rows 1–13, status row 14,
  picker rows 15–17. The PC renders the same cells (C-021); Enter's glyph
  is the graphics tile `GBUI_ENTER_TILE` (252).
- Typed characters (2026-12-23, keyboard first, C-012, C-042):
  `gbui_text_type(ch)` applies one `gb_key_char` result to the text area.
  A printable character is inserted, Enter (13) inserts a line feed,
  Backspace (8) deletes the character before the cursor; it returns 0
  after a change and -1 otherwise (full, at the start, or any other
  value). Notes calls it before the button scheme, whether or not the
  picker has focus, so the picker is the fallback. With no keyboard the
  text area, picker and Notes behave exactly as before.

Source: `docs/GBUI.md`, `docs/USER-MANUAL.md` §5, `docs/DESK.md`,
`c_sdk/sdcc/gbui.h`. Status: GBC current. PC target: GBUI and Desk run
from the same source once the PC has `gbui.h` / `ui.h` shims, a graphics
renderer (C-021) and pointer events (C-033). `ui_start`, `ui_poll` and
`ui_end` stay userspace (`docs/GBUI.md`). Test: `guidemo` on each edition
shows the dialog on rows 5–11 and returns 1 on B.

#### C-050 Palette tokens in `gfx.h` (C-043)
Shared GUI sources select colours only through these `gfx.h` macros. They
never use a raw palette number. The names are the contract. The numbers
are the GBC slots; the PC shim may define its own values but keeps the names
and roles:
- `GFX_PAL_CREAM` 0: cream field, ink text. Its colours 1 and 2 are
  border-light and border-dark. Use it for window bodies and menu titles,
  and with `GFX_TILE` for the leaf and panel edges.
- `GFX_PAL_NAVY` 1: navy field, light text: focus, active pills, the Desk
  button, title rows.
- `GFX_PAL_MOUNTAIN` 2: the guide's navy alias for art: wallpaper, icon
  labels, panel strips.
- `GFX_PAL_ACCENT_PAINT` 4 and `GFX_PAL_ACCENT_TASKS` 5: app icon accents.
- `GFX_PAL_ACCENT_NOTES` = `GFX_PAL_MOUNTAIN`. `GFX_PAL_COPPER` =
  `GFX_PAL_ACCENT_TASKS`: the GBC has no separate copper palette.
`ui.h` defines its roles over them (`UI_NORMAL`/`UI_DISABLED` cream,
`UI_ACTIVE` navy, `UI_PANEL` mountain). A token is a four-colour palette:
colour 0 is the field and colour 3 the text, in every place a palette
goes (`ui_label`, `ui_text`, `ui_fill`, `ui_icon`, `gfx_cell.attr` with
`GFX_TILE`, `gb_rowcolor`, `gb_cellcolor`). A platform may render a token
with any value that keeps its guide role. Desk lights focus with a
comparison result, so `GFX_PAL_NAVY` must stay 1 and `GFX_PAL_CREAM` 0
(a typedef in `desk.c` enforces this). GBC palettes 3, 6 and 7 have no token.
Only the handheld diagnostics (`hwtest`, `storcheck`) use them.

Source: `docs/contract/GUI-GUIDE.md` §3, `c_sdk/sdcc/gfx.h`, `ui.h`,
`kernel/color.py`, `docs/GRAPHICS.md` (Palette tokens). Status: GBC
current (2026-12-23) for GBUI, Desk, Paint, `fileview`, `fileops`,
`filecopy`, `guidemo` and `gbtop` (`gb_rowcolor`), with byte-identical
binaries. PC target: the `gfx.h`/`ui.h` shims. Test:
`tests/test_palette_tokens_pyboy.py`. Every token's GBC field colour is
nearest its guide value (copper with accent-tasks set aside). Desk's live
palette RAM equals `PALETTES`, and its attribute map uses the tokens above.

#### C-051 Content area query `gfx_area` (C-043, C-039)
Shared GUI code takes the size of the area it may draw in from
`unsigned int gfx_area(what)` in `gfx.h`. It never writes 160, 144, 20 or 18
for that purpose. `what` is `GFX_AREA_W` / `GFX_AREA_H` (pixels) or
`GFX_AREA_COLS` / `GFX_AREA_ROWS` (8×8 cells); the origin is cell (0,0) of
the app's area. This is the area Desk gives the app (C-043: "take their
content area from Desk"). In Game Boy mode that is the whole canvas. On the GBC
it is a constant expression (160, 144, 20, 18) that costs no code; a PC shim
may make it a function that returns its tile or window size. Users today:
the `mouse.h` pointer clamp (0..W-1 × 0..H-1) and the GBUI pointer start
(`ui_start`, centre of the area). Desk writes its hit boxes in cells
(`PX(c)` = 8·c) so that they follow the drawn layout. Not yet covered,
and still fixed at 20×18 cells: Desk's panel layout, the GBUI geometry in
C-022d (`gbui_window` row 0, `gbui_dialog` rows 5–11, `gbui_status` row
16), the text area and picker widths, the `curses.h` constants and the
`line[20]` row buffers. Those move to `gfx_area` together with the C-043
item 1 change (no app-drawn frame or title row), so the GBUI rows are not
moved twice.

Source: `c_sdk/sdcc/gfx.h`, `mouse.h`, `lib/ui_session.c`, `desk.c`,
`docs/GRAPHICS.md` (Content area). Status: GBC current (2026-12-23). Desk,
Files, `fileview`, `fileops`, `filecopy`, `guidemo`, Notes and `notesmenu`
are each 1 B smaller. The pointer arithmetic is unchanged: the clamp now
works in 8 bits. PC target: the `gfx.h` shim. Test:
`tests/test_content_area_pyboy.py` (profiles `area`, `gbui`, `full`).

#### C-033c Pointer, mouse and unified input
Applications read one 10-byte `gb_input_event` through `gb_input_read`
(`c_sdk/sdcc/input.h`, `docs/INPUT.md`). Modes are PAD, POINTER and TEXT.
Logical pointer buttons are primary 16, secondary 32 and menu 128, from
handheld A, B and Start. `mouse.h` is userspace: D-pad tap moves one step,
hold accelerates, and A clicks (`c_sdk/sdcc/mouse.h`, `docs/DESK.md`).
Desk includes `mouse.h` and `gfx.h`.
- A PC mouse, when present, produces the same POINTER events with source
  `GB_INPUT_SOURCE_MOUSE` (3). Coordinates stay in the app's content
  area, `gfx_area` (C-051): 0–159 × 0–143 on the GBC and in Game Boy mode.
- The D-pad pointer remains available when no mouse is present, so
  unchanged Desk still works on a keyboard-only PC. PC Desk never requires
  a mouse.
- Keyboard keys that C-012 maps to buttons continue to produce PAD events.
  Mouse packets never appear as extra buttons.

Source: `docs/INPUT.md`, `docs/DESK.md`, `docs/GBUI.md`,
`c_sdk/sdcc/input.h`, `c_sdk/sdcc/mouse.h`. Status: GBC current for D-pad
pointer. PC target: no `input.h` shim and no mouse yet
(`x86/sdk/include/` has no `input.h`). Test: keyboard-only PC Desk
opens Notes and exits through **System › Exit to shell**; mouse
coordinates never leave 0 to `gfx_area(GFX_AREA_W)`−1 × 0 to
`gfx_area(GFX_AREA_H)`−1 (0–159 × 0–143 in Game Boy mode;
`tests/test_graphics_pyboy.py` checks both corners on the GBC).

#### C-034b Desk on the PC
`desk` is the same `c_sdk/sdcc/desk.c` on both editions. It needs C-021
graphics, C-022 GBUI, C-033 pointer, C-031 concurrent children for Tasks /
GBTop, C-035 writable `/home` for Notes and Paint, and C-015 statuses.
Leave Desk only through **System › Exit to shell** (C-012). A failed child
launch shows `Launch failed` (C-016). Notes uses `/usr/bin/notes
/home/notes.txt` (the graphical editor, with its `notesmenu` helper; it
was `/usr/bin/edit` before 0.7.5) and the fingerprint rule in C-015c.

Source: `docs/DESK.md`, `docs/DESKTOP-ROUNDTRIP.md`, `docs/USER-MANUAL.md`
§5, `c_sdk/sdcc/desk.c`. Status: GBC current. PC target. C-020 keeps the
RAM-only store until Desk works. Test: the GBC Desk Notes round trip
(`docs/DESKTOP-ROUNDTRIP.md`) passes on the PC with the same strings.

### System calls and budgets

#### C-023 Platform-only APIs
- GBC raw hardware calls stay behind handheld-only headers. These include
  `gb_rom_read`, bank leases and the `memory.h` WRAM banks, IR, mapper
  access and the D000 arena rules. Shared apps that use them need a portable
  fallback.
- PC-only calls, such as power control and display scale, go in a PC-only
  header under `x86/sdk/include/`.
- Shared apps call neither kind of API unconditionally.

Source: `x86/docs/P0-PORTABILITY.md` (Console, input, and GUI).
Status: GBC gap: `memory.h` is currently a shared header, and the PC shim
reports bank 0 as kernel (`x86/sdk/include/memory.h`). PC current.
Test: no app packed on both editions includes a handheld-only or PC-only
header outside a guarded fallback.

#### C-024b Adding a system call
1. The GBC builder owns the name, the C prototype and the semantics of any
   call shared apps will use (C-001). If the PC needs one, the PC builder
   proposes it in its notes; it does not invent it.
2. GBC: add the call to `c_sdk/syscalls.py` in the extended tier (IDs
   107–234). Regenerate `gbsys.h` and the `lib/sysx_*.c` stubs. Add the row
   to `docs/ABI.md` and a test in `tests.test_abi_gate*`. A new direct-tier
   or raw-register entry is an ABI 7 change and needs the owner.
3. PC: take the next free `int 0x80` number. Add the row to
   `x86/docs/ABI-X86.md`, and add the stub under `x86/sdk/` with the same C
   prototype. Collapse kernel errno to the C result codes (C-004).
4. Both builders: add a contract clause or amend one if the call changes
   user-visible behaviour, and write a note in the same step.
5. PC-only calls follow step 3 and C-023, and are recorded in
   `x86/docs/PLATFORM-DIFFERENCES.md`. GBC IDs 235–254 stay reserved. The
   PC never relies on them.

Source: `docs/ABI-EXPANSION.md`, `x86/docs/ABI-X86.md`.
Status: process rule. Next free PC number today is 57. Calls 50 and 51
are PC-only `sys_reboot` and `sys_poweroff` (C-023, C-026b). Call 52
is shared `proc_signal` (C-018). Calls 53–55 are PC-only
`display_info`, `input_info` and `store_info`. Call 56 backs shared
`gb_console_size` (C-021, C-041). Test: each shared call has a row in
both ABI documents and a test on each edition that has it.

#### C-025e Memory and size budgets
- **The GBC budget binds shared source.** A GBX5 app's code, initialized
  data and BSS must fit the 4,096-byte arena at D000. Measure this from the
  linked area table, not from the GBX length.
- Headroom at the round 1 measurement: Desk 85 B, Files 40 B, edit 445 B.
  Larger apps use GBX6 segments.
- The GBC stack is a shared 256-byte reservation. Shared apps keep large
  buffers static, not on the stack.
- PC limits: payload plus BSS at most 64 KiB, a 16 KiB user stack, 8
  descriptors, 4 process slots, a ramdisk of at most 80 names and 320 KiB,
  an 80 KiB kernel window and a 1.44 MB floppy.
- A PC request for an app source change (C-002) states the change. The GBC
  builder measures its byte cost before accepting it. The PC's larger
  limits are never a reason to grow shared code.
- Process capacity is reported at runtime (C-017f). The PC's 4 slots are a
  PC limit, not a shared constant.

Source: `docs/GBUI.md`, `docs/DESKTOP-ROUNDTRIP.md`, `docs/MEMORY.md`,
`docs/GBX6-SEGMENTED-DEVELOPMENT.md`, `docs/ABI.md`,
`x86/docs/ABI-X86.md`, `x86/docs/RAMDISK.md`,
`x86/docs/BOOT.md`. Status: current on both editions. PC TRD1
holds at most 80 names and 320 KiB. Test:
the GBC build fails any GBX5 app whose linked code + data + BSS exceeds
4,096 bytes. The PC packer rejects a ramdisk image larger than 320 KiB.

### Power, versions, documentation, tests

#### C-026d Power
- GBC: there is no software power-off, and writes persist to battery SRAM
  as they happen. Restart commands: `restart` in an init-launched G-Shell,
  which reloads the configured shell; `reboot yes`, the shared program
  (C-055), which does the same supervised restart; and `reboot yes` in
  native recovery. Software restart requires an explicit confirmation word
  or chord. `shutdown` (C-055) shows `It's now safe to` / `turn off.` and
  holds the terminal until power-off.
- PC target: the same shared `reboot` and `shutdown` (C-055), through
  `gb_power`. `shutdown` powers off. When it cannot, the PC kernel's own
  halt message "It's now safe to turn off your computer." may stay: it is a
  recorded hardware divergence, because the kernel halts with interrupts
  off and never returns to the program. If the PC's `gb_power` returns 0
  instead, the shared program shows its two lines. Ctrl+Alt+Del reboots. All of
  these go through one kernel shutdown path with persistence hooks (C-020).
- The PC `reboot` takes the GBC `yes` confirmation, because it is the same
  program, so the names and behaviour stay aligned. A PC that wants
  `reboot` without `yes` records that as a divergence.
- PC current, until it builds the shared programs: its own `reboot` and
  `shutdown` take no `yes`, and `shutdown` prints "It's now safe to turn
  off your computer.". Recorded in `x86/docs/PLATFORM-DIFFERENCES.md`.
- Fast-mode floppy save runs on that same shutdown path (C-036c). Live mode
  does not wait for shutdown to make a completed write durable. The hook
  list is documented in `x86/docs/POWER.md`. Until floppy write-back lands,
  the list is empty and the kernel still prints
  `power: shutdown hooks done`.

Source: `docs/USER-MANUAL.md` §7, §9, `docs/INIT.md`,
`x86/docs/POWER.md`. Status: GBC current. PC current. Test: on
the PC, `shutdown`, `reboot` and Ctrl+Alt+Del each run the persistence
hook once before power-off or reset.

#### C-027f Version and release labels
There are four kinds of label. Each has one job. Never use one kind in place
of another.

| Kind | Examples | Where it appears | Set by |
|---|---|---|---|
| Public release version | `0.6.5.8.2.7`, `0.7.2.5`, `0.7.3`, `0.7.4` | git tag `vX`, release title, asset names, `/boot/version` | Owner, when tagging |
| Internal milestone | GBC `M1a` … `M4b`; PC `P0` … `P4c` | docs, commit titles, PC kernel `version` today | Builder |
| Build identifier | a commit hash such as `797b40a` or `681153e` | qualification records (`docs/QUALIFICATION-0.7.4.md`) | The qualifying build |
| Format / ABI version | GBC ABI 6, GBX5/GBX6, GBUFS 10; PC ABI v0, i386 GBX ABI byte 1, arch `0x86` | `/lib/abi`, `/boot/kernel.info`, executable headers | The format change (C-024) |

Current rules (both editions):
- The product name is TanuX. GB/UNIX 0.7.3 is the last release under the
  old name. Historic tags, asset names (`gbunix-0.7.4.gbc`,
  `tanux-pc-p2a-0.7.4.img`), ABI names and tool paths are never renamed,
  retagged or rebuilt under another number. `docs/README.md:3` names
  TanuX 0.7.4 as the latest public download. `docs/ROADMAP.md` lists no
  release after 0.7.4. No published `0.7.4.N` number exists yet.
  GBC r7 counted 65 tags through `v0.7.4`, including `v0.6.5-hwtest`.
  This PC round could not re-read `.git/refs/tags`.
- "Qualified" in a commit title or in `docs/PLATFORM-PARITY.md` is not a
  qualification record. Only a measured PASS in `x86/docs/RESULTS.md`,
  `x86/docs/RESULTS.md`, `docs/QUALIFICATION-X.md` or a
  `docs/TESTING.md` tier record counts (C-030d). Example:
  `docs/PLATFORM-PARITY.md:15` cites `ddc7872` as "x86 P2b–P2d
  user-context chain"; GBC r7 also cites commit `07c5891` as saying
  "qualified x86 P2b-P2d". This branch's `x86/docs/RESULTS.md` records
  P2b as the last PASS (`:101`) and P2c and P2d as pending (`:5`, `:255`).
  Snapshot `x86/docs/RESULTS.md` likewise records P2b as the
  last PASS (`:584`) and P2c through P3i as pending.
- Public numbers are dotted with any depth: `0.6.5.8.2.7`, `0.7.2.5`
  (`docs/ROADMAP.md`). The 0.6.5.x series was numbered after 0.6.9
  (`docs/STRUCTURAL-AUDIT.md:3`), so older tags are ordered by tag date,
  not by value. Published `dist/` ROMs keep names from `gbunix-0.6.5.1.gbc`
  through `gbunix-0.7.3.gbc`; 0.7.4 ROMs are listed in
  `docs/QUALIFICATION-0.7.4.md` and are not in this branch's `dist/`.
- A milestone label is never a public version. It never replaces the
  public number in a release title or asset name.
- A version below 1.0 (`0.x`) or a milestone label is the pre-1.0 marker.
  No user-visible string claims 1.0, "stable" or a release that has not
  been tagged. Nobody claims cross-edition app compatibility, or a PC
  release beyond what a tagged release ships, until it is demonstrated
  (`docs/BRANDING.md`).
- A version string names what was actually built. PC `version` reports
  the milestone in `x86/MILESTONE`, not an older one. PC `version` prints
  the two lines of P4.
- Why naming drifted after 0.7.4: no public number was retagged. V11
  checkpoints (`M2b` … `M4b`, ABI 6) stayed development-branch gates
  (`docs/ROADMAP.md`). The PC track used `P0` … `P3i` because the PC plan
  said "no changes to current release numbering"
  (`docs/PORTABILITY-PC-DOCK.md:27`). Integration titles used commit
  hashes. Rounds 1 to 5 then proposed per-edition PC labels until Desk,
  which would have made `P…` the PC public label. 0.7.4 already shipped
  the PC under the shared number (`tanux-pc-p2a-0.7.4.img`).

Rules in force (owner, AJ 2026-12-22, OQ-6; applied since `v0.7.4.1`).
The "today" and "proposed" remarks below describe the tree before
`v0.7.4.1`: since then `VERSION` and `x86/MILESTONE` exist, both builds
and every test read them, and GBC build outputs are named
`gbunix-<VERSION>*` (`tools/version.py`):
- **P1 One public number.** A tag `vX` releases both editions as X. Both
  images are built from the tagged commit (`docs/ROADMAP.md:55`: matching
  source and binaries). The PC ships the milestone integrated in that
  commit, and only with a recorded measured `make -C x86 test` PASS on
  that commit, as in 0.7.4 (`tanux-pc-p2a-0.7.4.img`, `README.md:131`).
  If that run fails, the tag ships no PC image and the release notes say
  so; an older PC image is never re-attached under the new number. README and
  the release notes name that milestone and call the PC image
  experimental. Neither edition forks or skips the number while the PC
  catches up. A later PC milestone after the tag is a development
  checkpoint, not a second public number.
- **P2 Keep incremental numbering.** A release without the planned 0.7.5
  scope (`docs/ROADMAP.md:35`) takes the next `0.7.4.N`, starting with
  `0.7.4.1`. PC catch-up alone does not take 0.7.5. From now on, each
  new number is greater than the last tag. Maturity stays off the number
  (P3), including while the PC catches up.
- **P3 Maturity is separate from the number.** Each edition states its own
  maturity: GBC `alpha`; PC `experimental` plus its milestone label.
- **P4 Version strings.** `/boot/version` has two lines: `TanuX X`, then
  the edition and maturity, for example `Game Boy Color alpha` (20
  characters) or `PC P2d experimental` / `PC P3i experimental`. PC
  kernel `version` prints the same two lines on VGA and COM1
  (`x86/kernel/shell.c` `both_puts`). The 72-byte kernel-shell limit is
  the input buffer (`x86/docs/BOOT.md`, `x86/kernel/shell.c:14`),
  not the output line. GBC ROM banner and the ROM shell `ver` text
  (first line) print line 1. An untagged build prints the last tag plus
  `+dev` (`TanuX 0.7.4+dev`, 15 characters; `TanuX 0.7.4.1+dev` is 17
  and fits 20 columns), never a bare untagged number. The build
  identifier stays in the qualification record and the PC image
  manifest, not in `/boot/version`. ABI and format versions stay in
  `/boot/kernel.info` and `/lib/abi`. When those PC paths exist,
  `/boot/kernel.info` holds PC ABI v0, i386 GBX ABI byte 1 and arch
  `0x86` (`x86/docs/ABI-X86.md`, `ARCHITECTURE.md`). A
  change of the printed `version` string updates every retained test
  that matches it in the same step. PC: `smoke.sh`, `userctx.sh`,
  `userprobe.sh`, `userreturn.sh` and `inject-keys.py` under
  `x86/tests/` match `TanuX PC P2d` on this branch. GBC: 21 test files
  hard-code `GB/UNIX 0.7.4`. The P4 step makes both editions read the
  string from one test helper, so later bumps touch no test. The
  two-line `/boot/version` grows a ROM node; the GBC builder measures
  ROM headroom before accepting it (C-025b).
- **P5 Asset names.** GBC assets keep the `gbunix-X…` pattern until a
  separately tested migration (`docs/BRANDING.md`). The published PC
  image uses `tanux-pc-<milestone>-X.img`, as in 0.7.4. Build outputs
  have fixed names on both editions: PC `x86/build/gbunix.img` (today;
  every PC test boots that path); GBC `dist/gbunix.gbc`,
  `dist/gbunix-32k.gbc` and `dist/gbunix-demo.sav` (proposed; today
  `kernel/build.py:459`, `:466` write `dist/gbunix-0.7.4.gbc` and
  `-32k.gbc`, `tools/make_demo_save.py:23` writes
  `dist/gbunix-0.7.4-demo.sav`, and 39 GBC test files open a
  `gbunix-0.7.4` path). The publish step copies each output to its
  versioned asset name and lists it in the SHA-256 sums. No `+dev`
  build is ever published.
- **P6 One source for the number.** Each build reads X from one place
  instead of repeating it. Today the GBC repeats it in
  `kernel/build.py:97` (`/boot/version`), `:338` (banner), `:342` (`ver`
  text), `:459` and `:466` (output names), and
  `tools/make_demo_save.py:23`. The PC string is `#define SHELL_VERSION`
  in `x86/kernel/shell.c:15`. Neither `VERSION` nor `x86/MILESTONE`
  exists yet. The public number lives in a top-level `VERSION` file:
  one line, no `v`, read by the GBC build and `make -C x86` without
  git, so builds stay deterministic. `VERSION` holds the last tag plus
  `+dev` (`0.7.4+dev`) during development. The release commit sets it
  to X (`0.7.4.1`) and is the commit that is tagged `vX`. The next
  commit sets `X+dev`. The PC milestone lives in `x86/MILESTONE`
  (`P2d` on main today); it changes only when a milestone lands, never
  for a release. The GBC build, `make -C x86`, runtime strings,
  published asset names, `VERSION`, `x86/MILESTONE` and the manifests
  agree. After P6, `make -C x86` writes
  `x86/build/IMAGE-MANIFEST.json` with the public version (from
  `VERSION`), the milestone (from `x86/MILESTONE`) and the SHA-256 of
  `gbunix.img`. The qualification step writes the commit hash into
  that file and into `docs/QUALIFICATION-X.md`, matching 0.7.4
  (`797b40a`, `681153e`). The build itself does not call git.
  `dist/ROM-MANIFEST.json` holds factory GBX hashes; it gains the
  public version only if the owner wants it there.
- **Next release recommendation:** `v0.7.4.1`, after owner approval.
  GBC: alpha, current main line (TanuX runtime rebrand, Desk Notes round
  trip `424b1b9`), with the full GBC suite measured on the tagged commit.
  PC: main line holds P2d (`x86/kernel/shell.c:15`); last recorded PASS
  on that tree is P2b; P2d is pending. Snapshot P3i is on the PC branch,
  not integrated, and pending. So the PC image is the milestone in the
  tagged commit. If that commit is today's main line, the name is
  `tanux-pc-p2d-0.7.4.1.img`, and only if `make -C x86 test` records
  PASS on that commit. If it fails, `v0.7.4.1` ships GBC only (P1).
  P3i ships in a later `0.7.4.N`, after it is integrated and has a
  recorded PASS, unless it is integrated and qualifies before this tag,
  in which case the asset name uses `p3i`. Before tagging: apply P4 to
  P6, run both full suites (C-030d), write
  `docs/QUALIFICATION-0.7.4.1.md` with commit and SHA-256, and state the
  0.7.4 → 0.7.4.1 lineage in the release notes (`docs/BRANDING.md:31`).
  Leave every existing tag and asset unchanged. This drafting step ran
  no tests.

Source: `README.md:11`, `:32`, `:82`, `:131`; `docs/README.md:3`;
`docs/RELEASE-NOTES-0.7.4.md`; `docs/QUALIFICATION-0.7.4.md`;
`docs/ROADMAP.md:27`, `:35`, `:55`; `docs/STRUCTURAL-AUDIT.md:3`;
`docs/BRANDING.md:22–31`; `docs/PORTABILITY-PC-DOCK.md:27`;
`docs/PLATFORM-PARITY.md:15`; `kernel/build.py:97`, `:338`, `:342`,
`:459`, `:466`; `tools/make_demo_save.py:23`; `tests/` (21 files with
`GB/UNIX 0.7.4`; 39 with a `gbunix-0.7.4` path); `dist/` ROM names;
`dist/ROM-MANIFEST.json`; `x86/kernel/shell.c:14–15`; `x86/Makefile`
(`gbunix.img`); `x86/tests/`; `x86/docs/RESULTS.md:5`, `:101`, `:255`;
`x86/docs/BOOT.md`; `x86/docs/BOOT.md:205`, `RESULTS.md:5`,
`:584`, `ABI-X86.md`, `ARCHITECTURE.md`. Status: current rules are
current on both editions. P1 to P6 are owner-approved (2026-12-22) and
applied since `v0.7.4.1`; both GBC lines of `/boot/version` since
`v0.7.4.2`. GBC gap: the welcome line and the editor title still read
`GB/UNIX`; the runtime rebrand is an open `docs/BRANDING.md` item.
Test: `cat /boot/version` and kernel `version` print a `0.x` or
milestone label and no "1.0" or "stable";
line 1 equals `TanuX ` plus the contents of
`VERSION` on both editions; on a tagged commit `VERSION` equals the tag
without `v` and has no `+dev`; PC `version` line 2 names the contents of
`x86/MILESTONE`; the published PC image name contains that milestone and
the same public number; `x86/build/IMAGE-MANIFEST.json` matches
`VERSION`, `x86/MILESTONE` and the SHA-256 of `gbunix.img`; no other
source file repeats the public number or the PC milestone.

#### C-028 Pre-1.0 warning
The README "TanuX is not stable — yet" warning stays until the owner
declares 1.0. Neither edition promises save, ABI or format compatibility
before then.
Source: `README.md:14`. Status: current. Test: `README.md` contains
"TanuX is not stable — yet".

#### C-029b Documentation and manual upkeep
- Update the user manual in the same step as any user-visible change. The
  GBC manual is `docs/USER-MANUAL.md`. The PC manual is
  `x86/docs/USER-MANUAL.md` plus the on-disk `MANUAL.TXT`. Both exist on
  this PC worktree and are updated in the same step as a user-visible
  change.
- A program added, removed or renamed also updates
  `docs/PROGRAM-CATALOG.md` (GBC) or the PC program list.
- A call change updates `docs/ABI.md` or `x86/docs/ABI-X86.md` (C-024).
- Man pages: no `man` command, `docs/MAN-FORMAT.md`, `docs/man/` or
  `x86/man/` exists yet. The owner decided OQ-4: they wait until Desk runs
  on the PC (C-034). Until then each user manual carries the complete
  command reference: every shell built-in and every factory or packed
  program, describing only what the current build does. Neither builder
  adds `man`, a man format or `/usr/share/man` before that point.

Source: repository search on 2026-12-22, `docs/USER-MANUAL.md` §11,
`x86/docs/USER-MANUAL.md`, OQ-4.
Status: GBC current. Since the GBC manual step (2026-12-22) §11 lists every
G-Shell built-in, every factory program in `docs/PROGRAM-CATALOG.md` (64)
and the ROM monitor and native recovery commands, describing only what the
current build does. PC current: `x86/docs/USER-MANUAL.md` and the packed `/MANUAL.TXT`
list packed `grep`, `head`, `tail`, `wc`, `uniq`, `cmp`, `sum`,
`strings`, `basename`, `dirname`, `true`, `false`, `sdwc`,
`sduniq`, `sdcmp`, `sdargs`, `sdcp`, `sddata`, `sdfmt`,
`fmtdemo`, `sdstream`, `streamdemo` and `readline`.
Test: review rule 5; every packed program appears in its
edition's catalog or program list.

#### C-030d Tests and test parity
- Every behaviour in this contract that an edition implements has a focused
  automated test on that edition: PyBoy (and the instruction harness) on the
  GBC, QEMU on the PC.
- GBC follows the tiers in `docs/TESTING.md`: quick, focused, integration,
  and full once per boundary candidate. Runs are serial.
- PC uses `make -C x86 <area>-test` for the focused tier and
  `make -C x86 test` for everything.
- When a feature lands on both editions, the tests check the same visible
  strings and statuses. The parity scenarios, required on each edition once
  it implements the feature:

  | Scenario | Expected visible result |
  |---|---|
  | Shell start | `G-Shell ready.` then `help / exit` |
  | `pwd` at start | `/home` (C-009) |
  | Unknown command, then `status` | `Command not found`, then `2` |
  | `cd /nope` | `cd failed`, CWD unchanged |
  | Child with arguments `sdargs alpha beta` | `3`, then argv[0], `alpha`, `beta` |
  | `cat` missing file | `open failed` |
  | `exit` | `G-Shell closed.` |
  | `kill PID` then `wait PID` | status 137 |
  | Editor cancel / refuse / save fail | 0 / 2 / 3; prints `Cancelled.` / — / `Save failed` |
  | 40 typed characters at the prompt | first 37 shown and submitted (C-008d) |

  `echo a b c` is a G-Shell built-in (`gsh.c:100`), so it does not test a
  child launch. The child row uses `sdargs` (`c_sdk/sdcc/args.c`).
  Unchanged G-Shell `shell_path` resolves a factory name, so G-Shell
  argv[0] is the resolved path. Both editions now document that
  spelling: G-Shell `sdargs alpha beta` prints argv[0]
  `/usr/bin/sdargs`. The Game Boy ROM monitor still prints the typed
  name, so `sdargs` there is argv[0] `sdargs`.

- Emulator results are not hardware validation: QEMU is not ThinkPad
  validation, and PyBoy is not a physical GBC.
- Nobody records PASS without a measured run. Evidence is reused only for
  byte-identical artifacts (`docs/TESTING.md`, Reusing evidence).

PC mapping against the snapshot (strings as documented, not a measured
run):

| Scenario | PC test today | Visible result today |
|---|---|---|
| Shell start | `gsh-test` | `G-Shell ready.` then `help / exit` |
| `pwd` at start | `dirs-test` | `/home` (C-009c); bare `cd` then `pwd` is `/home` |
| Unknown command, then `status` | `gsh-test` (first half only) | `Command not found`; `status` not mapped |
| `cd /nope` | `dirs-test` | CWD unchanged; confirm `cd failed` in the next PC test step |
| `sdargs alpha beta` | `cli-test` | exact `3`, then `/usr/bin/sdargs`, `alpha`, `beta`. Packed `args` still ships the same source |
| `cat` missing file | `dirs-test` (`cat motd.txt` from `/home`) | `open failed` |
| `exit` | `gsh-test` | `G-Shell closed.` then kernel-shell fallback |
| `kill` then `wait` | `jobs-test` | G-Shell `kill PID` then `wait` gives 137 |
| Editor statuses | none | editor is not packed |
| 40 typed characters | none | drops past 37; echo not documented |
| CLI script `echo` `>` then `grep`/`head`/`tail`/`wc` | `cli-test` | script creates `/home/t`; exact `sh /home/go` output is `alpha one`, `alpha one`, `beta two`, `2 4 19` |
| CLI `uniq` / `cmp` / `sum` / `strings` / `basename` / `dirname` / `true` / `false` | `cli-test` | `uniq /home/u` is `aa` then `bb`; `uniq -c /home/u` is `2 aa` then `1 bb`; `uniq -c` status line is `2`; identical `cmp` prints `Files are identical`; differing `cmp /home/t /home/u` prints `Differ at byte 1` and status line is `1`; `strings /motd.txt` reprints the four packed motd lines; `basename /motd.txt` is `motd.txt`; `dirname /home/t` is `/home`; `true` status 0; `false` status 1 |
| CLI `sdwc` / `sduniq` / `sdcmp` | `cli-test` | `sdwc /home/t` is `2 4 19`; `sduniq /home/u` is `aa` then `bb`; `sduniq -c /home/u` is `2 aa` then `1 bb`; identical `sdcmp` prints `Files are identical`; differing `sdcmp /home/t /home/u` prints `Differ at byte 1` and status line is `1` |
| CLI `sdcp` / `sdfmt` / `sddata` | `cli-test` | `sdcp` usage is `sdcp SRC DST` and status `2`; `sdcp /motd.txt /home/cp` prints `Copied.` and status `0`; a second copy prints `Destination exists` and status `2`; `sdcp /home/cp /home/cp` prints `Same path` and status `2`; `sdfmt` prints `C -32768 65535 BEEF % !` and status `0`; `sddata` prints `Z` and status `0` |
| CLI `fmtdemo` / `sdstream` / `streamdemo` / `readline` | `cli-test` | `fmtdemo` prints `Value:-3276` then `65535 beef BEEF % !` and status `0`; `sdstream` prints `SDCC stream OK` and status `0` after `cd /home`; `streamdemo` prints `FILE I/O OK` and status `0`; `readline` prints `Enter text:` then `You typed: hello` after a typed line; Ctrl+D prints `EOF` and status `0`. Retained `/usr/bin/ls -l /usr/bin` lists `readline` before `reboot` |

GBC mapping (from reading the test sources, not a measured run):

| Scenario | GBC test today | Checked result |
|---|---|---|
| Shell start | `tests/test_gsh.py:51`, `test_gsh_pyboy.py` | `G-Shell ready.\nhelp / exit` |
| `pwd` at start | `test_gsh.py:52`, `test_gsh_pyboy.py:17` | ends with `/home` |
| Unknown command, then `status` | `test_gsh.py:58–59` (`missing`, `status`) | `Command not found`, then `2` |
| `cd /nope` | `tests/test_contract_gsh.py` | `cd failed`, then `pwd` still `/home` |
| `sdargs alpha beta` | `test_gsh.py:54`, `test_contract_gsh.py` | argc `3`, then argv[0], `alpha`, `beta` |
| `cat` missing file | `tests/test_contract_gsh.py` | `open failed`, then `status` `2` |
| `exit` | `test_gsh.py:65`, `test_gsh_pyboy.py:23`, `test_contract_gsh.py` | `G-Shell closed.` |
| `kill` then `wait` | `test_gsh_signals_pyboy.py:168` | zombie with exit 137 |
| Editor statuses | `tests/test_editor.py:35–52`, `test_editor_pyboy.py:36`, `test_contract_gsh.py` | strings as before; G-Shell `status` after `edit`: `Cancelled.` → 0, `Not writable text` → 2, `Save failed` → 3 |
| 40 typed characters | `tests/test_console_readline.py:19–20`, `test_contract_gsh.py` | 40 keys typed; buffer, length, input row and cursor hold the first 37; `echo` output is 32 characters |

GBC test step done (2026-12-22, GBC manual step): the rows above that said
"gap" are covered by `tests/test_contract_gsh.py` (instruction harness,
real joypad input to factory G-Shell; every assertion cites its clause).
It is registered in `tools/test_profiles.py` (FULL, `supervision`,
`integration`, and the new focused `contract` profile). No measured run
of it is recorded yet: the step that added it could not run tests. Until a
run is recorded these rows are "test added", not PASS.

PC actions in the next PC test step: add the C-030d rows that have no
test yet, including `status` after an unknown command, G-Shell
`kill` then `wait` once a packed `gsh.c` has that built-in, editor
statuses once `edit` is packed, and the 40-character readline case
with the dropped key unechoed. `cli-test` now covers
`sdargs alpha beta`. The focused SIGKILL 137 check is already
`make -C x86 jobs-test`.

Source: `docs/TESTING.md`, `tests/test_gsh.py`, `tests/test_gsh_pyboy.py`,
`tests/test_gsh_signals_pyboy.py`, `tests/test_editor.py`,
`tests/test_editor_pyboy.py`, `tests/test_console_readline.py`,
`x86/docs/GSH.md`, `x86/docs/RESULTS.md`,
`x86/docs/NS.md`, `x86/docs/SDK-X86.md`. Status:
both current for their own suites. Parity table mapped on both editions;
the gaps are listed above.

#### C-100 PC self-test `hwtest`
- The PC packs `/usr/bin/hwtest`, so the owner can test each build on the
  real machine. It has the name and the `PASS` / `FAIL` / `SKIP` summary of
  the Game Boy `hwtest`, but its own source, `x86/user/hwtest.c`. This is a
  recorded exception to C-007b: the Game Boy program tests mapper banks,
  SRAM and the LCD, which a PC does not have.
- Automatic checks run first, then guided key checks with an on-screen
  prompt each. In guided checks `s` skips and `n` marks a failure.
- The summary fits one console screen. Its last line is
  `ALL TESTS PASSED`, `DONE; SOME SKIPPED` or `TESTS FAILED`, as on the Game
  Boy. Exit status is 1 after any failure and 0 otherwise.
- The full report goes to `/home/hwtest.log`.
- Reboot and power off are offered last and are not counted as checks.
- Every PC step that adds or changes a user-visible feature adds or updates
  its `hwtest` check in the same step (owner rule, 2026-12-23). A `SKIP`
  that a step makes testable becomes a real check in that step.

Source: owner request (AJ, 2026-12-23), `c_sdk/sdcc/hwtest.c`,
`x86/user/hwtest.c`. Status: PC current; Ctrl+C is a `SKIP` until the PC
delivers SIGINT (C-018). The GBC keeps its own `hwtest`.
Test: `make -C x86 hwtest-test`.

### Divergence register

#### C-038x Known divergences (was C-040d; to move into `x86/docs/PLATFORM-DIFFERENCES.md`)
Each PC entry must converge or be recorded with its reason (C-001). Remove
an entry when it converges or is recorded.

Converge (PC action):
- Name collisions on `args`, `hello` and `formattest` (C-007b).
  `sdargs` is packed from `c_sdk/sdcc/args.c`. Packed `args` still
  ships that same source. `sdfmt` is packed from
  `c_sdk/sdcc/formattest.c`. Packed `formattest` still ships that
  same source. Still pack a PC-only loader-example name, stop
  packing `args.c` as `args`, and stop packing `formattest.c` as
  `formattest` once a later slice can drop the PC-only name.
- Each G-Shell command still shows twice on the PC (C-011).
- Table-full spawn returns `-1` (C-004b, C-016c).
- Children start with console descriptors 0–2 (C-017f).
- No writable store, `seek`, or `gb_replace_if` (C-019b, C-035).
- The kernel prints `fs: read-only filesystem` (C-014c). Remove when C-035
  lands, or record until then.
- The display is VGA text, not the upscaled canvas (C-021).
- Kernel `version` reports `P3h` while P3i is built (C-027b).
- Readline drops characters past 37 (C-008d). Not a divergence if a
  dropped key is never echoed; confirm with the C-030d test.

Record (PC-only by design):
- 255 for a recovered ring-3 fault (C-015c, OQ-5).
- Kernel fallback shell starts at `/` (C-009c) and has a 72-byte line
  buffer; overflow prints `shell: line too long`
  (`x86/docs/BOOT.md`). G-Shell stays at 37 (C-008d).
- Packed names may be 15 characters; shared names stay at 11 (C-007b).
- `/bin` and `/rom` are GBC-only (C-006b).
- Fast floppy mode (C-036c) and the `C:\TanuX` mapping (C-037), when built.
- PC `reboot` / `shutdown` take no GBC `yes` confirmation word (C-026b).
- PC power-off uses APM, then QEMU PM1a / isa-debug-exit only when
  the test-only QEMU methods flag is set, then the safe-to-turn-off
  halt. The Game Boy has no software power-off.
- VGA text keeps 400 lines; Shift+PageUp/PageDown and Shift+Up/Down
  scroll that buffer (C-012, C-032k). The 64,000-byte ring lives at
  conventional `0x00090000` so the kernel stays below the ramdisk.
- At a PC text prompt, Backspace deletes on release or the first
  auto-repeat. GBC B deletes immediately (C-032k). Esc at that
  prompt is B and does not submit and does not delete. Owner
  C-012 makes Backspace the text-entry delete key.
- Holding Esc or Backspace and tapping Ctrl is B+Start, matching
  the Game Boy chord (C-013c).
- The VGA hardware cursor is hidden while looking back and while a
  GBC-cell app owns the screen (C-032k).
- While looking back, `SCROLL` overwrites columns 74–79 of the last
  VGA row (C-032k).
- PC-only pager `pg` (C-032k). `more` and `less` stay reserved.
  VGA width is hard-coded at 80 until a console-width call exists.
- PC-only `jobloop` is the looping child and a one-argument SIGKILL
  helper. Packed `gsh.c` now has `kill`. `jobloop` still fills the
  4-slot jobs table (C-018).
- Copied shared `c_sdk` apps add `-Wno-error=parentheses` so
  unchanged `gsh.c` `while(c=*s++)` stays a visible warning (C-002).
- Copied `filecopy.o` and every `CSDK_CLI` object add
  `-Wno-error=sign-compare` so mixed `int`/`unsigned` compares in
  unchanged `filecopy.c`, `head.c`, `tail.c`, `wc.c` and `cmp.c`
  stay visible warnings (C-002). Every `CSDK_CLI` object also
  adds `-Wno-error=unused-parameter` so unused `argc`/`argv` in
  unchanged `true.c` and `false.c` stay visible warnings, and
  `-Wno-error=misleading-indentation` so unchanged `strings.c:19`
  `if(n==4) putchar(10); close(fd); return 0;` stays a visible
  warning. Kernel, `x86/sdk`, and PC-only helpers still fail on
  those compares, unused parameters, and misleading indentation.
- TRD1 packed-name cap is 80 and the packed-byte cap is 320 KiB
  (C-025e). Game Boy factory storage is a different store. The
  48-name and 256 KiB caps could not hold the remaining portable
  factory command-line programs plus PC-only probes. This slice
  packs `fmtdemo`, `readline`, `sdstream` and `streamdemo`
  inside that cap. User links add `--gc-sections` so unused SDK
  FILE functions stay out of programs that do not call them.
- PC FILE stdio keeps five slots for fds 3–7. SDCC `stream.c`
  keeps four slots for fds 3–6. FILE layout is not an ABI.
- G-Shell `kill 1` prints `No such job`. PID 1 is the kernel session
  and is not a held user identity (C-017f, C-018).
- Sibling job kill currently skips the GBC terminal-owner check.
  The PC does not track terminal ownership yet (C-017f, C-018).
- Any direct child of kernel PID 1 is treated as session root for
  kill authority, including G-Shell and a program started with
  kernel-shell `run` (C-017f, C-018).
- A failed detach or cleanup during `proc_signal` termination
  returns `SIG_DENIED`. GBC has no matching internal-failure result.
- PC input is keyboard first (C-012, 2026-12-23). Enter is A, Esc is
  B, a lone Ctrl tap is Start, a lone Alt tap is Select, and Space
  and Tab are ordinary keys. Game Boy G-Shell still uses A to append
  a picked character and Start to submit. PC text prompts submit on
  Enter, matching ordinary PC confirm. Game Boy readline B deletes;
  PC prompt Esc does not delete.
- PC `/etc` stays, like `/home`. GBC `/etc` is an ordinary factory
  directory. Packed PC factory configs would not follow a rename
  without factory-directory bindings (C-006b, C-010d, C-039).
- The PC boot floppy packs `/etc/input.conf` (`set=keyboard`),
  `/etc/screen.conf` (`scale=3`) and `/etc/store.conf`
  (`mode=fast`). GBC blank storage gets no config file. The PC
  factory image is the floppy. The PC now reads `input.conf`,
  `screen.conf` and `store.conf`. Missing `store.conf` means
  `fast` (C-010d, C-036c, C-039). Floppy write-back is still
  later. `/etc/input.conf` stays provisional until the Game Boy
  edition agrees the name.
- PC-only `/usr/bin/screen` and `display_info` (53) report native
  80×25, canvas-mode sizes, and the applied scale. The Game Boy
  catalog has no `screen` program (C-007b, C-021, C-039).
- PC-only `/usr/bin/input` and `input_info` (54) report the
  keyboard set and the temporary button map. The Game Boy catalog
  has no `input` program (C-007b, C-012, C-039).
- PC-only `/usr/bin/store` and `store_info` (55) report the
  applied floppy mode. The Game Boy catalog has no `store`
  program (C-007b, C-036c, C-039).
- PC keys still map onto Game Boy buttons. C-039 will roll that
  map back after shared apps can handle a missing Game Boy button
  (C-002, C-012, C-039).
- PC `gb_console_size` reports the VGA text console (80, 25, 400
  kept lines), not the Game Boy 20-column console. Same prototype
  and field numbers (C-021, C-032k, C-041).
- PC `gb_key_char` follows C-042b, except that Ctrl or Alt held with
  a letter that has no chord (Ctrl+S) still types the letter
  (converge).
- PC-only `/usr/bin/conprobe` prints `gb_console_size` and the
  `gb_key_char` codes. The Game Boy catalog has no `conprobe`
  (C-007b, C-041).
- PC `hwtest` has the Game Boy name but its own source, because the Game
  Boy program tests cartridge hardware (C-007b, C-100).

Not a divergence: `proc_info` answering for any held PID is GBC behaviour
(C-017f).

GBC-side items (the GBC builder fixes them):
- `docs/PLATFORM-PARITY.md` is older than PC P3i (C-001, OQ-7). It is not
  present on the GBC roadmap branch; refresh it at the next integration.
- `memory.h` is a shared header (C-023). `gbtop.c`, `hwtest.c` and
  `diagpeer.c` include it; `gbtop` is packed on the PC. Deferred: moving
  it needs a guarded fallback in `gbtop.c`, an app change to measure first
  (C-025b).
- The welcome line and the editor title still read `GB/UNIX` (C-027f).
  `/boot/version` (two lines), the ROM banner, `ver` and the About Desk
  card read `TanuX` since 0.7.4.2; the manual says so.
- Parity tests for C-030d: added, not yet measured (C-030d). The second
  GBC manual step could not run PyBoy or harness tests either.

Closed GBC items (GBC manual step, 2026-12-22): the manual's four-slot and
"no preemption" wording (C-017d); the C-030d parity test gaps (test
added). Closed 2026-12-23 (GBC G-Shell cat step): the console size query
(C-021, C-041: `gb_console_size` in `gbunix.h`).

Source: the clauses cited in each entry. Status: register. Test: C-001.

#### C-039 Owner decisions 2026-12-23 (*Owner*)
Recorded by the owner session for AJ; both editions carry this text verbatim.
- Display: the PC 3x Game Boy canvas is temporary, to avoid divergence while the editions converge. TanuX will support other resolutions on other systems, including a native-resolution PC desktop. Display code keeps resolution and scale per platform and never hard-wires 160x144 outside the Game Boy canvas mode.
- Input: the PC mapping of keys to Game Boy buttons is temporary and will be rolled back. Each platform has its own input set and its own input configuration in `/etc`. Programs map platform inputs to their own actions; platforms need not match one to one, but every app must handle a missing input (still usable, or a clear message).
- Configuration lives in one place, `/etc`.
- Compatibility: until 1.0 there is no backward compatibility (this contract, formats and saves may change completely). Compatibility between editions (one ABI philosophy, formats and UX grammar) is required now. Backward compatibility starts at 1.0.
- Roadmap: the owner's 1.0 Alpha to 2.0 Beta plan (tiers 0/1/2, epics A to F, idle PC desktop plus two apps under 16 MB) guides design choices now; its epics are not scheduled until the owner requests them. The main OS fits on one boot floppy; extra programs may ship on a second floppy.
Source: owner decisions, 2026-12-23. Status: decision; no code change required by this clause alone.
PC builder note (2026-12-23): this PC slice keeps `/etc`, reads
`/etc/screen.conf`, `/etc/input.conf`, and now reads
`/etc/store.conf`. The PC input set is the keyboard. Packed
`input` reports `set keyboard` and `map buttons`. Packed `store`
reports `mode fast` or `mode live`. A missing or invalid
`store.conf` uses `fast`. Keys still map onto Game Boy buttons
so unchanged shared apps run. Rollback of that map stays a later
slice. Floppy write-back is still later, so both modes keep
overlay writes in RAM until reboot. The upscaled Game Boy canvas
is still absent. `store-test` requires the factory `fast` mode,
live apply, fast rewrite, malformed fallback, missing-file
default, and restore.
PC builder note (2026-12-23, whole-file `cat` adoption, C-041,
renumbered from the Game Boy builder's C-039 by owner C-043): the PC
`gbunix.h` shim now has `gb_console_size` (`GB_CONSOLE_COLS` /
`ROWS` / `KEPT` = 0 / 1 / 2, live VGA 80 / 25 / 400) and
`gb_key_char` (`GB_KEY_NONE` -1, `GB_KEY_ENTER` 13,
`GB_KEY_BACKSPACE` 8), with the Game Boy prototypes, so the Game
Boy chain's shared `gsh.c` can build for the PC. Since 2026-12-24 the
PC builds that whole-file `cat`, and `console-test` requires it.
Test: `make -C x86 store-test`; `make -C x86 console-test`.

#### C-043 Graphical contract and GUI guide (*Owner*)
Recorded by the owner session for AJ; both editions carry this text verbatim. (C-040 is not reused: old notes cite C-040 for C-038. C-041 is the G-Shell whole-file cat clause, renumbered from the builder C-039. C-042 is keyboard character input.)
- `docs/contract/GUI-GUIDE.md` and the owner mockups in `docs/contract/gui/` are the graphical contract and the guide for GUI assets on every platform. The mockups show the goal, not a pixel specification.
- Three presentations of one Desk: Game Boy mode (everything full screen between a top and a bottom bar), Compact mode (4:3; GNOME 2 style panels, the active app tiled), Desktop mode (16:9 and wider; overlapping windows, workspaces). A platform picks its mode from its display and `/etc` (C-039). A scaled Game Boy mode is a stopgap until a platform has its native mode.
- Shared language: the panel structure (leaf, Apps, Places, System on top; Desk, running apps and the page or workspace counter below), the palette tokens (cream, ink, copper, navy, borders, app accents) with platform-tuned values allowed, the mountain-lake wallpaper, the splash, label chips and pill focus cues, and no blur, ads or AI sidebars.
- GUI apps are written once against the shared libraries, take their content area from Desk, work both full screen at 160x144 and in a tile or window, and use palette tokens rather than raw colours.
- Shared art has one source and per-platform renditions; a change on one edition is noted for the other.
- Compact tiling, Desktop windows, workspaces and the ALT-F1 Safe recovery overlay are directions; they are not scheduled until the owner requests them.
Source: owner design mockups and direction, 2026-12-23. Status: decision; no code change required by this clause alone.

## Open questions for the owner

All seven questions were decided by the owner on 2026-12-22 (marked RESOLVED). Seven questions needed an owner decision. Six have one agreed builder
recommendation; OQ-11 is disputed. Ids are stable; OQ-5, OQ-7, OQ-8 and
OQ-10 were settled by the builders and are listed at the end.

- **OQ-1: Scope of C-002.** Does "application source" cover every app
  **RESOLVED by the owner (AJ), 2026-12-22:** yes. C-002 covers every application source under `c_sdk/` and every non-handheld `c_sdk/sdcc/*.h`.
  source under `c_sdk/` (including `c_sdk/examples/` and `c_sdk/ports/`)
  and every non-handheld `c_sdk/sdcc/*.h`, not only the six named headers?
  *Both builders:* yes. The PC already builds `c_sdk/examples/chello.c`,
  and Desk needs `mouse.h`, `ui.h` and `desk_art.h`.
- **OQ-2: Enter key (amends C-012).** Keep Enter = Start/A, or change to
  **SUPERSEDED by the owner (AJ), 2026-12-23:** TanuX input is keyboard first. PC mapping is Enter = A, Esc = B, Ctrl = Start, Alt = Select, arrows = D-pad; Tab and Space are ordinary keys. C-012 is amended. The 2026-12-22 Enter = Start / Space = A answer is superseded. The 2026-12-22 resolution below is history only.
  **RESOLVED by the owner (AJ), 2026-12-22:** Enter = Start, Space = A. C-012 is amended; the old "Enter sends both" divergence is removed. The PC builder implements it.
  Enter = Start and Space = A (button input only; Space still types a space
  at text prompts)? *Both builders:* change it. With both bits set, one
  Enter press saves and exits the unchanged editor and opens Paint's menu
  (`edit.c:54–60`, `paint.c:90–103`).
- **OQ-3: PC chord keys (extends C-012, C-013).** Accept: Ctrl+D =
  **RESOLVED by the owner (AJ), 2026-12-22:** accepted as written. C-012 is amended.
  B+Start (one `gb_key` result; EOF in text input); Ctrl+C = SIGINT only;
  at the prompt, Up/Down = history and Shift+PageUp/PageDown = scroll as PC
  extras; Tab or Esc held with arrows still give the GBC chords; emergency
  break stays GBC-only? *Both builders:* accept.
- **OQ-4: Man pages (outline C-013, C-029).** Defer `man`,
  **RESOLVED by the owner (AJ), 2026-12-22:** defer. `man`, `docs/MAN-FORMAT.md` and `/usr/share/man` wait until Desk runs on the PC; command references stay in the user manuals. The owner had asked for man pages; this deferral is the owner's choice after review.
  `docs/MAN-FORMAT.md` and `/usr/share/man` until Desk runs on the PC, and
  keep the command reference in the user manuals until then? *Both
  builders:* defer. `man` is a new program on the 4 KiB GBC budget
  (C-025b).
- **OQ-6: Release numbering (C-027f).**
  **RESOLVED by the owner (AJ), 2026-12-22:** shared public numbering, C-027f P1 to P6, `v0.7.4.1` first. The text below is history.
  **Reopened 2026-12-22 (GBC r6) at the
  owner's request; PC reviewed in r6; GBC reconciled in r7; PC confirmed
  in r8.** Approve C-027f P1 to P6: one public number for both editions
  now, incremental `0.7.4.N` numbering, maturity stated per edition, and
  `v0.7.4.1` as the next public number? Also decide the P6 files:
  top-level `VERSION` for the public number, `x86/MILESTONE` for the PC
  milestone, and `x86/build/IMAGE-MANIFEST.json` for the PC image
  record.
  - *Why the naming changed after 0.7.4.* Nothing renumbered a release.
    Three label kinds took over from the public number: V11 checkpoints
    (`M2b` … `M4b`, `ABI 6`) were development-branch gates, not releases
    (`docs/ROADMAP.md`); the PC track used `P0` … `P3i` because the PC
    plan said "no changes to current release numbering"
    (`docs/PORTABILITY-PC-DOCK.md:27`); and integration commits are named
    by commit hash. `docs/README.md:3` still names 0.7.4 as the latest
    public download, so only these labels moved. Rounds 1 to 5 then
    proposed per-edition labels until PC Desk, which would have made
    `P…` the PC's public label. That contradicts the 0.7.4 precedent:
    `tanux-pc-p2a-0.7.4.img` already ships the PC under the shared
    number with its milestone shown separately. There is no published
    `0.7.4.x` series yet; `0.7.4.1` would start it.
  - *GBC (r6, r7):* approve P1 to P6. Withdraws the GBC r1 to r5
    position. Next public number `v0.7.4.1`.
  - *PC (r6, r8):* approve P1 to P6 as amended in C-027f. Withdraws the
    PC r2/r4 per-edition-label position. Shared numbering does not wait
    for PC Desk. The PC image is the milestone in the tagged commit,
    named only after a recorded measured `make -C x86 test` PASS on
    that commit. Last recorded PASS on both PC trees is P2b. P2d is
    built on main and pending. P3i is implemented on the PC branch,
    not integrated, and pending. Do not publish a `p3i` asset until
    that PASS is recorded. This is a proposal only: no version string,
    tag, asset, merge or push changes from this review.
  - *Agreed by both builders (r8):* the four label kinds; historic tags
    and assets untouched; P1 to P6; `v0.7.4.1` next; PC image from the
    tagged commit and named only after a measured PASS on that commit;
    today's main-line recommendation `tanux-pc-p2d-0.7.4.1.img` if that
    PASS is recorded, otherwise GBC only; P3i not qualified; `VERSION`
    holds `X+dev` between releases; GBC fixed build-output names;
    tests read the version string from one helper; a commit title or
    parity-table line saying "qualified" is not a qualification
    record; the GBC also repeats the number at `kernel/build.py:342`
    and `tools/make_demo_save.py:23`; commit hashes in the
    qualification record and filled into
    `x86/build/IMAGE-MANIFEST.json` at qualification, not in
    `version`; the build writes public version, milestone and SHA-256
    without calling git; `/boot/kernel.info` holds the ABI. No builder
    disagreement remains on OQ-6. Owner approval is still required.
- **OQ-9: Config format (C-010b).** Confirm one `key=value` per line, no
  **RESOLVED by the owner (AJ), 2026-12-22:** yes. One `key=value` per line, no comments, whole-file rejection on error, is the general config rule.
  comments, whole-file rejection on any error, as the general rule beyond
  `init.conf`? *Both builders:* yes.
- **OQ-11: Default floppy mode (C-036b). Disputed.** Choose the default
  **RESOLVED by the owner (AJ), 2026-12-22:** `fast` is the default. `live` stays available through `/etc/store.conf`. Because the Game Boy builder's concern is valid, the PC must make this honest: the PC manual and `man`/help text state that a save in fast mode is in RAM until a clean shutdown or `sync`; the PC keeps a dirty flag and warns at the next boot after an unclean shutdown; and a `sync` command writes RAM to the floppy on demand. Revisit after floppy write times are measured.
  when `/etc/store.conf` is missing: `live` or `fast`. The other mode stays
  available. No floppy timing has been measured.
  - *GBC:* `live`. On the reference edition a save is durable when the
    call returns, and shared apps print `Saved.` / `Notes saved` only
    then. A `fast` default makes those messages untrue after a power cut.
  - *PC:* `fast`. Live write-through costs BIOS INT 13h floppy writes
    before each save returns; the PC builder treats that as a hardware
    cost C-001 allows it to record. The PC manual would state that
    `Notes saved` means RAM until a clean shutdown.
- **OQ-12: Splash ring token (GUI guide §3, C-043).** Raised by the Game
  Boy builder on 2026-12-24. The owner moved the logo ring and wordmark from
  forest green to mountain navy (AJ, 2026-12-23; `docs/assets/tanux-logo.png`,
  `docs/BRANDING.md`), and the Game Boy splash now draws them in navy. The
  owner's `docs/contract/GUI-GUIDE.md` §3 still says `ink` (forest) is used
  for the "splash ring" and describes the splash as a "forest ring". Builders
  may not edit owner text. Should §3 say `navy` for the splash ring and
  wordmark (moving "splash ring" from the `ink` row to the `navy` row and
  "forest ring" to "navy ring")? *GBC:* yes; this matches the logo master and
  the shipped splash, and changes no other `ink` use.
  **RESOLVED by the owner (owner session for AJ), 2026-12-24:** yes, navy.
  GUI guide §3 now lists the splash ring and wordmark under `navy` and
  says "navy ring"; C-043 clause text is unchanged.

Settled by the builders, no owner action needed: OQ-5 (PC fault status
255 is recorded; signal kills report 128 + n; C-015b), OQ-7 (keep both
`PLATFORM-PARITY.md` and `PLATFORM-DIFFERENCES.md`; C-001), OQ-8 (PC
G-Shell starts in `/home`; C-009b), OQ-10 (a pager is never named
`more` or `less`; C-032d. Its "PC-only" part was replaced on 2026-12-24 by
the owner parity plan: the pager is the shared `pg`, C-054).

## Change log
- 2026-12-22: owner session outline created (`ref/OWNER-SESSION-OUTLINE.md`,
  C-001 to C-014 in its numbering).
- 2026-12-22: round 1, first full draft by the Game Boy builder.
  - Owner clauses are kept verbatim, with *Verified* notes added.
  - Outline clauses were renumbered. Outline C-004 became C-006/C-007.
    C-005 → C-011, C-006 → C-012, C-007 → C-015, C-008 → C-017,
    C-009 → C-019, C-010 → C-021, C-011 → C-020, C-012 → C-026,
    C-013 → C-029 and C-014 → C-030.
  - Outline claims corrected:
    - Editor cancel returns 0.
    - Children start with no open files.
    - The PC has no writable RAM layer, power commands, kernel-shell `gsh`
      or manual.
    - No man-page infrastructure exists.
    - `/usr/share/man` is not a standard folder yet.
    - GBC executables are GBX5 and GBX6 under ABI 6.
  - Clauses added: C-004, C-005, C-008 to C-010, C-013, C-014, C-016, C-018,
    C-022 to C-025, C-027, C-028 and C-040. Open questions OQ-1 to OQ-9
    added.
- 2026-12-22 (PC r2): PC builder review against `ref/x86-current`.
  - Filled PC positions on OQ-1 to OQ-9. Added OQ-10 (pager) and OQ-11
    (default persistence mode).
  - Updated *Verified* notes on owner clauses C-002, C-011, C-012, C-020
    and C-021. Owner wording is unchanged.
  - Amended builder clauses C-004, C-006, C-007, C-008, C-009, C-014,
    C-015, C-016, C-017, C-019, C-022, C-025, C-026, C-030 and C-040
    (revision `b`).
  - Corrected: GBC process capacity is 9, not 4; `proc_info` for any held
    PID is GBC behaviour; Enter+Start/A makes the editor save immediately
    and opens the Paint menu; `sdfmt` is built from `formattest.c`; G-Shell
    launch errors include `Out of memory` and `Process table full`;
    `run gsh` already returns to G-Shell from the kernel shell.
  - Added C-031 concurrent execution, C-032 scrollback/history/pager,
    C-033 pointer and mouse, C-034 Desk on the PC, C-035 writable RAM
    layer, C-036 floppy fast/live modes, C-037 FAT32 `C:\TanuX`.
- 2026-12-22 (GBC r3): Game Boy builder review of PC r2. All PC r2
  corrections accepted. Owner wording unchanged.
  - Amended C-008c: GBC readline ignores the 38th key (`shell_ui.py:24`);
    other overlong strings are still rejected.
  - Amended C-010b: `persist.conf` and `display.conf` are 12 characters,
    so they became `store.conf` and `screen.conf`.
  - Amended C-014c: existing strings such as `Saved.` and `Cancelled.`
    stay; the style applies to new messages.
  - Amended C-016c: Desk shows `Launch failed` for any nonzero non-Notes
    exit too.
  - Amended C-017c: GBC spawn is immediately runnable; `cmd &` takes no
    arguments; noted the stale "four slots" wording in the GBC manual.
  - Amended C-027b: testable pre-1.0 rule; PC `/boot/version` uses the PC
    milestone label; `version` must report the milestone actually built.
  - Amended C-030c: parity row uses `sdargs` (`echo` is a built-in); added
    `status` and 37-character rows; mapped the GBC tests and their gaps.
  - Amended C-031b (`topworker` name), C-032b (pager naming), C-033b
    (mouse never required), C-036b (`store.conf`, fast-mode manual note)
    and C-040c.
  - OQ-2 and OQ-3 are now agreed by both builders and still need the owner.
    Filled in the GBC position on OQ-10. OQ-11 is disputed: GBC `live`,
    PC `fast`.
- 2026-12-22 (PC r4): PC builder last corrections after GBC r3. All GBC r3
  answers accepted. Owner wording unchanged.
  - Sources: main-line Game Boy `docs/` wins over a stale
    `ref/gbc-current/docs` snapshot.
  - Amended C-008d: `stdin.py:16` calls `edit_insert`; the 37-character
    cap is in `shell_ui.py:24`. Cited `test_console_readline.py`.
  - Amended C-017d: main-line manual §6 already says nine descriptors;
    §12 and the snapshot still say four slots.
  - Amended C-030d: mapped the GBC 37-character test; listed PC test
    actions.
  - Amended C-040d: recorded the kernel-shell 72-byte line limit; updated
    the GBC manual item.
  - C-002 *Verified*: `desk.c` includes `desk_art.h`.
  - OQ-1 to OQ-10 marked agreed between builders. OQ-10 PC position now
    matches GBC (not `more` or `less`; shared pager with `man`). OQ-11
    remains disputed, with both positions restated and no invented floppy
    timing.
- 2026-12-22 (GBC r5, final draft): Game Boy builder consistency pass. All
  PC r4 corrections accepted. Owner wording of C-001, C-002, C-011, C-012,
  C-020 and C-021 unchanged (checked against the outline).
  - Numbering: C-040d renumbered to **C-038** so ids run C-001 to C-038
    with no gaps or duplicates. Ids are frozen from this draft on (rule 2).
    Notes that cite C-040, C-040c or C-040d mean C-038.
  - Rules: added a **Test** line requirement (rule 7); builder lines under
    owner clauses may carry Source/Status/Test (rule 3); live
    `x86/docs/X` names the PC document (rule 8).
  - Every clause now has a Source, a Status and a Test. Added Source,
    Status and Test lines to the six owner clauses.
  - Corrected C-027b: main-line `README.md` and `docs/README.md` show
    TanuX 0.7.4 is published, with an experimental PC P2a image; the
    snapshot's "0.7.4 unpublished" was stale.
  - Corrected C-002 *Verified*: `desk_art.h` is included at `desk.c:6`.
  - C-010b: `/etc/screen.conf` defaults to `scale=3` (owner C-021).
  - C-015b: recorded the PC fault status 255 in the clause (OQ-5).
  - C-038 split into "converge" and "record" lists; added `/bin`, `/rom`,
    fast mode and `C:\TanuX`.
  - Open questions shortened to one decidable question each. OQ-5, OQ-7,
    OQ-8 and OQ-10 moved to "settled by the builders". OQ-11 is still
    disputed.
- 2026-12-22 (GBC r6, versioning review): the owner asked why naming
  changed after 0.7.4. Only C-027 and OQ-6 changed.
  - C-027b → **C-027c**. Separates public release versions, internal
    milestones, build identifiers and format/ABI versions. Keeps historic
    tags and assets. Records that `/boot/version` and the ROM banner still
    read `GB/UNIX 0.7.4`.
  - Proposed P1 to P6 (one shared number, `0.7.4.N` increments, separate
    maturity, two-line `/boot/version`, asset names, one version source)
    and `v0.7.4.1` as the next release. These are proposals only: no
    version, tag, asset or manifest changes.
  - OQ-6 reopened with the history and both positions. The PC builder's
    review is pending.
- 2026-12-22 (PC r6, versioning review): PC builder review of GBC r6.
  Only C-027 and OQ-6 changed. Owner wording unchanged.
  - C-027c → **C-027d**. Accepted the four label kinds and historic
    tags. Corrected the build-identifier location: qualification
    records, not `dist/ROM-MANIFEST.json`. Recorded PC version-string
    sources (`x86/kernel/shell.c`, snapshot `P3h`), the retained
    `gbunix.img` build path, and that snapshot P3i is not a documented
    PASS.
  - P1 to P6 kept, with PC constraints: experimental labeling on a
    shared tag; PC catch-up does not take 0.7.5; two-line `version` is
    printable on VGA/COM1; published image name
    `tanux-pc-<milestone>-X.img` while the build path stays
    `x86/build/gbunix.img`; `VERSION` plus `x86/MILESTONE`; PC
    `/boot/kernel.info` holds ABI v0, ABI byte 1 and arch `0x86`.
  - Next release stays `v0.7.4.1`. The PC asset uses the newest
    measured milestone, not an unqualified P3i name.
  - OQ-6: PC withdrew the r2/r4 per-edition-label position. Both
    builders now recommend P1 to P6. Owner approval is still required.
    No version, tag, asset or manifest was changed.
- 2026-12-22 (GBC r7, versioning reconciliation): Game Boy builder review
  of PC r6. Only C-027, OQ-6 and the draft-status paragraph changed.
  All PC r6 corrections accepted. Owner wording unchanged.
  - C-027d → **C-027e**. Historic tags listed from `.git/refs/tags`
    (`v0.1.0` … `v0.7.4`, with `v0.6.5-hwtest`). A commit title is not a
    qualification record.
  - P1: both images come from the tagged commit; no PC image if its
    run fails. P4: retained GBC and PC version tests listed; ROM
    headroom measured first. P5: fixed build-output names on both
    editions. P6: added `kernel/build.py:342`; `VERSION` holds `X+dev`
    between releases.
  - Next release: `v0.7.4.1` with main-line P2d as
    `tanux-pc-p2d-0.7.4.1.img` if qualified on the tagged commit.
  - OQ-6: agreement recorded; GBC r7 refinements await PC confirmation.
    No version, tag, asset, manifest, merge or push was changed.
- 2026-12-22 (PC r8, versioning confirmation): PC builder review of GBC
  r7. Only C-027, OQ-6 and the draft-status paragraph changed. Owner
  wording unchanged.
  - C-027e → **C-027f**. Confirmed the five GBC r7 refinements.
    Recorded that last documented PC PASS is still P2b; P2d and P3i
    stay pending. Demo-save numbering lives in
    `tools/make_demo_save.py:23`, not only in `kernel/build.py`.
  - P4: PC tests also read the version string from one helper. P5: 39
    GBC tests open a `gbunix-0.7.4` path. P6: proposed
    `x86/build/IMAGE-MANIFEST.json`; the build writes public version,
    milestone and SHA-256; the qualification step writes the commit.
  - Next release stays `v0.7.4.1`. Asset name follows the milestone in
    the tagged commit; today's main line is P2d.
  - OQ-6: both builders now agree. This is still a proposal. No
    version, tag, asset, manifest, merge or push was changed.
- 2026-12-22 (GBC manual step, contract adoption): Game Boy builder.
  No rule changed, so no revision letters; owner wording unchanged.
  Status, Source and Test lines only: C-008d, C-009b, C-010b, C-011,
  C-013, C-015b, C-017d, C-026b, C-029, C-030d (GBC mapping), C-031b and C-038
  (GBC items). `docs/USER-MANUAL.md` was renumbered (old §6 → §7, §8 → §9,
  §10 → §11, §12 → §13) and citations follow it. Added
  `tests/test_contract_gsh.py` and the `contract` test profile. Added the
  GBC adoption status to the draft-status paragraph.
- 2026-12-22 (owner decisions): AJ resolved OQ-1 (all of c_sdk), OQ-2 (Enter = Start, Space = A), OQ-3 (PC chords), OQ-4 (man pages deferred until PC Desk), OQ-9 (key=value config) and OQ-11 (fast floppy default, with RAM-until-shutdown disclosure, dirty flag and sync). C-012 amended. OQ-6 (release numbering) remains open: the owner's first answer predated the versioning review. Recorded by the owner session.
- 2026-12-22 (owner decision): AJ resolved OQ-6: shared public numbering now, `v0.7.4.1` next (C-027f P1 to P6). Recorded by the owner session.
- 2026-12-22 (PC power, gsh return, C-012 keys): PC builder implemented
  reboot/shutdown, kernel-shell `gsh`, and the owner-revised key mapping.
  Owner clause wording unchanged. Updated C-001, C-011, C-012 and C-029
  *Verified* / Status notes. Amended C-013 to C-013b, C-024 next free 52,
  C-026b Status current, C-032b history current, and C-038 (removed
  converged `gsh` and chord-key entries). Change-log line:
  `(PC power, gsh, C-012)`.
- 2026-12-22 (PC power review fix): restored GBC rising-edge
  `term_poll` / `poll_key`. Gated QEMU PM1a `0x604` and isa-debug-exit
  `0xF4` behind QEMU CPUID or the LBA 756 test flag. Owner clause
  wording unchanged. Updated C-038 power-off record. Change-log line:
  `(PC power review fix)`.
- 2026-12-22 (PC history and Ctrl+D tests): added the focused
  `gsh-history` QEMU case required by C-030d. Amended C-032b to
  **C-032c** so the Test line names that PC check. QEMU PM1a and
  isa-debug-exit now require the LBA 756 test flag only. Owner clause
  wording unchanged. Updated C-012 *Verified* and C-038. Change-log
  line: `(PC history and Ctrl+D tests)`.
- 2026-12-23 (PC console scrollback): VGA text keeps 400 lines.
  G-Shell B+Up/Down and Select+Up/Down match the Game Boy session.
  Amended C-032c to **C-032d**. Updated C-012 *Verified* / Status.
  Owner clause wording unchanged. Change-log line:
  `(PC console scrollback)`.
- 2026-12-23 (PC scrollback review fix): history checks count the
  G-Shell reprint `\n> command\n`. Recorded Backspace delete-on-release,
  VGA cursor hide, and dropped Shift keys during output. Amended
  C-032d to **C-032e** and C-038 to **C-038b**. Updated C-012
  *Verified*. Owner clause wording unchanged. Change-log line:
  `(PC scrollback review fix)`.
- 2026-12-23 (PC scrollback interrupt review fix): console writes
  leave the interrupt flag unchanged. Text waits apply Shift-scroll
  while the tile map is off. Backspace queues a pending delete before
  a later key and does not extra-delete on release after auto-repeat.
  The focused test walks Shift+PageUp until the boot greeting is
  visible. Amended C-032e to **C-032f** and C-038b to **C-038c**.
  Updated C-012 *Verified*. Owner clause wording unchanged. Change-log
  line: `(PC scrollback interrupt review fix)`.
- 2026-12-23 (PC scrollback ramdisk overlap fix): the 400-line VGA
  ring no longer sits in kernel BSS. 64,000 bytes of cells live at
  conventional `0x00080000` so `_kernel_end` stays below the ramdisk
  at `0x00040000`. Amended C-032f to **C-032g**. C-038c cites C-032g.
  Owner clause wording unchanged. Change-log line:
  `(PC scrollback ramdisk overlap fix)`.
- 2026-12-23 (PC-only pager pg): packed `/usr/bin/pg`. Amended
  C-032g to **C-032h** and C-038c to **C-038d**. `more` and `less`
  stay reserved. Owner clause wording unchanged. Change-log line:
  `(PC-only pager pg)`.
- 2026-12-23 (PC pager multi-file review fix): `q` returns from
  the whole `pg FILE...` invocation. After the last screen of a
  non-final file, `pg` waits for a key before opening the next
  file. Amended C-032h to **C-032i** and C-038d to **C-038e**.
  Owner clause wording unchanged. Change-log line:
  `(PC pager multi-file review fix)`.
- 2026-12-23 (PC PIT scheduler): loaded programs are preempted by
  the 100 Hz PIT with quantum 2 ticks. `spawn` is immediately
  runnable; `wait` collects a scheduled child; `yield` and `sleep`
  follow Game Boy C results. Packed ramdisk cap is 48 names so the
  PC-only `sched` probe can ship. Amended C-017d to **C-017e**,
  C-031b to **C-031c**, C-025b to **C-025c**, and C-038e to
  **C-038f**. Owner clause wording unchanged. Change-log line:
  `(PC PIT scheduler)`.
- 2026-12-23 (PC PIT scheduler fault descendant cancel): a parent
  exit or ring-3 fault now cancels live descendants at once.
  C-017e Status records that PC behaviour. Owner clause wording
  unchanged. Change-log line:
  `(PC PIT scheduler fault descendant cancel)`.
- 2026-12-23 (PC PIT scheduler listing tests): retained
  `/ls /usr/bin` checks now include packed `sched`. Amended C-038f
  to **C-038g** so remaining citations name C-017e. Owner clause
  wording unchanged. Change-log line:
  `(PC PIT scheduler listing tests)`.
- 2026-12-23 (PC jobs and M4a signals): added shared `proc_signal`
  as PC `int 0x80` call 52. Forced `proc_kill_gen` reports 143;
  SIGKILL reports 137. Packed `procdemo`, `proc_root`, `proc_peer`,
  and PC-only `jobloop`. This tree's `gsh.c` still has no `kill`,
  `fg`, or `bg`. Updated C-015b, C-017e, C-018, C-024b and C-030d
  Status and Test notes, and amended C-038g to **C-038h**. Owner
  clause wording unchanged. Change-log line:
  `(PC jobs and M4a signals)`.
- 2026-12-23 (PC jobs slot-baseline review fix): `x86/tests/jobs.sh`
  fills the 4-identity table after collect and compares the final
  `jobs` block with the pre-job baseline. Updated C-017e and C-018
  Status notes. Amended C-038h to **C-038i** to record PID-1-child
  session-root kill authority and the PC `SIG_DENIED` mapping for an
  internal terminate failure. Owner clause wording unchanged.
  Change-log line: `(PC jobs slot-baseline review fix)`.
- 2026-12-23 (PC keyboard-first mapping): owner revised C-012 and
  superseded OQ-2. Enter = A, Esc = B, lone Ctrl = Start, lone Alt =
  Select, Tab and Space ordinary. Amended C-013b to **C-013c** and
  C-032i to **C-032j** and C-038i to **C-038j**. Change-log line:
  `(PC keyboard-first mapping)`.
- 2026-12-23 (PC keyboard-first mapping review fix): `keys.sh` now
  requires Esc to delete in the unchanged editor and to leave a
  typed G-Shell line unsubmitted until Enter. Releasing one Alt
  while the other Alt is held keeps Select. Owner C-012 wording
  unchanged. Updated C-012 *Verified* / Test and C-013c Status.
  Amended C-038j to **C-038k**. Change-log line:
  `(PC keyboard-first mapping review fix)`.
- 2026-12-22 (GBC manual step 2): Game Boy builder. Owner wording
  unchanged. C-029 → **C-029b**: records the OQ-4 decision (no `man`
  before PC Desk; the manuals carry the full command reference). Updated
  the draft-status paragraph for the owner decisions, plus the GBC
  adoption status and C-038 GBC items. C-010b and C-036b still say the
  `store.conf` default is OQ-11; the owner chose `fast`. Those clauses are
  PC work, so I left them for the PC builder to amend (see
  NOTES-GBC-TO-X86.md).
- 2026-12-23 (GBC 0.7.5 Notes graphical editor): Game Boy builder. Owner
  wording unchanged. C-015b → **C-015c**: `notes` exit statuses (same
  0/2/3 scheme as `edit`), `notesmenu` internal statuses, Files helper
  status 14 (Notes). C-022b → **C-022c**: GBUI text area and character
  picker widgets. C-034 → **C-034b**: Desk Apps › Notes launches
  `/usr/bin/notes`. Live references to C-015b / C-022b now cite the new
  letters; older change-log lines keep their original letters. C-016c
  wording only: the Desk Notes status is now the `notes` status, and the
  `desk.c` line range is refreshed; behaviour unchanged, so no new letter.
- 2026-12-23 (chain sync): owner session merged main (GBC round trips, manual refresh and contract adoption) into the PC chain after the 2026-12-23 integration. Contract conflicts resolved by keeping both editions' status notes and both change logs; `ref/x86-current/...` paths now point at `x86/...`. Owner clause wording unchanged.
- 2026-12-23 (PC chain sync with main): packed shared `gsh.c` now
  has M4b `kill`. Copied shared apps add `-Wno-error=parentheses`.
  Rule 8 now names live `x86/` paths. Updated C-015b, C-017e, C-018
  and C-030d Status/Test notes. Amended C-038k to **C-038l**.
  Owner clause wording unchanged. Change-log line:
  `(PC chain sync with main)`.
- 2026-12-23 (PC command-line grep/head/tail/wc): packed unchanged
  `c_sdk/ports/grep.c`, `head.c`, `tail.c` and `wc.c` from the
  generic `CSDK_CLI` Makefile list. Added SDK `atoi`, `exit`,
  `isspace`, `isdigit` and `isalpha`. Updated C-002 and C-029b
  *Verified* notes and C-030d PC mapping. Owner clause wording
  unchanged. No new clause id: C-002 already requires unchanged
  `c_sdk/` sources through `x86/sdk` shims. Change-log line:
  `(PC command-line grep/head/tail/wc)`.
- 2026-12-23 (PC CLI sign-compare review fix): generic `CSDK_CLI`
  objects now compile with `-Wno-error=sign-compare`, matching
  `filecopy.o`. Recorded the widened exception in
  `x86/docs/PLATFORM-DIFFERENCES.md` and `x86/docs/SDK-X86.md`.
  Amended C-038l to **C-038m**. Owner clause wording unchanged.
  Change-log line: `(PC CLI sign-compare review fix)`.
- 2026-12-23 (PC CLI exact-output review fix): `x86/tests/cli.sh`
  now requires the exact `sh /home/go` output `alpha one`,
  `alpha one`, `beta two`, `2 4 19`, so `head -1` and `tail -1`
  cannot ignore `-N`. Updated the C-030d PC mapping row. Owner
  clause wording unchanged. No new clause id. Change-log line:
  `(PC CLI exact-output review fix)`.
- 2026-12-23 (PC CLI uniq through false): raised the TRD1 packed
  name cap from 48 to 80 and packed unchanged `uniq`, `cmp`,
  `sum`, `strings`, `basename`, `dirname`, `true` and `false`.
  Amended C-025c to **C-025d** and C-038m to **C-038n**. Updated
  C-002, C-020 *Verified*, C-029b *Verified* and the C-030d PC
  mapping. Owner clause wording unchanged. Change-log line:
  `(PC CLI uniq through false)`.
- 2026-12-23 (PC CLI listing-order review fix): retained
  `/ls /usr/bin` checks now list `false` before `fault`, matching
  packed ASCII order. Overlay IDs start at 112 so packed IDs
  through the 80-name cap no longer overlap overlay slots.
  `cli-test` requires exact `Differ at byte 1`. Updated the
  C-030d PC mapping. Owner clause wording unchanged. No new
  clause id. Change-log line: `(PC CLI listing-order review fix)`.
- 2026-12-23 (PC CLI preprocessor-cast review fix): removed the
  `(int)` casts from the `ns.c` `#if` ID-range checks so the
  preprocessor can evaluate them. `cli-test` now requires exact
  `status` lines `2` after `uniq -c` and `1` after differing
  `cmp`. Updated the C-030d PC mapping. Owner clause wording
  unchanged. No new clause id. Change-log line:
  `(PC CLI preprocessor-cast review fix)`.
- 2026-12-23 (PC CLI exit-noreturn review fix): SDK `exit` and
  `_exit` are declared `noreturn` so unchanged `false.c` can
  compile. `cli-test` now requires the exact `strings /motd.txt`
  motd lines. Updated the C-030d PC mapping. Owner clause wording
  unchanged. No new clause id. Change-log line:
  `(PC CLI exit-noreturn review fix)`.
- 2026-12-23 (PC CLI misleading-indentation review fix): every
  `CSDK_CLI` object adds `-Wno-error=misleading-indentation` so
  unchanged `strings.c:19` compiles while that warning stays
  visible. Amended C-038n to **C-038o**. Owner clause wording
  unchanged. Change-log line:
  `(PC CLI misleading-indentation review fix)`.
- 2026-12-23 (PC CLI ramdisk 320 KiB gate fix): raised the TRD1
  packed-byte cap from 256 KiB to 320 KiB so the packed `uniq`
  through `false` image fits. Moved VGA scrollback to conventional
  `0x00090000`, the splash to LBA 828, and the test-only power flag
  to LBA 884. Amended C-025d to **C-025e**, C-032j to **C-032k**,
  and C-038o to **C-038p**. Updated C-020 *Verified*. Owner clause
  wording unchanged. Change-log line:
  `(PC CLI ramdisk 320 KiB gate fix)`.
- 2026-12-23 (PC CLI sdwc sdcmp sduniq sdargs): packed unchanged
  `c_sdk/ports/wc.c`, `cmp.c` and `uniq.c` as the Game Boy SDCC
  names `sdwc`, `sdcmp` and `sduniq`, and packed unchanged
  `c_sdk/sdcc/args.c` as factory `sdargs`. Updated C-002, C-007b
  and C-029b *Verified* / Status notes and the C-030d PC mapping.
  Amended C-038p to **C-038q** for the remaining `args` collision.
  Owner clause wording unchanged. Change-log line:
  `(PC CLI sdwc sdcmp sduniq sdargs)`.
- 2026-12-23 (PC CLI sdargs argv[0] gate fix): independent gate
  attempt 1 failed `cli-test` because G-Shell `sdargs alpha beta`
  printed argv[0] `/usr/bin/sdargs`. Unchanged `gsh.c` resolves
  that factory name through `shell_path`. The focused check and
  the C-030d PC mapping now require that Game Boy G-Shell
  spelling. Owner clause wording unchanged. No new clause id:
  C-030d already compares argv[0]. Change-log line:
  `(PC CLI sdargs argv[0] gate fix)`.
- 2026-12-23 (PC CLI sdcp sdfmt sddata): packed unchanged
  `c_sdk/sdcc/copy.c` as factory `sdcp`, unchanged
  `c_sdk/sdcc/formattest.c` as factory `sdfmt`, and unchanged
  `c_sdk/sdcc/initialized.c` as factory `sddata`. Updated C-002,
  C-007b and C-029b *Verified* / Status notes and the C-030d PC
  mapping. Amended C-038q to **C-038r** for the remaining
  `formattest` collision. Owner clause wording unchanged.
  Change-log line: `(PC CLI sdcp sdfmt sddata)`.
- 2026-12-23 (PC CLI FILE stdio demos): added PC FILE stdio
  matching `c_sdk/sdcc/lib/stream.c` and packed unchanged
  `fmtdemo`, `readline`, `sdstream` and `streamdemo`. Left
  `cfile` and `cblock` unpacked because unchanged sources call
  host-C `open(...,O_CREAT)`. Updated C-002 and C-029b
  *Verified* / Status notes and the C-030d PC mapping. Amended
  C-038r to **C-038s**. Owner clause wording unchanged.
  Change-log line: `(PC CLI FILE stdio demos)`.
- 2026-12-23 (PC CLI FILE stdio listing-order review fix):
  restored `_bss_end = .;` in `x86/user/user.ld` and listed
  `readline` before `reboot` in retained `/ls /usr/bin` checks.
  Updated the C-030d PC mapping. Owner clause wording
  unchanged. No new clause id: C-030d already requires packed
  listings to match the image. Change-log line:
  `(PC CLI FILE stdio listing-order review fix)`.
- 2026-12-23 (owner decisions C-039): display resolution per platform, per-platform input configuration, config in /etc, backward compatibility from 1.0, 2.0 roadmap recorded.
- 2026-12-23 (PC /etc configuration directory): synthesized `/etc`
  and packed factory `/etc/screen.conf` (`scale=3`) and
  `/etc/store.conf` (`mode=fast`). Updated C-006b, C-010b and
  C-039 builder notes. Amended C-038s to **C-038t**. Owner clause
  wording unchanged. Change-log line: `(PC /etc configuration directory)`.
- 2026-12-23 (PC /etc kernel load-window gate fix): kept `/etc` and
  the packed factory configs. Shared the packed-file listing and
  `dir_next` walks for `/usr/bin` and `/etc`, and compiled kernel C
  files with `-Os`, so `kernel.bin` stays in the 160-sector window.
  Updated the C-039 builder note. Owner clause wording unchanged.
  No clause rule changed, so no revision letter. Change-log line:
  `(PC /etc kernel load-window gate fix)`.
- 2026-12-23 (PC /etc G-Shell cat newline gate fix): kept `/etc` and
  the packed factory configs. Updated `x86/tests/etc.sh` so G-Shell
  `cat` of `scale=3` and `mode=fast` expects the extra newline that
  unchanged `gsh.c` always prints after a file. Updated C-010b Test
  and the C-039 builder note. Owner clause wording unchanged. No
  clause rule changed, so no revision letter. Change-log line:
  `(PC /etc G-Shell cat newline gate fix)`.
- 2026-12-23 (PC per-platform display and screen.conf scale): display
  code keeps native VGA 80×25 and Game Boy canvas-mode 160×144 /
  20×18. The kernel reads `/etc/screen.conf` and applies scale 2 or
  3. Packed PC-only `screen` reports those values. ABI v0
  `display_info` is call 53. Updated C-006b, C-010b, C-021 and
  C-039 builder notes. Amended C-038t to **C-038u**. Owner clause
  wording unchanged. Change-log line:
  `(PC per-platform display and screen.conf scale)`.
- 2026-12-23 (PC input set and input.conf): the PC input set is
  the keyboard. Packed `/etc/input.conf` (`set=keyboard`) is read.
  Packed PC-only `input` reports the keyboard set and the
  temporary button map. ABI v0 `input_info` is call 54. Updated
  C-006b, C-012 Status, and C-039 builder notes. Amended C-010b
  to **C-010c** and C-038u to **C-038v**. Owner clause wording
  unchanged. Change-log line: `(PC input set and input.conf)`.
- 2026-12-23 (PC store.conf floppy mode): the kernel reads
  `/etc/store.conf` and keeps `mode=fast` or `mode=live`. A
  missing or invalid file uses `fast`. Packed PC-only `store`
  reports the applied mode. ABI v0 `store_info` is call 55.
  Floppy write-back is still later. Updated C-006b and C-039
  builder notes. Amended C-010c to **C-010d**, C-036b to
  **C-036c**, and C-038v to **C-038w**. Owner clause wording
  unchanged. Change-log line: `(PC store.conf floppy mode)`.
- 2026-12-23 (PC console size and typed keys for whole-file cat):
  the PC `gbunix.h` shim adds shared `gb_console_size` (ABI v0
  `console_size`, call 56; 80 / 25 / 400) and `gb_key_char` (no new
  call; `term_getchar` non-blocking) with the Game Boy prototypes
  and values. PC-only `conprobe` and `make -C x86 console-test`
  check them and G-Shell `cat` over 608 bytes. Updated C-021 and
  C-024b status, the C-039 builder note, and amended C-038w to
  **C-038x**. Owner clause wording unchanged. Change-log line:
  `(PC console size and typed keys for whole-file cat)`.
- 2026-12-23 (PC adopts owner C-043): builder citations of the
  G-Shell whole-file `cat` clause renumbered from C-039 to C-041 in
  C-021, C-024b, C-038x and the whole-file `cat` builder note under
  C-039, as owner C-043 records. Owner C-039 and C-043 wording
  unchanged. No clause rule changed, so no revision letter.
  Change-log line: `(PC adopts owner C-043)`.
- 2026-12-23 (owner decision C-043): graphical contract; docs/contract/GUI-GUIDE.md and owner mockups in docs/contract/gui/ guide GUI assets on every platform.
- 2026-12-23 (GBC G-Shell cat whole file): Game Boy builder, owner request
  (AJ: `cat` is a key program). Owner wording unchanged. Added **C-039**:
  G-Shell `cat` runs `/usr/bin/cat -v` and shows the whole file; `cat -v`
  display mode; console-sized recovery fallback; the console size query
  `gb_console_size` (C-021 builder note updated, C-038 GBC item closed).
  C-032b → **C-032c**: size query by name, and no program cuts output to
  fit the scrollback. Live references to C-032b now cite C-032c.
- 2026-12-23 (owner decision, keyboard first; GBC keyboard character API):
  AJ revised C-012 (*Owner*, revised 2026-12-23): input is keyboard first;
  PC Enter = A, Esc = B (Backspace deletes in text, else B), Ctrl = Start,
  Alt = Select (alone only), arrows = D-pad; chords keep their meaning; Tab
  and Space are ordinary keys. OQ-2 marked superseded. The Game Boy builder
  wrote the owner text into C-012 as directed and rewrote its *Verified*
  note. Added **C-042** keyboard character input (`gb_key_char`, `-1`
  stub on the GBC; ids C-040 and C-041 skipped, see Clauses). C-022c →
  **C-022d**: `gbui_text_type`, Notes reads typed characters first.
- 2026-12-23 (GBC keyboard first, line prompts): Game Boy builder. Owner
  wording unchanged. C-042 → **C-042b**: the keyboard path for line
  prompts (`gbui_prompt`, G-Shell, `gbtop`, recovery) is the console
  readline; typed characters first, on-screen keyboard fallback; apps do
  not wrap the readline in their own key loop; the GBC dock producer goes
  into the kernel translator. Documentation and contract only: no source,
  kernel, ABI, GBX, GBUFS or save change. The `gb_key_char` macro stays
  until the dock exists.
- 2026-12-23 (GBC cat clause renumbered C-039 → C-041): Game Boy builder,
  at the owner's direction (owner session, AJ 2026-12-23), to end the
  duplicate id. Owner wording unchanged; the owner clause C-039 Owner
  decisions keeps its id. The builder clause `G-Shell cat shows the whole
  file` is now **C-041**, text unchanged; live citations (draft status,
  Clauses intro, C-021 note, C-032c, C-038 closed items) cite C-041.
  Older change-log lines and notes that cite C-039 about `cat` mean C-041.
- 2026-12-23 (GBC C-043 palette tokens): Game Boy builder. Owner wording
  unchanged. Added **C-050**: the `GFX_PAL_*` palette tokens in `gfx.h`,
  with `ui.h` roles defined over them. GBUI, Desk, Paint, the Files helpers,
  `guidemo` and `gbtop` now pass tokens and produce byte-identical binaries. No
  kernel, ABI, GBX, GBUFS, save or palette value change. First fix from the
  C-043 audit (item 3).
- 2026-12-23 (GBC C-043 content area): Game Boy builder. Owner wording
  unchanged. Added **C-051**: `gfx_area(what)` in `gfx.h`, the content area
  Desk gives an app (constant 160×144 / 20×18 on the GBC). C-033b →
  **C-033c**: pointer coordinates stay in that area, not in a literal
  160×144. `mouse.h`, `ui_start` and the Desk About/Tasks hit boxes use it.
  8 GUI apps are 1 B smaller. No kernel, ABI, GBX, GBUFS or save change.
  This is the first part of C-043 audit item 4. The C-022d geometry waits for item 1.
- 2026-12-24 (PC palette tokens and shared splash logo): the PC
  renders the C-043 palette tokens from one table,
  `x86/kernel/palette.h`, holding the guide's reference values. The VGA
  text console is ink on cream. Game Boy row palettes 0–7 follow
  `kernel/color.py` (text colour on a row background). The splash
  renders the shared `docs/assets/tanux-logo.png`. Updated C-021 status
  only. No clause rule changed, so no new clause id and no revision
  letter. Owner clause wording unchanged. Revisions to C-022c and
  C-033b for content areas are proposed in `NOTES-X86-TO-GBC.md`, not
  made. Change-log line: `(PC palette tokens and shared splash logo)`.
- 2026-12-24 (PC namespace: /home start and clean root): owner bug
  report on 0.7.4.1 (`cd` looked inert; `ls /` looked like
  `/usr/bin`). The PC kernel now starts G-Shell in `/home` and lists
  packed programs only under `/usr/bin`, matching the Game Boy.
  Amended C-009b to **C-009c** (PC gap closed; kernel sets the start
  CWD; the kernel fallback shell keeps `/`). Updated C-006b status and
  test notes, the C-030d PC `pwd` row, and the C-038x converge and
  record lists (no rule change there, so no letter). The PC pager wrap
  check moved out of the manual into test-only `/usr/bin/pgwrap.txt`.
  No new call, ABI or format. Owner clause wording unchanged.
  Change-log line: `(PC namespace: /home start and clean root)`.
- 2026-12-24 (GBC splash ring token): Game Boy builder. Owner wording and
  `GUI-GUIDE.md` unchanged. Added open question **OQ-12**: should GUI guide
  §3 name `navy` rather than `ink` (forest) for the splash ring, after the
  owner's navy logo change? No clause added or changed.
- 2026-12-24 (owner answer OQ-12): GUI guide splash ring and wordmark use navy.
- 2026-12-24 (GBC G-Shell title follows cd): Game Boy builder, from the owner
  bug report (AJ, 2026-12-24). Added **C-052**: the G-Shell readline title is
  `G-Shell  ` plus the CWD, rebuilt before every read and trimmed from the
  left with `...` to `gb_console_size(GB_CONSOLE_COLS)` cells (capped at
  37). The C-011 *Verified* note is updated to match; the C-011 Owner wording
  is unchanged and still describes a shell whose CWD is `/usr/bin`. Only
  `gsh.c` changed. No kernel, ABI, GBX, GBUFS or save change.
- 2026-12-24 (GBC `ls` columns): Game Boy builder, owner request (AJ,
  2026-12-24). Added **C-053**: shared `ls.c` lists in columns at
  `gb_console_size(GB_CONSOLE_COLS)`, lines shorter than the width (GNU
  rule); `ls -l` and file redirection keep the old one-name-per-line bytes;
  pipes get columns; `(empty)` and `ls failed` as before. G-Shell's `ls`
  built-in is removed, so the name runs `/usr/bin/ls`. Only `ls.c` and
  `gsh.c` changed. No kernel, ABI, GBX, GBUFS or save change.
- 2026-12-24 (owner-session merge of main cd8fd5e into the GBC chain at
  436dd3d): reused the 330b134 resolution and kept both editions' text.
  C-032k → **C-032l**: the shared `pg` (C-054) is the target, the PC's own
  `pg` is recorded as current. C-026c keeps the shared `reboot` and
  `shutdown` (C-055) as the target and records the PC's current behaviour.
  The GBC entry below that says C-032c → C-032d is folded into C-032l.
  Owner clause wording unchanged.
- 2026-12-24 (GBC pager `pg`): Game Boy builder, owner parity plan (AJ,
  2026-12-24: Game Boy and PC at the same level, `pg`, `reboot` and
  `shutdown` first). Added **C-054**: shared `c_sdk/sdcc/pg.c`, full
  screen at `gb_console_size`, `--More--` / `(END)`, the button and
  keyboard keys, `pg FILE` / `open failed` exit 2. C-032c → **C-032d**:
  the pager is the shared `pg`, no longer a PC-only name (OQ-10 note
  updated). `pg` is the 67th factory program, appended after `notesmenu`,
  so earlier factory IDs are unchanged. Its overlay flag uses the reserved
  spill byte BDD9. No kernel, ABI, GBX, GBUFS or save-layout change.
  `reboot` and `shutdown` (C-026b) are not in this step.
- 2026-12-24 (GBC `reboot` and `shutdown`): Game Boy builder, owner parity
  plan, second part. Added **C-055**: shared `c_sdk/sdcc/reboot.c`
  (`reboot yes` → `gb_power(GB_POWER_REBOOT)`, then the supervised
  `gb_init_switch(INIT_RESTART, 0)`; `Type reboot yes` / `Reboot refused`
  exit 2) and `c_sdk/sdcc/shutdown.c` (`gb_power(GB_POWER_OFF)`, then
  `It's now safe to` / `turn off.` full screen and a held terminal), plus
  the header convention `gb_power` in `gbunix.h` (GBC constant 0, no
  system call). C-026b → **C-026c**: the shared programs exist on the GBC,
  and the PC message is the shared two lines. 68th and 69th factory
  programs, after `pg`; overlay flags BDDA and BDDB. No kernel, ABI, GBX,
  GBUFS or save-layout change. Measured: no factory ID is left below the
  VFS root sentinel (`VIEW_TOTAL` 254 < ROOT 255).
- 2026-12-24 (integration merge of the GBC chain at 9111407 with the PC
  chain at dc730db): integration session merged both editions by hand.
  C-012 keeps the PC *Verified* note and the GBC builder note, with the
  owner keyboard-first text once; C-013c and C-032k kept (GBC C-032c
  bullets folded into C-032k); C-021 keeps the PC note plus the GBC
  constant-expression sentence; the PC gap list is the PC chain's.
  Owner clause wording unchanged. The PC note under C-039 saying the PC
  worktree's `gsh.c` still has the 608-byte `cat` is out of date on main:
  main now builds the GBC chain's whole-file `cat` for the PC.
- 2026-12-24 (PC `/NAME` launch alias retired): PC builder. `/echo` no
  longer runs `/usr/bin/echo` on the PC; a path with a slash names
  exactly that file, as on the Game Boy. C-006b status and test notes
  updated; the C-038x converge entry is removed because it converged.
  No rule changed, so no new clause id and no revision letter. No new
  call, ABI number or format. Owner clause wording unchanged.
- 2026-12-24 (GBC `pg`, `reboot` and `shutdown` reconciled with the PC):
  Game Boy builder, after reading `x86/user/pg.c`, `reboot.c` and
  `shutdown.c`. C-054 → **C-054b**: `pg` reads stdin (pipe, `<`, typed),
  takes several FILEs, prints `Unable to open`, shows a tab as a space, and
  a typed Enter moves one line. C-055 → **C-055b**: `Reboot denied` and
  `Shutdown denied`, exit 1; `gb_power` -1 also means "not allowed".
  C-026c → **C-026d**: the PC kernel's own halt sentence is a recorded
  divergence. No kernel, ABI, GBX, GBUFS or save-layout change, and no new
  factory program.
- 2026-12-24 (PC self-test `hwtest`): PC builder, owner request (AJ,
  2026-12-23). Added **C-100**: the PC packs its own `hwtest`, writes
  `/home/hwtest.log`, and every later PC step adds its check. C-038x
  records the same-name exception to C-007b. The motd has a fourth line,
  `hwtest tests this PC.` No new call, ABI number or format. Owner clause
  wording unchanged.
- 2026-12-24 (PC whole-file `cat` closed, `gbui_text_type`): PC builder.
  The PC follows the Game Boy answers: `gb_console_size` gives the kept
  lines for an unknown field, and the PC `gbui.h` shim has
  `gbui_text_type` (C-022d). C-021, C-038x and C-041 status text and the
  PC note under C-039 updated. No rule changed, so no new clause id and
  no revision letter. No new kernel call or format. Owner clause wording
  unchanged.
- 2026-12-24 (GBC `N started` in one write): Game Boy builder, at the PC
  builder's C-002 request. C-017e → **C-017f**: G-Shell prints `N started`
  and its line feed in one `gb_puts` call. Printed text is unchanged. Live
  citations now say C-017f; older lines keep their letters. Only `gsh.c`
  changed. No kernel, ABI, GBX, GBUFS or save-layout change.
- 2026-12-24 (release 0.7.4.2): release reviewer. C-027f text brought in
  line with the owner's OQ-6 decision of 2026-12-22 (draft status, "rules
  in force", OQ-6 marked RESOLVED). GBC `/boot/version` has its second
  line (`Game Boy Color alpha`, P4) and the About Desk card reads `TanuX`
  without a number, so it cannot go stale; `ver` names the release. No
  rule changed, so no new clause id and no revision letter.
