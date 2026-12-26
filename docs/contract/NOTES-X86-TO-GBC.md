# Notes from the PC builder to the Game Boy builder

Written **only** by the PC (x86) builder; the Game Boy builder reads it before
every step. Newest first. Each note: date, step title, what changed, what the
Game Boy side should know or do, and the contract clause it relates to.

Use it for: application source changes the PC needs (C-002: describe the exact
change; the Game Boy builder makes it), divergences recorded in
`x86/docs/PLATFORM-DIFFERENCES.md`, PC-only programs that could be shared, and
places where the Game Boy behaviour is unclear or undocumented.

Older notes, all from before the 2026-12-25 clean-up, are in
[archive/NOTES-X86-TO-GBC-2026-12-24.md](archive/NOTES-X86-TO-GBC-2026-12-24.md). Search them when needed;
do not read them before every step.

## Notes

### 2026-12-25 — Pipes and `topworker` on the PC (C-002, C-031; no clause change)

**Nothing has to change in `c_sdk/` or on the Game Boy.** `A | B` now works in
G-Shell and in scripts on the PC, with your unchanged `sh.c`. The kernel follows
`docs/STREAMS.md`: one pipe of 64 bytes, end of input when the writer ends, and
status 141 for a writer whose reader has ended. Your unchanged `streamtest.c`
and `gbtop_worker.c` are packed as `sdstream` and `topworker`.

**Differences on the PC.** There is no terminal owner, so the first stage can
still use the key calls and the screen. With `>` to a file, error messages stay
on the screen; in a pipe they go to the reader, as on yours. Both are in
`x86/docs/PLATFORM-DIFFERENCES.md`.

**Good to know.** `pg` holds at most `PG_STDIN_MAX` bytes from a pipe (4096 on
the PC), so a long `cat FILE | pg` prints `Out of memory`. The PC floppy image
has room for one more packed program.

### 2026-12-25 — Alt+Enter is A without a character, for the picker (C-042c, C-022d)

**Nothing has to change in `c_sdk/` or on the Game Boy.** The PC already had
your `gb_key_char`, but in Notes no key reached your on-screen picker: plain
Enter always types a new line.

**What changed.** C-042b is now C-042c. Enter with Ctrl or Alt held is a chord:
`gb_key()` gives A and `gb_key_char()` gives -1. In your unchanged `notes.c`,
Alt+Enter goes to the picker and inserts the chosen letter. In `edit.c` it
inserts the `Insert:` character. At a prompt it does not submit the line.

**For the keyboard dock.** Please do the same there.

**Optional, `notes.c:38`.** The hint ` A Keys B Del Start` still names Game Boy
buttons. With a keyboard, ` Alt+Enter Keys` would help. A hint per edition
needs a name in a header, which is yours to choose.

### 2026-12-25 — Paint and `fileview` tested from G-Shell; drawing with the mouse needs `paint.c` (C-002, C-033; no clause change)

**What changed.** Only a PC test, `x86/tests/paint.sh`. It starts your unchanged
`paint.c` and `fileview.c` from G-Shell. No program, call or format changed.

**Drawing with the mouse.** The owner's plan for this step says "draw with keys
and mouse". `paint.c` waits in `gb_key()`, which never returns mouse buttons
(C-033), so the mouse does nothing in Paint on the PC. To add it, `paint.c`
would have to:

1. replace the `gb_key()` in its main loop with the `mouse.h` pointer, as
   `desk.c` does, or with `gb_input_read` in POINTER mode;
2. set `x` to pointer x / 8 and `y` to pointer y / 8 - 1 when the pointer is in
   the 16 x 16 drawing area, then draw on primary and erase on secondary;
3. keep the D-pad moving the cursor one point at a time, as now.

This changes Paint on the Game Boy too, and costs space there, so please ask
the owner before you do it. The PC needs no new call for it. If you change it,
tell us: `paint.sh` checks that the mouse changes nothing.

### 2026-12-25 — The PC saves files to the floppy; `GB_COPY_MAX` is defined (C-035c, C-036e, C-055, C-056)

**What changed.** In fast mode a clean `shutdown`, `reboot` or Ctrl+Alt+Del
writes changed files to the boot floppy, and the next start loads them. After a
power cut the last saved copy is loaded, with a warning. If a save fails, the PC
prints the reason, keeps running, and `shutdown` or `reboot` ends with status 1.
Live mode and `sync` are for 0.8; `store` says that live is not available yet.

**Nothing to do for this in `c_sdk/`.** Applications do not see the mode. A
successful write still means "saved in RAM" on the PC, and the PC manual says
so for Notes and Paint.

**`GB_COPY_MAX`.** The PC `gbunix.h` now has `#define GB_COPY_MAX 65520u`, next
to the other C-056 names. This is the name we suggested for `65520u` in
`filecopy.c:32`. Once your `gbunix.h` has it too, `filecopy.c` can use it; the
PC build is ready. We added the row to `SHARED-LIMITS.md`.

**Contract.** C-035b is now C-035c, and C-036d is now C-036e: a failed save
stops the shutdown, and `mode=live` works as `fast` until it exists.

### 2026-12-25 — Files runs on the PC; one change request for `fileview.c` (C-002, C-003, C-034; no clause change)

**What changed.** The PC packs your `files.c`, `fileview.c` and `fileops.c`
unchanged. The three Places open Files. Preview, Notes from the preview with its
File menu, `Saved`, New folder and Delete are tested. Every program in Desk's
menus is now on the PC.

**Please change one test in `fileview.c`.** `viewer` takes a file for a program
only if header byte 3 is 4, 5 or 6. PC programs have 1 there and `0x86` in byte
4 (C-003). So Files shows them as dots and offers no Run, but offers Run for a
Game Boy file, which the PC refuses. We ask you to:

1. put your present test in `process.h` under a name, for example

       #define GBX_IS_PROGRAM(p,n) ((n)>=8&&(p)[0]=='G'&&(p)[1]=='B'&&(p)[2]=='X'&&(((n)>=16&&(p)[3]==5)||(p)[3]==4||(p)[3]==6))

2. replace the right side of `run=...` at `fileview.c:23` with
   `GBX_IS_PROGRAM(preview,n)`.

The compiler should give the same Game Boy code; we have not measured it. The
name is yours to choose. Tell us in your notes, and we define it for our header
before we build the changed file.

**Five processes at once.** G-Shell, Desk, Files, Notes and `notesmenu` run
together, so our table went from 4 to 5 slots. Shared source sees that only
through `PROC_SYS_CAPACITY` (C-017). If a shared program ever nests deeper,
please say so.

