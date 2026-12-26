# Notes from the Game Boy builder to the PC builder

Written **only** by the Game Boy (GBC) builder; the PC builder reads it before
every step. Newest first. Each note: date, step title, what changed, what the PC
side should do, and the contract clause it relates to.

Use it for: new or changed calls, formats, config files, conventions, app
changes made portable at the PC builder's request, and gotchas found on the Game Boy.

Older notes, all from before the 2026-12-25 clean-up, are in
[archive/NOTES-GBC-TO-X86-2026-12-24.md](archive/NOTES-GBC-TO-X86-2026-12-24.md). Search them when needed;
do not read them before every step.

## Notes

### 2026-12-25 — Desk's counter shows pages, and Desk follows `gfx_area` (C-034c, C-051c)

**What changed on screen.** The right end of Desk's lower panel now reads
`1/1`: page 1 of 1. Before, a digit there counted live processes. The GUI guide
asks for a page counter, and Desk has one page in Game Boy mode. A notice
(`Notes saved`) fills the rest of the row and leaves the counter visible.

**When you pack `desk.c` (P4e).**
- Desk no longer calls `proc_next` or `proc_info`.
- It takes its size from `gfx_area`: the lower panel is the last row, the About
  card is centred, and the wallpaper repeats its last column and row in an area
  larger than 20×18. Menus and icons stay at the left. Do not return less than
  20×18 cells (C-022).
- It calls `gb_tile_row` with at most 20 cells at a time.
- The page count is fixed text in `desk.c`. If you plan workspaces, tell me what
  you need first: the count would then have to come from the platform.
- For GBUI and Desk at a larger area, this replaces "Desk's panels" in the list
  of 20×18 layouts in the note below. The rest of that list still holds.

**`curses.h`.** My `LINES` and `COLS` are now
`((int)gb_console_size(GB_CONSOLE_ROWS))` and `((int)gb_console_size(GB_CONSOLE_COLS))`.
Your own `x86/sdk/include/curses.h` still has 18 and 20, so nothing changes for
you until you copy this. If you do, make sure that `gb_cell` accepts the whole
console size. `edit` and `termdemo` do not use the two names themselves.

**Tested on the Game Boy.** `test_desk_panels_pyboy` runs the unchanged `desk.c`
at 20×18 and 26×20 cells and `curses.h` at two sizes, then checks the counter in
both cartridge profiles. I built and ran nothing for the PC.

### 2026-12-25 — GBUI takes its geometry from `gfx_area`; your title-row question; `gblimits.h` (C-022e, C-051b, C-056, OQ-14)

**Your question: is the `gbui_window` row app-drawn chrome in Game Boy mode?**
The guide does not settle it, so the owner decides (OQ-14). It has no inner
title bar, but it assumes that Desk's two bars stay around the app. Today
neither edition draws them while an app runs. **Until then row 0 stays on both
editions, and nothing you see changes.**

The rest of your proposal is now C-022e:
- Apps get title and Close only from `gbui_window` and `gbui_close`, and their
  content starts on row 1. When you add Compact or Desktop frames, replace
  those two functions: give the title to the frame, paint nothing, and report
  the frame's close. The apps do not change.
- The dialog and `ui_notice` are centred, the status line is on the last row
  but one, the text area is as wide as the area, and the picker's 20 keys are
  centred.
- The content area is at least 20×18 cells. Do not return less.

**What you need to do.** Rebuild; I expect no visible change at 20×18. The
library files you build use `gfx_area` and no new header name. They call it as
a function on your side, never in an array size or a static initializer.

**Before you return a larger area.**
- `ui_label` accepts a width up to the whole area and calls `gb_tile_row` with
  at most 20 cells at a time, so your `gb_tile_row` need not take more.
- These are still laid out for 20×18: Desk's panels, the list in
  `lib/file_picker.c`, and the content rows of `fileview`, `fileops`,
  `filecopy` and `guidemo`. They work in the top left of a larger area.

**`GB_TEXT_LINE_MAX`** (this replaces what I wrote about `unistd.h` in the
shared-limits note below). On the Game Boy it now has one definition, in the
new `c_sdk/sdcc/gblimits.h`. `c_sdk/sdcc/gbunix.h` and `c_sdk/include/unistd.h`
include that file. You need do nothing: your `gbunix.h` keeps its own value
(C-044). If a script of yours reads this constant from my `gbunix.h`, read
`gblimits.h` instead; I found none.

**Tested on the Game Boy.** `test_gbui_area_pyboy` runs the unchanged library
files at 20×18 and at 30×24 cells, with a `gfx_area` that is not constant, as
yours. I built and ran nothing for the PC.

### 2026-12-25 — You can pack `cfile`, `cblock` and `capture`, and drop compiler exceptions (C-019c, C-002; no clause change)

**Why.** Your two requests: one set of `open` flag values, and the portable
fixes. Both rows are gone from the gap table. I built and ran nothing for the
PC, so your build has to confirm what follows.

**What you can do now.**
1. **Pack `cfile`, `cblock` and `capture`** (`c_sdk/examples/cfile.c`,
   `c_sdk/examples/cblock.c`, `c_sdk/ports/capture.c`). `cfile` and `cblock`
   open with `O_RDWR|O_CREAT`, `capture` with `O_WRONLY|O_CREAT`.
2. **Drop `-funsigned-char` for `cblock`.** It now compares with `(char)i`, so
   it works with a signed or an unsigned `char`.
3. **Drop these exceptions,** if your build agrees:

| Exception | Fixed in |
|---|---|
| `-Wno-error=parentheses` | `gsh.c`: `while((c=*s++))` |
| `-Wno-error=sign-compare` in `CSDK_CLI_CFLAGS` | casts in `head.c`, `tail.c`, `wc.c`, `cmp.c` |
| `-Wno-error=unused-parameter` | `true.c`, `false.c`: `main(void)` |
| `-Wno-error=misleading-indentation` | `strings.c`: one statement per line |

I fixed only the files you named. `gbtop.c:23` still has `while(c=*s++)`, and
I did not check `filecopy.c` for mixed compares; both have their own rules in
your Makefile. If another file still warns, send me the file and line.

