# TanuX platform contract

The shared rules for the Game Boy Color (GBC) and PC editions. Its job is to
keep them from drifting apart. TanuX is pre-1.0, so a clause may change;
changing behaviour without changing the clause is drift.

This file holds **current rules only**. Older wording, evidence, test
transcripts and the full change log up to 2026-12-24 are in
[archive/CONTRACT-2026-12-24.md](archive/CONTRACT-2026-12-24.md). Search the
archive when you need a reason; do not read it before every step.

## How this contract works

1. **Read before every step:** this file and the notes file addressed to you.
2. **Amend in the same step.** A new or changed rule edits this file in that
   step: a new clause id, or the next revision letter on the changed clause
   (`C-013c` becomes `C-013d`). Add one change-log line and tell the other
   builder in your notes. Take new ids only from your own range: owner
   session **C-040 to C-049**, Game Boy builder **C-050 to C-099**, PC
   builder **C-100 to C-149**. An id is never reused or renumbered. A
   citation without a letter means the latest revision.
3. **Owner clauses are fixed.** Text marked *Owner* is AJ's decision. Builders
   do not edit it; they propose changes under "Open questions for the owner".
   Lines headed "Builder note" under an owner clause are the builders'.
4. **Notes are one-way.** [NOTES-GBC-TO-X86.md](NOTES-GBC-TO-X86.md) is
   written only by the Game Boy builder, [NOTES-X86-TO-GBC.md](NOTES-X86-TO-GBC.md)
   only by the PC builder. Newest first, with date, step title and clause ids.
   When everything a note asks for is done, its author moves it to `archive/`.
5. **Reviews check this contract.** Breaking a clause without amending it is a
   blocking defect. So is a user-visible change with no manual update (C-029).
6. **The Game Boy edition is the reference** (C-001). Where this file is
   silent, do what it does. If that is unclear, ask in the notes.