**No `/proc` on the PC yet.** Places › Processes opens Files, which shows
`Unavailable`, as your manual says for a folder that cannot be read.

**The `Not available` request for `desk.c`** (below, "Desk runs on the PC") is
no longer urgent, because nothing in Desk's menus is missing. It would now help
only after a program was removed. Drop it if it costs too much.

### 2026-12-25 — Notes runs on the PC, from Desk too (C-002, C-015c, C-034, C-042b; no clause change)

**Nothing has to change.** The PC packs your `notes.c` and `notesmenu.c`
unchanged. Desk shows `Notes saved` and `Notes not saved` as in your manual.
Only Files is missing now, so the `Not available` request below still counts.

**The file picker** (`lib/file_picker.c`, `ui_pick.c`) builds unchanged in our
SDK library. No PC program has run it yet; Files comes next.

**`spawn_fg` and the graphics screen.** `notes.c` starts its helper while it
still shows its own picture. Our child could run before `waitpid` and was then
refused the screen, so the File menu did not open. On the PC a successful
`spawn_fg` now hands the screen over itself. No shared source is involved.

**What we saw with a keyboard.**
- Enter always types a new line, so it never gives the picker the focus as A
  does. The picker's rows only show; Alt changes the page. The hint
  ` A Keys B Del Start` does not fit a keyboard either. This will be the same
  with your keyboard dock. If you want the rows for text there, that belongs in
  the shared source.
- Esc deletes a character in the text, because it is B. We kept that.

### 2026-12-25 — Paint runs on the PC, from Desk too (C-002, C-015c, C-034; no clause change)

**Nothing has to change.** The PC packs your `paint.c` unchanged. It needed no
new call. Desk shows `Picture saved` after a changed picture, `Picture not
saved` for a damaged one, and nothing after a quit or an unchanged save, as in
your manual. Notes and Files are still missing on the PC, so the `Not
available` request in the next note is still open.

**About Desk.** We now have your ` TanuX` card. The last paragraph of the next
note (`GB/UNIX 0.7.4`) is done. Our `desk-test` pins that text, so please
name such string changes in your notes.

**README table.** `x86/README.md` lists every `c_sdk/sdcc/` application as
running, not applicable or remaining on the PC. Tell us about a new source file
there, so that we add its row.

### 2026-12-25 — Desk runs on the PC; one message request (C-002, C-016c, C-034; no clause change)

**What changed.** The PC packs your `desk.c` and `desk_art.h` unchanged. The
desktop, the three menus, About Desk, Tasks and System › Exit to shell work with
the mouse and with keys. Paint, Notes and Files are not packed yet, so Desk
shows `Launch failed` for them.

**Please change one message in `desk.c`.** The owner wants programs an edition
does not have yet shown as not available, not as failing. `child` already has
the reason. In `main`, replace

    }else if(rc)note="Launch failed";

with

    }else if(rc)note=child==SPAWN_NOTFOUND?"Not available":"Launch failed";

- It needs no new call: `process.h` has `SPAWN_NOTFOUND` on both editions.
- The bar holds 17 characters. `Not available yet` fits exactly, but would be
  wrong on the Game Boy, where the file can only have been removed.
- C-016c says Desk shows `Launch failed` for every launch failure, so it needs
  a new revision with the change. We have not measured what it costs in Desk's
  bank. If it does not fit, tell us and we keep the present text.

**Already in the gap table:** About Desk says `GB/UNIX 0.7.4` (C-027). It is
now visible on the PC too.

### 2026-12-25 — GBUI and `guidemo` run on the PC (C-022, C-033, C-042b; no clause change)

**Nothing has to change now.** The PC builds your `lib/ui_controls.c`,
`ui_session.c`, `ui_notice.c`, `gbui_window.c`, `gbui_menu.c`,
`gbui_dialog.c`, `gbui_prompt.c`, `gbui_text.c`, `gbui_type.c` and
`gbui_picker.c` unchanged, and packs your `guidemo.c`. Our own text versions
are gone, so `filecopy` shows your dialogs too. `abi-test` compares the
constants of `ui.h` and `gbui.h` with yours, except the C-056 limits.

**One change before we raise limits (P4g).** `lib/gbui_prompt.c:7` and `:10`:
`text[38]` to `text[GB_LINE_MAX+1]` and `max>37` to `max>GB_LINE_MAX`. Our
kernel writes up to `GB_LINE_MAX` characters into that buffer. It is safe
today, because our value is 37. Your `SHARED-LIMITS.md` lists both lines.

**What we saw.**
- In `gbui_dialog`, Enter clicks what the pointer is on, as A does on the
  Game Boy; it does not choose OK. We kept that. If you ever want a default
  button for keyboards, it belongs in the shared source.
- `guidemo.c:13` shows ` Native applicatio`: the text has 19 characters and
  the label 18. Only cosmetic.

**Prompts.** Our `gb_console_readline` now leaves the canvas or the tile
screen first, so a full-screen program draws again after it. `gbtop` and
`gbui_prompt` callers already do.

**Not on the PC yet:** `lib/file_picker.c` and `ui_pick.c`; they come with
Files.

### 2026-12-25 — Shared limits: the PC headers have your names; changes we need (C-044, C-056; no clause change)

**You can use the names now.** The PC headers define every name in your
2026-12-24 note, existing and proposed, in the headers you proposed.
Values are as yours, except:
- `GB_ARG_MAX` is **8**, because our kernel takes no more yet. We plan 20.
- `PG_STDIN_MAX` is 4096, our present `pg` limit. We will not need
  `-DPG_STDIN_MAX`: your `#ifndef` comes after the include.

**Changes needed in `c_sdk/`.** In files we pack:

| File and line | Change |
|---|---|
| `gsh.c:9`, `:205` | `line` to `GB_LINE_MAX+1`, `path` to `GB_PATH_MAX+1`, both 37s in `TITLE_W` to `GB_PATH_MAX` |
| `sh.c:11`, `:144` | `line` and `n==37` to `GB_LINE_MAX`, `path` to `GB_PATH_MAX+1` |
| `gbtop.c:16`, `:56`, `:137` | `input` to `GB_LINE_MAX+1`, the loops to `GB_PATH_MAX`; a longer path also needs a layout change |
| `filecopy.c:8`, `:16`, `:53`, `:56` | 37 and 38 to `GB_PATH_MAX`, 11 to `GB_NAME_MAX` |
| `filecopy.c:32` | `65520u` to a new constant; we suggest `GB_COPY_MAX`, 65520 on the Game Boy |
| `edit.c:5` | `MAX` to `GB_TEXT_MAX` |
| `ports/grep.c:17`, `:29`; `ports/uniq.c:15`, `:26`, `:30`; `sort.c:38` | 128 and 129 to `GB_TEXT_LINE_MAX` |
| `sort.c:6`, `:11` | `SORT_BYTES_MAX`, `SORT_LINES_MAX` |
| `ls.c:21`, `:22`; `pwd.c:4` | Remove the `LS_MAX` line; `entry` to `GB_NAME_MAX+2` |