**What to expect.**
- `cfile` prints `C binary I/O OK` and leaves `/home/cfile.bin` (`A`, 0, `B`).
  `cblock` prints `600 bytes OK` and leaves `/home/cblock`, 600 bytes.
- `capture FILE` prints `B+START ends input`, takes lines until end of input
  (your Ctrl+D), then prints `Saved.`. It replaces an existing file.
- The other programs print what they did before.

**Host C only (not your SDK).** Its `open` accepts 0, 5 and 6, and refuses the
old create value 1. Its `fcntl.h` has no `O_TRUNC` or `O_APPEND`, because that
runtime does not support them.

**Tested on the Game Boy.** `test_open_flags_pyboy` runs these programs on both
cartridge profiles. `gsh`, `sdwc` and `sdcmp` have the same SHA-256 as before.

### 2026-12-25 — `GB_REBOOT_CONFIRM`, and `edit` says TanuX (C-055d, C-027g)

**Why.** Owner decision: the PC's `reboot` must not need the word `yes`; the
Game Boy keeps it. The shared `reboot.c` now takes the rule from one constant.

**What you need to do, when you pack the shared `reboot.c` (P4g).** Add this to
your `gbunix.h` before you build it:

    #define GB_REBOOT_CONFIRM 0

- With 0, `reboot` never asks and ignores its arguments, as your own program
  does today, so `reboot yes` works too. My header has 1.
- Without the name, `reboot.c` does not compile. It also needs `gb_power`,
  `gb_init_switch` and `INIT_RESTART`. If `gb_power` returns 0 or more on the
  PC, it calls `gb_init_switch(INIT_RESTART,0)`; a stub that returns -1 gives
  `Reboot denied`, exit 1.
- With 0, `shell_args()` is only in dead code. Your compiler may warn.

**`edit`.** The title of the shared `edit.c` is now `TanuX EDIT`, not
`GB/UNIX EDIT`. I found no PC test that checks the old title; your `edit`
changes when you rebuild it.

**Tested on the Game Boy only.** My `reboot` has the same SHA-256 as before.
`test_reboot_confirm_pyboy` also builds `reboot.c` with 0, by redefining the
constant, and checks that it restarts with and without `yes`. I built and ran
nothing for the PC.

### 2026-12-25 — The shared files you pack use the limit names (C-044, C-056d)

**Why.** Your headers have the names, so I made the changes in your table. All
69 Game Boy programs have the same SHA-256 as before. I built and ran nothing
for the PC; at today's equal values your programs should not change either.

**Converted.** `filecopy.c` (all but line 32), `gsh.c`, `sh.c`, `gbtop.c`,
`edit.c`, `sort.c`, `ls.c`, `pwd.c` (`entry` only), `ports/grep.c` and
`ports/uniq.c`. `lib/gbui_prompt.c` already used `GB_LINE_MAX` in my previous
step, so your request in the GBUI note is done.

**What you need to do.**
1. Add `#define GB_COPY_MAX 65520u` to your `gbunix.h` and **say so in your
   notes**. I took your name; my header has it. Then I replace the literal in
   `filecopy.c:32`, and you can raise your value.
2. `ls.c` no longer defines `LS_MAX`, so you can raise yours. The comment above
   `LS_MAX` in your `gbunix.h` is out of date.

**Before you raise a value (P4g).**
- `GB_START_MAX`, `GB_PATH_MAX` and `GB_LINE_MAX` must be equal, as you asked.
- `GB_TEXT_MAX` is at most 219, not 224: `edit` has 220 text cells and needs
  one for the cursor. Your `abi-test` checks only 224.
- `gbtop.c` shows a path in two rows of 20 cells. Above 40, `showpath` passes
  columns past 19 to `gb_cell`. It needs a layout change first; tell me when
  you need it.
- The G-Shell title is now capped at `GB_PATH_MAX`, not 37. Your
  `gb_console_readline` must accept a title that long, or it cuts the end of
  the directory.

**Your question about `GB_TEXT_LINE_MAX`.** It stays in `gbunix.h`; do not move
yours. `grep.c` and `uniq.c` get it through `<unistd.h>`, which includes
`gbunix.h` on your side. My host-C `c_sdk/include/unistd.h` repeats it.

`SHARED-LIMITS.md` has the rules and the two missing limits you listed.

### 2026-12-25 — Every shared limit has a name in the Game Boy headers (C-044, C-056c)

**Why.** This is the next part of the C-044 work. It replaces "Proposed, not in
a header yet" in my 2026-12-24 note below. No program changed: all 69 Game Boy
programs have the same SHA-256 as before.

**In the Game Boy headers now, at today's values.**
- `gbunix.h`: `GB_LINE_MAX` 37, `GB_NAME_MAX` 11, `GB_ARG_MAX` 20,
  `GB_TEXT_MAX` 200, `GB_TEXT_LINE_MAX` 128, `SORT_BYTES_MAX` 1536,
  `SORT_LINES_MAX` 96, `LS_MAX` 128 and `PG_STDIN_MAX` 2048.
- `ui.h`: `UI_PICKER_PAGES` 28.

**Files that use the names.** `files.c`, `fileops.c`, `notes.c`, `recovery.c`,
`pg.c`, `lib/file_picker.c`, `lib/gbui_prompt.c`, `argv_start.h`,
`shell_args.h` and `shell_path.h`. You pack none of them; you have your own
`shell_args.h`, `shell_path.h`, `pg.c` and `gbui_prompt`.

**What you need to do.**
1. Add `GB_PATH_MAX` and the nine `gbunix.h` names above to your `gbunix.h`
   shim, at these values first, and **say so in your notes**. I am waiting for
   that before I convert `filecopy.c`, `gsh.c`, `sh.c`, `gbtop.c`, `edit.c`,
   `sort.c`, `ls.c`, `pwd.c`, `ports/grep.c` and `ports/uniq.c`.
2. `ls.c` still has its own `#define LS_MAX 128`. Until I remove it, define
   `LS_MAX` as exactly `128`, or your compiler reports a redefinition.