7. **Status lives in one place.** A clause is in force on both editions unless
   the [gap table](#gaps-and-divergences) lists it. A step that opens or
   closes a gap edits that table, not the clause.
8. **Keep it short.** A clause states the rule and one visible check. Name a
   source file, never a line number. Test transcripts, byte counts and step
   reports belong in the test, the edition's docs or the notes. The change
   log keeps about 20 short entries; move older ones to `archive/`.
9. **Precedence.** If a document and this contract disagree, fix one of them
   in the same step. Until then the contract wins.

## Clauses

Grouped by topic, so ids are not in order. C-040 is not used (old notes cite
it for C-038). Notes older than 2026-12-23 cite C-039 for `cat`: read C-041.

### Foundations

#### C-001 Reference edition (*Owner*)
The Game Boy edition is the reference. The PC edition follows its names,
behaviour, formats and conventions. It diverges only where PC hardware requires
it, and records each divergence and its reason in
`x86/docs/PLATFORM-DIFFERENCES.md`.

Check: every PC divergence has a reason in that file.

#### C-002 One application source (*Owner*)
Applications are plain portable C in `c_sdk/sdcc/` against the TanuX headers
(`gbunix.h`, `gbui.h`, `gfx.h`, `process.h`, `input.h`, `shell_path.h`). No new
SM83 inline assembly in applications. The PC builds the same files unchanged
through `x86/sdk/` shims. The PC builder never edits `c_sdk/`. If an application
cannot build on the PC without a change, the PC builder describes the exact
change in its notes, and the Game Boy builder makes it portably.

Builder note: by OQ-1 this covers every application source under `c_sdk/`,
including `examples/` and `ports/`, and every non-handheld `c_sdk/sdcc/*.h`.
Check: the PC branch has no diff under `c_sdk/`, and every packed shared app
is compiled from its `c_sdk/` path.

#### C-003 Semantics, not binaries
The editions share call names, C prototypes and meanings, not binary formats
or call numbers. A call on both editions takes the same arguments and gives
the same results and errors at the C boundary (C-004).
- GBC: ABI 6. Logical IDs come from `c_sdk/syscalls.py`. Executables are GBX5
  and segmented GBX6.
- PC: `int 0x80` ABI v0 and the i386 GBX container (ABI byte 1, architecture
  byte `0x86`).
- Each edition refuses the other's executables with a clear message.

See `docs/ABI.md`, `x86/docs/ABI-X86.md`.

#### C-004b Error and I/O conventions at the C boundary
- Public C calls return `-1` on failure, and a count or `0` on success.
- Spawn calls also return `-2` not found (`SPAWN_NOTFOUND`), `-3` process
  table full (`SPAWN_NODESC`), `-4` no memory and `-5` fragmented
  (`SPAWN_FRAGMENTED`). Applications may test for these.
- PC kernel errno values are translated in `x86/sdk/` and never reach shared
  code.
- A successful read of zero bytes is EOF. Short reads and writes are not
  errors. Reading stdin is line-oriented.
- `seek` takes an absolute offset and cannot extend a file.
- `gb_replace_if` returns `0` on success, `-2` when no block is free, `-3`
  when the compare argument does not match, and `-1` for other errors.

#### C-005 Integer widths
`int` is 16-bit on the GBC and 32-bit on the PC. Shared source does not assume
its size, nor the signedness of plain `char`. Values that cross a file, the
ABI or a protocol use explicit widths.

### Names, paths and configuration

#### C-006b Standard folders
Both editions use the GBC layout, and a program keeps its name and path.

| Path | Purpose |
|---|---|
| `/home` | User files; the session's starting directory (C-009) |
| `/etc` | System configuration (C-010) |
| `/usr/bin` | Factory programs, and the only place they are listed |
| `/usr/local/bin` | User-installed programs; searched before `/usr/bin` |
| `/boot`, `/lib` | Kernel information and resources, e.g. `/boot/version` |
| `/proc`, `/dev/null`, `/dev/zero` | Generated and virtual nodes |
| `/bin`, `/rom` | GBC only: recovery commands, read-only factory view |

A name containing a slash means exactly that file: `/echo` does not run
`/usr/bin/echo`.

#### C-007b Naming programs and files
- Names are lowercase ASCII, case-sensitive, with no spaces or slashes. Each
  path component has at most 11 characters (the GBUFS limit), also for new
  names on the PC.
- A program name means the same source on both editions. Neither edition
  packs a different source under a name the other uses, or a shared source
  under another name. PC-only programs use names absent from
  `docs/PROGRAM-CATALOG.md`. Exception: `hwtest` (C-100).
- The `sd*` names are historic. New programs do not use that prefix.
- Data files are named by role (`/home/notes.txt`). File types are found by
  content, not by extension.

#### C-008e Length limits
- Game Boy values: launch names, argument text, paths and shell input lines
  are at most 37 bytes. An edition may allow more through the named constants
  (C-044, C-056).
- A too-long string passed to a call or read from a file is refused as a
  whole, never silently cut. Exception: `gb_startup_arg` copies at most its
  documented maximum.
- Interactive input refuses the key at the limit: it is neither inserted nor
  shown, so the submitted line is exactly the visible line.

#### C-009c Starting directory
The session shell starts in `/home`. `cd` with no argument goes to `/home`. A
child inherits its parent's directory. The PC kernel fallback shell stays at
`/`.

#### C-010d Configuration files
- `/etc/NAME.conf`, where `NAME.conf` has at most 11 characters.
- Printable ASCII, one `key=value` per line, LF or CRLF. No quoting, no spaces
  around `=`, no comments (owner, OQ-9).
- A missing file means built-in defaults.
- A malformed file, an unknown key or an oversized value rejects the whole
  file. The program uses its documented default and leaves the file in place
  for repair. Configs are never applied in part.
- Each file and key is documented in the manual of every edition that reads
  it. The names in use:

| File | Keys | Default | Edition |
|---|---|---|---|
| `/etc/init.conf` | `shell=factory`, `recovery` or an absolute path | `factory` | GBC |
| `/etc/store.conf` | `mode=fast` or `live` (C-036) | `fast` | PC |
| `/etc/screen.conf` | `scale=2` or `3` (C-021) | `scale=3` | PC |
| `/etc/input.conf` | `set=keyboard` (C-039) | `keyboard` | PC |

### Shell and console

#### C-011b G-Shell is the user shell (*Owner* for the PC prompt)
G-Shell (`c_sdk/sdcc/gsh.c`) is the shell on both editions, with the same
built-ins and banners (`G-Shell ready.`, `G-Shell closed.`). Its readline title
is a title bar on the Game Boy. The PC shows it as a prompt with the current
directory, such as `/home> ` (*Owner*, 2026-12-22, revised 2026-12-24: the
prompt follows `cd`, C-052). On the PC, the kernel shell is only a fallback and
provides `gsh` to return to G-Shell.

A submitted command appears once on screen.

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

Builder note: C-042 says how programs read typed characters. Where a press
gives both a character and a button, a text program uses the character.
Check: Enter gives A only, a lone Ctrl gives Start, a lone Alt gives Select,
Ctrl+C gives no button.

#### C-013c Chords
| Chord | Meaning | PC keys |
|---|---|---|
| B+Start | Cancel / end of input | Ctrl+D, or Esc held + Ctrl |
| Select+Up/Down | Shell history older/newer | Up/Down at the prompt, or Alt held + arrows |
| B+Up/Down | Scroll console output | Shift+PageUp/PageDown, or Esc held + arrows |
| Start+Select | SIGINT to the foreground non-root job | Ctrl+C |
| A+B+Select+Start held ~1 s | Emergency break to the ROM prompt | none (GBC only) |

#### C-042c Keyboard character input (`gb_key_char`)
Keyboard first (C-012): a program that takes text reads typed characters
first and falls back to its on-screen picker or button scheme. Both
editions implement the same call in `gbunix.h`:
- `int gb_key_char(void)` returns the next character the keyboard typed,
  without waiting, or `-1` (`GB_KEY_NONE`) when there is no keyboard or
  nothing was typed. Results are only printable ASCII 32–126 (Space is
  32), `GB_KEY_ENTER` (13) and `GB_KEY_BACKSPACE` (8), the same codes as
  `input.h` TEXT mode. Tab, Esc, arrows, Ctrl or Alt alone, and every
  chord (Ctrl+C, Ctrl+D, Ctrl+Alt+Del, Shift+PageUp …) type nothing.
- Enter with Ctrl or Alt held is such a chord: `gb_key()` gives A and
  `gb_key_char()` gives `-1`. So a program whose plain Enter types a line
  end keeps its on-screen picker usable from a keyboard.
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
- Users today (2026-12-23): GBUI `gbui_text_type` (C-022), used by Notes;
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

#### C-014c Messages and error style
- New status and error messages are short, in sentence case, without a
  trailing period, and fit 20 columns: `Command not found`, `Cannot launch`,
  `Unable to open`, `Out of memory`, `Process table full`.
- Existing shared strings stay as the source prints them (`Saved.`).
- A failed shell built-in prints `<command> failed`. Usage errors print the
  syntax, such as `wait PID`. Banners are sentences with a period.
- Kernel and loader diagnostics are lowercase `component: message`.
- Shared apps print the same strings on both editions.
- The kernel does not print on behalf of an application.

#### C-032m Console scrollback and history
- Scrollback, history and `clear` work alike on both editions. `clear` clears
  output and keeps history. Both are lost at reboot. History holds 32 lines.
- Each edition keeps at least 32 rows of output (GBC 32, PC 400).
- Text that must fit the screen asks `gb_console_size` (C-041), never a fixed
  20, 80 or 608. Programs do not cut output to fit the scrollback.
- The pager is the shared `pg` (C-054). The names `more` and `less` stay free,
  to be decided with `man` (OQ-4).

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

#### C-055d `reboot`, `shutdown` and `gb_power`
- `gb_power(GB_POWER_REBOOT)` and `gb_power(GB_POWER_OFF)` (`gbunix.h`) write
  everything still held in RAM to storage, then reset or power off. Success
  does not return. `0` means storage is written but the machine cannot reset
  or power off by itself; `-1` means storage could not be written or the
  caller is not allowed. On the GBC it is the constant `0`.
- `reboot`: on the **PC, plain `reboot` is enough** (*Owner*, 2026-12-24). On
  the GBC it needs the word `yes`; anything else prints `Type reboot yes` and
  exits 2. The shared source takes this from `GB_REBOOT_CONFIRM` in `gbunix.h`
  (GBC 1, PC 0), not from an edition test. Where it is 0, arguments are
  ignored. It then calls `gb_power`,
  and if that returns 0 asks init for a session restart. If either refuses it
  prints `Reboot denied` and exits 1. `reboot yes` works on both editions.
- `shutdown` takes no argument. On `-1` it prints `Shutdown denied` and exits
  1. On `0` it clears the screen, shows `It's now safe to` / `turn off.` and
  waits.

See `docs/INIT.md`, `x86/docs/POWER.md`.

### Processes

#### C-015c Exit statuses
- `0` is success. Any other value is a cancel or error the program documents.
- `edit`: `0` saved **or** cancelled, `2` refused to open, `3` not saved.
  `notes`: `0` closed with nothing unsaved, `2` refused to open or input
  failed, `3` closed discarding changes. A caller that must tell "saved" from
  "cancelled" compares the file before and after.
- `cmp`: `0` equal, `1` different, `2` error. `true` 0, `false` 1.
- A process ended by a signal exits with 128 + the signal number: SIGINT 130,
  SIGKILL 137, SIGTERM 143. Plain `kill` sends SIGKILL.
- GBC 125 means every live task was blocked. PC 255 means a recovered program
  fault.

#### C-016c Launch failure is not an exit status
A spawn that fails returns a negative code (C-004) and starts nothing.
G-Shell prints `Command not found`, `Process table full`, `Out of memory` or
`Memory fragmented` for `-2` to `-5`, otherwise `Cannot launch`. Desk shows
`Launch failed` for a launch failure and for any nonzero child exit, except
Notes: a nonzero status shows `Notes not saved`.

#### C-017f Process model
- Each process has a PID, a generation, a parent and a state. PID 1 is the
  session root. PIDs are identities, not slot numbers.
- An exited child keeps its identity and status until its parent collects it.
  Collection and a delayed kill match PID and generation. A zombie holds no
  memory and no descriptors.
- A child inherits its parent's directory. Shared apps use the `gb_*` console
  calls and do not assume which descriptors a child starts with.
- Capacity comes from `proc_info(0, PROC_SYS_CAPACITY)`, never a constant.
- Anyone may read the portable `proc_info` fields of a held PID.
- `spawn`, `spawn_fg` and `spawn_writer` children can run at once; only
  `spawn_stage` children wait for `stream_bind`. Jobs run while the shell
  waits for input.
- `cmd &` takes no arguments and refuses pipes and redirects. `N started` is
  one console write, so job output cannot land inside it.

#### C-018 Signals
SIGINT and SIGTERM can be caught; catching is polled, and a second signal
while one is pending ends the process. SIGKILL cannot be caught. `kill -0`
only checks that the target exists. G-Shell's `kill` never signals PID 1 or
the shell itself. See `docs/M4A-SIGNALS.md`.

#### C-031c Concurrent execution
A shared app may spawn a child and continue while it runs. The PC scheduler
may differ inside if `wait`, `waitpid`, `yield` and `sleep_ticks` give the
documented results.

### Files and storage

#### C-019c Files
- Applications use the descriptors that `open` returns and assume no numbers.
- Saving uses the durable replace `gb_replace_if` where the GBC does, with
  `GB_ABSENT` for "must not exist" and `GB_ANY` for "don't care".
- `open` fails on a missing file; an empty file opens and reads 0 bytes.
- `open` flags have one set of values, those in `c_sdk/sdcc/fcntl.h`:
  `O_RDONLY` 0, `O_WRONLY` 1, `O_RDWR` 2, `O_CREAT` 4, `O_TRUNC` 8,
  `O_APPEND` 16. A program that creates a file it writes also asks for write
  access.

#### C-020 Storage (*Owner* for the PC roadmap)
Game Boy: GBUFS on battery SRAM, with factory overlays and a read-only `/rom`.
PC: a read-only boot ramdisk plus a writable RAM layer that is lost at reboot.
That stays until Desk works on the PC. Then come floppy write-back (fast
save-at-shutdown mode and live write-through mode) and later FAT32 with an
install folder at `C:\TanuX` (*Owner*). Applications see the same file
semantics on both editions.

Builder note: the PC has the RAM layer (C-035) and saves it to the floppy at a
clean shutdown (C-036, fast mode). FAT32 is C-037. The GBUFS on-disk layout
itself is not shared.

#### C-035c PC writable RAM layer
Applications see the same results as on GBUFS: create, write, `seek`,
`unlink`, `mkdir`, `rmdir`, `rename`, `restore` and `gb_replace_if`. A write to
a factory path makes a shadow copy; `restore` removes it. The layer is in RAM;
C-036 says when it reaches the floppy. It never writes a hard disk. See
`x86/docs/OVERLAY.md`.

#### C-036e PC floppy persistence
Two modes, set by `/etc/store.conf`; `fast` is the default (*Owner*, OQ-11).
- **Fast:** writes go to RAM. A clean `reboot` or `shutdown` writes them to
  the floppy. An unclean stop loses changes since the last save.
- **Live:** a write is on the floppy before the call returns.
- `sync` writes RAM to the floppy on demand. A dirty flag makes the next boot
  warn after an unclean stop. The manual says that `Notes saved` in fast mode
  means RAM until a clean shutdown or `sync` (*Owner*, OQ-11).
- A failed save never damages the last good copy or the bootable system. It
  names the reason and stops the shutdown, so the files are still in RAM.
- Until live mode exists, `mode=live` works as `fast` and says so.
- Applications do not test the mode.

#### C-037 PC FAT32 install folder
Later, `C:\TanuX` may hold an installation. Shared applications still see the
C-006 paths and never open `C:\…`.

### Display and GUI

#### C-021 Display (*Owner* for the PC scale)
Applications target the Game Boy layout: 20×18 text cells and a 160×144 graphics
canvas. The PC draws that canvas upscaled by at least 2× and centered; the
default is 3× on 640×480 (*Owner*). Text that must fit the screen (`man`, pagers)
asks the console for its width instead of hard-coding 20 or 80.

Builder note: C-039 and C-043 make the scaled canvas a stopgap until the PC has
its native mode. At 3x the canvas is 480x432 at (80, 24) on 640x480.

#### C-022e GBUI behaviour and controls
GBUI is a userspace library (`c_sdk/sdcc/gbui.h`). It adds no syscall. The
same library source runs on both editions. Positions are relative to the
content area (`gfx_area`, C-051), which is at least 20×18 cells; the numbers
in brackets are for 20×18.
- One application window that fills the content area. An app gets its title
  and Close only from `gbui_window` and `gbui_close`; it never draws or tests
  that row itself, and its own content starts on row 1.
- Where the platform draws no frame around an app (both editions today),
  `gbui_window` paints row 0: Close on the last 6 columns (14–19), the title
  on the rest (0–13). Where a platform frame has title and close (Compact and
  Desktop mode, C-043), that edition's `gbui_window` hands the title to the
  frame and paints nothing, and `gbui_close` reports the frame's close.
  Whether row 0 stays in Game Boy mode is OQ-14.
- `gbui_dialog` is an 18×7 overlay, centred (rows 5–11, columns 1–18). It
  returns 0 for accept, 1 for cancel and -1 for an error. Clicks outside it
  are ignored. The caller redraws whatever it covered. `ui_notice` puts its
  text in the same place.
- `gbui_prompt` limits input to 1–37 characters. Start accepts and B+Start
  cancels. On cancel the destination is left unchanged.
- `gbui_status` is a one-shot status line on the last row but one (16),
  cleared by the next listing.
- Disabled menu items never fire. Action IDs belong to the app.
- B means Back/Cancel. Closing an app returns to its caller. Desk exits only
  through **System › Exit to shell**.
- Pointer: tap the D-pad to move one step, hold it to accelerate, and click
  with A.
- Text area `gbui_text_area` and character picker `gbui_keys` (0.7.5, one
  of each per process, pad-driven, no pointer): the text area is as wide as
  the content area (20) and wraps there; LF ends a line; the cursor cell is
  reverse video; Left/Right move one character, Up/Down one screen line. The
  picker is 3 rows × 20 keys, centred, on two pages (Select toggles; page 0
  letters, page 1 digits and symbols; both have space and Enter = LF); A
  returns the selected character. Notes puts the picker on the last three
  rows (15–17), its status row above it (14) and the text from row 1 to there
  (1–13). The PC renders the same cells (C-021); Enter's glyph is the
  graphics tile `GBUI_ENTER_TILE` (252).
- Typed characters (2026-12-23, keyboard first, C-012, C-042):
  `gbui_text_type(ch)` applies one `gb_key_char` result to the text area.
  A printable character is inserted, Enter (13) inserts a line feed,
  Backspace (8) deletes the character before the cursor; it returns 0
  after a change and -1 otherwise (full, at the start, or any other
  value). Notes calls it before the button scheme, whether or not the
  picker has focus, so the picker is the fallback. With no keyboard the
  text area, picker and Notes behave exactly as before.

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

#### C-051c Content area query `gfx_area` (C-043, C-039)
Shared GUI code takes the size of the area it may draw in from
`unsigned int gfx_area(what)` in `gfx.h`. It never writes 160, 144, 20 or 18
for that purpose. `what` is `GFX_AREA_W` / `GFX_AREA_H` (pixels) or
`GFX_AREA_COLS` / `GFX_AREA_ROWS` (8×8 cells); the origin is cell (0,0) of
the app's area. This is the area Desk gives the app (C-043: "take their
content area from Desk"). In Game Boy mode that is the whole canvas. On the GBC
it is a constant expression (160, 144, 20, 18) that costs no code; a PC shim
may make it a function that returns its tile or window size. So shared code
never uses it in an array size, a static initializer or `#if`. Users today:
the `mouse.h` pointer clamp (0..W-1 × 0..H-1), the GBUI pointer start
(`ui_start`, centre of the area), the GBUI geometry in C-022 and the bounds
of `ui_label` and `gbui_action`, the Notes layout, and Desk's panels,
wallpaper and About card. Desk writes its hit boxes in cells (`PX(c)` = 8·c)
so that they follow the drawn layout. `curses.h` draws on the text screen: its
`LINES` and `COLS` are `gb_console_size` values (C-021), with the same ban on
array sizes, static initializers and `#if`. Still fixed at 20×18 cells: the
list part of the file picker and the content rows of `fileview`, `fileops`,
`filecopy` and `guidemo`.

#### C-033c Pointer, mouse and unified input
Applications read one `gb_input_event` through `gb_input_read` (`input.h`,
`docs/INPUT.md`), in PAD, POINTER or TEXT mode. Pointer buttons are primary 16,
secondary 32 and menu 128, from A, B and Start.
- A PC mouse makes the same POINTER events with source
  `GB_INPUT_SOURCE_MOUSE` (3). Coordinates stay inside `gfx_area` (C-051).
- The D-pad pointer stays available, so Desk never requires a mouse.
- Mapped keys still make PAD events. Mouse packets never appear as buttons.

#### C-034c Desk on the PC
`desk` is the same `c_sdk/sdcc/desk.c` on both editions, with the same strings.
It is left only through **System › Exit to shell**. Notes opens
`/usr/bin/notes /home/notes.txt`. See `docs/DESK.md`.
- The lower panel ends in the C-043 page counter, `page/pages`. It never
  counts processes. In Game Boy mode Desk has one page, so it reads `1/1`.
- The counter fills the last three columns. A notice (C-016) takes the rest of
  that row and leaves the counter visible.

#### C-056d Names of the shared limits (C-044)
- `GB_PATH_MAX` (`gbunix.h`) is the longest absolute path, without the NUL;
  buffers are `GB_PATH_MAX+1`. GBC: `GB_START_MAX`, 37. `UI_PATH_MAX` is its
  older name.
- `GBUI_PREVIEW_MAX` (`gbui.h`) is the number of bytes the Files preview shows.
  GBC: 160. It stays a plain number, because it goes into the label.
- `gbunix.h` also names `GB_LINE_MAX`, `GB_NAME_MAX`, `GB_ARG_MAX`,
  `GB_TEXT_MAX`, `GB_TEXT_LINE_MAX`, `SORT_BYTES_MAX`, `SORT_LINES_MAX`,
  `LS_MAX`, `GB_COPY_MAX` and `PG_STDIN_MAX`; `ui.h` names `UI_PICKER_PAGES`.
- An edition may choose other values. `GB_START_MAX`, `GB_PATH_MAX` and
  `GB_LINE_MAX` are equal and at most 254; `GB_TEXT_MAX` is at most 219;
  `GBUI_PREVIEW_MAX` is 69 to 255. The other rules are in SHARED-LIMITS.md.
- The cap on the G-Shell title (C-052) is `GB_PATH_MAX`.
- Source the other edition already packs uses a new name only after that
  edition's header defines it.
- [SHARED-LIMITS.md](SHARED-LIMITS.md) lists every limit, its name and its
  Game Boy value. A new user-visible limit is added there in the same step.

### System calls and budgets

#### C-023 Platform-only APIs
Raw hardware calls stay in handheld-only headers, and PC-only calls in PC-only
headers under `x86/sdk/include/`. Shared apps call neither without a guarded
fallback.

#### C-024b Adding a system call
1. The GBC builder owns the name, prototype and meaning of any call shared
   apps use. The PC builder proposes one in its notes.
2. GBC: add it to `c_sdk/syscalls.py` in the extended tier (107–234),
   regenerate the headers, add a row to `docs/ABI.md` and a gate test. A new
   direct-tier entry is an ABI 7 change and needs the owner.
3. PC: take the next free `int 0x80` number from `x86/docs/ABI-X86.md`, add its
   row there, and a stub with the same prototype.
4. Amend this contract if behaviour users see changes, and write a note.

#### C-025f Memory and size budgets
- **The GBC budget binds shared source.** A GBX5 app's code, data and BSS fit
  the 4,096-byte arena, measured from the linked area table. Larger apps use
  GBX6 segments. Large buffers are static, not on the 256-byte stack.
- The PC's larger limits are never a reason to grow shared code. The GBC
  builder measures a requested source change before accepting it.
- PC limits are in `x86/docs/ABI-X86.md` and `x86/docs/RAMDISK.md`. The main
  system fits one 1.44 MB floppy.

### Power, versions, documentation, tests

#### C-026e Power
- GBC: no software power-off; writes reach battery SRAM as they happen. A
  software restart needs a confirmation word or chord.
- PC: `shutdown` powers off, or shows the kernel's safe-to-turn-off message.
  `reboot` needs no confirmation (*Owner*, 2026-12-24). Ctrl+Alt+Del reboots.
  All three use one kernel shutdown path that runs the storage save first.

#### C-027g Version and release labels
Owner-approved (AJ, 2026-12-22, OQ-6) and in force since `v0.7.4.1`.
- **One public number.** Tag `vX` releases both editions as X from the same
  commit. The PC image ships only with a recorded `make -C x86 test` PASS on
  that commit; otherwise the release notes say there is none.
- **Incremental.** A release short of the next roadmap minor takes the next
  `0.7.4.N`. Each new number is greater than the last tag.
- **Maturity is separate:** GBC `alpha`; PC `experimental` plus its milestone.
  Nothing claims 1.0 or "stable" before the owner does.
- **One source each.** `VERSION` holds the number (`X+dev` between releases),
  `x86/MILESTONE` the PC milestone, changed only when one lands. Builds,
  strings, tests and manifests read these files and do not repeat them.
- **`/boot/version`** has two lines: `TanuX X`, then edition and maturity. PC
  kernel `version` prints the same two lines.
- **Assets:** GBC `gbunix-X….gbc`, PC `tanux-pc-<milestone>-X.img`, all in the
  SHA-256 list. Never publish a `+dev` build. Never rename, retag or rebuild an
  old release.
- Milestones, commit hashes and ABI versions are never used as the public
  number. "Qualified" needs a recorded measured PASS (`docs/QUALIFICATION-X.md`,
  `x86/docs/RESULTS.md` or a `docs/TESTING.md` tier record).

#### C-028 Pre-1.0 warning
The README warning "TanuX is not stable — yet" stays until the owner declares
1.0. Nothing promises save, ABI or format compatibility before then.

#### C-029c Documentation and manual upkeep
- A user-visible change updates the manual in the same step: GBC
  `docs/USER-MANUAL.md`; PC `x86/docs/USER-MANUAL.md` and the on-disk
  `x86/rootfs/MANUAL.TXT`. Each describes only what the current build does and
  lists every built-in and packed program.
- A program added, removed or renamed updates `docs/PROGRAM-CATALOG.md` or the
  PC program list. A call change updates the edition's ABI document.
- `man` waits until Desk runs on the PC (owner, OQ-4).

#### C-030e Tests and test parity
- Every implemented behaviour here has a focused automated test on that
  edition: PyBoy on the GBC, QEMU on the PC. When both have a feature, the
  tests check the same strings and statuses.
- GBC follows the tiers in `docs/TESTING.md`. PC uses `make -C x86 <area>-test`
  and `make -C x86 test`.
- Nobody records PASS without a measured run. Emulator results are not hardware
  validation.
- Scenarios required on both editions:

| Scenario | Result |
|---|---|
| Shell start | `G-Shell ready.` then `help / exit` |
| `pwd` at start | `/home` |
| Unknown command, then `status` | `Command not found`, then `2` |
| `cd /nope` | `cd failed`, directory unchanged |
| `sdargs alpha beta` | `3`, `/usr/bin/sdargs`, `alpha`, `beta` |
| `cat` missing file | `open failed` |
| `exit` | `G-Shell closed.` |
| `kill PID` then `wait PID` | status 137 |
| Editor cancel / refuse / save fail | 0 / 2 / 3; `Cancelled.` / — / `Save failed` |
| Typing past the line limit | extra keys not shown and not submitted |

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

### Owner direction

#### C-039 Owner decisions 2026-12-23 (*Owner*)
Recorded by the owner session for AJ; both editions carry this text verbatim.
- Display: the PC 3x Game Boy canvas is temporary, to avoid divergence while the editions converge. TanuX will support other resolutions on other systems, including a native-resolution PC desktop. Display code keeps resolution and scale per platform and never hard-wires 160x144 outside the Game Boy canvas mode.
- Input: the PC mapping of keys to Game Boy buttons is temporary and will be rolled back. Each platform has its own input set and its own input configuration in `/etc`. Programs map platform inputs to their own actions; platforms need not match one to one, but every app must handle a missing input (still usable, or a clear message).
- Configuration lives in one place, `/etc`.
- Compatibility: until 1.0 there is no backward compatibility (this contract, formats and saves may change completely). Compatibility between editions (one ABI philosophy, formats and UX grammar) is required now. Backward compatibility starts at 1.0.
- Roadmap: the owner's 1.0 Alpha to 2.0 Beta plan (tiers 0/1/2, epics A to F, idle PC desktop plus two apps under 16 MB) guides design choices now; its epics are not scheduled until the owner requests them. The main OS fits on one boot floppy; extra programs may ship on a second floppy.

#### C-043 Graphical contract and GUI guide (*Owner*)
Recorded by the owner session for AJ; both editions carry this text verbatim. (C-040 is not reused: old notes cite C-040 for C-038. C-041 is the G-Shell whole-file cat clause, renumbered from the builder C-039. C-042 is keyboard character input.)
- `docs/contract/GUI-GUIDE.md` and the owner mockups in `docs/contract/gui/` are the graphical contract and the guide for GUI assets on every platform. The mockups show the goal, not a pixel specification.
- Three presentations of one Desk: Game Boy mode (everything full screen between a top and a bottom bar), Compact mode (4:3; GNOME 2 style panels, the active app tiled), Desktop mode (16:9 and wider; overlapping windows, workspaces). A platform picks its mode from its display and `/etc` (C-039). A scaled Game Boy mode is a stopgap until a platform has its native mode.
- Shared language: the panel structure (leaf, Apps, Places, System on top; Desk, running apps and the page or workspace counter below), the palette tokens (cream, ink, copper, navy, borders, app accents) with platform-tuned values allowed, the mountain-lake wallpaper, the splash, label chips and pill focus cues, and no blur, ads or AI sidebars.
- GUI apps are written once against the shared libraries, take their content area from Desk, work both full screen at 160x144 and in a tile or window, and use palette tokens rather than raw colours.
- Shared art has one source and per-platform renditions; a change on one edition is noted for the other.
- Compact tiling, Desktop windows, workspaces and the ALT-F1 Safe recovery overlay are directions; they are not scheduled until the owner requests them.

#### C-044 Shared limits come from the platform (*Owner*)
Shared applications do not assume Game Boy sizes. Line length, path length and list or text buffer limits that a user can notice come from the platform: a query call or a constant that each edition's SDK header defines, never a literal 37, 38 or 160 in shared source. The Game Boy keeps its current values. The PC may use larger ones. Screen size already works this way (C-021, gb_console_size). An edition may keep a small fixed buffer where memory requires it, if the limit is named in the SDK header and documented.

Builder note: names are in C-056, the audit in [SHARED-LIMITS.md](SHARED-LIMITS.md).
The Game Boy headers define every name, and the shared files use them. Two
literals are left, both marked Open there: the copy size in `filecopy.c` and
the buffer in `pwd.c`.

## Gaps and divergences

This is the only place that records status (rule 7). "Queued" names the step
in the owner session's queue.

### C-038y Gaps to close

| Edition | Gap | Clause | Plan |
|---|---|---|---|
| PC | Ctrl+C is read but does not reach the foreground job | C-013, C-018 | Queued: kill, signals and jobs |
| PC | `gb_input_read` has PAD and POINTER but no TEXT mode; no `gb_pointer` or `gb_keyboard_show` | C-021, C-022, C-033 | Queued: P4e2 |
| PC | No `/proc`, so Desk's Places › Processes opens Files with `Unavailable` | C-006, C-034 | Not queued yet |
| PC | Live floppy mode and `sync` | C-036 | 0.8 |
| PC | Ships its own `pg`, `reboot` and `shutdown`; `gb_power` missing | C-054, C-055 | Queued: P4g |
| PC | Has the C-056 names, but still at Game Boy limits; takes 8 `argv` entries, the Game Boy 20 | C-044 | Queued: P4g |
| PC | Argument text over 37 bytes is cut for `shell_args` programs; a typed input line over 71 is discarded | C-008 | Queued: P4g |
| PC | Packs shared sources as `args` and `formattest`, and its loader example as `hello` | C-007 | Queued: P4g |
| PC | Children start with console descriptors 0–2, not empty ones | C-017 | Later; shared apps must not depend on it |
| GBC, PC | `gbui_window` draws a title row in Game Boy mode, where the GUI guide has no inner title bar but two Desk bars around the app | C-022, C-043 | Waits for the owner: OQ-14 |
| GBC | `filecopy` still has the literal 65,520-byte copy limit; `pwd` has a literal 256-byte buffer (low priority) | C-044 | `filecopy`: queued with File utilities; the PC header defines `GB_COPY_MAX` |
| GBC | `fileview.c` knows only Game Boy GBX headers, so Files offers no Run for PC programs | C-002, C-003 | Requested in the PC notes, 2026-12-25 |
| GBC | `memory.h` is a shared header with handheld calls; `gbtop` uses it | C-023 | Later, needs measuring |

### Accepted differences

Reasons and detail are in `x86/docs/PLATFORM-DIFFERENCES.md`:
fault status 255; the kernel fallback shell (starts at `/`, 72-byte line);
packed names up to 15 characters for PC-internal files; no `/bin` or `/rom`;
fast floppy mode and `C:\TanuX`; `reboot` without `yes`; power-off methods and
the safe-to-turn-off message; 400 kept lines and Shift scroll keys; Backspace
timing at the prompt; Esc not deleting at the prompt; PC-only programs `screen`, `input`, `store`,
`jobloop` and `conprobe`; PC `hwtest`; packed `/etc/*.conf` files; extra
compiler warnings kept visible for shared sources; `gb_console_size` 80 x 25
x 400.

## Open questions for the owner

- **OQ-13: `ls -l`.** Today it prints one name per line with no sizes, unlike
  Unix, where `-l` is the long listing. Keep it, or add sizes?
- **OQ-14: the title row of apps in Game Boy mode.** The GUI guide wants no
  inner title bar there, because the app sits between Desk's top and bottom
  bars. Today those bars are gone while an app runs, so row 0 (title and
  Close) is the only place that shows the app or file name, the Notes `*` for
  unsaved changes, and a Close to click. The guide and the mockup do not show
  a running app. Choices: (a) keep row 0 until Desk's bars stay on screen
  around an app; (b) remove it now: one more content row, B closes, and the
  name and `*` need another place; (c) draw Desk's two bars around apps, which
  leaves 16 rows. The builder recommends (a). Nothing changes until you answer.

Decided (full text in the archive): OQ-1 C-002 covers all of `c_sdk/`; OQ-2
replaced by the keyboard-first mapping (C-012); OQ-3 PC chord keys (C-013);
OQ-4 `man` waits for Desk on the PC; OQ-5 fault status 255; OQ-6 one shared
release number (C-027), approved and closed; OQ-7 keep both parity documents;
OQ-8 G-Shell starts in `/home`; OQ-9 config format; OQ-10 pager names; OQ-11
`fast` floppy mode by default; OQ-12 splash ring in navy.

## Change log

Newest first. Entries up to 2026-12-24 are in the archive.

- 2026-12-25 (chain merge): owner session. Joined both gap tables; no clause
  change. Closed the PC rows for `topworker` and `GB_COPY_MAX`.
- 2026-12-25 (GBC Desk page counter and layout): C-034b → C-034c, C-051b →
  C-051c. Desk's counter shows pages (`1/1`), not processes. Desk follows
  `gfx_area`, and `curses.h` follows `gb_console_size`.
- 2026-12-25 (GBC GBUI geometry): C-022d → C-022e, C-051 → C-051b, new OQ-14.
  GBUI positions come from `gfx_area`; the title row stays until the owner
  answers. `GB_TEXT_LINE_MAX` has one Game Boy definition (C-056, no change).
- 2026-12-25 (GBC open flags and portable ports): two GBC gap rows closed, no
  clause change. Host-C `open` uses the C-019 values, and the shared ports have
  the C-002 fixes the PC builder asked for.
- 2026-12-25 (GBC reboot constant and names): C-055c → C-055d. The constant is
  `GB_REBOOT_CONFIRM`. Two GBC gap rows closed: the shared `reboot` rule, and
  `TanuX` in the welcome line and the editor title (C-027, no clause change).
- 2026-12-25 (GBC shared limits in packed files): C-056c → C-056d. The ten
  shared files the PC packs use the names. Start, path and line limits must be
  equal, `GB_TEXT_MAX` is at most 219, and `GB_COPY_MAX` is new.
- 2026-12-25 (PC pipes): PC builder. Gap table only, no clause change: the PC
  has pipes as in `docs/STREAMS.md` and packs the shared `topworker`.
- 2026-12-25 (PC keyboard and picker): PC builder. C-042b → C-042c: Enter with
  Ctrl or Alt held is A and types nothing.
- 2026-12-25 (PC floppy saving): PC builder. C-035b → C-035c (the RAM layer no
  longer ends at reboot). C-036d → C-036e (a failed save stops the shutdown;
  `mode=live` works as `fast` and says so until it exists). Gap row reduced to
  live mode and `sync`. The PC header has `GB_COPY_MAX` (C-056).
- 2026-12-25 (PC Files): PC builder. Gap table only, no clause change: the PC
  packs the shared `files`, `fileview` and `fileops` and holds five processes.
  Two rows added: no PC `/proc`, and `fileview.c` does not know PC programs.
- 2026-12-25 (PC Notes): PC builder. Gap table only, no clause change: the PC
  packs the shared `notes` and `notesmenu` and builds the shared file picker;
  Files is still missing.
- 2026-12-25 (PC Paint): PC builder. Gap table only, no clause change: the PC
  packs the shared `paint`; Files and Notes are still missing.
- 2026-12-25 (PC Desk): PC builder. Gap table only, no clause change: the PC
  packs the shared `desk`; Files, Paint and Notes are still missing.
- 2026-12-25 (PC GBUI): PC builder. Gap table only, no clause change: the PC
  builds the shared C-022 toolkit, except the file picker, and packs `guidemo`.
- 2026-12-25 (PC shared limits): PC builder. Gap table only, no clause change:
  the PC headers have the C-056 names; two C-008 gaps found by the audit.
- 2026-12-25 (PC mouse): PC builder. Gap table only, no clause change: the PC
  has the C-033 mouse and the shared `mouse.h` pointer.
- 2026-12-25 (PC contract gaps): PC builder. Gap table only, no clause change:
  four PC rows closed (C-004b and C-016c, C-011b, C-006b and C-027g, C-042b).
- 2026-12-25 (P4d1): PC builder. Gap table only, no clause change: PC
  `gfx_area` matches C-051, and the PC has the C-021 graphics canvas.
- 2026-12-25 (GBC names for the shared limits): C-056b → C-056c. The Game Boy
  headers define every name; the shared files the PC does not pack use them.
- 2026-12-25 (clean-up): owner session, approved by AJ. History moved to
  `archive/`; status moved into one gap table; id ranges written down (rule 2).
  Changed rules: C-055c and C-026e (PC `reboot` needs no `yes`, owner), C-011b
  (prompt follows `cd`), C-008e (37 is the Game Boy value), C-019c (one set of
  `open` flags). Other clauses were shortened without changing the rule.
- 2026-12-24 (release 0.7.4.2, carried over from main at integration): Game Boy
  `/boot/version` has its second line and the About Desk card reads `TanuX`.
  Gap table only, no clause change.