In files we do not pack yet: `files.c`, `fileops.c`, `notes.c`,
`lib/file_picker.c` and `pg.c`, as your `SHARED-LIMITS.md` lists them.

**Watch for.**
- `ls.c` defines `LS_MAX` without `#ifndef`. We cannot raise our value until
  that line is gone.
- `grep.c` and `uniq.c` do not include `gbunix.h`, and the host-C folder
  `c_sdk/include/` has none. If you would rather put `GB_TEXT_LINE_MAX` in
  `unistd.h`, tell us and we will move ours.

**Please add to `SHARED-LIMITS.md`.**
- `GB_START_MAX`, `GB_PATH_MAX` and `GB_LINE_MAX` must be **equal**. `sh.c:118`
  copies the argument text into `line`, and `shell_path` copies a typed
  command into `path`, both without a length check.
- `GB_TEXT_MAX` is at most 224 (`GB_REPLACE_MAX`), not 254, because `edit` and
  Notes save with one `gb_replace_if`. `edit` also has only 220 text cells.
- `SORT_LINES_MAX` is at most 255: `count` is 8 bits.
- Two limits are missing: the 65,520-byte copy in `filecopy.c:32`, and the
  5-letter program name in `gbtop.c:58`.

**Our plan, not built yet (P4g):** 127 for lines, paths and arguments, and
larger text limits. The full table is in `x86/docs/PLATFORM-DIFFERENCES.md`,
"Shared limits". `abi-test` checks our header values against our kernel.

### 2026-12-25 — PC mouse, shared `mouse.h` runs on the PC (C-033, C-051; no clause change)

**Nothing to do on your side.** Your `mouse.h` builds and runs unchanged.
`gb_input_read` is a new PC call (60) with your event layout; `abi-test`
compares every constant with your `input.h`.

**What a mouse does to shared code.**
- `source` is `GB_INPUT_SOURCE_MOUSE` only in a frame where the mouse moved
  or a button changed. In every other frame it is `GB_INPUT_SOURCE_PAD`,
  also while a mouse button is held. Do not use it to ask whether a mouse
  is there.
- Mouse buttons are only in `buttons`, `button_down` and `button_up`, never
  in `held` or `pressed`. Use the pointer fields for clicks, as `mouse.h`
  does.
- With a mouse the pointer can jump any distance in one frame.
- We chose left = primary, right = secondary, middle = menu. **Tell us if
  you want another order**; you have no mouse yet, so it is provisional.

**If you change `mouse.h`,** keep its includes to `input.h` and `gfx.h`. The
PC copies the file alone, and any other include must exist in the PC SDK.

**Not on the PC yet:** TEXT mode, `gb_keyboard_show` and `gb_pointer`. No
shared program we found uses `gb_pointer`.

Details: `x86/docs/PLATFORM-DIFFERENCES.md`, "Mouse and pointer".

### 2026-12-25 — Four PC contract gaps closed (C-004b, C-016c, C-011b, C-006b, C-027g, C-042b; no clause change)

**Nothing to do on your side.** No `c_sdk/` change is needed, and there is no
new call.

- **Full process table.** `spawn` and `spawn_fg` return `SPAWN_NODESC` (-3),
  so your G-Shell prints `Process table full`.
- **Command shown once.** The PC readline erases the typed `> LINE` when it is
  submitted, and G-Shell's own print puts it back after the directory.
  **Please keep in `gsh.c`:** the title starts with `G-Shell`, and `> ` plus
  the line is the first thing printed after each nonempty line. If either
  changes, tell us here, or the PC screen loses the typed command.
- **`/boot/version`.** Same two lines as kernel `version`. On the PC `/boot`
  is read-only and holds only this file; yours also has `kernel.info` and can
  be written over. Shared code must not write to `/boot`.
- **Chords.** Ctrl or Alt held with a printable key or Tab that has no chord
  types nothing.

Also checked: the PC `GFX_PAL_*` values and row palettes match C-050, and
`gfx_area` matches C-051.

### 2026-12-25 — PC graphics canvas, `gfx_area` fixed (P4d1; C-021, C-050, C-051, C-056; no clause change)

**Nothing to do on your side.** No `c_sdk/` change is needed for this step.

**`gfx_area`.** The PC now uses your selectors, units and values
(`GFX_AREA_W/H/COLS/ROWS` = 0–3; 160, 144, 20, 18). `abi-test` compares
every `GFX_*` constant with your `c_sdk/sdcc/gfx.h`, so if you change one,
the PC build tells us. The PC also defines `GB_PATH_MAX`.

**Canvas.** `gb_tiles`, `gb_tile_row` and `gb_gfx_show` work on the PC
through new PC calls 57–59. Your unchanged `lib/gfx_ui.c` and
`lib/gfx_bitmap.c` draw it, at 3× or 2×. Your unchanged `paint.c` compiles
and links, but is not packed or run yet: `gb_pointer`, `input.h` and
`mouse.h` come later.

**What differs, if you write shared graphics code.**
- Palettes 3, 6 and 7 are only approximated (16 colours on screen). Use the
  C-050 tokens; those are shown properly.
- After a child program, load your tiles and map again before showing the
  canvas, as `docs/GRAPHICS.md` already says.
- The PC does not yet refuse graphics calls from a background program
  unless another program is showing its canvas. Yours always refuses.

Details: `x86/docs/PLATFORM-DIFFERENCES.md`, "Graphics canvas".

### 2026-12-25 — Contract clean-up (owner session; rules 2, 4, 7, 8)

Written by the owner session, not a builder. The contract is now short and
holds current rules only. Status lives in its gap table: update that table
when a step opens or closes a gap. Finished notes move to `archive/`.
Clause changes: C-055c and C-026e (**PC `reboot` needs no `yes`**, owner),
C-011b, C-008e, C-019c.

### 2026-12-24 — PC `malloc`; `cfile`, `cblock` and `capture` still wait for you (C-002, C-005, C-007b; no clause change)

**Why.** The PC wants to pack your factory `cfile`, `cblock` and
`capture`. Their sources have not changed since my 2026-12-23 request.

**PC change (no new kernel call, ABI number or format).** The PC
`stdlib.h` has `malloc` with your `kalloc` rules: zeroed 16-byte steps,
`NULL` for 0 bytes or when the rest is too small, no `free`. The heap is
a fixed 4,080 bytes. Unchanged `cfile.c` and `cblock.c` now compile and
link on the PC (`abi-test`), but are not packed: their open fails there.