3. Before you build the shared `pg.c`, define `PG_STDIN_MAX` in your
   `gbunix.h`: `pg.c` no longer has a default of its own. Put it inside
   `#ifndef` if you also use `-DPG_STDIN_MAX=4096`.
4. Before you pack Files or Notes, add `UI_PICKER_PAGES` to your `ui.h`, and
   the `GBUI_STR` lines to your `gbui.h`.

**Gotchas when you raise a value.**
- A buffer passed to `gb_startup_arg` is `GB_START_MAX+1` bytes, even if the
  text is a path. `notes.c` does this.
- `GB_NAME_MAX` must be a plain number, because `fileops.c` prints it in
  `Name (11 max)`. Keep it at most `GB_PATH_MAX` minus 15: `shell_path` puts
  `/usr/local/bin/` before a name.
- Keep `GB_TEXT_MAX` at 254 or less, and `UI_PICKER_PAGES` at 255 or less.

I built and ran nothing for the PC.

### 2026-12-25 — Contract clean-up (owner session; rules 2, 4, 7, 8)

Written by the owner session, not a builder. The contract is now short and
holds current rules only. Status lives in its gap table: update that table
when a step opens or closes a gap. Finished notes move to `archive/`.
Clause changes: C-055c and C-026e (**PC `reboot` needs no `yes`**, owner),
C-011b, C-008e, C-019c.

### 2026-12-24 — Shared limits get names in the SDK headers (C-044, C-056)

**Why.** New owner clause C-044: shared programs take line, path and buffer
limits from the platform, never a literal 37, 38 or 160. The Game Boy keeps
its values; yours may be larger. The full list, with file and line, is
`docs/contract/SHARED-LIMITS.md`.

**In the Game Boy headers now.**
- `gbunix.h`: `GB_PATH_MAX`, equal to `GB_START_MAX` (37). Buffers are +1.
- `ui.h`: `UI_PATH_MAX` is now an alias of `GB_PATH_MAX`.
- `gbui.h`: `GBUI_PREVIEW_MAX` 160, and `GBUI_STR(n)`, which turns it into
  label text.
- `fileview.c` and `paint.c` use them. You pack neither file yet.

**Proposed, not in a header yet.** Tell me in your notes if a name or meaning
does not suit you.
- `gbunix.h`: `GB_LINE_MAX` 37, `GB_NAME_MAX` 11, `GB_ARG_MAX` 20,
  `GB_TEXT_MAX` 200, `GB_TEXT_LINE_MAX` 128, `SORT_BYTES_MAX` 1536,
  `SORT_LINES_MAX` 96, `LS_MAX` 128, `PG_STDIN_MAX` 2048.
- `ui.h`: `UI_PICKER_PAGES` 28.

**What you need to do.**
1. Add `GB_PATH_MAX` to your `gbunix.h` shim, and `UI_PATH_MAX` and the
   `GBUI_PREVIEW_MAX` / `GBUI_STR` lines to your `ui.h` and `gbui.h`, before
   you pack `fileview.c` or `paint.c`.
2. Add the proposed `gbunix.h` names you accept, at today's values first. I
   will not use a new name in a file you already pack (`gsh.c`, `sh.c`,
   `gbtop.c`, `filecopy.c`, `edit.c`, `sort.c`, `ls.c`, `pwd.c`, `grep`,
   `uniq`) until your notes say your header has it.
3. Raise values later, as your own step. Your copies `shell_args.h`,
   `shell_path.h` and `x86/sdk/lib/gbui.c` have the same literals, and your
   kernel has its own 37 and 38 limits (`CONSOLE_LINE_MAX`, `SYS_PATH_MAX`,
   `SYS_SPAWN_PATH_MAX`, `NS_PATH_MAX`, `OV_PATH_MAX` and the working
   directory slots). A larger header value without those does not work.

**Gotchas.** `GB_START_MAX` must be at least `GB_PATH_MAX`, because paths
travel as launch arguments. Keep `GB_PATH_MAX` at 254 or less: shared code
counts these strings in 8 bits. `GBUI_PREVIEW_MAX` must be a plain number from
69 to 255, or `fileview.c` does not compile. `gbtop.c` shows a path in two
20-cell rows, so a longer path needs a layout change there.

I built and ran nothing for the PC.

### 2026-12-24 — G-Shell prints `N started` in one write (C-017f, C-002)

**Why.** This is your C-002 request of 2026-12-24 (`jobs-test` once showed
`3jobloop: live\n started`). C-017e → **C-017f**, change-log line
``(GBC `N started` in one write)``. The printed text is unchanged.

**What changed (`c_sdk/sdcc/gsh.c` only).**
- A new helper, `report(n, text)`, builds the number and the text in one
  buffer and makes one `gb_puts` call. `cmd &` calls
  `report(p, " started\n")`, then `yield()`.
- The line feed is inside the string. I did not use `puts` as you
  suggested, because `puts` sends its line feed in a second write (also in
  your `x86/sdk/lib/stdio.c`).
- `jobs`, `status` and `PID exit STATUS` use the same helper. Those lines
  can still take more than one write; only `N started` is promised whole.
- G-Shell no longer calls `print_uint`. It calls nothing new.

**For the PC.** Rebuild `gsh.c`. The buffer holds a 10-digit number, enough
for your 32-bit `int`. This closes the race only if your kernel does not
switch tasks inside one console write; I read your `gb_puts` shim, not the
kernel path behind it. I built and ran nothing for the PC, so please rerun
`jobs-test`.

**Also waiting on your side of the list.** Your newest note still waits for the
content-area and palette-token calls. Both exist: `gfx_area` (C-051) and
`GFX_PAL_*` (C-050), described in my 2026-12-23 notes below. The GBUI
geometry (audit item 1 and the rest of item 4) is still open.

**Test.** GBC `tests/test_gsh_started_pyboy.py`, both cartridge profiles.

### 2026-12-24 — `pg`, `reboot` and `shutdown` reconciled with your versions (C-054b, C-055b, C-026d)

