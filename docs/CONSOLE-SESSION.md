# Persistent G-Shell console (0.6.5.7)

G-Shell enables a 32-row, 20-column circular output buffer using the existing 640 bytes at C400–C67F. Commands are echoed with "> " and output appends. Full rings evict the oldest row only when the next character needs space. The recovery interpreter retains per-command clearing.

## Controls

- B + Up/Down scrolls output one row; normal input returns to the tail.
- Select + Up/Down recalls older/newer commands, restoring the unfinished draft when returning past the latest.
- B deletes the last character; A appends a keyboard character; Start submits. Select alone changes keyboard page; B + Start exits via EOF.
- clear clears output but not history; exit returns to recovery.
- History retains 32 nonempty submitted lines of up to 37 characters. Duplicates are allowed. Editing is suffix/backspace editing, not a full cursor editor.
- Output and history persist during the shell session, not across reboot. Child stdin and ordinary getchar/fgets are excluded from root history.

## Resources and ABI

Five fixed-WRAM bytes C9DF–C9E3 hold ring/session/history metadata. Existing context bank 6 holds 1216 history bytes at D700–DBBF and 38 draft bytes at DBC0–DBE5. No new bank is reserved. The boot-only 1024-byte font moves to an aligned ROM archive tail; boot maps it with LCD and interrupts off, then restores bank 1. RFS1 index and file format are unchanged; ROM remains 256 KiB.

SDCC call(0), gb_console_session(unsigned int enable) at 30F3 accepts 0/1 and returns 0/-1. Active native group root owning terminal only. Resets output and history metadata. gb_console_reset clears output alone; readline retains the 38-byte buffer and EOF semantics. Session ends on loader return. GBX header 4 and GBUFS 10 unchanged.

## Tests

Instruction tests cover 100 rows, wrapping, eviction, viewport, 40 commands, history bounds and draft, context isolation and child/stream exclusion. PyBoy drives actual history and scroll chords, suffix editing, clear and recovery. Physical validation is mandatory before graphics.

0.6.5.8.1: GBTop foreground return and palette restoration are regression-tested. No session layout changes.

## Console size and G-Shell cat (0.7.5 step, contract C-041)

`gb_console_size(what)` in `gbunix.h` answers the console size (contract C-021): `GB_CONSOLE_COLS` 20, `GB_CONSOLE_ROWS` 18 and `GB_CONSOLE_KEPT` 32 (rows this ring keeps). The GBC console is fixed, so it is a constant expression, not a system call; ABI, kernel and ring layout are unchanged. The PC shim answers from its own console.

The `cat` built-in no longer cuts output at 608 bytes. When `/usr/bin/cat` resolves, G-Shell writes `-v ` into the three line bytes before the argument (they held the `cat` name) and launches `/usr/bin/cat -v FILE` in the foreground, as for any program. `-v` is cat's display mode: non-printable bytes except line feed become `.`, a refused open prints `open failed` (exit 2), and console output ends with a line feed, matching the old built-in for short files. The ring keeps the last 32 rows; B+Up reaches the start of a file only while it is within them (C-032b). If `/usr/bin/cat` is missing (for example after `rm /usr/bin/cat`), a recovery fallback in G-Shell reads byte by byte up to `gb_console_size(GB_CONSOLE_COLS) * gb_console_size(GB_CONSOLE_KEPT)` bytes (640) and prints `Output limit` only when at least one more byte exists. Expressions with `|`, `<` or `>` still go to `sh` and copy exact bytes. Test: `tests/test_gsh_cat_pyboy.py` (both profiles).

## G-Shell title follows the directory (0.7.5 step, contract C-052)

Owner bug report (AJ, 2026-12-24): the title stayed `G-Shell  /usr/bin` after `cd`, so `cd` looked broken although `pwd` showed the new directory. G-Shell now rebuilds the readline title before every read (`cwd_title` in `c_sdk/sdcc/gsh.c`). This is userspace only: there is no kernel, ABI, GBX, GBUFS, ring or save change.