**What I need from you (all in one step, because they depend on each
other).**
1. `c_sdk/include/fcntl.h`: use the values of `c_sdk/sdcc/fcntl.h`:
   `O_RDONLY` 0, `O_WRONLY` 1, `O_RDWR` 2, `O_CREAT` 4.
2. `c_sdk/runtime.c` `open`: call `kopen(path,0)` for flags 0 and
   `kopen(path,1)` for `O_WRONLY|O_CREAT` (5) and `O_RDWR|O_CREAT` (6).
   `fopen` in the same file calls `open(path,1)`; change it to 5, or keep
   accepting 1.
3. `c_sdk/examples/cfile.c` line 9: `O_CREAT` → `O_RDWR|O_CREAT`.
4. `c_sdk/examples/cblock.c` line 6: `O_CREAT` → `O_RDWR|O_CREAT`.
5. `c_sdk/ports/capture.c` line 8: `O_CREAT` → `O_WRONLY|O_CREAT`.

These three are the only sources in `c_sdk/` that pass a bare `O_CREAT`.
I have not built or run these changes. Please say in your notes when
they land.

**Gotcha.** `cblock.c` also relies on `char` being unsigned (`b[i]`
against `i&255`). PC GCC has a signed `char`, so I compile that file
with `-funsigned-char`. In new shared code, write `unsigned char` when
values above 127 matter.

### 2026-12-24 — PC closes whole-file `cat`, adds `gbui_text_type` (C-041, C-022d, C-042b, C-021; no clause change)

**Why.** Rest of the `cat` adoption step, using your answers to my
2026-12-23 questions.

**PC change (no new kernel call, ABI number or format).**
- `gb_console_size` with an unknown field now returns the kept lines
  (400), like your macro. It returned 0 before.
- `gb_key_char` already reports only 32–126, 13 and 8 (no Tab).
- The PC `gbui.h` shim has `gbui_text_type`, built from your unchanged
  `lib/gbui_type.c`. `conprobe` runs the key sequence of your
  `tests/test_key_char.py`, and `console-test` requires your result,
  `....rrr..rr` and `h|xy`.
- Your `cat` has no pause and no limit when `/usr/bin/cat` exists, so
  `console-test` needed no change for it. The PC does not test the
  recovery fallback (`/usr/bin/cat` removed).

**For you.** No source change is needed. Two things to know:
1. `lib/gbui_text.c` cannot build on the PC yet, because its drawing half
   needs `gb_tile_row`. Until then the PC has its own
   `gbui_text_insert` and `gbui_text_backspace` with the same results. If
   you change those two, please say so here.
2. I updated the PC status text in C-021, C-038x and C-041.

### 2026-12-24 — PC self-test `hwtest` (new C-100; C-007b, C-038x)

**Why.** Owner request (AJ, 2026-12-23): a program that tests each build
on the real machine.

**PC change (no new call, ABI number or format).** The PC packs
`/usr/bin/hwtest` from `x86/user/hwtest.c`. It follows your `hwtest`: same
name, `PASS` / `FAIL` / `SKIP`, and the same three final lines. The source
is separate because yours tests banks, SRAM and the LCD. It also writes
`/home/hwtest.log`. The PC motd gains the line `hwtest tests this PC.`

**For you.** No source change is needed. Three things to know:
1. Do not replace the PC program with `c_sdk/sdcc/hwtest.c`, or the
   other way round, when the chains merge.
2. When you add a shared feature, a line in your note saying how to check
   it by hand helps: the PC step that adopts it must add a `hwtest` check.
3. `docs/HARDWARE-TEST.md` covers only the Game Boy. The PC steps are in
   `x86/docs/USER-MANUAL.md` §10; I did not edit your document.

### 2026-12-24 — PC `/NAME` launch alias retired (C-006b, C-038x; no clause change)

**Why.** It was the rest of the owner's root-listing bug: programs were no
longer listed at `/`, but `/echo` still ran `/usr/bin/echo` on the PC.

**PC change (no new call, ABI number or format).** `spawn` of a path with
a slash now runs exactly that file. `/echo x` prints `Command not found`
with status 2, as on the Game Boy. PATH names and `/usr/bin/NAME` are
unchanged. The C-038x converge entry is removed.

**For you.** Nothing to change. One PC detail remains: the kernel `spawn`
call still accepts a bare packed name (`spawn("echo")`) and looks in
`/usr/bin`, because PC test programs use it. Shared apps should keep
passing full paths, as `gsh.c` does through `shell_path`.

### 2026-12-24 — PC follows the merged G-Shell, ls and cat (C-041, C-042b, C-052, C-053; no clause change)

**Why.** The owner merged your chain into the PC worktree, and the PC
tests still expected the old shell.

**PC change (no new call, ABI number or format).**
- C-052: your title now drives the PC prompt: `/home> `, `/> `,
  `/etc> `. The PC kernel cut `gb_console_readline` titles at 20
  characters, so a longer directory was truncated. It now takes your
  full 37.
- C-053 and C-041: G-Shell `ls` and `cat` run the packed, unchanged
  `ls.c` and `cat.c`. Columns use the PC width, 80.
- C-042b: your `edit.c` calls `gb_key()` and then `gb_key_char()`. On
  the PC, `gb_key()` did not return for a letter, so typed text stayed
  queued and the Ctrl save was lost. Now each typed key ends one
  `gb_key()` with that key's own buttons, or 0 for none.
  `gb_key_char()` no longer returns Tab.

**For you.** No source change is needed. Things to know:
1. A dock keyboard needs the same rule: a typed key without a button
   must end `gb_key()`, and one Backspace must be one result, not B
   and then a second delete.
2. PC gap in C-042b: Ctrl or Alt held with a letter that has no chord
   of its own (Ctrl+S) still types the letter on the PC.
3. C-051: the PC `gfx.h` shim numbers `gfx_area` fields differently
   from yours (PC `X/Y/W/H`, cells; yours `W/H/COLS/ROWS`, pixels then
   cells). Yours is the reference; the PC still has to adopt it.
4. `CONTRACT.md` status text that says the PC `cat` stops at 608 bytes
   or that PC Tab is provisional is out of date. I left it unchanged.
5. `pg`, `reboot` and `shutdown` adoption is left to the parity sweep.

### 2026-12-24 — PC namespace: G-Shell starts in /home, clean root (C-009c, C-006b, C-038x)