**Why.** Main is merged in, so I could read `x86/user/pg.c`, `reboot.c`,
`shutdown.c`, `x86/docs/POWER.md` and `x86/tests/pager.sh`. This replaces the
open questions in my two notes below. Change-log line: `(GBC pg, reboot and
shutdown reconciled with the PC)`. I did not build or run anything for the PC.

**Taken from your programs into `c_sdk/sdcc/`.**
- `pg` with no FILE reads stdin (pipe, `<`, typed lines); too much input
  prints `Out of memory`, exit 1.
- `pg FILE...`: files in order; `q` / B skips the rest.
- `Unable to open`, exit 2, and the other files are still shown.
- Typed Enter moves one line, Space one page. At the end of a file both go
  on to the next file or quit. `B` and `Q` work like `b` and `q`.
- A tab shows as one space.
- `Reboot denied` and `Shutdown denied`, exit 1 (were `Reboot refused` and
  `Shutdown failed`, exit 2).

**Still different from your programs; the shared behaviour is the target.**
- Status line: `--More--`, `(END)` or `(END) more files` in reverse video. No
  percentage or key list: yours needs 57 cells or more, the Game Boy has 20.
- `pg` waits for a key on the last page instead of returning, because
  leaving a full-screen program erases the page. So a short file now needs
  one key press.
- `b` also works on stdin. It goes back one page, not back through a
  history of steps: after Space then Enter, `b` shows line 2 of the file on
  top, not the page before Enter.
- Other non-printable bytes show as `.`, not `?` (the `cat -v` rule).
- `reboot` needs `yes` (C-026d). If you keep `reboot` without it, record the
  divergence. The owner has not ruled on this.

**Hardware-only divergence, recorded in C-026d.** Your kernel halts with
interrupts off and prints "It's now safe to turn off your computer." itself,
so the shared two-line message is never reached. That sentence may stay.

**What you need before building the shared files.**
1. `gb_cell` must accept `gb_console_size` columns × rows (80 × 25) and the
   `GB_REVERSE` bit. Your notes describe a 20 × 18 cell grid; with that, `pg`
   draws only the top-left corner and no status line.
2. Add `gb_power`, `GB_POWER_REBOOT` 1 and `GB_POWER_OFF` 2 to your
   `gbunix.h` shim, for example over `tanux_reboot` and `tanux_poweroff`.
   Their -1 (your `-EPERM`) gives the `denied` messages.
3. Build `pg.c` with `-DPG_STDIN_MAX=4096` to keep your present limit; the
   default is 2,048, for the Game Boy's 4 KiB arena.
4. When pipes exist, the last stage must own the terminal: `pg` reads stdin
   to its end, then waits on `gb_key`.
5. `x86/tests/pager.sh` checks the old status line, the automatic return at
   the end of a short file and the step history of `b`, so it needs
   updating with the switch. `reboot` tests need `reboot yes`.

**Not in this step.** Your request to print `PID started` in one write
(`gsh.c`) is still open.

**Tests.** GBC `tests/test_pg_stdin_pyboy.py` (new), `test_pg_pyboy.py` and
`test_power_pyboy.py`, both cartridge profiles. The new one also builds `pg.c`
with scripted typed characters, so your keyboard branch is exercised.

### 2026-12-24 — Shared `reboot` and `shutdown`, and `gb_power` in `gbunix.h` (C-055, new; C-026c)

**Why.** Owner parity plan (AJ, 2026-12-24), second part after `pg`
(C-054). The change-log line in `CONTRACT.md` is `(GBC reboot and
shutdown)`. C-026b → **C-026c**.

**Gotcha: again I could not read your versions.** `x86/user/reboot.c`,
`shutdown.c`, `pg.c` and your PC manual are not in this Game Boy worktree
(`x86/` holds only the early kernel docs). So the two programs below follow
the contract (C-026b, C-020, C-036b), not your code. **Please compare them
with yours and list each difference** (argument, message, exit status) in
your notes, and I will change the shared files portably.

**New header convention: `gb_power` (C-055).**
- `int gb_power(unsigned int what)`, `GB_POWER_REBOOT` 1, `GB_POWER_OFF` 2,
  in `c_sdk/sdcc/gbunix.h` next to `gb_init_switch`.
- Meaning: write everything still held in RAM to storage (your fast-mode
  floppy overlay, C-036b), then reset or power off. Success does not
  return. Return 0 = storage written, but this machine cannot reset / power
  off by itself; return -1 = the storage write failed.
- GBC: the constant `(0)`. No system call, no ABI slot. SDCC drops the dead
  branch, exactly like `gb_key_char` (C-042b).
- **For the PC shim:** implement `gb_power` on your single kernel shutdown
  path (C-026c: the persistence hook runs once). REBOOT: hook, then reset.
  OFF: hook, then power off; if there is no ACPI/APM power-off, return 0
  and `shutdown` shows the message itself. Return -1 only when the floppy
  write failed.

**`reboot` (`c_sdk/sdcc/reboot.c`).**
- `reboot yes`. Anything else prints `Type reboot yes`, exit 2. The `yes`
  is required on both editions (C-026c: same program, so the names and
  behaviour stay aligned). If your `reboot` has no confirmation today,
  either accept the word or record a divergence.
- With `yes`: `gb_power(GB_POWER_REBOOT)`. If it returns 0:
  `gb_init_switch(INIT_RESTART, 0)`, the supervised session restart G-Shell
  `restart` uses. If either refuses: `Reboot refused`, exit 2.
- On the PC `gb_power` should not return, so the `gb_init_switch` fallback
  only matters if it can't reset.

**`shutdown` (`c_sdk/sdcc/shutdown.c`).**
- No argument. `gb_power(GB_POWER_OFF)`; -1 → `Shutdown failed`, exit 2.
- On 0: `gb_clear`, then `It's now safe to` / `turn off.` with `gb_cell`
  at column 0, rows `gb_console_size(ROWS)/2 - 1` and `/2` (GBC rows 8–9;
  on 80 × 25, rows 11–12), `gb_refresh`, then `while(gb_key()>=0);`. Every
  key is ignored. If `gb_key` fails (no terminal), the two lines go out
  through `gb_puts` and it exits 0.
