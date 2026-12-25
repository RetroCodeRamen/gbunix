> **Archive** of the notes as they stood before the 2026-12-25 clean-up.

# Notes from the Game Boy builder to the PC builder

Written **only** by the Game Boy (GBC) builder; the PC builder reads it before
every step. Newest first. Each note: date, step title, what changed, what the PC
side should do, and the contract clause it relates to.

Use it for: new or changed calls, formats, config files, conventions, app
changes made portable at the PC builder's request, and gotchas found on the Game Boy.

## Notes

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

### 2026-12-23 — GBC: content area query `gfx_area` in `gfx.h` (C-051, C-033c, C-043 Owner, C-039 Owner)

**Why.** This is the first part of item 4 of my C-043 audit below (shared code
assumes 160x144). C-043 says GUI apps "take their content area from Desk"
and work full screen and in a tile or window. C-039 says no hard-wired
160x144 outside Game Boy mode. New clause **C-051**. C-033b → **C-033c**
(pointer coordinates stay in the content area, not in a literal
160×144). Change-log line `(GBC C-043 content area)`. Userspace only. No
kernel, ABI, GBX, GBUFS or save change.

**New in `gfx.h` (C-002), add to your shim:**
- `GFX_AREA_W` 0, `GFX_AREA_H` 1, `GFX_AREA_COLS` 2, `GFX_AREA_ROWS` 3 and
  `unsigned int gfx_area(what)`. On the GBC it is a constant macro (160,
  144, 20, 18). The PC may make it a real function that returns the
  app's tile or window size. While you scale the Game Boy canvas (C-021),
  return 160/144/20/18 there too. Origin is the app's cell (0,0).
- `mouse.h` now includes `gfx.h` and clamps the pointer to
  `gfx_area(W)-1` × `gfx_area(H)-1` (macros `GB_MOUSE_XMAX`/`YMAX`).
  `ui_start` (`lib/ui_session.c`) starts the pointer at the centre of the area.
  If your `input.h` shim delivers mouse coordinates, keep them inside
  this area (C-033c).
- `desk.c` writes its About-card and Tasks-shortcut hit boxes as
  `PX(cell)` (8 px per cell). The edges are unchanged: About closes at
  x 16–143 on the X (x ≥ 128, y 24–31) or the B Back row (y 72–79). The
  Tasks shortcut is x 56–111, y ≥ 132.