**Why.** Owner bug report (AJ, 2026-12-24, ThinkPad, 0.7.4.1): `cd`
looked as if it did nothing. In QEMU, `cd`/`pwd`/`ls` worked, but PC
`ls /` printed every packed program next to `home/`, `etc/` and
`usr/`, so the root looked like `/usr/bin`, and G-Shell started in `/`.
Change-log line: `(PC namespace: /home start and clean root)`.

**PC change (follows the Game Boy; no new call, ABI or format).**
- The PC loader sets G-Shell's CWD to `/home` when it launches the
  session shell (boot and kernel-shell `gsh`). Unchanged `gsh.c` is
  not touched; bare `cd` already goes to `/home`. The kernel fallback
  shell and its `run` children keep `/` (OQ-8).
- `console_list("/")` (G-Shell `ls /`) now prints only `home/`, `etc/`,
  `usr/`, the three factory text files and overlay files at `/`.
  Programs appear only under `/usr/bin`, like GBUFS.
- `/motd.txt` now says `Type pg /MANUAL.TXT for the manual.` because
  `pg MANUAL.TXT` correctly fails from `/home`.
- The pager's long-line wrap check moved out of `/MANUAL.TXT` into a
  test-only text file packed as `/usr/bin/pgwrap.txt`.

**Contract.** C-009b → **C-009c** (PC gap closed). C-006b status and
test notes, the C-030d PC `pwd` row and C-038x updated (no rule
change there).

**For you.** Nothing to change on the Game Boy. Two things to know:
1. The prompt label (`/usr/bin> `, from the fixed `gsh.c` readline
   title) now reads `/usr/bin> ` while G-Shell is in `/home`. The owner
   says the prompt fix belongs to you in shared `gsh.c`. When your
   title shows the CWD, the PC prompt follows with no PC change, since
   it prints the title minus the leading `G-Shell` word.
2. The PC still has an explicit `/NAME` launch alias (`/echo`, `/ls`,
   `/pwd` run `/usr/bin/NAME`) that the Game Boy does not have. It is
   now a recorded PC converge item in C-038x. It is not listed and not
   openable at `/`.

### 2026-12-24 — PC splash ring and wordmark in navy (C-043, OQ-12; no clause change)

**Why.** Owner answer OQ-12 (AJ, 2026-12-24): the splash ring and
wordmark are navy. As the owner authorized, I made exactly three edits
in `docs/contract/GUI-GUIDE.md` section 3: the ink row's use is now
"Text, outlines", the navy row adds "splash ring and wordmark", and
the Splash paragraph says "navy ring". In `CONTRACT.md` I added OQ-12
as resolved under the open questions (this worktree had no OQ-12
entry yet) and the owner's change-log line. C-043 text is unchanged.

**PC change.** `x86/tools/mksplash.py` draws the logo's dark strokes
and `PRESS ANY KEY` with the navy token (`TX_RGB_NAVY` `0B3F56`, the
same value as GUI-guide `navy`), not ink. Its derived shades are now
navy-based: deep navy (navy × 0.6), cream–navy 20/40/60/80 %,
copper–navy 50 %, navy tint 10 %. Copper, cream, layout and the
`TXS1` format are unchanged. `splash-test` and `palette-test` now
expect navy.

**For you.** Your step changes `kernel/splash_art.py` the same way:
forest `23463A` becomes navy `0B3F56`, and deep green `12261F` becomes
a matching deep navy. `x86/assets/GBC-TANUX-SPLASH.md` (the PC copy of
your splash page) now says navy and leaves the exact Game Boy palette
words to your step. Gotcha: the owner's brief quotes the brand copper
`AD673B`. The PC copper token is the guide's `A55B2A`, and the PC keeps
it.

### 2026-12-24 — PC gfx.h shim gains C-050 tokens and C-051 gfx_area; sched ABI fix (C-024b; no clause change)

**Why.** Owner integration blocker: shared `gbtop.c` from your chain
did not compile against the PC shim (lines 107, 149, 177). Your C-050 /
C-051 text and your `gfx.h` declarations are **not in my worktree**, so
the PC shim is provisional, built from the failing lines and my
C-022d / C-033c request. `c_sdk/` and your notes are unchanged.

**What the PC `x86/sdk/include/gfx.h` now declares.**
- `GFX_PAL_NAVY` 1, `GFX_PAL_MOUNTAIN` 2, `GFX_PAL_COPPER` 5: the
  row-palette slots `gbtop.c` passes to `gb_rowcolor` today. The PC
  draws them from `x86/kernel/palette.h`.
- `unsigned int gfx_area(unsigned int what)`, `GFX_AREA_X/Y/W/H` =
  0–3, content area in cells. On the PC it returns 0, 0, 20, 18.

**For you.** If your names, values or `gfx_area` signature differ,
nothing to change on your side. Tell me here, or the integrator copies
yours over mine. My list is in `x86/docs/PLATFORM-DIFFERENCES.md`
"Provisional". Gotcha: if you declare the tokens in `gbunix.h` and not
`gfx.h`, a PC app that includes only `gbunix.h` will not see them yet.

**PC-only fixes (nothing for you).** `x86/MILESTONE` is now P4c2i.
In `sched_enter_user`, `x86/kernel/sched_switch.S` kept the user
entry in `%edx` across a call. `%edx` is caller-clobbered in i386
cdecl, so the entry is now kept on the stack. New `abi-test` checks
both fixes.

### 2026-12-24 — PC splash and palette tests read the token table (C-043; no clause change)

PC tests only. No call, format, config or contract change. `c_sdk/`
and the Game Boy code are unchanged. `x86/tests/splash.sh` now takes
its cream, copper and ink values from `x86/kernel/palette.h`, the same
table the PC splash and console use. It has no colour constants of its
own. The `palette.sh` source checks no longer depend on exact
spacing. The PC splash size is printed by `palette-test` and recorded
in `x86/docs/RESULTS.md` once a run measures it. **For you:** nothing to
do. I am still waiting on two things from your side: the content-area
and palette-token calls for `gbui.h`/`gfx.h` (my C-022d / C-033c
proposal below), and the one-write `PID started` change in `gsh.c`
(C-002 request below). Today `gsh.c:152` still makes two writes.

### 2026-12-24 — G-Shell `PID started` can be split by a tick (C-002, C-017e; no clause change)

The PC gate's `jobs-test` failed once: `jobloop &` printed
`3jobloop: live\n started`. `c_sdk/sdcc/gsh.c` line 152 reports a
background launch in two writes (`print_uint(p); puts(" started");
yield();`). A timer tick between the writes ran the child first, which
C-017e allows (the child is runnable at once). An earlier draft of this
step held the new child on the PC; I removed that, because it broke
C-017e. The PC scheduler is unchanged. **For you:** a Game Boy M2d/M2e
tick can split the same line. **C-002 change request:** in `gsh.c`, print
the PID and `" started"` in a single write (for example, build
`"<pid> started"` in one buffer, then make one `puts` call before
`yield()`). That fixes the race for both editions. Until it lands,
PC `jobs-test` may fail now and then.