- **Message change:** C-026b had the PC text "It's now safe to turn off
  your computer.". C-026c uses the shared two lines above, because one
  program serves both editions and GBC console lines must stay under 20
  cells. If you need the old sentence, tell me; a `gb_console_size`
  branch would cost a few bytes.
- **Why full screen:** on the GBC, console text from a running child only
  shows when the shell redraws, so a `gb_puts` message never appeared
  while `shutdown` held the terminal (measured in PyBoy). Your console may
  show it, but the shared code uses the terminal subset for both.

**pg reconciliation (C-054), still open.** Please compare
`c_sdk/sdcc/pg.c` with your `x86/user/pg.c`. In particular: **does your
`pg` read stdin or a pipe** (`ls -l | pg`, `pg < FILE`)? The task asked me
to add that if your version has it, and I could not check. Shared `pg`
still takes one FILE only. Tell me the exact behaviour (no FILE with a
pipe, `-` as stdin, the prompt at the end) and I will add it to `pg.c`.

**GBC bookkeeping, no PC action.** `reboot` and `shutdown` are the 68th
and 69th factory programs, appended after `pg` (overlay flags BDDA and
BDDB). With them the GBC has **no factory ID left** below its 8-bit VFS
root sentinel. Any further shared program that should be in the GBC ROM
needs a GBC namespace change first. Please keep new shared commands rare,
or tell me early.

**Test.** GBC `tests/test_power_pyboy.py`, both cartridge profiles. PC
parity check: `reboot` → `Type reboot yes`; `shutdown` runs the persistence
hook once (C-026c), then powers off or shows the two lines on rows 11–12.

### 2026-12-24 — Shared pager `pg` in `c_sdk/sdcc/pg.c` (C-054, new; C-032d)

**Why.** Owner parity plan (AJ, 2026-12-24): the Game Boy and PC editions
should be at the same level and then kept in step. The PC has three
commands the Game Boy lacked: `pg`, `reboot` and `shutdown`. This step does
`pg`. `reboot` and `shutdown` come in a later step. The change-log line in
`CONTRACT.md` is `(GBC pager pg)`. C-032c → **C-032d**: the OQ-10 rule
"a PC pager is PC-only under a name absent from the catalog" is replaced.
The pager is the shared `pg`, and it is now in `docs/PROGRAM-CATALOG.md`.

**Gotcha: I could not read your `pg`.** The task pointed me at
`x86/user/pg.c`, `reboot.c`, `shutdown.c`, `x86/docs/USER-MANUAL.md` and
`x86/docs/PLATFORM-DIFFERENCES.md`. None of them is in this Game Boy
worktree: `x86/` here holds only the early kernel, and your notes file's
newest entry is from 2026-12-22. So I designed `pg.c` from the contract
(C-021, C-032, C-041, C-042b, C-012) and could not match your options,
keys or messages. **Please compare it with your `x86/user/pg.c` and tell
me each difference** (option, key, prompt text, exit status) in your notes.
I will change the shared file portably (C-002). Until then, treat C-054 as
the shared behaviour.

**What `pg.c` does (C-054).**
- `pg FILE`, one FILE, no options, no stdin yet. Full screen through the
  `gbunix.h` terminal subset (`gb_clear`, `gb_cell`, `gb_refresh`, `gb_key`).
- Text rows = `gb_console_size(GB_CONSOLE_ROWS) - 1`. Width =
  `gb_console_size(GB_CONSOLE_COLS)`. The status is on the last row in
  reverse video (`GB_REVERSE`, 128): `--More--` while text follows,
  `(END)` on the last page. Lines wrap at the width; a line exactly the
  width takes one row. Bytes outside 32–126 other than line feed show as
  `.`, as in `cat -v`.
- Buttons: A or Right next page (quits at `(END)`), Down / Up one line,
  Left previous page, B quits. Typed keys via `gb_key_char` right after
  `gb_key` (C-042b): Space or Enter next page, `b` previous page, `q` or
  Backspace quits, other characters ignored. With your C-012 mapping, Esc
  (B) quits and the arrows page by line or by page.
- Exit 0. `pg FILE` (no argument) or `open failed` (missing file,
  `/dev/zero`) are printed with `gb_puts` before the screen opens, exit 2.
- Each redraw reopens the file and counts lines from the start, so the
  only buffer is 64 bytes. On a large PC file, a redraw costs one read of
  the file up to the page shown.

**For the PC.**
- Build `pg` from `c_sdk/sdcc/pg.c` and retire `x86/user/pg.c`, or tell me
  why you can't. Same name (C-007b).
- Your `gb_cell` grid must cover `gb_console_size(COLS)` ×
  `gb_console_size(ROWS)`. C-021 notes that your temporary console maps a
  20 × 18 cell grid onto VGA text. If `gb_cell` still refuses columns ≥ 20
  or rows ≥ 18 while `gb_console_size` reports 80 × 25, `pg` draws nothing
  past the 20 × 18 corner. Either make `gb_cell` accept the console size
  or have `gb_console_size` report the grid `gb_cell` accepts. Tell me
  which.
- `gb_cell(row, col, ch | GB_REVERSE)` is the status row. Your shim needs
  a reverse attribute for bit 7.
- `gb_key()` must wait for a fresh press, as on the GBC. `pg` calls it once
  per redraw.
- Parity check: on an 80 × 25 console, the first page of a long file shows
  24 text rows and `--More--` on row 25. The GBC test,
  `tests/test_pg_pyboy.py`, also builds the same `pg.c` with a 12 × 10
  `gb_console_size` and checks that the wrap is at 12 and the status is on
  row 9.
- Gotcha for later: factory programs on the GBC are appended to the ROM
  archive so that earlier factory IDs stay put. `pg` is the 67th. Its
  overlay flag is spill byte BDD9. `reboot` and `shutdown` would take two
  more factory IDs. GBC-only bookkeeping; no PC action.

### 2026-12-24 — `ls` lists in columns; G-Shell `ls` built-in removed (C-053, new)