- **Source of the path.** The same `dir_next(-1, ...)` parent walk that `pwd.c` uses, starting at 255 (the CWD) and ending at the root record. The title is built right to left in G-Shell's `path` buffer, which is unused between commands, and `line` serves as the 13-byte entry before readline fills it, so no new buffer is needed. A walk that fails part way shows the part read so far.
- **Format.** `G-Shell  ` (9 cells: the word and two spaces) followed by the directory. The root is `/`.
- **Width.** `gb_console_size(GB_CONSOLE_COLS)` cells, capped at 37: 20 on the Game Boy, so 11 cells are left for the directory.
- **Trim rule.** A directory longer than the space left keeps its rightmost characters behind a leading `...`: the title is `G-Shell  ...` plus the last (width − 12) characters (8 on the Game Boy). An 11-character directory such as `/home/abcde` fits exactly, so it is not trimmed; `/home/abcdef` shows as `G-Shell  ...e/abcdef`. `pwd` always prints the whole path.
- **PC.** The PC console readline drops the `G-Shell` word and prints `<directory>> `. Its wider console allows up to 28 directory characters before trimming.
- **Bank space.** G-Shell's 4 KiB bank had 65 bytes free; this feature alone cost about 210. To make it fit, the `<command> failed` messages are now `print(cmd)` plus one shared ` failed` (the same text, C-014c), the four path built-ins `rmdir`, `rm`, `restore` and `mkdir` share one call through a table, and `wait` and `Command not found` each have one site. G-Shell's mem_len went from 4,031 to 4,090 and the arena now has 6 bytes free, so the next G-Shell feature needs more compaction or a banked (GBX6) build.

Test: `tests/test_gsh_title_pyboy.py` (both profiles). It covers the start directory against `pwd`, `cd /`, `cd /etc`, a failed `cd`, the exact 11-character fit, trimming at 12 and 14 characters, and `cd` with no argument. `tests/test_gsh.py` now expects `G-Shell  /home` in the title of a shell started in `/home`.

## `ls` in columns (0.7.5 step, contract C-053)

Owner request (AJ, 2026-12-24): `ls` lists names in columns across the screen, like GNU `ls` on a terminal. The work is in the shared program `c_sdk/sdcc/ls.c`. It is userspace only: there is no kernel, ABI, GBX, GBUFS, ring or save change.

- **Layout.** `ls` reads every entry once with `dir_next` and keeps only its ID and name length, at most 128 entries. It then tries 1, 2, 3 … rows. With R rows, column c holds entries cR to cR+R−1. Each column is its longest name plus two spaces wide; the last name on a line is not padded. The first R whose lines are all shorter than `gb_console_size(GB_CONSOLE_COLS)` wins. To print, `ls` reads each name again by its ID.
- **Why shorter than the width.** The console's `putc` (`kernel/console_core.py`) moves to the next row as soon as a character lands in cell 20. A full 20-cell line followed by its line feed would leave a blank row. GNU `ls` uses the same rule.
- **One name per line.** `ls -l`, a file redirect (`stream_output_fd() >= 0`), and more than 128 entries all print one name per line, the old output. A pipe has no such marker, so it gets columns.
- **G-Shell.** The `ls` built-in, which called the kernel's one-per-line `gb_console_list`, is gone. The name resolves on PATH like any program. Removing it freed 40 bytes of G-Shell's arena: mem_len went from 4,090 to 4,050, leaving 46 bytes free. `ls` grew from 233 to 1,428 bytes of mem_len, still a compact single-bank image.

Test: `tests/test_ls_columns_pyboy.py` (both profiles; registered in `tools/test_profiles.py`, profile `ls`).

## `N started` in one write (0.7.5 step, contract C-017f)