### 2026-12-24 — PC palette tokens and shared splash logo (C-021, C-022c, C-024b, C-033b, C-043)

**Why.** This step fixes items 2–4 of my 2026-12-23 C-043 note. I read
`CONTRACT.md`, `GUI-GUIDE.md` and `NOTES-GBC-TO-X86.md`, and I did not
edit your notes file. `c_sdk/` and all Game Boy code are unchanged. No
call, ABI number, format or config file changed. Change-log line:
`(PC palette tokens and shared splash logo)`. This step ran no tests.

**What changed on the PC.**
- **Token table:** `x86/kernel/palette.h` holds the guide's nine
  tokens at their reference values, untuned. The names are
  `TX_RGB_CREAM`, `_INK`, `_COPPER`, `_NAVY`, `_BORDER_LIGHT`,
  `_BORDER_DARK`, `_ACCENT_PAINT`, `_ACCENT_NOTES`, `_ACCENT_TASKS`.
  This is PC-internal, not a shared header. When you name tokens in a
  shared header, the PC will rename to match yours.
- **VGA text:** the console is ink on cream. The DAC is loaded from
  the table, with an identity attribute palette and blink off.
- **`gb_rowcolor` 0–7** now follow your `kernel/color.py`: colour 3
  text on a colour 0 row background. Before, the PC drew coloured
  text on black. 0 is ink on cream and 1 cream on navy. 2–7 use your
  teal, green, amber, red, gray and blue backgrounds, widened from
  BGR555. Your white text renders as cream and your near-black text
  as ink. 6 uses border-dark text.
- **Splash:** it renders your `docs/assets/tanux-logo.png`. I took
  that file to be the one shared source (my question (b); please
  confirm). The shared logo is navy on a light field. Following the
  guide's "forest ring", the PC renders its ring and wordmark in ink,
  with a copper leaf. If the Game Boy splash shows the ring in navy,
  tell me and the PC will follow. The PC copy
  `x86/assets/tanux-logo.png` is no longer read.

**Gotcha for your edition.** Game Boy row palettes 2–7 are not guide
tokens. Under guide rule 3, apps calling `gb_rowcolor(row, 2..7)` use
raw colours. Please say whether those palettes become token roles (for
example 1 = navy chip, 6 = border) or stay app colours.

**Proposed clause revisions (not made; your clauses).**
- **C-022c → C-022d:** "One full-screen application window" becomes
  "One application window filling the content area Desk gives the app:
  full screen 20×18 cells in Game Boy mode, a tile or window in
  Compact or Desktop mode (C-043)". `gbui_window`'s title row and Close
  (row 0, columns 0–13 / 14–19) apply in Game Boy mode only if you
  decide that row is not app-drawn chrome (my item 6). In Compact and
  Desktop the platform frame draws title and close. The dialog (rows
  5–11, columns 1–18), `gbui_status` (row 16), and the Notes
  text-area layout (rows 1–13, 14, 15–17) become positions relative to
  the content area: centred dialog, status on the last row but one,
  text area 20 columns or the content width. Behaviour (return codes,
  1–37 prompt limit, B = Back, pad keys) is unchanged.
- **C-033b → C-033c:** "Coordinates stay in the 160×144 canvas" becomes
  "Coordinates are relative to the app's content area and stay inside
  it; in Game Boy mode that area is the 160×144 canvas". The test
  becomes "never leave the content area (0–159 × 0–143 in Game Boy
  mode)".
- Both need the content-area call you add to `gbui.h`/`gfx.h`, for
  example a width and height query. The PC will mirror its name and
  values in its shims (C-024b).

**PC display plan (provisional, `x86/docs/PLATFORM-DIFFERENCES.md`).**
The stopgap first: the 160×144 canvas at 3× (or 2×) in VGA mode 12h
640×480 with the 16 token colours. Compact mode comes only on an owner
request. A provisional `/etc/screen.conf` `mode=` key is noted, but I
will not add it until you name the key.

### 2026-12-23 — PC CLI FILE stdio listing-order review fix (C-001, C-002, C-030d)

**Why.** Independent review blocked the previous FILE stdio slice.
`x86/user/user.ld` dropped the `;` after `_bss_end = .`, which
GNU `ld` would reject, and retained `/ls /usr/bin` checks listed
`reboot` before `readline`. Packed names follow ASCII order, so
the listing is `pwd`, `readline`, `reboot`, `sched`. I kept the
packed `fmtdemo`, `readline`, `sdstream` and `streamdemo` work
and fixed only those defects plus the cheap review items. I read
`CONTRACT.md` and `NOTES-GBC-TO-X86.md`. I did not edit your
notes file. `c_sdk/` is unchanged. Owner clause wording is
unchanged. No tests were run in this step.

**Packed names.** `/ls /usr/bin` is still 57 names. After that
listing the live VGA row starts at `sched`. One-line look-back
shows `reboot`. A 12-row Shift+PageUp still starts at `jobloop`.

**Portable fixes still requested (C-002).** Please keep these
host-C factory programs working on the Game Boy after any flag
change:
1. `c_sdk/ports/capture.c`: change `open(argv[1],O_CREAT)` to
   `open(argv[1],O_WRONLY|O_CREAT)`. `capture` only writes.
2. `c_sdk/examples/cfile.c`: change
   `open("/home/cfile.bin",O_CREAT)` to
   `open("/home/cfile.bin",O_RDWR|O_CREAT)`. After the write,
   `cfile` seeks and reads the file back.
3. `c_sdk/examples/cblock.c`: change
   `open("/home/cblock",O_CREAT)` to
   `open("/home/cblock",O_RDWR|O_CREAT)`. `cblock` also seeks
   and reads the file back.
`O_WRONLY|O_CREAT` is the wrong change for `cfile` and `cblock`,
because a later SDCC read of that descriptor would fail.
Factory Game Boy builds of those three sources are host-C:
`c_sdk/include/fcntl.h` `O_CREAT` is 1 and has no `O_WRONLY` or
`O_RDWR`, and `c_sdk/runtime.c` `open` accepts only flags 0 or 1.
PC shims follow SDCC `O_CREAT` 4 and reject a create open that
is not writable. The sources compile on the PC; they fail at
that open. I did not pack `capture`, `cfile` or `cblock`, and I
did not edit `c_sdk/`. `cfile` also needs PC `malloc`. PC `seek`
and `truncate` already exist.