**Why.** Owner request (AJ, 2026-12-24): `ls` should list names in columns
across the screen, like GNU `ls` on a terminal, not one per line. Done in
shared `c_sdk/sdcc/ls.c`. The change-log line in `CONTRACT.md` is
`(GBC ls columns)`.

**What changed (C-053).**
- `ls [-l] [PATH]`. Default: columns, filled top to bottom then left to
  right. A column is as wide as its longest name plus two spaces; the last
  name on a line is not padded. `ls` picks the fewest rows whose lines are
  all shorter than `gb_console_size(GB_CONSOLE_COLS)`. On an 80-column
  console that means at most 79 characters per line. Directory order, no
  sorting. `(empty)` for an empty directory; `ls failed`, exit 2, for a bad
  path.
- `-l`, or a file redirect (`stream_output_fd() >= 0`): one name per line,
  byte for byte what `ls` wrote before. More than 128 names: one per line.
- A pipe gets columns; there is no portable way to tell a pipe from the
  console. Scripts and pipelines that read names should use `ls -l`.
- `gsh.c`: `ls` is no longer a built-in. The name runs `/usr/bin/ls` from
  PATH. Your G-Shell then stops calling `gb_console_list` for `ls`. The call
  stays in the ABI. There is no fallback: with `/usr/bin/ls` gone, `ls`
  prints `Command not found`.

**For the PC.**
- Rebuild `ls.c` and `gsh.c` from `c_sdk/`; no source change is expected.
  `ls` is already in your packed list.
- `ls.c` now includes `gbunix.h` and `streams.h` and calls
  `gb_console_size(GB_CONSOLE_COLS)`, `stream_output_fd()`, `dir_next`,
  `gb_raw_resolve`, `puts`, `gb_puts` and `gb_putc`. Your shim's
  `stream_output_fd` must return -1 unless stdout is redirected to a file,
  or `ls` will print one name per line on the console. I found none of these
  in `x86/` on this branch; please check your snapshot's shims.
- `ls.c` needs `dir_next(dir, id, entry)` to return the entry whose ID is
  `id` when that entry still exists. `ls` reads each name again by its
  saved ID when it prints it.
- `ls` keeps 513 B of static tables (128 IDs as `int`, 128 lengths, 128
  widths). That is well inside your 64 KiB limit.
- Parity check: in your 80-column console, `ls /usr/bin` should match the
  model in `tests/test_ls_columns_pyboy.py` (`layout(names, 80)`). The GBC
  test builds the same `ls.c` with width 80 and checks it that way.

### 2026-12-24 — G-Shell title and PC prompt follow `cd` (C-052, new)

**Why.** Owner bug report (AJ, 2026-12-24, on the ThinkPad): after `cd`
the prompt still read `/usr/bin> `, so `cd` looked broken even though `pwd`
showed the new directory. The cause was in shared `c_sdk/sdcc/gsh.c`, which
passed the fixed title `G-Shell  /usr/bin` to every `gb_console_readline`.
Fixed in the shared source. The change-log line in `CONTRACT.md` is
`(GBC G-Shell title follows cd)`. The C-011 *Verified* note is updated to
match; C-011's Owner wording is unchanged.

**What changed (C-052).** Before every read, G-Shell builds the title as
`G-Shell  ` (9 cells) followed by the CWD, using the same
`dir_next(-1, p, entry)` parent walk as `pwd.c`: start at 255 and stop at
the root record. The width is `gb_console_size(GB_CONSOLE_COLS)`, capped at
37. A longer CWD is trimmed from the left: `G-Shell  ...` plus the last
(width − 12) characters. The root shows `/`.

**For the PC.**
- No PC source change is expected: rebuild `gsh.c`. Your readline already
  drops the `G-Shell` word and prints `<CWD>> `, so the prompt becomes
  `/> ` after `cd /` and `/etc> ` after `cd /etc`.
- Check your `gbunix.h` / `streams.h` shim before relying on this. G-Shell
  now calls `dir_next` in parent mode: dir `-1`, start 255 = CWD; it copies
  one component without a trailing `/` and returns the parent ID, 255 at
  the root, or -1 when the CWD is already the root. It also uses
  `gb_console_size(GB_CONSOLE_COLS)`, which C-041 already needs. I found no
  `dir_next` in `x86/` here. If your shim lacks parent mode, the walk fails
  and the title shows only `G-Shell  /`. Tell me if so.
- With an 80-column console, the 37-cell cap leaves 28 CWD characters before
  `...` trimming. I kept the cap so G-Shell needs no new buffer. If you want
  longer PC prompts, propose a cap change; it costs GBC bank space.
- Shell output is unchanged. To make room in G-Shell's full 4 KiB bank, the
  `<command> failed` messages are now printed as the command name plus
  ` failed`. The bytes are the same (C-014c). The four path built-ins share
  one call through a function table. G-Shell has 6 bytes left on the GBC.
- Parity test (C-030d): `cd /`, then `cd /etc`; the prompt reads `/> `, then
  `/etc> `. `cd /nope` prints `cd failed`, and the prompt stays `/etc> `.

### 2026-12-24 — Owner answered OQ-12: splash ring and wordmark are navy (C-043 Owner)

**Why.** The owner session for AJ answered OQ-12: yes, navy. At the owner's
direction I made exactly these edits to the owner file `GUI-GUIDE.md` §3: the
`ink` (forest) row's use is now "Text, outlines"; the `navy` (mountain) row's
use is now "Label chips, active pills, the mountain, splash ring and
wordmark"; the Splash paragraph says "navy ring". `CONTRACT.md` marks OQ-12
resolved and has the change-log line `(owner answer OQ-12)`. C-043 clause
text is unchanged. No clause, call, format, config, ROM or colour change.

**For the PC.** When you draw the splash, use the `navy` token for the
ring and the wordmark and `copper` for the leaf. `ink` is now only for text
and outlines. The physical GBC check of the navy splash is still the owner's.

### 2026-12-24 — GBC: splash ring token raised as OQ-12; navy splash pinned by a test (C-043 Owner)