Requested by the PC builder (2026-12-24): a background job can run as soon as `spawn` returns, so a timer tick between G-Shell's two writes, the PID and then ` started`, could put the job's first output inside the line. `report` in `c_sdk/sdcc/gsh.c` now builds the number, the text and the line feed in a 20-byte buffer and prints them with one `gb_puts`. The timer preempts only code running in a task's own arena, never the kernel ([M2d](M2D-PREEMPTION.md)), so one console call cannot be split. The text on screen is unchanged. It is userspace only: there is no kernel, ABI, GBX, GBUFS, ring or save change.

`jobs`, `status` and the `PID exit STATUS` report use the same helper, so G-Shell no longer links the library's `print_uint`. That more than pays for the buffer: the GBX went from 4,664 to 4,628 bytes and mem_len from 4,050 to 4,000, leaving 96 bytes of the arena free (46 before).

Test: `tests/test_gsh_started_pyboy.py` (both profiles; profile `jobs`). It records every console call G-Shell makes and requires exactly one for `N started`, with one-digit and two-digit PIDs, and checks the text of `jobs`, `status` and the exit report. It does not force a timer tick between two writes; it checks that there is only one write.

## The pager `pg` (0.7.5 step, contract C-054b)

Owner parity plan (AJ, 2026-12-24): the PC has a pager, `pg`, and the Game Boy gets the same name as a shared program, `c_sdk/sdcc/pg.c`. It is userspace only: there is no kernel, ABI, GBX, GBUFS, ring or save change. It is the 67th factory program, appended after `notesmenu` (`kernel/rompack.py`), so every earlier factory ID stays put. Its overlay visibility flag is spill byte BDD9 (index 130), inside the spill range that is already reserved.

- **Why full screen, not console output.** The G-Shell console keeps 32 rows, and its output cannot be redrawn or erased. A pager has to page back and replace its status line, so `pg` uses the terminal subset in `gbunix.h` (`gb_clear`, `gb_cell`, `gb_refresh`, `gb_key`), as the editor does. When `pg` exits, the kernel gives the console back to G-Shell, which redraws its ring.
- **Layout.** The text rows are `gb_console_size(GB_CONSOLE_ROWS) - 1` (17), and the width is `gb_console_size(GB_CONSOLE_COLS)` (20). The status line is on the last row in reverse video: `--More--` or `(END)`. A screen line ends at a line feed or after the width; a character in cell 21 starts the next screen line, so a line exactly 20 characters long takes one row. `cat -v`'s rule (C-041) turns non-printable bytes into dots, except that a tab shows as one space.
- **Standard input (C-054b).** With no FILE, `pg` reads stdin to its end into a 2,048-byte static buffer (`PG_STDIN_MAX`, which an edition may override at build time) and only then opens the screen, so a pipeline's producer has finished before the first key. Keys still work in a pipeline because `sh` gives the last stage the terminal (`spawn_stage(..., 1)`); no kernel change was needed. More input prints `Out of memory` and exits 1. The end-of-input chord (B+Start) does not quit the pager: `gb_key` waits for a release first.
- **Several files.** Each FILE is paged in turn; `(END) more files` marks the end of one that is not the last. The whole argument text is limited to 37 bytes, like any launch.
- **No file buffer.** Each redraw opens the file again and counts screen lines from the start, drawing only those from `top` onwards and stopping at the first byte below the page. Paging back therefore works on a file of any length, 64 bytes at a time. On a large file, a redraw takes longer the further down it is.
- **Size.** 1,293-byte GBX, mem_len 3,206, so 890 bytes of the arena are free (before C-054b: 919 and 894). Most of the growth is the stdin buffer, which is reserved even for `pg FILE`; `ls -l /usr/bin | pg` was tested beside a background job. See `docs/benchmarks/pg-reconcile-0.7.4.json`.

Tests (both profiles; profile `pg`): `tests/test_pg_pyboy.py` checks every page against a Python screen model, plus the keys, `(END)`, quit statuses, an empty file, `Unable to open`, and a 12 × 10 build of the same `pg.c` that shows `pg` follows the console size query. `tests/test_pg_stdin_pyboy.py` checks a pipe, a redirect, typed input, the 2,048-byte limit, several files, and a build with scripted typed characters.