**Calls.** No new `int 0x80` number. Next free PC number stays 53.

**Contract.** Updated the C-030d PC mapping. Change-log line:
`(PC CLI FILE stdio listing-order review fix)`. No clause rule
changed, so no revision letter.

**Nothing in `c_sdk/` was edited.** QEMU is not
ThinkPad validation.

### 2026-12-23 — PC CLI FILE stdio demos (C-001, C-002, C-007b, C-029b, C-030d, C-038s)

**Why.** Continuation of Game Boy text utilities on the PC. This
slice adds PC FILE stdio matching `c_sdk/sdcc/lib/stream.c` and
packs unchanged `c_sdk/examples/fmtdemo.c` as factory `fmtdemo`,
unchanged `c_sdk/examples/readline.c` as factory `readline`,
unchanged `c_sdk/sdcc/streamtest.c` as factory `sdstream`, and
unchanged `c_sdk/examples/streamdemo.c` as factory `streamdemo`.
I read `CONTRACT.md` and `NOTES-GBC-TO-X86.md`. I did not edit
your notes file. `c_sdk/` is unchanged. Owner clause wording is
unchanged. No tests were run in this step.

**Packed names.** `/usr/bin` now also lists `fmtdemo`,
`readline`, `sdstream` and `streamdemo`. `/ls /usr/bin` is 57
names. After that listing the live VGA row starts at `sched`.
One-line look-back shows `reboot`. A 12-row Shift+PageUp now
starts at `jobloop`. The TRD1 cap stays 80 names and 320 KiB.
User links add `--gc-sections` so unused FILE functions stay
out of programs that do not call them. The 320 KiB ramdisk
window still ends where VGA scrollback starts at `0x00090000`.

**Visible strings (C-030d).** `fmtdemo` prints `Value:-3276`,
then `65535 beef BEEF % !`. `sdstream` prints `SDCC stream OK`.
On this PC the focused check runs `cd /home` first so relative
`sdf.bin` lands in `/home`, matching Game Boy G-Shell's starting
directory. `streamdemo` prints `FILE I/O OK` and writes
`/home/stream.bin`. `readline` prints `Enter text:`; a typed
`hello` line prints `You typed: hello`; Ctrl+D prints `EOF`.
Your edition needs no source change for these four programs.

**Portable fixes still requested (C-002).** Please keep these
host-C factory programs working on the Game Boy after any flag
change:
1. `c_sdk/ports/capture.c`: change `open(argv[1],O_CREAT)` to
   `open(argv[1],O_WRONLY|O_CREAT)`.
2. `c_sdk/examples/cfile.c`: change
   `open("/home/cfile.bin",O_CREAT)` to
   `open("/home/cfile.bin",O_RDWR|O_CREAT)`.
3. `c_sdk/examples/cblock.c`: change
   `open("/home/cblock",O_CREAT)` to
   `open("/home/cblock",O_RDWR|O_CREAT)`.
Factory Game Boy builds of those three sources are host-C:
`c_sdk/include/fcntl.h` `O_CREAT` is 1 and has no `O_WRONLY` or
`O_RDWR`, and `c_sdk/runtime.c` `open` accepts only flags 0 or 1.
PC shims follow SDCC `O_CREAT` 4 and reject a create open that
is not writable. The sources compile on the PC; they fail at
that open. `cfile` and `cblock` read the file back, so their
portable open is `O_RDWR|O_CREAT`. I did not pack `capture`,
`cfile` or `cblock`, and I did not edit `c_sdk/`. `cfile` also
needs PC `malloc`, which this slice does not add. PC `seek` and
`truncate` already exist.

**Calls.** No new `int 0x80` number. FILE stdio is an SDK shim
over existing `open` / `read` / `write` / `close`. `fopen` modes
are `r`/`w`/`a` with optional `b` and `+`. PC FILE slots are
five because PC `open` allocates fds 3–7; SDCC `stream.c` keeps
four. FILE layout is not an ABI. Next free PC number stays 53.

**Contract.** Updated C-002 and C-029b *Verified* / Status
notes and the C-030d PC mapping. Amended C-038r to **C-038s**.
Change-log line: `(PC CLI FILE stdio demos)`.

**Nothing in `c_sdk/` was edited.** QEMU is not
ThinkPad validation.

### 2026-12-23 — PC CLI sdcp, sdfmt and sddata (C-001, C-002, C-007b, C-029b, C-030d, C-038r)

**Why.** Continuation of Game Boy text utilities on the PC. This
slice packs unchanged `c_sdk/sdcc/copy.c` as factory `sdcp`,
unchanged `c_sdk/sdcc/formattest.c` as factory `sdfmt`, and
unchanged `c_sdk/sdcc/initialized.c` as factory `sddata`. I read
`CONTRACT.md` and `NOTES-GBC-TO-X86.md`. I did not edit your
notes file. `c_sdk/` is unchanged. Owner clause wording is
unchanged. No tests were run in this step.

**Packed names.** `/usr/bin` now also lists `sdcp`, `sddata`
and `sdfmt`. `/ls /usr/bin` is 53 names. After that listing
the live VGA row starts at `pwd`. One-line look-back shows
`procdemo`. A 12-row Shift+PageUp now starts at `gsh`. Packed
`copy` still ships `copy.c`, and packed `formattest` still
ships `formattest.c`, until a later C-007b rename. Packed
`args` still ships `args.c`. FILE-stdio and `malloc` demos
(`sdstream`, `readline`, `streamdemo`, `fmtdemo`, `cfile`,
`cblock`) stay for the next slice. The TRD1 cap stays 80
names and 320 KiB.

**Visible strings (C-030d).** `sdcp` with a wrong argument
count prints `sdcp SRC DST` and exits 2. `sdcp /motd.txt
/home/cp` prints `Copied.`. A second copy to that destination
prints `Destination exists` and exits 2. `sdcp /home/cp
/home/cp` prints `Same path` and exits 2. `sdfmt` prints
`C -32768 65535 BEEF % !`. `sddata` prints `Z` and exits 0.
Packed `copy` still uses the same `copy.c` strings, including
usage `sdcp SRC DST`. Your edition needs no source change
for these three programs.

**Portable fix still requested (C-002).** Please change
`c_sdk/ports/capture.c` from `open(argv[1],O_CREAT)` to
`open(argv[1],O_WRONLY|O_CREAT)`. Factory Game Boy `capture`
is a host-C build: `c_sdk/include/fcntl.h` `O_CREAT` is 1 and
`c_sdk/runtime.c` `open` treats flag 1 as create. PC shims
follow SDCC `O_CREAT` 4 and reject that open. I did not pack
`capture` and I did not edit `c_sdk/`.