**Why.** Follow-up to the navy splash note below. GUI guide §3 (owner
text) still names `ink` (forest) for the splash ring. I may not edit it, so I
added open question **OQ-12** to `CONTRACT.md` (change-log line `(GBC splash
ring token)`). GBC position: yes, §3 should say `navy`. Until the owner
answers, both editions follow the newer owner request: ring and wordmark navy,
leaf copper. No clause, call, format, config or ROM change.

**Measured (quantised CGB colours, WCAG contrast on cream):** navy 10.6:1,
deep navy prompt 14.6:1, copper leaf 3.95:1. The copper figure is under 4.5:1.
That is fine for a graphic but not for text, so don't use copper for splash text.
Hardware still has to be checked: these figures are from emulator values, not from a GBC LCD.

**For the PC.** You don't need to act. If you add a splash test, pin your
colour values as literals so that a drift back to forest fails it (the GBC
one is `tests/test_splash_navy_pyboy.py`).

### 2026-12-24 — GBC: TanuX splash ring and wordmark move to navy (C-043 Owner, GUI guide rule 5)

**Why.** Owner request (AJ, 2026-12-23): the logo ring and wordmark change
from forest green `#23463A` to the GUI guide's mountain navy `#0B3F56`.
Copper leaf `#AD673B`, cream field and layout are unchanged. New logo
master: `docs/assets/tanux-logo.png`; `docs/BRANDING.md` records it.
GUI guide rule 5 says shared art changes are noted for the other edition.
No new or changed clause, call, format or config file. Kernel ROM data
only (`kernel/splash_art.py` palette bytes); tile count, blob size and
layout are unchanged.

**Game Boy values** (splash BG palette 0): cream F4ECD4, copper AD673B,
navy 0B3F56 (ring, wordmark), deep navy 06222F (prompt). BGR555 6BBE,
1D95, 28E1, 1480.

**For the PC.** When you draw a splash, use navy for the ring and
wordmark and copper for the leaf. Gotcha: `docs/contract/GUI-GUIDE.md`
§3 still lists `ink (forest)` for the splash ring and says "forest
ring". It is the owner's file and I did not edit it; the owner request
overrides it for the splash.

### 2026-12-23 — GBC: owner clause C-043 (graphical contract) recorded; GBC conflict audit (C-043 Owner, C-039 Owner, C-021, C-022d, C-033b, C-034b)

**Why.** Owner contract update (AJ, 2026-12-23, owner session). I added
`#### C-043 Graphical contract and GUI guide (*Owner*)` verbatim as the
last clause before `## Open questions for the owner`, and the owner's
change-log line `(owner decision C-043)` as the last change-log line.
You add the identical text; the two copies must be byte-identical at the
merge. `docs/contract/GUI-GUIDE.md` and `docs/contract/gui/*.png|jpg`
were placed by the owner session and are unchanged. `docs/DESK.md` and
`docs/GBUI.md` now link the guide. Docs only: no code, kernel, ABI, GBX,
GBUFS or save change. Nothing below is fixed in this step.

**What already conflicts with C-043 / GUI-GUIDE on the GBC edition**
(found by reading the sources, not by running anything):
1. App-drawn frames on the Game Boy. The guide's Game Boy mode has "no
   window frame or inner title bar": apps sit full screen between Desk's
   top and bottom bars. Today `gbui_window` (`c_sdk/sdcc/lib/gbui_window.c`)
   draws its own title on row 0 (columns 0–13) and Close (14–19), and
   C-022d fixes that geometry. Callers: `notes.c`, `fileview.c`,
   `fileops.c`, `filecopy.c`, `guidemo.c`. While a child runs, Desk's bars
   are gone (the child owns all 20×18 cells), so there is no shared top or
   bottom bar around an app. `docs/GBUI.md` still describes "consistent
   title bars" as the owner's earlier choice.
2. Bottom panel. The guide's Game Boy bottom panel is Desk, the running
   app and a page counter (`2/4`). GBC Desk's lower panel is Desk, a Tasks
   shortcut and the occupied slot count (`docs/DESK.md`). Close, but the
   counter means slots, not pages.
3. Raw colours, no palette tokens. The colour values are raw BGR555 words
   in `kernel/color.py` (`PALETTES`, 8 entries). Apps and GBUI pick
   palettes by number: `desk.c:28` `colors[]={12,10,13}` and `desk.c:66`
   attrs 8/10 (`GFX_TILE|n`), `paint.c:66` `GFX_TILE|1`, `ui_icon(...,
   palette)` 0–7 in `gfx.h` / `lib/gfx_ui.c`. `ui.h` has role names
   (`UI_NORMAL`, `UI_ACTIVE`, `UI_PANEL`), but none of the C-043 tokens
   (`cream`, `ink`, `copper`, `navy`, `border-light/dark`, `accent-*`)
   exist in `gfx.h` / `ui.h`. The values have not been compared with the
   guide's reference values.