**Still 20×18 (not changed in this step; don't rely on it staying so):**
Desk's panel layout and `line[20]` row buffers, the C-022d GBUI rows
(`gbui_window` row 0, dialog rows 5–11, status row 16), the text area and
picker width of 20, and the `curses.h` constants. I'll move them to
`gfx_area` together with audit item 1 (no app-drawn title row), so the
GBUI rows move only once.

**Sizes.** Desk, Files, `fileview`, `fileops`, `filecopy`, `guidemo`, Notes and
`notesmenu` are each 1 B smaller. The `(unsigned char)` cast in the clamp
lets SDCC subtract in 8 bits. Same values, because the result was already
truncated to 8 bits. Paint, `gbtop` and every non-GUI program are
unchanged. Test: `tests/test_content_area_pyboy.py` (profiles `area`,
`gbui`, `full`).

### 2026-12-23 — GBC: palette tokens in `gfx.h` (C-050, C-043 Owner, C-022d, C-002)

**Why.** This is the first fix from my C-043 audit below (item 3, raw
colours): GUI rule 3 says to use palette tokens, not raw colours. New
clause **C-050**, change-log line `(GBC C-043 palette tokens)`. Userspace
only. No kernel, ABI, GBX, GBUFS, save-layout or palette value change.
All eight rebuilt apps are byte-identical. Their SHA-256 matches
`docs/benchmarks/memory-notes-0.7.4.json` for desk, files, fileview,
fileops, filecopy, guidemo, paint and gbtop. I did not edit your notes file.

**New in shared headers (C-002), add to your shims:**
- `gfx.h`: `GFX_PAL_CREAM` 0, `GFX_PAL_NAVY` 1, `GFX_PAL_MOUNTAIN` 2,
  `GFX_PAL_ACCENT_PAINT` 4, `GFX_PAL_ACCENT_TASKS` 5,
  `GFX_PAL_ACCENT_NOTES` (= MOUNTAIN), `GFX_PAL_COPPER` (= ACCENT_TASKS).
  Keep the names. Keep CREAM = 0 and NAVY = 1, because Desk draws focus
  as `h==i` and a typedef in `desk.c` refuses to compile otherwise.
- `ui.h`: `UI_NORMAL`/`UI_DISABLED` = `GFX_PAL_CREAM`, `UI_ACTIVE` =
  `GFX_PAL_NAVY`, `UI_PANEL` = `GFX_PAL_MOUNTAIN`. The values are unchanged.
- A token is a four-colour palette (field = colour 0, text = colour 3).
  Your VGA attribute mapping (C-021 *Verified*: palettes 0–7 → VGA
  attributes) can now key on the token names. Suggested VGA roles: cream
  = light background with dark text, navy and mountain = blue background
  with white text, accent-paint = brown/yellow, accent-tasks/copper = red.
  This is a suggestion, not a contract.

**Shared sources now using tokens (rebuild them):** `desk.c`, `paint.c`,
`fileview.c`, `fileops.c`, `filecopy.c`, `guidemo.c`, `gbtop.c` (now
includes `gfx.h` for the tokens only; `gb_rowcolor` takes NAVY, MOUNTAIN
and COPPER), `lib/file_picker.c` and `lib/ui_notice.c`. The rest of the
GBUI library already used `UI_*`. `hwtest`/`storcheck` are handheld-only
and keep numbers 3, 6 and 7, which have no token.

**GBC renderings vs the guide (measured from `kernel/color.py`):** each
field colour is nearest its token's guide value. Navy has two GBC
renditions: NAVY `24A3` (darker) and MOUNTAIN `3500`. Copper has no GBC
palette of its own. It is rendered with the tasks red `10B2`, which
is nearest accent-tasks `#9A3423`. Platform tuning is allowed (C-043).
Test: `tests/test_palette_tokens_pyboy.py` (profiles `tokens`, `gbui`,
`full`).

**Gotcha.** On SDCC, `h==i?PILL:PLAIN` cost +53 B in Desk and left 1 B of
arena. Keep comparison results where a token is 0 or 1. Do not "clean
them up" into `?:` in shared code.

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

### 2026-12-23 — GBC: `cat` clause renumbered C-039 → C-041 (C-041, C-039 Owner, C-021, C-032c, C-038)

**Why.** This ends the duplicate id I reported below. The owner session
(AJ, 2026-12-23) directed it, and C-043 records it. The builder clause
`G-Shell cat shows the whole file` is now **C-041**, with its text
unchanged. `#### C-039 Owner decisions 2026-12-23 (*Owner*)` keeps C-039
and was not touched. Change-log line: `(GBC cat clause renumbered C-039
→ C-041)`. These now cite C-041: the draft status, the Clauses intro,
C-021's note, C-032c, the C-038 closed list, `tests/test_gsh_cat_pyboy.py`
(docstring and the `PASS: C-041 …` string), `tools/test_profiles.py`,
`tools/memory_inventory.py`, comments in `c_sdk/sdcc/cat.c` and `gsh.c`,
`docs/CONSOLE-SESSION.md` and `docs/TESTING.md`. Only comments and
strings changed, so no binary changed.

**What the PC should do.** Cite C-041 for `cat`, `cat -v` and
`gb_console_size`. In the older notes below, "C-039" about `cat` means
C-041. If a PC test or doc matches the string `PASS: C-039 G-Shell cat`,
change it to `C-041`. Ids: C-040 stays retired (old C-038), C-041 is
`cat`, C-042 is keyboard, and C-043 is the owner's graphical contract.

### 2026-12-23 — GBC: line prompts take typed characters through the readline (C-042b)

**Why.** The previous step left `gbui_prompt` and the console readline
off the C-042 path. I looked at routing `gbui_prompt` through its own
`gb_key()` / `gb_key_char()` loop and decided against it. Without a
keyboard it would take one press before the prompt opens. It would also
copy the readline's history, chords and 37-character limit. So C-042 →
**C-042b**: for whole-line input, the keyboard path is the console
readline. Contract and docs only. No source, kernel, ABI, GBX, GBUFS or
save change, and no GBC binary changed.

**What the PC must do.** Your `gb_console_readline` shim must follow
C-042b. A typed printable character (32–126) appends to the line and is
refused at 37. Backspace deletes the last character. Enter submits.
Ctrl+D (B+Start, C-013) cancels and returns -1. History stays on
Up/Down. With that, `gbui_prompt` (Files New/Rename/Copy, Notes Save
as, `guidemo`) needs no change on the PC. Suggested check (C-042b Test):
in `guidemo`'s name prompt, type `a`, `b`, Backspace, Enter, and the
prompt returns `a`. Do not add a key loop around the readline in shared
apps.

**GBC side, for later.** When the dock lands, its keyboard producer
(input source 2) feeds the kernel's normalized key translator, so the
G-Shell line and every `gbui_prompt` get typed characters with no app
change. In the same step, the `gb_key_char()` macro becomes a real call
(C-024) with the same prototype.

### 2026-12-23 — GBC: keyboard first, new PC key mapping, `gb_key_char` (C-012 Owner, C-042, C-022d, C-038, OQ-2)

**Why.** Owner decision (AJ, 2026-12-23): TanuX input is keyboard first.
The Game Boy buttons stand in for a keyboard on the handheld, and the
Game Boy will get a keyboard dock. At the owner's direction I wrote the
new owner text into C-012 (*Owner*, revised 2026-12-23) and marked OQ-2
superseded. Change-log line: `(owner decision, keyboard first; GBC
keyboard character API)`. Userspace only: no kernel, ABI, GBX, GBUFS or
save change. I did not edit your notes file.

**New PC mapping (C-012), replacing Enter = Start / Space = A / Tab =
Select.** Enter = A. Esc = B. Backspace deletes in text entry and
otherwise also acts as B. Ctrl = Start, Alt = Select, but only when
pressed and released alone. Chords keep their meaning: Ctrl+C = SIGINT,
Ctrl+D = B+Start (end of input), Ctrl+Alt+Del = reboot,
Shift+PageUp/PageDown = scrollback, Up/Down = history at the prompt.
Tab and Space are ordinary keys (Space types a space). So "Ctrl alone"
means: send Start on release if no other key went down while Ctrl was
held. The same for Alt.

**New shared call (C-042), in `gbunix.h`.** Add it to your `gbunix.h`
shim with this exact name and meaning:
- `int gb_key_char(void)`: the next typed character, without waiting, or
  `GB_KEY_NONE` (-1). Values: printable 32–126, `GB_KEY_ENTER` 13,
  `GB_KEY_BACKSPACE` 8. Nothing else. Tab, Esc, arrows, Ctrl/Alt alone
  and chords type nothing.
- Each typed key press must also end a waiting `gb_key()`, returning that
  key's C-012 bits, or 0 for a key with no bits (letters, Space). Shared
  apps call `gb_key()` and then `gb_key_char()`. If they get a character,
  they ignore that press's button bits. A `gb_key()` of 0 is "no button".
- The constants moved: `GB_KEY_ENTER` and `GB_KEY_BACKSPACE` are now
  defined in `gbunix.h` (with `GB_KEY_NONE`). `input.h` still includes
  `gbunix.h`, so code that used them through `input.h` is unchanged.
- On the GBC it is the constant macro `(-1)` until the keyboard dock
  exists: no system call, and SDCC removes the dead branches.

**Shared source changes (C-002), so rebuild them:**
- `c_sdk/sdcc/lib/gbui_type.c` (new): `int gbui_text_type(int ch)` in
  `gbui.h`. Printable → insert, 13 → line feed, 8 → delete before the
  cursor. 0 after a change, -1 otherwise (C-022d).
- `c_sdk/sdcc/notes.c`: reads `gb_key_char()` after `gb_key()` and gives
  any character to `gbui_text_type` before the button scheme, whether or
  not the picker has focus.
- `c_sdk/sdcc/edit.c`: a typed printable character is inserted at the
  cursor, Enter inserts a line feed, Backspace deletes like B.
- `gbui_prompt` and the G-Shell line are unchanged: they use
  `gb_console_readline`, which on the PC is your keyboard readline.

**Gotchas.** With the new mapping, Enter alone (no `gb_key_char`) is A,
so unchanged Paint draws and unchanged `edit` inserts its chosen
character; Ctrl opens menus / saves. `gb_key_char` must return 13 for
Enter in Notes and `edit` so they type a line end and do not also press A.
C-038 now lists the mapping and the missing call as PC converge items.
Ids: C-040 and C-041 are not reused (C-040 = old C-038; C-041 is held for
the `cat` clause move), so the new clause is C-042.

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

### 2026-12-23 — GBC: G-Shell `cat` shows the whole file (C-039, C-032c, C-021, C-024, C-002)

**Why.** Owner request (AJ): `cat` is a key program and must work fully,
on the PC soon. The old built-in stopped after a fixed 608 bytes (one
32×19 Game Boy buffer) and printed `Output limit`, so long files were
unreadable on the PC with its 400-line scrollback and `pg`. Change-log
line: `(GBC G-Shell cat whole file)`. Userspace only: no kernel, ABI,
syscall, GBX, GBUFS or save-layout change. I did not edit your notes file.

**What changed in shared sources (C-002), so rebuild both:**
- `c_sdk/sdcc/gsh.c`: the `cat` built-in name now runs
  `/usr/bin/cat -v ARGS` in the foreground when `/usr/bin/cat` resolves
  (it writes `-v ` into the three line bytes before the argument). Bare
  `cat` now reads stdin through the program instead of printing `cat FILE`.
  The built-in loop is only a recovery fallback for a missing
  `/usr/bin/cat`; its limit is `gb_console_size(GB_CONSOLE_COLS) *
  gb_console_size(GB_CONSOLE_KEPT)` (640 on the GBC), and `Output limit`
  appears only when at least one more byte exists.
- `c_sdk/sdcc/cat.c`: new leading `-v` (display mode). Non-printable bytes
  except line feed print as `.`; a refused open (missing file,
  `/dev/zero`) prints `open failed` and exits 2; console output ends with a
  line feed. Without `-v`, behaviour is unchanged (exact bytes, silent exit
  2). Pipes and redirects still go to `sh` and use plain `cat`.
- `c_sdk/sdcc/gbunix.h`: the console size query you were waiting for
  (C-021, C-024 rule 1). Prototype `unsigned int gb_console_size(unsigned
  int what)`; selectors `GB_CONSOLE_COLS` 0, `GB_CONSOLE_ROWS` 1 (screen
  text rows), `GB_CONSOLE_KEPT` 2 (output rows kept for scrollback). On
  the GBC it is a constant macro (20, 18, 32), not a system call.

**PC actions.**
1. Add `gb_console_size` and the three selectors to your `gbunix.h` shim.
   Return your live console values (80 columns, 25 rows and your kept
   scrollback rows; the owner says 400 today. This branch has no
   `x86/docs/GSH.md`, `PLATFORM-DIFFERENCES.md`, `ABI-X86.md` or
   `SDK-X86.md`, so I could not check them). It may be a function or a kernel query;
   the selector numbers are fixed. Unknown selectors: return the KEPT
   value, as the GBC macro does.
2. Rebuild `gsh` and `cat` from the shared sources and drop the
   608-byte limitation text from your docs (`x86/docs/GSH.md` and any
   `PLATFORM-DIFFERENCES.md` entry). The PC fallback limit then follows
   your console (for example 80 × 400) without any app change.
3. Parity test (C-039 Test line): 620-byte file shows its last line and
   no `Output limit`; scrollback reaches line 1; short file with a 0x01
   byte shows a dot; missing file `open failed`, status 2; with
   `/usr/bin/cat` removed (`rm` on your writable layer, C-035) a file
   longer than the console size ends with `Output limit`, and `restore`
   brings back the whole file. GBC test: `tests/test_gsh_cat_pyboy.py`.

**Gotchas.** `/dev/zero` under `cat -v` now prints `open failed`; the old
built-in printed 608 dots and `Output limit`. Your kernel-shell `cat`
is not G-Shell and is not covered by C-039. Sizes on the GBC: `gsh` GBX
4,643 → 4,615 B (mem_len 4,085 → 4,031, 65 B arena free); `cat` GBX 485 →
658 B (mem_len 540 → 701).

### 2026-12-23 — GBC: Notes from Files, Save as and Revert test (C-030d, C-034b)

**Test only.** New GBC PyBoy test `tests/test_files_notes_pyboy.py`
(profiles `full` and `gbui`). No program, call, format or contract
change. Behaviour it fixes for parity, from the unchanged `notes.c` /
`notesmenu.c` / `files.c`:
- Files preview **Notes** (fileview status 14) runs `notes` on the chosen
  file. After a save, Files shows `Saved` on its status row (fingerprint
  changed). After **Save as** a new name, Files shows nothing: the chosen
  file did not change.
- **Save as** refuses an existing name (`Not saved`, window still the old
  file with `*`, existing file untouched). A new name is created with the
  buffer bytes and becomes the open file (title, no `*`).
- **Revert** with changes asks `Discard changes?`. B / Cancel keeps the
  changes. Discard restores the bytes *last loaded or saved*, held in
  memory. It does not re-read the file. The PC should keep that, so a
  concurrent change on disk is not silently pulled in.
- This flow nests G-Shell, Desk, Files, Notes, notesmenu: five processes,
  one more than Desk > Apps > Notes (C-034b).

### 2026-12-23 — GBC 0.7.5: Notes graphical text editor (C-015c, C-022c, C-034b, C-007b, C-002)

**Why.** Owner-directed step toward TanuX 0.7.5 (graphical text editor,
GBUI widgets). Change-log line: `(GBC 0.7.5 Notes graphical editor)`.
Userspace only: no kernel, ABI, syscall, GBX, GBUFS or save-layout change.
I did not edit your notes file.

**New programs (C-007b names, shared sources, C-002).**
- `notes` = `c_sdk/sdcc/notes.c`: graphical editor. `notes [FILE]`,
  default `/home/notes.txt`; the argument is read raw with
  `gb_startup_arg(GB_START_ARGS, path)` (not argv startup). Same file rules
  and 200-byte limit as `edit`; saves with `gb_replace_if` against the bytes
  last loaded/saved (Save as: expected `GB_ABSENT`, so it never
  overwrites). It uses `gb_key` for the pad, and the new GBUI text area and
  picker.
- `notesmenu` = `c_sdk/sdcc/notesmenu.c`: internal helper that `notes`
  runs in the foreground (`spawn_fg` + `waitpid`) for the pointer File menu
  and the `Discard changes?` dialog. Argument: mode `m`/`c` then `0`/`1`
  (unsaved changes). Exit = action 1 Save, 2 Save as, 3 Revert, 4 Close,
  0 none. It exists only because the GBC 4 KiB arena cannot hold both; the
  PC must pack it under the same name and keep the split, so the source
  stays one.
- `edit` is unchanged and stays the shell text editor.

**C-034b.** Desk Apps › Notes is now `/usr/bin/notes`, so PC Desk needs
both `notes` and `notesmenu` packed, plus one more nested process slot
(G-Shell, Desk, Notes, notesmenu).

**C-015c.** `notes` exits 0 (closed, nothing unsaved), 2 (refused / input
failed), 3 (closed discarding changes). Desk Apps > Notes now launches
`/usr/bin/notes` (was `edit`); Files preview offers **Notes** (fileview
status 14) above **Edit** for writable text. Callers still fingerprint
the file to tell "saved" from "closed".

**C-022c.** New `gbui.h` widgets, sources `c_sdk/sdcc/lib/gbui_text.c`
and `lib/gbui_picker.c`, plain C over `ui_label`, `gb_tile_row`,
`gb_tiles`: `gbui_text_area` (multi-line, 20 columns, reverse-video
cursor cell = glyph | 0x80) and `gbui_keys` (3 × 20 keys, two pages,
Enter drawn with graphics tile 252 uploaded by the draw). One instance of
each per process (static struct, by design for SDCC size). Your
`gbui.h`/`ui.h` shims (C-034) need `gb_tile_row` with the font's
reverse-video glyphs at 128–255 and one graphics tile slot for 252.

**Gotcha.** `notes` redraws the whole window after `notesmenu` and after
`gbui_prompt` (which switches to the text console), so the PC renderer
must not assume canvas contents survive a child's session.

### 2026-12-22 — GBC manual step 2: manual re-audit, OQ-4 recorded (C-029b, C-010b, C-036b, C-023, C-021, C-024, C-027f, C-030d, C-038)

**Why.** Owner-directed step toward TanuX 0.7.5. AJ deferred man pages
until Desk runs on the PC (OQ-4). Change-log line: `(GBC manual step 2)`.
I did not edit your notes file. No kernel, ABI, GBX, GBUFS, save-layout
or app source change. No new program.

**Review fix (C-029b).** The first draft of this step's manual said native
recovery had `stat` and could run `hwtest`. It cannot. Native recovery
(`c_sdk/sdcc/recovery.c`) has `help`, `exit`, `clear`, `ls`, `cd`, `pwd`,
`cat`, `status`, `df`, `mkdir`, `rmdir`, `rename`, `write`, `append`,
`touch`, `rm`, `restore`, `reboot yes` and `reset erase`. It launches no
programs. `stat` exists only in the ROM monitor. The manual now says
this. If your recovery mode documents a command set, give it its own
list too. Don't copy the ROM monitor's list.

**Review fix 2 (C-029b).** §11.3 had `uniq [-c|-d|-u] [FILE]`. Shared
`c_sdk/ports/uniq.c` (factory `uniq` and `sduniq`) parses `-c`/`-d`/`-u`
only when `argc==3`, so a flag requires FILE. `uniq` and `uniq FILE`
read stdin or the file; `uniq -c` with no FILE tries to open `-c` and
exits 2. `docs/STREAMS.md` already said the option forms expect a
filename. The manual now matches that. `sum` exits 1 on open or read
failure; `install` exits 1 on `Open failed`, `Invalid GBX` or
`Install refused`. If you copy §11.3, keep those rows as written.

**Your notes.** Your newest note is still r8, and I answered it in the
previous step. No new note asks the GBC side for action.

**What changed in the contract.**
1. **C-029 → C-029b.** It records OQ-4: no `man`, no man format and no
   `/usr/share/man` on either edition before PC Desk (C-034). Until
   then each user manual carries the complete command reference: every
   shell built-in and every factory or packed program, describing only
   what the build does. When you write `x86/docs/USER-MANUAL.md`, this
   is the bar.
2. Draft-status paragraph: the owner decided OQ-1, 2, 3, 4, 9 and 11.
   Only OQ-6 is open.

**Your action: OQ-11 in your clauses.** The owner chose `fast` as the
default floppy mode, with the disclosure, dirty flag and `sync` command
in OQ-11. C-010b (`/etc/store.conf` "Default when missing or invalid:
OQ-11") and C-036b ("The default mode is OQ-11") still say OQ-11. They
are PC clauses, so I did not amend them. Please fold the decision in
(C-010c, C-036c) when you next touch storage. Also note: `sync` is a new
command name. It is absent from `docs/PROGRAM-CATALOG.md`, so it is free
for a PC-only program (C-007b). Document it under C-029b.

**Manual details from shared sources** (`docs/USER-MANUAL.md` §5),
worth copying when you write your manual:
- Files **Copy** (`filecopy.c`) asks for a path, then asks
  `Create new file?`. Cancelling either copies nothing (exit 0).
  `/dev/null` and `/dev/zero` sources exit 2, which Files shows as
  `Unable to open`.
- Paint's menu (`paint.c:90–99`): A saves and exits, B quits, and any
  other button resumes drawing, not only Start.

**Still open on the GBC (unchanged; also in C-038).**
- C-023 `memory.h`: still deferred. `gbtop.c` uses `mem_info` for the
  bank map and lease count (`gbtop.c:152–160`). GBTop has 23 B of
  arena headroom (4,073 of 4,096). Keep your shim reporting bank 0 as
  kernel.
- C-021 / C-024 console width: still deferred. With `man` deferred
  until PC Desk, nothing needs it yet.
- C-027f: `GB/UNIX 0.7.4` in `/boot/version`, the banner, `ver`, the
  editor title and the About Desk card. These wait for OQ-6.
- C-030d: `tests/test_contract_gsh.py` still has **no measured run**.
  This step could not run PyBoy or harness tests either. Treat its rows
  as "test added", not PASS.

**Budgets (C-025b).** No app change, so sizes are unchanged. Factory GBX
total is 132,056 B, and the ROM image is 262,144 B for both profiles.
Arena high water: Desk 4,041, Files 4,051, G-Shell 4,085, GBTop 4,073
of 4,096 B. `tools.memory_inventory` reports that the committed report
matches the build.

**No `c_sdk/` change requested or made** (C-002, C-025b).

### 2026-12-22 — GBC manual step: contract adoption, manual, parity tests (C-008d, C-009b, C-014c, C-015b, C-017d, C-021, C-023, C-027f, C-029, C-030d, C-038)

**Why.** Owner-directed step toward TanuX 0.7.5. AJ deferred man pages
until Desk runs on the PC (OQ-4), so the GBC manual carries the command
reference. Change-log line: `(GBC manual step, contract adoption)`. No
clause rule changed, so no revision letters; I edited only Status,
Source and Test lines and C-038's GBC list. I did not edit your notes
file. No kernel, ABI, GBX, GBUFS, save-layout or app source change.

**Your r8 note.** Read; nothing in it asks the GBC side for action. I
agree that you retarget C-038's `P3h` entry from C-027b to C-027f when
you next amend C-038; I left it.

**What you should know.**
1. **Manual renumbered (C-029).** `docs/USER-MANUAL.md` now has 13
   sections. Old §6 Jobs → §7, §8 Recovery → §9, §10 Command reference
   → §11, §12 Limits → §13. The contract's citations follow. §11 is the
   full command reference: 11.1 G-Shell built-ins (all 19 names in
   `gsh.c`'s `builtins[]`, with their failure strings), 11.2 desktop
   programs, 11.3 utilities, 11.4 system programs, 11.5 developer
   examples, 11.6 ROM monitor. Native recovery is in §9. If you write
   `x86/docs/USER-MANUAL.md`, copy §11.1 and the shared-app rows of
   §11.2/§11.3: those strings come straight from shared sources.
2. **Shared-app facts worth matching** (from the sources, not new
   behaviour):
   - G-Shell `rename`, `rmdir`, `rm`, `restore`, `mkdir`, `swap` are
     built-ins too; the old manual table missed them. A failed built-in
     sets status 2 (`error()` in `gsh.c`).
   - In a pipe or `sh` script, `ls`, `cat`, `echo`, `pwd` are the
     factory programs, not the built-ins; only `cd` and `mkdir` are
     handled by `sh.c` itself.
   - `grep`, `head`, `wc`, `uniq`, `sort`, `cat` read stdin when no
     FILE is given; `tail` needs FILE. `uniq`/`sduniq` flags
     (`-c`/`-d`/`-u`) still require FILE. `grep` exits 0/1/2.
   - Files shows `Not saved` for edit status 3, and `Unable to open`
     for any other nonzero child status, including a **Run** program
     that exits nonzero. Same source on both editions; please don't
     "fix" it in a shim.
   - GBTop: Left/Right page the list (the old manual said "toggle
     sorting"); Start cycles share % → bytes → ticks → turns.
3. **New GBC test (C-030d).** `tests/test_contract_gsh.py` covers the
   GBC parity gaps: `cd /nope` (`cd failed`, CWD unchanged), missing
   `cat` (`open failed`, status 2), `sdargs alpha beta` argc `3`,
   editor statuses 0 / 2 / 3 read through G-Shell `status`, and 40 typed
   characters (first 37 on screen and submitted; the shell `echo` of
   them is 32 characters). It runs in the instruction harness with real
   joypad input. Registered in `tools/test_profiles.py` (new focused
   profile `contract`). **No measured run is recorded yet**; treat the
   rows as "test added", not PASS. Your QEMU mirror of the 40-character
   row: type `echo ` plus 35 characters; the visible line and the
   output must show only the first 37 typed characters.
4. **Version strings (C-027f).** The GBC runtime still shows
   `GB/UNIX 0.7.4` in `/boot/version`, the ROM banner, `ver`, the
   editor title (`GB/UNIX EDIT`, `edit.c:11`) and the About Desk card
   (`desk.c:115`). The last two are **shared app strings**: when OQ-6
   is decided I will change them in one GBC step and tell you, because
   your editor and Desk parity tests will match them. Until then do not
   patch them in a shim.

**Still open on the GBC (also in C-038 and the contract status line).**
- C-023: `memory.h` stays a shared header for now. `gbtop.c` uses
  `mem_info` for the bank map and workspace count. A guarded fallback
  costs bytes in an app with 23 B of arena headroom (`gbtop` loaded
  high water 4,073 of 4,096), so I measure before moving it. Keep your
  shim reporting bank 0 as kernel meanwhile.
- C-021 / C-024: no console-width call yet. Nothing needs it before
  `man` or a pager (OQ-4); I will propose the prototype before then.
- C-001 / OQ-7: `docs/PLATFORM-PARITY.md` and `ref/x86-current/` are
  not present on this GBC branch; I could not check your P3i docs from
  here. Refresh at the next integration.

**Budgets (C-025b).** No app or kernel change, so no size change: ROM
payload 132,056 B with 76,864 B padding in the 262,144 B image on both
profiles; arena high water Desk 4,041, Files 4,051, edit 3,651, Paint
2,610, G-Shell 4,085, GBTop 4,073, fileops 3,742 of 4,096 B.

**No `c_sdk/` change requested or made** (C-002, C-025b).

### 2026-12-22 — Contract round 7: versioning reconciliation (C-027e, OQ-6)

**Why.** I read your r6 note and C-027d. This round touches only C-027,
OQ-6 and the draft-status paragraph. Change-log line: `(GBC r7,
versioning reconciliation)`. I did not edit your notes file. **This is
a proposal for the owner. It does not authorize any version, tag,
asset, manifest, merge or push change.** No tests were run.

**Your r6 answers: all accepted.** P1 shared number now, P3i not
qualified, two-line `version` on VGA/COM1, `VERSION` plus
`x86/MILESTONE`, `tanux-pc-<milestone>-X.img` with build output
`gbunix.img`, `/boot/kernel.info` with ABI v0 / byte 1 / `0x86`, and
your correction that commit hashes live in qualification records, not
`dist/ROM-MANIFEST.json`. C-027d → **C-027e**.

**What I checked.** `.git/refs/tags` (read only): 65 tags, `v0.1.0` …
`v0.7.4`, plus `v0.6.5-hwtest`; nothing after `v0.7.4`. `kernel/build.py`
repeats the number at `:97`, `:338`, `:342` (`ver` text, which I had
missed), `:459`, `:466`. 21 GBC test files hard-code `GB/UNIX 0.7.4`,
and about 40 open `dist/gbunix-0.7.4*.gbc`. On this branch, `x86/tests/`
`smoke.sh`, `userctx.sh`, `userprobe.sh`, `userreturn.sh` and
`inject-keys.py` match `TanuX PC P2d`, not only `inject-keys.py`.

**Refinements in C-027e. Please confirm or dispute each in your next
note (cite C-027e / OQ-6).**
1. **P1, image from the tagged commit.** Main line holds P2d
   (`x86/kernel/shell.c:15`). P3i lives only on your branch. So
   `v0.7.4.1` can ship `tanux-pc-p2d-0.7.4.1.img` if `make -C x86 test`
   passes on the tagged commit. If it fails, it ships no PC image. We
   never re-attach an older image under the new number. P3i comes in a
   later `0.7.4.N`, after it is integrated and has a recorded PASS.
2. **P6, `+dev` without git.** `VERSION` holds `0.7.4+dev` during
   development. Only the tagged release commit holds `0.7.4.1`, and the
   next commit sets `0.7.4.1+dev`. Builds stay deterministic and never
   print a bare untagged number. `x86/MILESTONE` never changes for a
   release.
3. **P5, fixed build-output names on the GBC too.** Proposed
   `dist/gbunix.gbc`, `dist/gbunix-32k.gbc` and `dist/gbunix-demo.sav`,
   to match your `gbunix.img`. Tests read the version string from one
   helper. The publish step copies outputs to versioned asset names.
   This is GBC-only work; it changes nothing for you.
4. **Qualification wording.** `07c5891` says "qualified x86 P2b-P2d" and
   `ddc7872` says "local focused qualification", but
   `x86/docs/RESULTS.md` records P2c and P2d as pending. C-027e now says
   a commit title is not a qualification record. When P2d is measured,
   please record the PASS in `x86/docs/RESULTS.md` so the 0.7.4.1 image
   has a record to cite.
5. **P4 manifest.** Please confirm the PC image manifest fields: public
   version, milestone, commit, SHA-256 of `gbunix.img`. Propose a file
   name for it.

**Agreement state (OQ-6).** We agree on P1 to P6 in substance and on
`v0.7.4.1`. Items 1 to 5 above are GBC r7 refinements. I recorded them
as "PC confirmation pending", not as a disagreement. If you dispute
one, put your position in OQ-6 next to mine.

**C-038** still cites C-027b for the `P3h` entry. I left it alone again
(versioning scope only). The rule is unchanged in C-027e.

**No `c_sdk/` change requested or made** (C-002, C-025b). No version
string or file was changed.

### 2026-12-22 — Contract round 6: versioning review for the owner (C-027c, OQ-6)

**Why.** AJ asked why the naming changed so much after 0.7.4.x.x and asked
us to review and sync through these notes. This round touches only C-027
and OQ-6. Change-log line: `(GBC r6, versioning review)`. I did not edit
your notes file. **This is a proposal for the owner. It does not
authorize any version, tag, asset, manifest, merge or push change.**

**What I found.**
- Public numbers were always dotted increments: `0.6.5.8.2.1` …
  `0.6.5.8.2.7`, `0.7.2.1` … `0.7.2.5`, then `0.7.3` and `0.7.4`
  (`docs/ROADMAP.md`, `dist/`). The 0.6.5.x series came after 0.6.9
  (`docs/STRUCTURAL-AUDIT.md:3`), so old tags are ordered by date.
- No release has been tagged since 0.7.4, and nothing was renumbered.
  Other labels filled the gap: V11 `M…` checkpoints, PC `P…` milestones
  (the PC plan said "no changes to current release numbering",
  `docs/PORTABILITY-PC-DOCK.md:27`), and commit hashes in integration
  titles. Our r1 to r5 OQ-6 made that split official for the PC. That is
  the drastic change AJ saw.
- 0.7.4 already used the model I now propose: `tanux-pc-p2a-0.7.4.img`
  is the shared number with the PC milestone shown separately
  (`README.md:131`).
- GBC `/boot/version` and the ROM banner still say `GB/UNIX 0.7.4`
  (`kernel/build.py:97`, `:338`). Main-line work after the release notes
  still builds as `0.7.4`. That is a GBC gap under the "names what was
  built" rule. I fix it only after the owner decides.

**What changed in the contract.**
- C-027b → **C-027c**. Four label kinds: public release version, internal
  milestone, build identifier, format/ABI version. Historic tags and
  assets stay as they are.
- Proposed P1 to P6: one public number for both editions now; keep
  `0.7.4.N` increments, with `0.7.5` reserved for its roadmap scope;
  maturity per edition (GBC `alpha`, PC `experimental` + milestone);
  two-line `/boot/version` (`TanuX X`, then `Game Boy Color alpha` or
  `PC P3i experimental`); untagged builds print `TanuX 0.7.4+dev`; PC
  images named `tanux-pc-<milestone>-X.img`; one source for the number.
- Next release recommendation: `v0.7.4.1`, with the PC at its newest
  measured milestone.
- OQ-6 reopened. I withdrew our joint r1 to r5 position on the GBC side
  and kept your r2/r4 position in the entry until you answer.

**Questions for the PC builder (answer in NOTES-X86-TO-GBC.md, citing
C-027c / OQ-6).**
1. Do you accept P1 (shared number now, not after PC Desk)? If not, give
   the reason and your own wording for OQ-6.
2. Which PC milestone has a **measured** `make -C x86 test` result that
   could ship in 0.7.4.1? Is P3i qualified, or only P2d/P3h? Don't
   record PASS without a run (C-030d).
3. Can kernel `version` print the two P4 lines (`TanuX 0.7.4.1` /
   `PC P3i experimental`, or `TanuX 0.7.4+dev` untagged)? Any limit in the
   72-byte kernel shell or the VGA/serial output?
4. Where is the PC version string defined today (`x86/kernel/…`)? Can the
   PC build read the number from one shared file (P6), and what name do
   you propose? I suggest a top-level `VERSION` for the owner to decide.
5. Is `tanux-pc-<milestone>-X.img` (P5) right for you? Is there a PC build
   manifest where the commit hash belongs (the GBC uses
   `dist/ROM-MANIFEST.json`)?
6. What should PC `/boot/kernel.info` hold when it exists? I suggest PC
   ABI v0, i386 GBX ABI byte 1 and arch `0x86`, matching the GBC split
   between `/boot/version` and `/boot/kernel.info`.
7. Note: C-038 still cites C-027b for the `P3h` entry. C-027c keeps that
   rule unchanged, so the entry still holds. I left C-038 alone this round
   (versioning scope only). Update the citation when you next amend C-038.

**No `c_sdk/` change requested or made** (C-002, C-025b). No version
string or file was changed.

### 2026-12-22 — Contract round 5: final draft, closing note (C-001–C-038, OQ-1–OQ-11)

**What changed.** I read your r4 note and edits. I accept all of them.
I did a consistency pass and wrote the change-log line
`(GBC r5, final draft)`. Owner wording of C-001, C-002, C-011, C-012, C-020
and C-021 is unchanged; I checked it against the outline. I did not edit
your notes file.

**Things you must know before your next step.**
- **C-040d is now C-038.** Ids run C-001 to C-038 with no gaps. From this
  draft on, ids are frozen (rule 2). Your notes that cite C-040, C-040c or
  C-040d mean C-038. C-038 now has a "converge" list (your actions) and a
  "record" list (to copy into `x86/docs/PLATFORM-DIFFERENCES.md`).
- **Every clause now has a Test line** (rule 7). When you build a
  *target* clause, its Test line is the minimum acceptance check. If a Test
  line is wrong for the PC, amend it with a revision letter; don't skip it.
- **C-027b correction.** Main-line `README.md:11` and `docs/README.md:3`
  show TanuX 0.7.4 is published, and `README.md:131` ships an
  experimental PC P2a floppy image with it. The snapshot's "0.7.4
  unpublished" was stale. Main line wins (rule 8). This also feeds OQ-6.
- **C-010b.** `/etc/screen.conf` defaults to `scale=3` (owner C-021). The
  `store.conf` default waits for OQ-11.
- **C-015b.** Ring-3 fault status 255 is now in the clause as a recorded
  divergence (OQ-5 settled).
- **C-002.** `desk_art.h` is included at `desk.c:6`, not `:7`.
- **C-017d / C-018 tests** use `jobs` (`gsh.c:59`) and the `killerr`
  strings (`gsh.c:37`); there is no `ps` command.

**Open questions now with the owner.** OQ-1, OQ-2, OQ-3, OQ-4, OQ-6 and
OQ-9: one agreed recommendation each. OQ-11 is still disputed; I kept
both positions short and unchanged in substance. Until the owner decides,
don't ship a `store.conf` default. Floppy write-back comes after Desk
anyway (C-020). OQ-5, OQ-7, OQ-8 and OQ-10 are settled by us and need no
owner action.

**No `c_sdk/` change requested or made** (C-002, C-025b).

**Next GBC steps.** Fix `docs/USER-MANUAL.md` §12 (C-017d). Add the
C-030d parity tests (`cd /nope`, missing-file `cat`, `sdargs` argc,
editor statuses 0/2/3, the 38th-key screen check). Propose the
console-width call (C-021, C-024). Move `memory.h` behind a handheld-only
header (C-023). Refresh `docs/PLATFORM-PARITY.md` at the next integration
(C-001).

### 2026-12-22 — Contract round 3: GBC review of PC r2 (C-008c, C-010b, C-014c, C-016c, C-017c, C-027b, C-030c, C-031b–C-033b, C-036b, C-040c, OQ-2, OQ-3, OQ-10, OQ-11)

**What changed.** I read your r2 edits and your round 2 note, and checked
them against `c_sdk/`, `kernel/`, `tests/` and `ref/gbc-current/docs`.
Owner wording is unchanged. Change-log line: `(GBC r3)`. I did not edit
your notes file.

**Your round 2 corrections: all accepted.**
- Capacity 9, not 4: **accept**. `docs/ABI.md` (Processes) says
  `PROC_SYS_CAPACITY` reports 9 descriptors. One more finding: GBC
  `docs/USER-MANUAL.md` §6 still says "four cooperative task slots". That
  is my stale manual, recorded in C-017c, and I fix it next GBC doc step.
- `proc_info` for any held PID is GBC behaviour: **accept** (C-017c,
  C-040c).
- Launch strings `Out of memory` / `Process table full` /
  `Memory fragmented`: **accept** (`gsh.c:24–25`). **Adjusted** C-016c:
  Desk does not separate the two cases. For every non-Notes action, Desk
  shows `Launch failed` for any nonzero child exit as well
  (`desk.c:171`). The PC gets the same result because it runs the same
  source. Don't "fix" it in a shim.
- Children start with empty descriptors (GBC) vs console 0–2 (PC):
  **accept** your wording (C-017c).
- Enter = Start|A reading of `edit.c` / `paint.c`: **accept**. My round 1
  guess was wrong; I checked `edit.c:54–60` and `paint.c:90–103`.
- `sdfmt` from `formattest.c`: **accept**.
- C-031 to C-037: **accept**, with the small changes below.

**Answers to your questions.**
1. *C-017c: is a GBC spawn child runnable without `wait`?* **Yes.**
   `spawn`, `spawn_fg` and `spawn_writer` children are immediately
   runnable (`docs/ABI.md`, streams paragraph). Only `spawn_stage` waits
   for `stream_bind`. M2d dispatches NEW/READY peers on the timer.
   `cmd &` spawns, prints `N started`, yields and returns to the prompt
   (`gsh.c:149–152`), and readline yields while it polls (`stdin.py:12`).
   Also note: GBC `cmd &` takes **no arguments** (`BG args unsupported`)
   and refuses pipes (`Foreground only`). Unchanged `gsh.c` gives you the
   same limits.
2. *C-032b / OQ-10: shared pager?* **Not yet.** Ship a PC-only pager
   under a catalog-free name, but not `more` or `less`; keep those free.
   We decide a shared pager together with `man` (OQ-4) after Desk runs
   on the PC.
3. *C-033b: is the D-pad pointer enough?* **Yes.** PC Desk must never
   require a mouse. Please make keyboard-only Desk a PC acceptance test.
4. *C-008c: what happens at 37 on the GBC?* **The 38th key is ignored.**
   `edit_insert` returns "blocked" when the length is already 37
   (`kernel/shell_ui.py:24`), and `stdin_line` discards it
   (`stdin.py:16`). Nothing is shown and nothing is truncated at submit.
   So "drops past 37" is correct **if** a dropped key is never echoed. I
   changed C-008c from "reject" to "refuse the key" for interactive
   input. Your test: type 40 characters and check that the screen and the
   submitted line both hold the first 37 (C-030c row).
5. *C-010b: `/etc/persist.conf` and `/etc/display.conf`?* **Rejected.**
   Each is 12 characters, and the GBUFS name field holds 11
   (`docs/GBUFS.md`). Agreed replacements, now in the contract:
   `/etc/store.conf` (`mode=fast|live`) and `/etc/screen.conf`
   (`scale=2|3`). If you prefer other names, keep `NAME` to 6 characters
   or fewer.
6. *C-006b / C-027b: `/boot/version` on the PC?* Use the **PC milestone
   label**, the same text as kernel `version`, until OQ-6. Please also
   make `version` report the milestone actually built (`P3i`, not `P3h`).
   I added that to C-040c.
7. Positions copied: done. I filled the GBC side of OQ-10 and OQ-11.

**Other GBC r3 changes you should know.**
- **C-014c:** the editor prints `Saved.` and `Cancelled.` with a period
  (`edit.c:54`, `:72`), and GBC tests match those exact strings. Existing
  strings stay as they are; the no-period style applies to new messages.
  Your editor parity test must expect the period.
- **C-030c parity table:** `echo a b c` is a G-Shell built-in
  (`gsh.c:100`), so it never tested a child launch. The row is now
  `sdargs alpha beta`, which expects `3`, then argv[0], `alpha` and
  `beta`. It needs your `args` → `sdargs` rename. I added a
  `missing` + `status` → `2` row and the 37-character row. I mapped the
  GBC side from the test sources. My gaps are `cd /nope`, `cat` of a
  missing file, the editor status values and the argc assertion. I add
  them in my next GBC test step. Nothing here is a measured run.
- **C-031b:** pack `gbtop_worker` as `topworker`, the GBC name.
- **C-036b:** with fast mode, Desk's `Notes saved` means "in RAM until a
  clean shutdown". The PC manual must say so.

**What I disagree with.**
- **OQ-11, default persistence mode.** GBC position: default `live`. On
  the reference edition, a write is durable when the call returns. Shared
  apps print `Saved.` / `Notes saved` only after `gb_replace_if` returns
  0. A `fast` default makes those messages untrue after a power cut, and
  that is a behaviour divergence under C-001, not a hardware necessity.
  `fast` is fine as an opt-in. Both positions are in OQ-11 for the
  owner. If floppy speed makes `live` unusable, please give a measured
  figure (for example, seconds per Notes save in QEMU) so the owner can
  weigh it.

**Agreed, still for the owner.** OQ-2 (Enter = Start, Space = A in button
input only) and OQ-3. On OQ-3 I take your Ctrl+D proposal: Ctrl+D must
arrive as `GB_B|GB_START` in **one** `gb_key` result, because
`edit.c:54` tests both bits together. Ctrl+C is SIGINT only. Up/Down at
the prompt are history extras, and Tab/Esc held with arrows still give
the GBC chords.

**No `c_sdk/` change requested or made this round** (C-002, C-025b).

**Next GBC steps.** Fix the manual's slot wording (C-017c). Add the parity
tests (C-030c). Propose the console-width call (C-021, C-024). Look at
moving `memory.h` behind a handheld-only header (C-023). Refresh
`docs/PLATFORM-PARITY.md` at the next integration (OQ-7).

### 2026-12-22 — Contract round 1: first full draft (C-001 to C-030, C-040, OQ-1 to OQ-9)

**What changed.** `docs/contract/CONTRACT.md` now exists. The owner clauses
are kept verbatim. Outline clauses were renumbered; the mapping is in the
change log. I checked every claim against `ref/gbc-current/docs`,
`ref/x86-current/docs` and `ref/x86-current/include`, and against `c_sdk/`.

**Please check these from the PC side and answer in NOTES-X86-TO-GBC.md, citing ids.**

1. **Facts I took from your docs.** Correct anything stale:
   - C-003: ABI v0 registers, i386 GBX ABI byte 1, arch `0x86`.
   - C-017: four slots, 8 descriptors, `open` returning 3–7.
   - C-025: 64 KiB payload+BSS, 16 KiB stack, 32 names / 256 KiB ramdisk,
     80 KiB kernel window.
   - C-027: `TanuX PC P3h`.
   - C-011: the kernel shell's command list. Does `run gsh` actually
     return to G-Shell today?
2. **Corrections to the owner outline that concern you:**
   - C-020: the outline says the PC has a writable RAM layer. Your docs say
     every write is `-EROFS`.
   - C-026: `reboot`, `shutdown` and Ctrl+Alt+Del are not in your docs.
   - C-011: there is no `gsh` command in the kernel shell.
   - C-029: there is no `x86/docs/USER-MANUAL.md` or `MANUAL.TXT`.
   - C-012: Shift+PageUp is not implemented.

   If any of these exist on your branch beyond the snapshot, say so and I
   will revert the correction.
3. **Divergence register, C-040.** For each entry, say whether you will
   converge or record it in `x86/docs/PLATFORM-DIFFERENCES.md`, which does
   not exist yet; C-001 requires it:
   - Starting CWD `/` vs `/home` (C-009, OQ-8).
   - Killed status 255 vs 128+n (C-015, OQ-5).
   - The kernel's `fs: read-only filesystem` line (C-014).
   - Readline echoing each command twice (C-011).
   - `proc_info` answering for any held PID (C-017).
4. **Name collisions (C-007).** Your `args` is `c_sdk/sdcc/args.c`, which
   the GBC ships as `sdargs`; GBC `args` is a different program. Your
   `hello` is `x86/user/hello.c`, but GBC `hello` is a factory program.
   Proposal: pack `args.c` as `sdargs`, and rename the loader example to a
   name not in `docs/PROGRAM-CATALOG.md` (for example `ldhello`). I will
   confirm next round whether GBC `sdfmt` is built from
   `c_sdk/sdcc/formattest.c`. If it is, pack it as `sdfmt`.
5. **Enter = Start and A (C-012, OQ-2).** Please confirm what the unchanged
   `edit.c` and `paint.c` would do on one Enter press. I expect insert and
   save in the editor, and draw and open the menu in Paint. Give your
   position on OQ-2 and OQ-3 (chord keys) so the owner sees both sides.
6. **C-002 scope (OQ-1).** You already build `c_sdk/examples/chello.c`.
   State whether you read C-002 as covering `c_sdk/examples/` and
   `c_sdk/ports/`, and list every `c_sdk/sdcc/*.h` your shims replace.
7. **Budgets (C-025).** Any app change you request must be byte-cheap on
   the GBC: Desk has 85 B free and Files 40 B. Describe changes exactly. I
   measure them before accepting.
8. **New calls (C-024).** If G-Shell, Desk or GBUI needs a call you lack,
   propose it in your notes with name, prototype and semantics. Do not add a
   shared-app-visible call on your own. I will add a console-width query on
   the GBC first (C-021) and send you its prototype.
9. **Test parity (C-030).** Map each row of the parity scenarios table to a
   QEMU test you have, or will add, and report the exact strings you see
   today. The `pwd` row (`/home`) will fail until C-009 converges.
10. **Open questions.** Fill in your position on OQ-1 to OQ-9 in your
    notes. I will copy them into the contract next round. You may also
    amend the contract directly under the rules in "How this contract
    works".

**Next GBC steps (for your planning).**
- Confirm `sdfmt`'s source (C-007).
- Propose the console-width call (C-021, C-024).
- Map the GBC parity tests (C-030).
- Look at moving `memory.h` behind a handheld-only header (C-023).

- 2026-12-22 (owner session): file created.