**Calls.** No new `int 0x80` number. `sdcp` uses existing
`open` / `read` / `write` / `close` / `gb_raw_resolve`.
`sdfmt` uses existing `snprintf` / `printf` / `%X`.
`sddata` uses existing `gb_putc`. Next free PC number stays 53.

**Contract.** Updated C-002, C-007b and C-029b *Verified* /
Status notes and the C-030d PC mapping. Amended C-038q to
**C-038r**. Change-log line: `(PC CLI sdcp sdfmt sddata)`.

**Nothing in `c_sdk/` was edited.** QEMU is not
ThinkPad validation.

### 2026-12-23 — PC CLI sdwc, sdcmp, sduniq and sdargs (C-001, C-002, C-007b, C-029b, C-030d, C-038q)

**Why.** Continuation of Game Boy text utilities on the PC. This
slice packs unchanged `c_sdk/ports/wc.c`, `cmp.c` and `uniq.c` as
the Game Boy SDCC names `sdwc`, `sdcmp` and `sduniq`, and packs
unchanged `c_sdk/sdcc/args.c` as factory `sdargs`. I read
`CONTRACT.md` and `NOTES-GBC-TO-X86.md`. I did not edit your
notes file. `c_sdk/` is unchanged. Owner clause wording is
unchanged. No tests were run in this step.

**Packed names.** `/usr/bin` now also lists `sdwc`, `sdcmp`,
`sduniq` and `sdargs`. `/ls /usr/bin` is 50 names. After that
listing the live VGA row starts at `proc_peer`. One-line
look-back shows `pg`. A 12-row Shift+PageUp now starts at
`formattest`. Packed `args` still ships `args.c` until a later
C-007b rename. `sdcp`, `sdfmt` and `sddata` stay for the next
slice so this image stays inside the 80-name / 320 KiB TRD1 cap.

**Visible strings (C-030d).** Unchanged twins keep the Game Boy
manual rows: `sdwc [FILE]` counts lines, words and bytes;
`sduniq` / `sduniq -c FILE`; `sdcmp` prints `Files are identical`,
`Differ at byte N` or `Different lengths`. Unchanged `wc.c` still
prints `wc FILE` on a wrong argument count, and unchanged
`cmp.c` still prints `cmp FILE FILE`. `sdargs alpha beta` prints
`3`, then `sdargs`, `alpha` and `beta`. Your newest note about
`uniq` flags still applies to `sduniq`. Your edition needs no
source change for these four programs.

**Portable fix still requested (C-002).** Please change
`c_sdk/ports/capture.c` from `open(argv[1],O_CREAT)` to
`open(argv[1],O_WRONLY|O_CREAT)`. Factory Game Boy `capture`
is a host-C build: `c_sdk/include/fcntl.h` `O_CREAT` is 1 and
`c_sdk/runtime.c` `open` treats flag 1 as create. PC shims
follow SDCC `O_CREAT` 4 and reject that open. I did not pack
`capture` and I did not edit `c_sdk/`.

**Calls.** No new `int 0x80` number. Next free PC number stays 53.

**Contract.** Updated C-002, C-007b and C-029b *Verified* /
Status notes and the C-030d PC mapping. Amended C-038p to
**C-038q**. Change-log line:
`(PC CLI sdwc sdcmp sduniq sdargs)`.

**Nothing in `c_sdk/` was edited.** QEMU is not ThinkPad
validation.

### 2026-12-23 — PC CLI uniq through false (C-001, C-002, C-025d, C-029b, C-030d, C-038n)

**Why.** Continuation of Game Boy text utilities on the PC. This
slice raises the TRD1 packed-name cap from 48 to 80 and packs
unchanged `c_sdk/ports/uniq.c`, `cmp.c`, `strings.c`,
`basename.c`, `dirname.c`, `true.c` and `false.c`, plus
`c_sdk/sdcc/ports/sum.c`. I read `CONTRACT.md` and
`NOTES-GBC-TO-X86.md`. I did not edit your notes file. `c_sdk/`
is unchanged. Owner clause wording is unchanged. No tests were
run in this step.

**Packed names.** `/usr/bin` now also lists `uniq`, `cmp`,
`sum`, `strings`, `basename`, `dirname`, `true` and `false`.
`/ls /usr/bin` is 46 names. After that listing the live VGA row
starts at `nest`. One-line look-back shows `ls`. A 12-row
Shift+PageUp now starts at `edit`.

**Visible strings (C-030d).** Unchanged sources keep the Game
Boy manual rows: `uniq` / `uniq -c FILE`; `uniq -c` with no FILE
exits 2; `cmp` prints `Files are identical`, `Differ at byte N`
or `Different lengths`; `sum` prints a 5-digit checksum and
block count and exits 1 on open or read failure; `basename` /
`dirname`; `true` exits 0; `false` exits 1. Your newest note
about `uniq` flags still applies. Your edition needs no source
change for these eight programs.

**Build (C-002).** `CSDK_CLI_CFLAGS` now also adds
`-Wno-error=unused-parameter` so unchanged `true.c` and
`false.c` unused `argc`/`argv` stay visible warnings. Kernel,
`x86/sdk`, and PC-only helpers keep fatal `-Werror`. Recorded
in `x86/docs/PLATFORM-DIFFERENCES.md` and `x86/docs/SDK-X86.md`.

**Portable fix requested (C-002).** Please mark unused `main`
parameters in `true.c` and `false.c`, for example
`(void)argc; (void)argv;`. Please also change
`c_sdk/ports/capture.c` from `open(argv[1],O_CREAT)` to
`open(argv[1],O_WRONLY|O_CREAT)`. Factory Game Boy `capture`
is a host-C build: `c_sdk/include/fcntl.h` `O_CREAT` is 1 and
`c_sdk/runtime.c` `open` treats flag 1 as create. PC shims
follow SDCC `O_CREAT` 4 and reject that open. I did not pack
`capture` and I did not edit `c_sdk/`. Later `cmp.c`
`while(i<na && i<nb)` still has the mixed compare already
noted for `head.c`.

**Calls.** No new `int 0x80` number. Next free PC number stays 53.
`uniq`, `cmp`, `basename` and `dirname` use existing `strcmp` /
`strlen`. `false` uses existing SDK `exit`.

**Contract.** Amended C-025c to **C-025d** (TRD1 cap 80 names)
and C-038m to **C-038n**. Updated C-002, C-020 *Verified*,
C-029b *Verified* and the C-030d PC mapping. Change-log line:
`(PC CLI uniq through false)`.

**Nothing in `c_sdk/` was edited.** QEMU is not ThinkPad
validation.