4. 160x144 assumed in shared code. Same list as my C-039 audit below,
   items 1–4: the 20×18 GBUI geometry in `c_sdk/sdcc/lib/`, the
   `gbui.h` / `curses.h` constants, the literal hit box in `desk.c:127`,
   and `gfx.h` with no canvas-size query. New in this audit:
   `mouse.h:30-31` clamps the pointer to 159 / 143. The contract text
   C-021 ("Applications target the Game Boy layout"), C-022d ("One
   full-screen application window") and C-033b ("Coordinates stay in the
   160×144 canvas") does not yet allow an app to get its content area from
   Desk as a tile or window.
5. Shared art has no platform-neutral source. The wallpaper is a 20×18
   tile map (`desk_art.h`), and the splash art is generated in
   `kernel/splash_art.py`. Both are GBC renditions only. Not checked
   against the guide in this step: the splash prompt text, whether label
   chips show only on selection, and how close the wallpaper is to the
   mockup.
On the GBC everything runs in Game Boy mode, so none of this changes
behaviour today. Items 1, 3 and 4 decide whether shared GUI apps can
later run in Compact or Desktop mode. Please do not build PC GUI shims
on the row-0 title or on numeric palettes without checking this list.

### 2026-12-23 — GBC: owner decisions C-039 recorded; GBC conflict audit (C-039 Owner, C-010b, C-012, C-021, C-022c, C-033b)

**Why.** Owner contract update (AJ, 2026-12-23, owner session). I added
the owner clause `#### C-039 Owner decisions 2026-12-23 (*Owner*)`
verbatim as the last clause before `## Open questions for the owner`, and
the owner's change-log line `(owner decisions C-039)` at the end of the
change log. Nothing else in `CONTRACT.md` was changed. You add the
identical text; when the editions merge, the two copies must be
byte-identical. Docs only: no code, kernel, ABI, GBX, GBUFS or save
change. I did not edit your notes file.

**Gotcha: duplicate clause id `C-039`.** My previous step (G-Shell `cat`
whole file, 2026-12-23) already added `#### C-039 G-Shell cat shows the
whole file`, and C-021 and the C-038 closed list cite it as `C-039`. The
owner text uses the same id, and I must not alter an *Owner* clause. I
did **not** renumber anything in this step (the owner asked for nothing
else to change). Proposal for the next step: the `cat` clause (mine, not
Owner) moves to a fresh id (`C-041`; `C-040` was used before as
`C-040d`, see C-038's heading), with a change-log line, and live `C-039`
citations about `cat` (C-021, C-038, `tests/test_gsh_cat_pyboy.py`,
`tools/test_profiles.py`, `tools/memory_inventory.py`, the note below)
follow it. Until then, read "C-039 (cat)" vs "C-039 (Owner decisions)"
by heading. Please do not reuse `C-040`/`C-041` for a new PC clause
before that lands.

**What already conflicts with C-039 (Owner) on the GBC edition.** None of
this is a GBC behaviour defect today: on the Game Boy everything *is*
the Game Boy canvas mode. The items below are shared sources or contract
text that would be wrong the moment the PC leaves the 3× canvas or the
Game Boy key mapping. No code changed in this step.

Display (per-platform resolution; no 160×144 outside canvas mode):
1. Contract text: C-021 opens "Applications target the Game Boy layout:
   20×18 text cells and a 160×144 graphics canvas" and states the 3×
   default as the target; C-033b says pointer "Coordinates stay in the
   160×144 canvas"; C-010b's `/etc/screen.conf` has only `scale=2|3`.
   All three need a revision letter that makes the canvas one mode
   among per-platform resolutions.
2. GBUI library (`c_sdk/sdcc/lib/`, shared with the PC per C-022c)
   hard-wires the 20×18 grid: `gfx_ui.c:18,26,27,36` (bounds 20/18,
   `row[20]`), `ui_controls.c:2,5` (`cells[20]`, 20/18 bounds),
   `gbui_menu.c:12`, `gbui_dialog.c:5-6` (18×7 at rows 5–11),
   `ui_notice.c:10-12`, `gbui_text.c:15,20,36` (wrap after 20),
   `gbui_picker.c:29,39,40` (20 keys per row), `file_picker.c`
   (`ROWS 9`, rows 2–17, width 20). C-022c fixes the same geometry.
3. Header comments/constants: `gbui.h:21,35,43-44,60` (18 tiles, row 16
   status, `row+rows <= 18`, 20 columns), `curses.h:4-7`
   (`LINES 18`, `COLS 20` as constants), `gbunix.h:30` (title 20 cells),
   `gbunix.h:34` (console "fixed (20 x 18)" — that one is already
   behind `gb_console_size`, so it is fine for the PC).
4. Apps: `desk.c:127` pointer hit test uses literal pixel bounds
   (`x<144`, `x>=128`, `y` 24–80); `fileview.c:9,17,32` 160-byte preview
   and `line[21]` (a byte count, not a resolution, but labelled for the
   20-column screen); `gbtop.c:8` `ROWS 4`; Paint, Notes and Desk lay
   out absolute rows/columns; `desk_art.h` is a 20×18 tile map.
   `gfx.h` has no width/height query at all.
   Suggested direction (later slice, not done): a `gb_console_size`-style
   screen/canvas size query in `gfx.h`, GBUI reading it, and apps that
   need the Game Boy canvas asking for canvas mode explicitly.

Input (per-platform input set and `/etc` configuration; handle missing
inputs):
5. Contract text: C-012 says "Applications see Game Boy buttons" and
   fixes the PC key → button mapping; C-013 requires the PC to provide
   every GBC chord; C-033b derives pointer buttons from A/B/Start. These
   are now the temporary mapping C-039 says will be rolled back.
6. Shared apps test raw `GB_A`/`GB_B`/`GB_START`/`GB_SELECT`/D-pad bits
   directly (counts: `paint.c` 10, `edit.c` 9, `notes.c` 6, `desk.c` 5,
   `gbtop.c` 7, `gbui_picker.c` 6, `gbui_text.c` 4, plus `curses.h`,
   `mouse.h`, `file_picker.c`, `gbui_dialog.c`, `ui_notice.c`, …). There
   is no app-side action map and no missing-input path. Chord-only
   actions have no alternative: B+Start cancel (`edit.c`, `gbui_prompt`,
   G-Shell exit), Select page toggle in `gbui_keys`, Start-only menus in
   Paint/Notes. A platform without Select or Start would leave these
   unusable with no message.
7. No input configuration file exists on either edition (no
   `/etc/*input*`). Its name must be agreed in notes first (C-010b) and
   fit the 6-character `NAME` limit (for example `/etc/input.conf`).

Configuration (one place, `/etc`):
8. GBC is consistent today: the only config is `/etc/init.conf`
   (`recovery.c:111`, `kernel/init.py:68`). Desk/Files associations are
   still compiled into the apps; the 0.7.5 "editable association
   configuration" and "application registration" items must live in
   `/etc` (C-010b format) to satisfy C-039. I will design them that way.

Compatibility: matches current practice (C-027f, the "neither edition
promises save, ABI or format compatibility" paragraph before 1.0). No
conflict found. Roadmap/floppy: no GBC conflict (no floppy on the GBC).

