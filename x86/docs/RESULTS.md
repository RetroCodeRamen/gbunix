# P0/P1/P1b/P1c/P1d/P2a/P2b/P2c/P2d/P2e/P2f/P3a/P3b/P3c/P3d/P3e/P3f/P3g/P3h/P3i/P4b/CLI checkpoint results

## PC Files from G-Shell (C-002, C-019, C-022, C-035)

Status: **PENDING coordinator qualification**. On 2026-12-25 the builder ran
`make -C x86 test` in this worktree, without a `clean` first: exit 0. QEMU is
not ThinkPad validation. Only a test was added; no program or kernel file
changed.

- `files-test` (new, `tests/desk.sh files`) starts the unchanged `files` from
  G-Shell on a folder in the writable layer and compares the whole canvas:
  New file, New folder, Rename, a Rename to a name that is taken
  (`Operation refused`), the preview, and removing the folder and the file.
  Close must return to G-Shell in text mode with status 0, and `ls -l` must
  show the same names. It is a separate, short QEMU session.
- Not tested: New picture, Copy, and Edit and Paint from the preview; removing
  a folder that is not empty; the arrow keys in Files; Files at scale 2.

## PC keyboard and on-screen picker (C-042c)

Status: **PENDING coordinator qualification**. On 2026-12-25 the builder ran
`make -C x86 desk-test` and then `make -C x86 test` in this worktree, without
a `clean` first: exit 0 both times. QEMU is not ThinkPad validation.

- `desk-test` types text and Backspace in Notes, types a new file name in the
  `Save as` prompt and compares both saved files. New: Alt+Enter goes to the
  on-screen picker and inserts its letter, a typed letter still goes in, Esc
  leaves the picker, and the saved text is compared.
- `keys-test` now requires that Ctrl+Enter and Alt+Enter do not submit a
  command line. It already typed into `edit` and compared the saved file.
- `hwtest-test` requires the new `Key Alt+Enter` check.
- The first coordinator gate then failed in `gbui-test`, which had passed
  before: its arrow-key helper measured the pointer once, while it was still
  moving. The helper now measures twice, as `desk-test` does. The picture
  comparison is unchanged.
- Not tested: Alt+Enter in `edit`, and the second page of the picker in Notes.

## PC Paint and preview from G-Shell (C-002, C-021, C-033)

Status: **PENDING coordinator qualification**. On 2026-12-25 the
builder ran `make -C x86 test` in this worktree, without a `clean` first: exit
0. QEMU is not ThinkPad validation. Only a test was added; no program or kernel file changed.

- `paint-test` (new) starts the unchanged `paint` and `fileview` from G-Shell
  at scale 3 and compares their whole canvas: drawing with the keys, save, the
  saved file in `/home`, the preview with Back and Paint clicked, the saved
  picture opened again, and a quit that leaves the file as it was.
- Paint does not draw with the mouse, because `paint.c` reads only buttons.
  The test requires that mouse movement and clicks change nothing.
- Not tested: Paint at scale 2, `Save failed!` on a full disk.
- Do not start two `make -C x86` commands at once: each one writes
  `gbunix.img` again, also while a test uses it.

## PC Files (C-022, C-034)

Status: **PENDING coordinator qualification**. On 2026-12-25 the
builder ran `make -C x86 clean` and then `make -C x86 test` in this
worktree: exit 0. QEMU is not ThinkPad validation: Files has not run on the
ThinkPad.

- `desk-test` runs the unchanged `files`, `fileview` and `fileops` from Desk
  and compares their whole canvas: the three Places, a preview, Notes from the
  preview with its File menu (five programs at once), `Saved`, New folder,
  Delete, and a second page of `/usr/bin`.
- `spawn-test`, `jobs-test` and `hwtest-test` fill all five process slots.
- `hwtest-test` requires the new `File browser` check.
- Not tested: New file, New picture, Rename, Copy, and Edit and Paint from the
  preview; the arrow keys in Files; Files at scale 2.
- An earlier `desk-test` run stopped at once, because the test could not type
  `-`. Its key table has it now.

The ramdisk has 78 files.

## PC Notes (C-034, C-042b)

Status: **PENDING coordinator qualification**. On 2026-12-25 the
builder ran `make -C x86 clean` and then `make -C x86 test` in this
worktree: exit 0. QEMU is not ThinkPad validation: Notes has not run on the
ThinkPad.

- `desk-test` runs the unchanged `notes` and `notesmenu` from Desk and
  compares their whole canvas: typing, File menu, Save, Save as, Revert,
  `Discard changes?`, a save with the keys alone, and a refused file.
- Before the `spawn_fg` change in the kernel, the same test failed because
  the File menu did not open. It now opens the menu six times in a row.
- `hwtest-test` requires the new `Notes` check.
- `abi-test` compiles and links the shared file picker. Nothing runs it yet.
- Not tested: Notes at scale 2, a full disk, and text longer than one window.

The ramdisk has 75 files, 205,312 B.

## PC Desk (C-034)

Status: **PENDING coordinator qualification**. On 2026-12-25 the
builder ran `make -C x86 clean` and then `make -C x86 test` in this
worktree: exit 0. QEMU is not ThinkPad validation: Desk has not run on the
ThinkPad.

- `desk-test` (new) runs the unchanged `desk` at scale 3 and compares
  screendumps with the whole expected canvas: desktop, three menus, lit
  items, About Desk, `Launch failed` for Paint, Tasks and back. It leaves
  through System > Exit to shell with the mouse and with the keys, and
  requires the text screen, the G-Shell prompt and status 0.
- `hwtest-test` requires the new `Desk` check.
- Not tested: Desk at scale 2, and Notes and the Places items.
- An earlier run stopped in `gbui-test`, in its arrow-key part: 20 canvas
  pixels differed near the pointer. It passed in the clean run with no
  change to that test. The likely cause, not proven, is that the test took
  its picture while the pointer still moved.

## PC GBUI toolkit and `guidemo` (C-022, C-033)

Status: **PENDING coordinator qualification**. On 2026-12-25 the
builder ran `make -C x86 clean` and then `make -C x86 test` in this
worktree: exit 0. QEMU is not ThinkPad validation: the windows have not
run on the ThinkPad.

- `gbui-test` (new) runs `guidemo` with the mouse at scale 3, the keys at
  scale 3 and the mouse at scale 2: window, menu, disabled item, dialog,
  prompt, Close, and G-Shell afterwards. Screendumps are compared with
  the whole expected canvas, pointer included.
- `hwtest-test` requires the new `GBUI calls` and `GBUI window` checks.
- `abi-test` compares the `UI_*` and `GBUI_*` constants with the shared
  headers, except `GBUI_PREVIEW_MAX` and `UI_PICKER_PAGES`.
- `writefs-test` now clicks Copy and OK in `filecopy`, which uses the
  shared dialogs instead of the old text prompts.

The ramdisk has 71 files, 186,368 B.

## PC mouse and shared `mouse.h` pointer (C-033, C-051)

Status: **PENDING coordinator qualification**. On 2026-12-25 the
builder ran `make -C x86 test` in this worktree, on an existing build
directory (no `clean` directly before it): exit 0, every target. QEMU is
not ThinkPad validation: the mouse has not run on the ThinkPad.

- `mouse-test` (new) runs `hwtest mouse` with injected QEMU mouse and key
  events: position at scale 3 and 2, three buttons, a drag, a click
  shorter than a frame, clamping at two opposite corners, the pointer
  picture in screendumps, and the arrow keys.
- `abi-test` compares 14 `input.h` constants with the shared header.
- `hwtest-test` requires the new `Arrow pointer` and `Mouse` checks.
- Not tested: a PC without a mouse (QEMU's always has one), and lost
  packet bytes.

`kernel.bin` is 83,176 B. The load window grew from 160 to 176 sectors
(90,112 B, 6,936 B free), and the ramdisk moved from LBA 169 to 185;
`ramdisk.sh` has the new number. Three earlier runs failed in
`mouse-test` through faults in the new script; the kernel was not changed
for them.

## PC contract gaps (C-004b, C-016c, C-011b, C-006b, C-027g, C-042b)

Status: **PENDING coordinator qualification**. On 2026-12-25 the
builder ran `make -C x86 clean` and then `make -C x86 test` in this
worktree: exit 0. QEMU is not ThinkPad validation.

- `jobs-test`: a full process table prints `Process table full`.
- `scrollback-test`: the VGA screen shows a submitted command once.
- `etc-test`: `/boot/version` equals kernel `version`, and changes to
  `/boot` are refused.
- `keys-test`: Ctrl or Alt with an unassigned key types nothing.
- `hwtest-test`: the new checks `Process table`, `Boot version`,
  `Key chords` and `Command line`.

An earlier full run failed in `spawn-test`, which expected `-1` for a
full table. It now expects `SPAWN_NODESC` (-3). The exact `ls /`
listings in the tests now include `boot/`.

## PC graphics canvas, `gfx_area` fixed (P4d1; C-021, C-050, C-051)

Status: **PENDING coordinator qualification**. On 2026-12-25 the
builder ran `make -C x86 test` in this worktree, on an existing build
directory (no `clean` directly before it): exit 0, every target. QEMU is
not ThinkPad validation: the canvas has not run on the ThinkPad, and
its drawing speed there is not measured.

- `canvas-test` (new) compares QEMU screendumps of `hwtest canvas` with
  the whole expected picture, at scale 3 and at scale 2 from
  `/etc/screen.conf`: 640×480, centred, cream border, every Game Boy
  pixel one uniform block. After the 3× picture the text screen is
  identical to the one before, and earlier text is still there. The
  picture uses the five token palettes; the approximated palettes 3, 6
  and 7 are not in it.
- `abi-test` compares all 16 `GFX_*` constants with the shared
  `c_sdk/sdcc/gfx.h` and links unchanged `paint.c`, which is not packed
  or run.
- `hwtest-test` requires the new `Graphics calls` and `Canvas` checks,
  including a killed program that was showing the canvas.

The first full run failed in `canvas-test`: the test's own helper did not
accept a command that prints nothing. The helper was fixed; the kernel
was not changed for it. An earlier build put `kernel.bin` at 82,952 B,
over its 81,920 B window. The kernel is now compiled with 4-byte stack
alignment (`-mpreferred-stack-boundary=2`): 80,136 B, 1,784 B free.

## PC SDK `malloc` (C-002)

Status: **PENDING coordinator qualification**. On 2026-12-24 the
builder ran `make -C x86 clean` and then `make -C x86 test` in this
worktree: exit 0, every target. QEMU is not ThinkPad validation.

`malloc` follows the Game Boy `kalloc` rules on a fixed 4,080-byte
heap. `hwtest-test` requires the `hwtest` `Memory` check to pass, which
now covers refused sizes, 16-byte steps, zeroed blocks and a heap used
to the last byte. `abi-test` compiles and links unchanged `cfile.c` and
`cblock.c`. Neither is packed or run: their `open` flags need a change
in `c_sdk/` first (`x86/docs/PARITY-NOTES.md`). The packed names and
the TRD1 count (69) are unchanged.

The first coordinator gate then failed in `hwtest-test`, after the first
`hwtest` run had passed: the background `jobloop` printed between the
PID and ` started`, so the test typed `kill live`. The guest was right
and the test was wrong. `hwtest.sh` now takes the PID and the `status`
number from the digits G-Shell printed (`jobloop` prints none while it
loops), and requires the status to be exactly 1. After the fix the
builder ran `make -C x86 hwtest-test` and then `make -C x86 test`, on
the existing build directory (no `clean` first): exit 0 both times.

## PC whole-file `cat` closed, `gbui_text_type` (C-041, C-022d)

Status: **PENDING coordinator qualification**. On 2026-12-24 the
builder ran `make -C x86 clean`, `make -C x86 console-test` and then
`make -C x86 test` in this worktree: exit 0, every target. QEMU is not
ThinkPad validation.

`console-test` requires the whole-file `cat` from the unchanged shared
`gsh.c`. `gb_console_size` now returns the kept lines (400) for an
unknown field, as the Game Boy macro does, so the expected `conprobe`
line changed from `bad 0` to `bad 400` and the `hwtest` console check
changed with it. `conprobe` also runs the key sequence of the Game Boy
`tests/test_key_char.py` through `gbui_text_type` and must print the
same result. Not tested on the PC: G-Shell's recovery `cat` loop, used
only when `/usr/bin/cat` is removed.

## PC self-test `hwtest` (C-100)

Status: **PENDING coordinator qualification**. On 2026-12-24 the
builder ran `make -C x86 test` in this worktree, on an existing build
directory (no `clean` first): exit 0, every target. QEMU is not
ThinkPad validation, and `hwtest` has not run on the ThinkPad.

`/usr/bin/hwtest` is built from `x86/user/hwtest.c` and uses existing
calls only. `make -C x86 hwtest-test` runs it three times in QEMU:

- every key answered correctly: 27 `PASS`, 0 `FAIL`, 1 `SKIP`, status 0,
  the summary on one VGA screen, and `/home/hwtest.log` equal to the
  printed report;
- wrong keys and `n`: `TESTS FAILED`, status 1. A running background job
  is refused first;
- every guided check skipped, then `r`, which resets the machine.

The one `SKIP` is Ctrl+C: this kernel does not deliver SIGINT to
programs yet. The power-off choice `o` is not exercised by this test;
`power-test` covers the `shutdown` program.

The new packed name changed the exact `/usr/bin` lists in `textapps.sh`
and `writefs.sh` and the row positions in `scrollback.sh`; the new motd
line changed the motd text in `cli.sh`.

## PC `/NAME` launch alias retired (C-006b)

Status: **PENDING coordinator qualification**. QEMU is not ThinkPad
validation.

`ns_spawn` no longer maps `/NAME` to `/usr/bin/NAME`, so `/echo x`
prints `Command not found` with status 2, as on the Game Boy. Tests that
typed `/echo`, `/cat`, `/ls`, `/pwd`, `/sort`, `/args`, `/sdhello`,
`/formattest`, `/termdemo` or `/gbtop` now type `/usr/bin/NAME` or the
bare name; `args` therefore prints argv[0] `/usr/bin/args`. Older
entries below still name the commands as they were typed then. Focused
check: `make -C x86 dirs-test` requires the exact `/echo x` output, then
`status` 2, then `/usr/bin/echo x` printing `x`.

## PC on the merged G-Shell, ls and cat (C-041, C-042b, C-052, C-053)

Status: **PENDING coordinator qualification**. On 2026-12-24 the
builder ran `make -C x86 clean` and then `make -C x86 test` in this
worktree: exit 0, every target. QEMU is not ThinkPad validation.

The tests now expect the current directory in the prompt, `ls` in
columns, and a whole-file `cat`. `x86/tests/gsh_expect.py` holds the
prompt pattern (an absolute path and `> ` at the start of a line) and
the exact column layout. PC defects found and fixed on the way:

- `console_readline` cut prompt titles at 20 characters; now 37.
- `gb_key()` did not end on a typed letter, so the shared editor missed
  typed text and the Ctrl save. It now follows C-042b. Backspace in a
  full-screen program is one result, and `gb_key_char` no longer
  returns Tab.

Known gap: Ctrl or Alt held with a letter that has no chord (Ctrl+S)
still types the letter. C-042b says chords type nothing.

## PC splash ring and wordmark in navy (OQ-12, C-043)

Status: **PENDING coordinator qualification**. Owner answer OQ-12
(2026-12-24): the splash ring and wordmark are navy. `mksplash.py`
now draws the logo's dark strokes and `PRESS ANY KEY` with the navy
token (`TX_RGB_NAVY` `0B3F56`) instead of ink; the derived shades
(deep navy, cream–navy blends, copper–navy, navy tint) replace the ink
blends so the antialiasing keeps its steps. Cream, copper, layout,
header format and the 24 KiB window are unchanged; the floppy stays
1,474,560 bytes. `splash-test` now counts navy and deep navy (navy ×
0.6) pixels, and `palette-test` requires splash palette entry 2 =
navy; both are intended owner changes, tolerances and pass rules
unchanged. Not yet run in this step; QEMU is not ThinkPad validation.

## PC palette tokens and shared splash logo (C-043)

Status: **PENDING coordinator qualification**. The source is in this
worktree. `x86/kernel/palette.h` is the PC token table, with the
guide's reference values. `vga.c` loads it into the VGA text DAC
(identity attribute palette, blink off). The console is ink on cream,
the first boot line is navy, and the `SCROLL` marker is an inverted
ink pill. `term.c` renders `gb_rowcolor` palettes 0–7 as Game Boy
text-on-background with token text colours. The power-off message
uses the token attribute. `mksplash.py` renders the shared
`docs/assets/tanux-logo.png` with the cream, copper and ink tokens.
No ABI or SDK call changed.

New focused check: `make -C x86 palette-test` (`x86/tests/palette.sh`,
wired into `make -C x86 test`). It runs host checks (guide tokens in
`palette.h`, VGA indices, no raw attributes in `term.c`/`vga.c`,
shared logo in the Makefile, splash palette entries 0–2 = cream,
copper, ink). It then boots QEMU and requires a cream field with ink
text on the text console. `splash-test` now reads cream, copper and
ink from `palette.h` too (no private colour constants); deep ink is
`mksplash.py` entry 3, ink × 0.6. Its tolerances and pass rules are
unchanged. `palette.sh` source checks now match C tokens with
flexible spacing and ignore comments, so reformatting does not break
them; the Makefile check requires every `tanux-logo.png` path it names
to be `docs/assets/tanux-logo.png`.

**Splash floppy budget.** The payload (16-byte header, 48-byte
palette, RLE) lives in the 48-sector window LBA 836–883 (24,576 B) of
the 2,880-sector, 1,474,560-byte floppy. The build fails above that
(`mksplash.py` and the Makefile `SPLASH_DATA_MAX` check). The measured
size is printed by `palette-test` as
`MEASURE: splash RLE N B, payload M B of 24,576 B window ...`.

| Item | Budget | Measured |
|---|---|---|
| Splash RLE (with end byte) | ≤ 24,512 B | 4,167 B (coordinator gate log, step 38: `MEASURE: splash RLE 4167 B, payload 4231 B of 24,576 B window (20345 B free, 9 sectors used of 48)`); `splash-test` and `palette-test` PASS |
| Splash payload | ≤ 24,576 B (48 sectors) | 4,231 B, 9 of 48 sectors (20,345 B free) |

This step had no shell, so it could not run `mksplash.py`; no number
is recorded until a run prints one.

Do not record PASS, sizes or SHA-256 until the coordinator runs an
independent `make -C x86 clean` and `make -C x86 test`. These steps
ran no build and no tests. QEMU is not ThinkPad validation: the
380ED's DAC, blink-off and colours are unvalidated.

## PC console size and typed keys for whole-file cat

Status: **PENDING coordinator qualification** — source implemented in
this worktree. The `gbunix.h` shim adds shared `gb_console_size`
(ABI v0 `console_size`, call 56; 80 / 25 / 400) and `gb_key_char`
(non-blocking `term_getchar`; Enter 13, Backspace 8, none -1) with
the Game Boy prototypes, so the Game Boy chain's `gsh.c` (C-039)
can build. PC-only `conprobe` is packed. Focused check:
`make -C x86 console-test`; it checks the whole-file G-Shell `cat`
only when the compiled `gsh.c` calls `gb_console_size`, otherwise
the 608-byte cut. That worktree's `gsh.c` was still the older one
(superseded 2026-12-24: the whole-file `cat` is now required).
Retained exact `/ls /usr/bin` listings now include `conprobe`;
scrollback expects 61 `/usr/bin` names with live first row
`sdargs`. Do not record PASS, sizes, or SHA-256 until the
coordinator runs an independent `make -C x86 clean` and
`make -C x86 test`. This step did not run tests. QEMU is not
ThinkPad validation.

## PC store.conf floppy mode

Status: **PENDING coordinator qualification** — source implemented in
this worktree. The kernel reads `/etc/store.conf` and keeps
`mode=fast` or `mode=live`. A missing or invalid file uses `fast`,
the owner default, and leaves a bad file on disk. Packed PC-only
`store` prints `mode fast` or `mode live`. ABI v0 `store_info` is
call 55. Overlay writes stay in RAM until floppy write-back lands,
so the applied mode does not yet change durability. Focused check:
`make -C x86 store-test`. Retained `/ls /usr/bin` listings now
include `store`. Scrollback expects 60 `/usr/bin` names; live first
row is `sdargs`. Keys still map onto Game Boy buttons. The
graphics canvas is still absent. Do not record PASS, sizes, or
SHA-256 until the coordinator runs an independent `make -C x86
clean` and `make -C x86 test`. This step did not run tests. QEMU
is not ThinkPad validation.

## PC input set and input.conf

Status: **PENDING coordinator qualification** — source implemented in
this worktree. The PC input set is the keyboard. The factory floppy
packs `/etc/input.conf` (`set=keyboard`). The kernel reads that file.
A missing or invalid file keeps the keyboard set and leaves a bad
file on disk. Packed PC-only `input` prints `set keyboard` and
`map buttons`. ABI v0 `input_info` is call 54. Keys still map onto
Game Boy buttons so unchanged shared apps run; rollback of that map
stays a later slice. Focused check: `make -C x86 input-test`.
Retained `/ls /etc` listings now include `input.conf`. Retained
`/ls /usr/bin` listings now include `input`. Scrollback expects 59
`/usr/bin` names; live first row stays `screen`. `/etc/store.conf`
is still unread. The graphics canvas is still absent. Do not record
PASS, sizes, or SHA-256 until the coordinator runs an independent
`make -C x86 clean` and `make -C x86 test`. This step did not run
tests. QEMU is not ThinkPad validation.

## PC per-platform display and screen.conf scale

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Display code keeps native VGA 80×25 and Game Boy
canvas-mode 160×144 / 20×18 in `x86/kernel/display.c`. The kernel
reads `/etc/screen.conf` and applies scale 2 or 3. A missing or
invalid file uses scale 3 and leaves a bad file on disk. Packed
PC-only `screen` prints `text 80x25`, `canvas 160x144`,
`cells 20x18` and `scale N`. ABI v0 `display_info` is call 53.
Focused check: `make -C x86 display-test`. Retained `/ls /usr/bin`
listings now include `screen`. Scrollback expects 58 `/usr/bin`
names, live first row `screen`, one-line look-back `sched`, and
12-row look-back first row `ls`. The graphics canvas is still
absent, so scale does not change the VGA picture. `/etc/store.conf`
is still unread. PC input-set rollback stays a later slice. Do not
record PASS, sizes, or SHA-256 until the coordinator runs an
independent `make -C x86 clean` and `make -C x86 test`. This step
did not run tests. QEMU is not ThinkPad validation.

## PC /etc G-Shell cat newline gate fix

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Independent gate attempt 2 failed `make -C x86 test`
at `etc-test`: `cat /etc/screen.conf output 'scale=3\n\n' !=
'scale=3\n'`. The packed files and G-Shell are unchanged. Unchanged
`c_sdk/sdcc/gsh.c` prints the file bytes and then one more newline.
`x86/tests/etc.sh` now requires that exact G-Shell output for
`scale=3` and `mode=fast`. Focused check remains `make -C x86
etc-test`. Do not record PASS, sizes, or SHA-256 until the
coordinator runs an independent `make -C x86 clean` and `make -C
x86 test`. This step did not run tests. QEMU is not ThinkPad
validation.

## PC /etc kernel load-window gate fix

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Independent gate attempt 1 failed `make -C x86 test`
while building `kernel.bin`: `kernel 82332 exceeds 160-sector load
window` (80 KiB is 81,920 bytes). The previous `/etc` slice is kept.
`x86/kernel/ns.c` now shares one packed-file listing walk and one
`dir_next` packed-file walk for `/usr/bin` and `/etc`. Kernel C files
compile with `-Os` so `kernel.bin` can stay inside the existing
160-sector window. LBA 169, stage2, and the 80 KiB window are
unchanged. Focused check remains `make -C x86 etc-test`. Do not
record PASS, sizes, or SHA-256 until the coordinator runs an
independent `make -C x86 clean` and `make -C x86 test`. This step
did not run tests. QEMU is not ThinkPad validation.

## PC /etc configuration directory

Status: **PENDING coordinator qualification** — source implemented in
this worktree. The PC namespace now synthesizes `/etc` (resolve ID 6).
The factory floppy packs `/etc/screen.conf` (`scale=3`) and
`/etc/store.conf` (`mode=fast`). Focused check: `make -C x86 etc-test`
requires packed `/ls` of `/` to list `home/`, `usr/`, `etc/` and the
three factory text files; packed `/ls /etc` to list `screen.conf` then
`store.conf`; `cat /etc/screen.conf` to print `scale=3`;
`cat /etc/store.conf` to print `mode=fast`; missing `/etc/init.conf`
and `/screen.conf` to print `open failed`; and `rmdir /etc` to print
`rmdir failed`. Retained exact packed `/ls` checks in `textapps.sh`
and `writefs.sh` now include `etc/`. This image does not yet apply
scale or floppy mode, and it does not yet ship a PC input config.
`/etc` stays, like `/home`. Do not record PASS, sizes, or SHA-256
until the coordinator runs an independent `make -C x86 clean` and
`make -C x86 test`. This step did not run tests. QEMU is not
ThinkPad validation.

## PC CLI FILE stdio listing-order review fix

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Independent review blocked the previous FILE stdio
slice: `x86/user/user.ld` dropped the `;` after `_bss_end = .`,
and retained `/ls /usr/bin` checks listed `reboot` before
`readline`. Packed names follow ASCII order, so `readline` comes
before `reboot`. I kept the packed `fmtdemo`, `readline`,
`sdstream` and `streamdemo` work. `user.ld` again ends `_bss_end`
with `;`. Retained exact listings now expect `pwd`, `readline`,
`reboot`, `sched`. Scrollback expects 57 `/usr/bin` names, live
first row `sched`, one-line look-back `reboot`, and 12-row
look-back first row `jobloop` with whole-row `ls` and `pwd`.
`cfile` and `cblock` stay unpacked: they read the file back, so
the portable open is `O_RDWR|O_CREAT`. See
`x86/docs/PARITY-NOTES.md`. `malloc` stays absent. Do not record
PASS, sizes, or SHA-256 until the coordinator runs an independent
`make -C x86 clean` and `make -C x86 test`. This step did not run
tests. QEMU is not ThinkPad validation.

## PC command-line FILE stdio demos

Status: **PENDING coordinator qualification** — source implemented in
this worktree. PC `x86/sdk` now provides SDCC-style FILE stdio.
Unchanged `c_sdk/examples/fmtdemo.c` packs as factory `fmtdemo`,
unchanged `c_sdk/examples/readline.c` packs as factory `readline`,
unchanged `c_sdk/sdcc/streamtest.c` packs as factory `sdstream`,
and unchanged `c_sdk/examples/streamdemo.c` packs as factory
`streamdemo`. Focused check: `make -C x86 cli-test` keeps the earlier
exact CLI strings and then requires exact `fmtdemo` output
`Value:-3276` then `65535 beef BEEF % !`, exact `sdstream` output
`SDCC stream OK` after `cd /home`, exact `streamdemo` output
`FILE I/O OK`, `readline` `You typed: hello` after a typed line,
and `readline` `EOF` after Ctrl+D. Retained `/ls /usr/bin` listings
now include those four names; scrollback expects 57 `/usr/bin`
names, live first row `sched`, one-line look-back `reboot`, and
12-row look-back first row `jobloop`. `capture`, `cfile` and
`cblock` stay unpacked: unchanged sources use host-C `O_CREAT` 1;
see `x86/docs/PARITY-NOTES.md`. `malloc` stays absent. The TRD1
packed-name cap stays 80 and the packed-byte cap stays 320 KiB.
User links add `--gc-sections`. Do not record PASS, sizes, or
SHA-256 until the coordinator runs an independent `make -C x86 clean`
and `make -C x86 test`. This step did not run tests. QEMU is not
ThinkPad validation.

## PC command-line sdcp, sdfmt and sddata

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Unchanged `c_sdk/sdcc/copy.c` packs as factory `sdcp`,
unchanged `c_sdk/sdcc/formattest.c` packs as factory `sdfmt`, and
unchanged `c_sdk/sdcc/initialized.c` packs as factory `sddata`.
Focused check: `make -C x86 cli-test` keeps the earlier exact CLI
strings and then requires `sdcp` usage `sdcp SRC DST`, exact
`Copied.` for `sdcp /motd.txt /home/cp`, `Destination exists` on a
second copy, `Same path` for `sdcp /home/cp /home/cp`, exact
`sdfmt` output `C -32768 65535 BEEF % !`, and exact `sddata` output
`Z` with status 0. Retained `/ls /usr/bin` listings now include
those three names; scrollback expects 53 `/usr/bin` names, live
first row `pwd`, one-line look-back `procdemo`, and 12-row
look-back first row `gsh`. `capture` stays unpacked: unchanged
source uses host-C `O_CREAT` 1; see `x86/docs/PARITY-NOTES.md`.
FILE-stdio and `malloc` demos stay unpacked. The TRD1 packed-name
cap stays 80 and the packed-byte cap stays 320 KiB. Do not record
PASS, sizes, or SHA-256 until the coordinator runs an independent
`make -C x86 clean` and `make -C x86 test`. This step did not run
tests. QEMU is not ThinkPad validation.

## PC command-line sdargs argv[0] gate fix

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Independent gate attempt 1 failed `make -C x86 test`
at `cli-test`: `sdargs alpha beta` printed `3`, `/usr/bin/sdargs`,
`alpha`, `beta`, and the focused check had required argv[0]
`sdargs`. Unchanged `gsh.c` resolves a factory name through
`shell_path` and `spawn_fg` copies that path into argv[0]. Game
Boy G-Shell does the same (`tests/test_startup_args_pyboy.py`
expects `/usr/bin/sdargs`). The focused check now requires that
exact four-line output. Packed `sdwc`, `sdcmp`, `sduniq` and
`sdargs` are unchanged. Do not record PASS, sizes, or SHA-256
until the coordinator runs an independent `make -C x86 clean` and
`make -C x86 test`. This step did not run tests. QEMU is not
ThinkPad validation.

## PC command-line sdwc, sdcmp, sduniq and sdargs

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Unchanged `c_sdk/ports/wc.c`, `cmp.c` and `uniq.c`
pack as the Game Boy SDCC names `sdwc`, `sdcmp` and `sduniq`.
Unchanged `c_sdk/sdcc/args.c` packs as factory `sdargs`. Focused
check: `make -C x86 cli-test` keeps the earlier exact CLI strings
and then requires exact `sdwc /home/t` counts, `sduniq` /
`sduniq -c` lines, `sdcmp` identical and differing results, and
exact `sdargs alpha beta` output `3`, `/usr/bin/sdargs`, `alpha`,
`beta`. Retained `/ls /usr/bin` listings now include those four
names; scrollback expects 50 `/usr/bin` names, live first row
`proc_peer`, one-line look-back `pg`, and 12-row look-back first
row `formattest`. `capture` stays unpacked: unchanged source uses
host-C `O_CREAT` 1; see `x86/docs/PARITY-NOTES.md`. The TRD1
packed-name cap stays 80 and the packed-byte cap stays 320 KiB.
Do not record PASS, sizes, or SHA-256 until the coordinator runs
an independent `make -C x86 clean` and `make -C x86 test`. This
step did not run tests. QEMU is not ThinkPad validation.

## PC command-line ramdisk 320 KiB gate fix

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Independent gate attempt 5 failed `make -C x86 test`
at `x86/build/ramdisk.img`: `mkramdisk: image 287862 exceeds
262144-byte cap`. Packing unchanged `uniq` through `false` made the
TRD1 image larger than 256 KiB. The packed-byte cap is now 320 KiB.
VGA scrollback cells moved to conventional `0x00090000` after that
window. Splash LBAs moved to 828 and 836, and the test-only power
flag moved to LBA 884. Packed `uniq` through `false` is unchanged.
Do not record PASS, sizes, or SHA-256 until the coordinator runs an
independent `make -C x86 clean` and `make -C x86 test`. This step
did not run tests. QEMU is not ThinkPad validation.

## PC command-line misleading-indentation review fix


Status: **PENDING coordinator qualification** — source implemented in
this worktree. Independent gate attempt 4 failed `make -C x86 test`
while compiling unchanged `c_sdk/ports/strings.c`. GCC
`-Wall -Werror` treated line 19
`if(n==4) putchar(10); close(fd); return 0;` as fatal
`-Wmisleading-indentation`, so `strings.o` did not compile.
Every `CSDK_CLI` object now adds
`-Wno-error=misleading-indentation`. The warning stays visible
and is not fatal. Kernel, `x86/sdk`, and PC-only helpers keep
fatal `-Werror`, including `-Wmisleading-indentation`. Packed
`uniq` through `false` is unchanged. Do not record PASS, sizes,
or SHA-256 until the coordinator runs an independent
`make -C x86 clean` and `make -C x86 test`. This step did not run
tests. QEMU is not ThinkPad validation.

## PC command-line exit-noreturn review fix

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Independent review blocked the previous CLI slice
because unchanged `c_sdk/ports/false.c` ends `main` in `exit(1)`
with no `return`. The PC `stdlib.h` shim declared `exit` without
`noreturn`, so `-ffreestanding -fno-builtin -Wall -Werror` treated
the missing return as a fatal `-Wreturn-type` error and `false.o`
did not compile. SDK `exit` and `_exit` are now declared
`__attribute__((noreturn))`. Both implementations call the next
layer, then loop forever, matching Game Boy `exit`, which does
not return. `cli-test` now requires the exact three packed
`/motd.txt` lines from `strings /motd.txt`. Do not record PASS,
sizes, or SHA-256 until the coordinator runs an independent
`make -C x86 clean` and `make -C x86 test`. This step did not run
tests. QEMU is not ThinkPad validation.

## PC command-line preprocessor-cast review fix

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Independent review blocked the previous CLI slice
because `x86/kernel/ns.c` compared ramdisk and overlay ID ranges with
`(int)` casts inside `#if`. The C preprocessor cannot evaluate those
casts, so `ns.c` failed to compile and `make -C x86 test` could not
build the kernel. Those two checks now compare the unsigned macros
without casts. `cli-test` also requires the exact G-Shell `status`
line `2` after `uniq -c` with no FILE, and the exact line `1` after
differing `cmp`. Do not record PASS, sizes, or SHA-256 until the
coordinator runs an independent `make -C x86 clean` and
`make -C x86 test`. This step did not run tests. QEMU is not
ThinkPad validation.

## PC command-line listing-order review fix

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Independent review blocked the previous CLI slice
because `x86/tests/textapps.sh` and `x86/tests/writefs.sh` expected
`/ls /usr/bin` to show `fault` before `false`. Packed names follow
ASCII order, so the listing is `false` then `fault`. Those two
exact checks now use that order. Overlay IDs now start at 112,
after packed IDs through the 80-name cap, and `writefs-test`
requires G-Shell `ls /usr/bin` to show overlay `ovname`.
`cli-test` requires exact `Differ at byte 1` for
`cmp /home/t /home/u`. Do not record PASS, sizes, or SHA-256
until the coordinator runs an independent `make -C x86 clean` and
`make -C x86 test`. This step did not run tests. QEMU is not
ThinkPad validation.

## PC command-line uniq, cmp, sum, strings, basename, dirname, true and false

Status: **PENDING coordinator qualification** — source implemented in
this worktree. The TRD1 packed-name cap is 80. Unchanged
`c_sdk/ports/uniq.c`, `cmp.c`, `strings.c`, `basename.c`,
`dirname.c`, `true.c` and `false.c`, plus `c_sdk/sdcc/ports/sum.c`,
pack through the generic `CSDK_CLI` Makefile list. `CSDK_CLI`
objects also add `-Wno-error=unused-parameter` so unused `argc` /
`argv` in `true.c` and `false.c` stay visible warnings. Focused
check: `make -C x86 cli-test` keeps the exact `sh /home/go` output
and then requires exact `uniq` / `uniq -c` lines, `uniq -c`
status 2, `cmp` identical and differing results, exact `sum`,
`strings`, `basename`, `dirname`, and `true` / `false` statuses
0 / 1. Retained `/ls /usr/bin` listings now include those eight
names; scrollback expects 46 `/usr/bin` names, live first row
`nest`, one-line look-back `ls`, and 12-row look-back first row
`edit`. `capture` stays unpacked: unchanged source uses host-C
`O_CREAT` 1; see `x86/docs/PARITY-NOTES.md`. Do not record PASS,
sizes, or SHA-256 until the coordinator runs an independent
`make -C x86 clean` and `make -C x86 test`. This step did not run
tests. QEMU is not ThinkPad validation.

## PC command-line CLI exact-output review fix

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Independent review blocked the previous CLI slice
because `x86/tests/cli.sh` accepted `sh /home/go` output when
`alpha one` appeared at least twice, `beta two` at least once, and
`2 4 19` appeared. A `head -1` or `tail -1` that ignored `-N`,
including a broken new `atoi`, would still pass. The focused check
now strips `\r` and requires the exact four-line output
`alpha one`, `alpha one`, `beta two`, `2 4 19`, with those exact
line counts. Do not record PASS, sizes, or SHA-256 until the
coordinator runs an independent `make -C x86 clean` and
`make -C x86 test`. This step did not run tests. QEMU is not
ThinkPad validation.

## PC command-line CLI compile-flag review fix

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Independent review blocked the previous CLI slice
because the generic `CSDK_CLI` compile rule used `-Werror` without
`-Wno-error=sign-compare`. Unchanged `head.c`, `tail.c` and `wc.c`
compare `unsigned int` with `int`, which `-Wextra -Werror` treats
as a hard error. Those objects now compile with `CSDK_CLI_CFLAGS`,
matching the existing `filecopy.o` exception: the warning stays
visible and is not fatal. Kernel, `x86/sdk`, and PC-only helpers
keep fatal `-Werror`. Do not record PASS, sizes, or SHA-256 until
the coordinator runs an independent `make -C x86 clean` and
`make -C x86 test`. This step did not run tests. QEMU is not
ThinkPad validation.

## Owner hardware validation of P4b3c

Owner note (AJ, 2026-12-23): the P4b3c floppy image (commit
`a7c8104`) works on the real ThinkPad 380ED. This records that
owner hardware validation of P4b3c. Later QEMU runs on this
worktree are not ThinkPad validation.

## PC command-line utilities grep, head, tail and wc

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Unchanged `c_sdk/ports/grep.c`, `head.c`, `tail.c`
and `wc.c` pack through the generic `CSDK_CLI` Makefile list and
`x86/sdk` `stdlib.h` / `ctype.h` shims. `CSDK_CLI` objects compile
with `-Wno-error=sign-compare`. Focused check:
`make -C x86 cli-test` (editor-saved script, `sh`, `echo` with `>`,
then exact `sh /home/go` output `alpha one`, `alpha one`,
`beta two`, `2 4 19`). Retained `/ls /usr/bin`
listings now include those four names; scrollback expects 38
`/usr/bin` names, live first row `head`, one-line look-back
`gsh`, and 12-row look-back first row `badhdr`. Hardware skips
and the remaining portable CLI names are in
`x86/docs/PARITY-NOTES.md`. Do not record PASS, sizes, or SHA-256
until the coordinator runs an independent `make -C x86 clean` and
`make -C x86 test`. This step did not run tests. QEMU is not
ThinkPad validation.

## PC chain sync with main after the 2026-12-23 integration

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Synced with main after the 2026-12-23 integration.
Shared `c_sdk/sdcc/gsh.c` now has M4b `kill` and `jobs` lines
`PID done STATUS`. Copied shared apps add `-Wno-error=parentheses`
so unchanged `gsh.c:21` `while(c=*s++)` stays a visible warning.
Focused check: `make -C x86 jobs-test` (`kill PID` then wait
status 137). Do not record PASS, sizes, or SHA-256 until the
coordinator runs an independent `make -C x86 clean` and
`make -C x86 test`. This step did not run tests. QEMU is not
ThinkPad validation.

## PC keyboard-first mapping status

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Owner mapping 2026-12-23: Enter = A, Esc = B, lone
Ctrl = Start, lone Alt = Select, Space types a space. Focused check:
`make -C x86 keys-test`. Independent review blocked attempt 1: the
editor sequence Enter, Esc, Ctrl could pass if Esc did nothing, and
the G-Shell Esc check ran after the prompt was already back. The
focused test now inserts twice, deletes with Esc, and requires the
saved file to start with `a` and not `aa`. It also types `echo keepln`,
sends Esc, requires no G-Shell reprint or `keepln` output before
Enter, then requires the intact command after Enter. Retained tests
that used Space as A or Enter as Start now send Enter or a lone Ctrl
tap. Do not record PASS, sizes, or SHA-256 until the coordinator runs
an independent `make -C x86 clean` and `make -C x86 test`. This step
did not run tests. QEMU is not ThinkPad validation.

## PC jobs and M4a signals status

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Shared `proc_signal` is PC `int 0x80` call 52. Packed
`procdemo`, `proc_root`, `proc_peer`, and PC-only `jobloop`. Focused
check: `make -C x86 jobs-test`. Independent gate attempt 1 failed
`scrollback-test` because packing those names made `/ls /usr/bin`
34 lines: a 12-row Shift+PageUp then showed the `ls` command and
earlier names, not the boot greeting. That half-screen check now
requires the earlier `/ls /usr/bin` command and names. The walk-back
still requires `TanuX PC 32-bit i386`. One-line look-back still
requires `filecopy`. Independent gate attempt 2 passed scrollback
and then failed `jobs-test`: `x86/tests/jobs.sh` sent the splash
dismiss key and closed the QEMU monitor immediately, unlike every
other harness, so the splash stayed at `waiting for key`. The jobs
harness now keeps that monitor client open for 80 ms after
`sendkey`, waits for a fresh G-Shell prompt after each command, and
allows 150 seconds for the QEMU run. Independent review attempt 3
blocked because `jobs.sh` could not detect one leaked slot: one extra
spawn still succeeded on a 4-identity table, the final `jobs` block
was never compared with the baseline, and the second background PID
was never checked as gone. After the first collect the test now starts
two background `jobloop` jobs and a foreground killer, which fills
the table, then requires the final `jobs` block to match the
baseline and both fill PIDs to be gone. `jobloop` prints
`jobloop: tick` so the background-progress check sees continued
scheduling. The QEMU budget is 180 seconds. Do not record PASS,
sizes, or SHA-256 until the coordinator runs an independent
`make -C x86 clean` and `make -C x86 test`. This step did not run
tests. QEMU is not ThinkPad validation.

## PC PIT scheduler status

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Loaded programs use PIT round-robin with quantum 2
ticks, per-slot kernel stacks, `yield`, and `sleep`. A parent exit
or ring-3 fault cancels live descendants at once. Focused check:
`make -C x86 sched-test` (two CPU-bound children overlap, a sleeper
wakes, a lone sleeper and a parent waiting on that sleeper resume,
a faulting non-root parent cancels its spinning child without wait,
held slots from `proc_info(0,11)` and free pages return). Retained
`textapps-test`, `writefs-test` and `scrollback-test` now expect
packed `sched` in `/ls /usr/bin`. Do not record PASS, sizes, or
SHA-256 until the coordinator runs an independent `make -C x86 clean`
and `make -C x86 test`. This step did not run tests. Kernel size is
left to the existing 160-sector `kernel.bin` assert. Kernel-stack
high-water is unmeasured. x87 state is not saved on a switch.
QEMU is not ThinkPad validation.

## PC user manual status

Status: **PENDING coordinator qualification** — source implemented in
this worktree. `x86/docs/USER-MANUAL.md` is the PC user manual.
`/MANUAL.TXT` is the 80-column packed copy. `/motd.txt` includes
`Type pg MANUAL.TXT for the manual.` Focused check:
`make -C x86 manual-test` (`pg MANUAL.TXT` shows its first page and
`q` returns). Do not record PASS, sizes, or SHA-256 until the
coordinator runs an independent `make -C x86 clean` and
`make -C x86 test`. This step did not run tests. QEMU is not
ThinkPad validation.

## PC-only pager status

Status: **PENDING coordinator qualification** — source implemented in
this worktree. PC-only `/usr/bin/pg` pages a file or stdin. `q`
returns from the whole `pg FILE...` invocation, and the last screen
of a non-final file waits for a key. Focused check:
`make -C x86 pager-test`. Pipes are not available yet, so that test
uses packed files and typed keyboard stdin. Do not record PASS,
sizes, or SHA-256 until the coordinator runs an independent
`make -C x86 clean` and `make -C x86 test`. This step did not run
tests. QEMU is not ThinkPad validation.

## Console scrollback status

Status: **PENDING coordinator qualification** — source implemented in
this worktree. VGA text keeps a 400-line bounded scrollback.
Shift+PageUp/PageDown, Shift+Up/Down, and G-Shell B+Up/Down /
Select+Up/Down keys are in the tree. History checks count the
G-Shell reprint `\n> command\n`. Console writes leave the interrupt
flag unchanged. The focused scrollback test walks Shift+PageUp until
the boot greeting is visible. Independent gate attempt 3 failed
because the 64,000-byte ring in kernel BSS pushed `_kernel_end` into
the ramdisk load window at `0x00040000`. Those cells now live at
conventional `0x00080000`. Independent review attempt 4 blocked
because Esc+Up called `require_earlier` after a one-line look-back
that can show only `ls /usr/bin` names. That check now requires the
revealed `cat` line, a one-row shift of the live dump, and `SCROLL`.
Focused check: `make -C x86 scrollback-test`. Do not record PASS,
sizes, SHA-256, or `_kernel_end` until the coordinator runs an
independent `make -C x86 clean` and `make -C x86 test`. This step
did not run tests. QEMU is not ThinkPad validation. Opening gbtop
clears the 400-line VGA history, matching C-032g. The scrollback
window still assumes conventional RAM through `0x0008F9FF`.

## Power, kernel-shell gsh, and key-map status

Status: **PENDING coordinator qualification** — source implemented in
this worktree. Reboot, shutdown, Ctrl+Alt+Del, kernel-shell `gsh`,
and the owner-revised Enter/Space/Ctrl+D mapping are in the tree.
Focused check: `make -C x86 power-test`, plus `writefs-test` for the
editor Enter/Space case and Ctrl+D `Cancelled.` `power-test` now also
covers Up/Down prompt history, `clear` keeping history, Ctrl+C
leaving the session, and Ctrl+D at the prompt. Do not record PASS,
sizes, or SHA-256 until the coordinator runs an independent
`make -C x86 clean` and `make -C x86 test`. This step did not run
tests. Independent review blocked attempt 2 because those history
and Ctrl+D prompt checks were missing. QEMU PM1a / `0xF4` now require
the test-only LBA 756 flag.

## P4b status

Status: **PENDING coordinator qualification** — source implemented in
this worktree on the P3i foundation. A bounded RAM overlay sits on the
read-only TRD1 image. Create, write, append, truncate, seek, rename,
unlink, mkdir, rmdir, whiteout, and the GBC raw calls used by packed
apps are implemented. Overlay bytes live in PMM pages and are lost on
reboot. Unchanged `edit`, `copy`, `filecopy`, and `sh` sources are
packed, plus the PC helper `ovfill`. Focused check:
`make -C x86 writefs-test`. `version` may report `TanuX PC P3h`. Do
not record PASS, sizes, or SHA-256 until the coordinator runs an
independent clean build and QEMU suite. Attempt 1 was blocked because
`ns_file` treated every packed file as an overlay file. Packed opens
now use `overlay_has_file`. Attempt 2 was blocked because
`stream_bind` ignored a non-zero writer, a partial overlay write left
the descriptor behind, and the `writefs.sh` edit check could pass on
`open failed`. Attempt 3 was blocked because `overlay.c` called the
static `free_entries()` helper before its definition, which is a
`-Werror` compile error. That declaration is now in place. `ovfill`
and `writefs.sh` now require the 128-entry count and the 1 MiB data
total at ENOSPC, and `ovfill clean` checks leftover overlay entries.
Attempt 4 was blocked because `dir_next` returned the overlay ID
of a copied-up packed file, so the unchanged `ls.c` walk skipped
later packed names. Packed names now keep `32+index` in that walk.
Attempt 5 was blocked because `spawn` still loaded the packed
program after an overlay replacement or whiteout. User `spawn` now
loads the effective overlay path and checks its i386 header.
Attempt 6 was blocked because `writefs.sh` redirected onto
`/usr/bin/cat` (refused by unchanged `sh.c`), required `version`
text without running `version`, required G-Shell `ls` to print
`x/` while `list_one` omitted the slash, and protected factory
directories without recording or implementing GBC rename/rmdir
and live-CWD rewrite. Those items are now implemented: G-Shell
`ls` prints `/` after a directory, empty factory directories
except `/` and `/home` may be renamed or removed, and a directory
rename rewrites held CWDs. Attempt 7 was blocked because
`make -C x86 test` compiled unchanged `c_sdk/sdcc/filecopy.c` with
`-Werror=sign-compare`. Line 32 compares `int n` with
`unsigned int` `65520u-total`. Only `filecopy.o` now uses
`-Wno-error=sign-compare` so that warning stays visible without
failing that object. Other copied apps, the kernel, and `x86/sdk`
keep fatal `-Werror`. `c_sdk/` is not edited. Attempt 8 was blocked because
`overlay_restore` rebound a renamed factory directory without
checking whether the original path was reused. Restore now returns
`-EEXIST` and changes nothing when that path holds a live file or
directory, or when a rewritten child path would collide.
`writefs.sh` covers that collision. Attempt 9 was blocked because
`overlay_map_factory` mapped every path under `/usr` through the
`/usr` binding, so a renamed factory directory stayed reachable at
its original path. Mapping now rejects the original path of a
rebound or hidden factory directory before that ancestor match.
`ns_list` treats a reused original name as an ordinary overlay
directory. Overlay names stay at 11 characters so `dir_next` fits
the 13-byte GBC entry. Redirected fd 1 and fd 3 share one overlay
offset. `writefs.sh` checks the renamed `/usr/local` paths and
sends the extra `filecopy` Done Enter. Independent gate attempt 4
failed because `ovfill raw` required a lone 1 MiB file while `/zz`
still occupied overlay data, so the helper stopped short of the
cap and `gb_replace_if` did not return `-2`. `ovfill raw` now
fills the remaining overlay bytes, including a short committed
prefix, then requires one more write to fail. Independent
measurement is still pending.

## P3i status

Status: **PENDING coordinator qualification** — source implemented in
this worktree on the P3h foundation. The PC G-Shell prompt is
`/usr/bin> `. The Game Boy 20×18 console API is mapped onto VGA text.
Unchanged `gbtop`, `ls`, `pwd`, `sort`, `args`, `hello`, `termdemo`
and `formattest` sources are packed; SDCC `hello` uses ramdisk name
`sdhello` so the P3c `hello` loader example stays. `gbtop_worker` is
deferred to P4c because it needs concurrent execution. Focused check:
`make -C x86 textapps-test`. Do not record PASS, sizes, or SHA-256
until the coordinator runs an independent clean build and QEMU suite.

## P3h status

Status: **PENDING coordinator qualification** — source implemented in
this worktree on the P3g foundation. A bounded read-only logical
namespace is synthesized over the packed TRD1 files. Each process-table
slot stores a CWD. `chdir`, `pwd`, `ls`, `open`, and resolve follow the
live CWD. Default G-Shell CWD stays `/`. Kernel-shell `ls`/`cat` stay a
flat packed-file view. Focused check: `make -C x86 dirs-test`.
`version` may report `TanuX PC P3h`. Do not record PASS, sizes, or
SHA-256 until the coordinator runs an independent clean build and QEMU
suite.

Acceptance (for qualification):

- Default `pwd` prints `/`; default `ls` still lists `motd.txt` and `chello`
- `cd /home`, empty `ls /home`, relative `cat motd.txt` fails, `/motd.txt` works
- Child `/cat` inherits `/home`; `cd /usr/bin` lists `chello` and `gsh`
- Failed `cd /nope` leaves CWD unchanged; `mkdir` stays read-only
- `exit` returns to the kernel shell; kernel `ls` still lists packed names
- Free pages return to the pre-G-Shell baseline after fallback
- Preserve P3a–P3g boot, diagnostics, ramdisk, syscalls, loader, SDK,
  spawn/wait, G-Shell fallback, splash, and the interactive kernel shell
- QEMU success is not ThinkPad validation

Limitations:

- Synthesized read-only directories; no writable overlay or GBUFS
- No `/proc` or `/dev`
- Packed names still at most 15 characters and 16 files
- `/` listing also prints packed program names for the retained G-Shell
  `ls` transcript; those programs open only as `/usr/bin/NAME`
- Wait-driven children; four held identities
- QEMU is not ThinkPad validation

## P3g status

Status: **PENDING coordinator qualification** — source implemented in
this worktree on the P3f foundation. A real-mode splash stage shows the
TanuX leaf-and-wordmark with `PRESS ANY KEY` before kernel diagnostics
and before G-Shell. Continue on a key or a COM1 byte, then restore text
mode 03h. Focused check: `make -C x86 splash-test`. `version` may
report `TanuX PC P3g`; this tree still reports `TanuX PC P3f` so the
retained version assertions stay unchanged. Do not record PASS, sizes,
or SHA-256 until the coordinator runs an independent clean build and
QEMU suite.

Acceptance (for qualification):

- Stage1 remains exactly 512 bytes; floppy image remains 1,474,560 bytes
- Kernel load window and ramdisk LBAs stay unchanged
- Splash appears first among the new boot graphics, before kernel
  diagnostics and G-Shell
- Serial prints `TanuX splash: waiting for key` then `TanuX splash: continue`
- After a key, text mode returns and G-Shell or the kernel shell prompt
  appears
- Splash payload stays at most 24 KiB; the source
  artwork is `docs/assets/tanux-logo.png` (C-043; the P3g-era
  `x86/assets/tanux-logo.png` was removed on 2026-12-24)
- Preserve i386 BIOS floppy boot, PIT/keyboard/VGA/serial, P2c–P3f
  behaviour, and the interactive kernel shell as fallback
- ThinkPad 380ED VGA mode 13h is expected to work and is not yet
  physically validated
- QEMU success is not ThinkPad validation

Limitations:

- Real-mode VGA mode 13h only; no VBE desktop
- No splash timeout; boot waits for a key or serial byte
- Stage1 still prints the BIOS text greeting before stage2 loads the splash
- QEMU success is not ThinkPad validation

## P3f status

Status: **PENDING coordinator qualification** — source implemented in
this worktree on the P3e foundation. Unchanged `c_sdk/sdcc/gsh.c` is
built with the i386 SDK shims and packed as ramdisk `gsh`. Boot runs
that image as PID 2 after diagnostics. Missing, unloadable, faulted,
or exited G-Shell prints why and falls back to the kernel shell.
Focused check: `make -C x86 gsh-test`. `version` may report
`TanuX PC P3f`. Retained
smoke/memory/userprobe/userreturn/userctx/userident/userfd/ramdisk-test/syscall-test/loader-test/sdkapps-test/spawn-test
stay in `make -C x86 test`. Do not record PASS, sizes, or SHA-256
until the coordinator runs an independent clean build and QEMU suite.

Acceptance (for qualification):

- Stage1 remains exactly 512 bytes; floppy image remains 1,474,560 bytes
- G-Shell prompt appears after diagnostics
- `ls` lists ramdisk names, including `motd.txt`
- `cat motd.txt` prints the packed motd in the output after that command
- `/echo` and `chello` run as child programs; `/echo` prints
  `child-echo` as its own line after the command
- An unknown command reports `Command not found`
- `rm motd.txt` reports `fs: read-only filesystem` and `rm failed`
- `exit` returns to the kernel shell
- Write operations report a read-only filesystem error
- Preserve i386 BIOS floppy boot, PIT/keyboard/VGA/serial, P2c–P2f
  diagnostics, ramdisk, public syscalls, the i386 loader, the SDK
  apps, spawn/wait, and the interactive kernel shell as fallback
- QEMU success is not ThinkPad validation

Limitations:

- Read-only ramdisk; no GBC tile console or writable overlay
- Wait-driven children; four held identities
- QEMU success is not ThinkPad validation

## P3e status

Status: **PENDING coordinator qualification** — source implemented in
this worktree on the P3d foundation. Replaces the single P2e identity
with a four-slot BSS process table and adds public `getpid`, `spawn`,
and `wait`. `spawn` loads a ramdisk i386 image as a child of the
caller. `wait` runs a ready child to completion and returns its
status. The SDK maps G-Shell `getpid`, `spawn`, `spawn_fg`, and
`waitpid`. Focused check: `make -C x86 spawn-test`. `version` reports
`TanuX PC P3e`. Retained
smoke/memory/userprobe/userreturn/userctx/userident/userfd/ramdisk-test/syscall-test/loader-test/sdkapps-test
stay in `make -C x86 test`. Do not record PASS, sizes, or SHA-256
until the coordinator runs an independent clean build and QEMU suite.

Acceptance (for qualification):

- Stage1 remains exactly 512 bytes; floppy image remains 1,474,560 bytes
- `run spawn` starts `echo` and `cat`, waits, and sees status 0
- After each wait, including nested `nest` wait, the parent resumes
  with its own PID, ESP, and callee-saved registers
- Nested spawn depth is rejected when four identities are held; `nest`
  prints the spawn return code and exactly two nested parent resumes
- A faulting child returns status 255 to the parent
- A child that spawns a grandchild and then faults still returns 255;
  free pages and free slots return so the parent can spawn three more
  READY children
- Free pages return to the pre-run baseline after `run spawn`
- `version` reports `TanuX PC P3e`
- Preserve i386 BIOS floppy boot, PIT/keyboard/VGA/serial, P2c–P2f
  diagnostics, ramdisk, public syscalls, the i386 loader, the SDK
  apps, and the interactive kernel shell as fallback
- No G-Shell launch in this slice

Limitations:

- Wait-driven child execution; no preemptive scheduler
- One mapped user window; four held identities
- QEMU success is not ThinkPad validation

## P3d status

Status: **PENDING coordinator qualification** — source implemented in
worktree v11-auto-x86-roadmap-8 on the P3c foundation. Adds an i386
C SDK under `x86/sdk/`: crt0, P3b `int 0x80` stubs, a
`gbunix.h`-compatible library, and a freestanding libc subset.
Unchanged `c_sdk/examples/chello.c`, `c_sdk/sdcc/echo.c`, and
`c_sdk/sdcc/cat.c` are compiled with include-path shims only;
`c_sdk/` is not edited. `c_sdk/sdcc/chello.c` is absent, so the
examples source is the closest equivalent. The three binaries are
packed into the ramdisk. Focused check: `make -C x86 sdkapps-test`
runs `chello`, `echo a b c`, and `cat motd.txt`, requires exact
output, and requires free pages to return after each run.
`version` reports `TanuX PC P3d`. Retained
smoke/memory/userprobe/userreturn/userctx/userident/userfd/ramdisk-test/syscall-test/loader-test
stay in `make -C x86 test`. Do not record PASS, sizes, or SHA-256
until the coordinator runs an independent clean build and QEMU suite.

Acceptance (for qualification):

- Stage1 remains exactly 512 bytes; floppy image remains 1,474,560 bytes
- `run chello` prints exactly `Hello from C!`
- `run echo a b c` prints exactly `a b c`
- `run cat motd.txt` prints the exact `motd.txt` bytes
- Free pages return to the pre-run baseline after each of those runs
- `version` reports `TanuX PC P3d`
- Preserve i386 BIOS floppy boot, PIT/keyboard/VGA/serial, P2c–P2f
  diagnostics, ramdisk `ls`/`cat`, public syscalls, the i386 loader,
  and the interactive kernel shell as fallback
- No G-Shell launch in this slice

Limitations:

- Fixed load base; no relocation, scheduler, or private address spaces
- One user identity; ramdisk basenames only; files stay read-only
- SDK `open` is read-only; no seek, spawn, or G-Shell
- `c_sdk/sdcc/chello.c` does not exist; `c_sdk/examples/chello.c` is used
- QEMU success is not ThinkPad validation

Independent test commands (coordinator):

```sh
make -C x86 clean && make -C x86
make -C x86 test
# or focused:
make -C x86 sdkapps-test
```

## P3c status

Status: **PENDING coordinator qualification** — source implemented in
worktree v11-auto-x86-roadmap-7 on the P3b foundation. Adds an
architecture-tagged i386 executable format modeled on the GBC GBX
header, a ramdisk loader, host-built `hello`/`fault` programs packed
into the rootfs, and kernel-shell `run NAME [ARGS]`. The loader maps
payload+BSS (at most 64 KiB) at `0x08000000` and a 16 KiB stack at
`0x08010000`, passes `argc`/`argv`, runs as PID 2, and frees every
page on exit or fault. SM83 GBX files are rejected with a clear
message. `version` reports `TanuX PC P3c`. Focused checks:
`make -C x86 loader-test` plus retained
smoke/memory/userprobe/userreturn/userctx/userident/userfd/ramdisk-test/syscall-test.
Do not record PASS, sizes, or SHA-256 until the coordinator runs an
independent clean build and QEMU suite.

Acceptance (for qualification):

- Stage1 remains exactly 512 bytes; floppy image remains 1,474,560 bytes
- `run hello alpha beta` prints argv and exits; shell continues
- Bad header, SM83 GBX, wrong architecture, and oversized files are
  rejected with clear messages
- A fault in a loaded program is recovered
- Free pages return to the pre-run baseline after each attempt
- `version` reports `TanuX PC P3c`
- Preserve i386 BIOS floppy boot, PIT/keyboard/VGA/serial, P2c–P2f
  diagnostics, ramdisk `ls`/`cat`, public syscalls, and the
  interactive kernel shell as fallback
- No G-Shell launch in this slice

Limitations:

- Fixed load base; no relocation, scheduler, or private address spaces
- One user identity; ramdisk basenames only; files stay read-only
- Diagnostic demos still use the two-page identity-mapped window
- QEMU success is not ThinkPad validation

Independent test commands (coordinator):

```sh
make -C x86 clean && make -C x86
make -C x86 test
# or focused:
make -C x86 loader-test
```

## P3b status

Status: **PENDING coordinator qualification** — source implemented in
worktree v11-auto-x86-roadmap-6 on the P3a foundation. Adds the first
public x86 system-call gate at `int 0x80` (DPL 3). Call numbers and
semantics are in [ABI-X86.md](ABI-X86.md): `exit`, `read`, `write`,
read-only `open` on the ramdisk, `close`, and `readdir`. User pointers
and lengths are checked against the calling context owned pages.
Kernel addresses, page zero, wraparound, and overlong lengths return
`-EFAULT` without a kernel fault. The P2f descriptor table grows to 8
BSS slots. Public stdin is a blocking line-buffered keyboard read.
P2c–P2f diagnostics and vector `0x30` remain. A ring-3 stub writes
hello, opens and reads `motd.txt`, checks `-EBADF`/`-EFAULT`, and
exits with status 7. `version` reports `TanuX PC P3b`. Focused checks:
`make -C x86 syscall-test` plus retained
smoke/memory/userprobe/userreturn/userctx/userident/userfd/ramdisk-test.
Do not record PASS, sizes, or SHA-256 until the coordinator runs an
independent clean build and QEMU suite.

Acceptance (for qualification):

- Stage1 remains exactly 512 bytes; floppy image remains 1,474,560 bytes
- `int 0x80` is a DPL 3 gate; vector `0x30` remains diagnostic-only
- Ring-3 stub `write(1)` emits hello; `open`/`read` of `motd.txt` emits
  the ramdisk contents; kernel reports exit status 7
- Bad fd returns `-EBADF`; bad pointers return `-EFAULT` with no kernel
  fault
- `version` reports `TanuX PC P3b`
- Preserve i386 BIOS floppy boot, PIT/keyboard/VGA/serial, P2c–P2f
  diagnostics, ramdisk `ls`/`cat`, and the interactive kernel shell
- No i386 program loader or G-Shell launch in this slice

Limitations:

- Kernel still writes the ring-3 stub; there is no executable loader
- Two identity-mapped user pages; one user identity; no scheduler
- Ramdisk names are basenames; files stay read-only
- Public stdin blocking is implemented but not driven by `syscall.sh`
- QEMU success is not ThinkPad validation

Independent test commands (coordinator):

```sh
make -C x86 clean && make -C x86
make -C x86 test
# or focused:
make -C x86 syscall-test
```

## P3a status

Status: **PENDING coordinator qualification** — source implemented in
worktree v11-auto-x86-roadmap-5 on the P2f foundation. Raises the kernel
load window from 64 sectors to at most 160 sectors through stage2
(stage2 at most 8 sectors), packs a read-only ramdisk from `x86/rootfs/`,
loads it with BIOS INT 13h into conventional memory, validates magic and
CRC32, copies a good image above 1 MiB into PMM-owned pages, and adds
kernel-shell `ls` and `cat`. Bad magic or CRC disables the ramdisk with
a clear message and still reaches the shell. The kernel frees only pages
it allocated for the high copy. Focused checks: `make -C x86 ramdisk-test`
plus retained smoke/memory/userprobe/userreturn/userctx/userident/userfd.
Do not record PASS, sizes, or SHA-256 until the coordinator runs an
independent clean build and QEMU suite.

Acceptance (for qualification):

- Stage1 remains exactly 512 bytes; floppy image remains 1,474,560 bytes
- Stage2 is at most 8 sectors; kernel binary is at most 160 sectors
- Ramdisk LBA is fixed after the kernel window; image at most 256 KiB
- `ls` lists shipped `README.TXT` and `motd.txt` with sizes
- `cat` prints those file contents, bounded
- A deliberately corrupted image under `x86/build/` is rejected for CRC
  and still reaches the shell
- Free-page accounting: successful copy consumes the reported ramdisk
  pages; CRC reject leaves the free-page count unchanged
- `version` reports `TanuX PC P3a`
- Preserve i386 BIOS floppy boot, PIT/keyboard/VGA/serial, P2c–P2f
  diagnostics, and the interactive kernel shell as fallback
- No public syscall ABI, i386 program loader, or G-Shell launch in this
  slice

Limitations:

- Read-only packed files; no paths, write, or directories
- Names at most 15 characters; at most 16 files
- Conventional ramdisk window assumes kernel BSS/stack stay below
  `0x00040000`
- Help text remains the retained P1d command list
- QEMU success is not ThinkPad validation

Independent test commands (coordinator):

```sh
make -C x86 clean && make -C x86
make -C x86 test
# or focused:
make -C x86 ramdisk-test
```

## P2f status

Status: **PENDING coordinator qualification** — source implemented in
worktree v11-auto-x86-roadmap-4 on the P2e foundation. Adds one bounded
kernel-internal 4-slot console descriptor table for the existing user
identity: fd 0 stdin console read, fd 1 stdout console write, fd 2
stderr console write, fd 3 closed. The table is owned by PID 2 and the
current generation, not by a page address. Live stdout/stderr writes
emit one bounded integer token on VGA and serial. Invalid fd, wrong
direction, zombie, and missing identity are rejected and emit nothing.
Stdin read while live returns 0 (EOF). A ring-3 stub may request the
same stdout write through the armed `0x30` diagnostic gate using
integer tokens only, then take the existing USER exit. On exit or
fault every descriptor is closed before the identity becomes a zombie.
Collect still requires matching PID+generation. After collect,
sequential relaunch installs a fresh table. P2d isolation/fault/cleanup
and P2e identity/collect remain required. Vector `0x30` remains an
armed diagnostic gate, not a public syscall ID. No public ABI,
filesystem, open-by-path, files, waitpid from user, blocking stdin,
scheduler, or loader. Focused checks: `make -C x86 userfd` plus
retained smoke/memory/userprobe/userreturn/userctx/userident. Do not
record PASS, sizes, or SHA-256 until the coordinator runs an
independent clean build and QEMU suite.

Acceptance (for qualification):

- Create installs fds 0/1/2 for PID 2 and the current generation; fd 3
  is closed; descriptors are not page addresses
- Live kernel-internal stdout write emits the token on VGA and serial
- Write to fd 0, read from fd 1 or fd 2, fd 3, other invalid fds, and
  a missing identity are rejected and emit nothing
- Stdin read while live returns 0 (EOF)
- Ring-3 stdout write through the armed diagnostic gate, then USER exit
- Exit or fault closes every descriptor before the identity is a zombie
- Zombie query shows zero open descriptors; zombie write/read fails
- Matching collect succeeds; later generation has a fresh table
- Unreaped create does not replace PID 2, generation, or descriptors
- P2d isolation/fault/cleanup and P2e PID/generation/parent/collect/
  fault-status checks remain required; free-page count is restored
- Serial lines include `fd: pid 2 owns 0/1/2`, `fd: live stdout write`,
  `5911`, `fd: invalid direction rejected`, `fd: invalid fd rejected`,
  `5913`, `fd: ring3 stdout write`, `fd: closed on exit`,
  `fd: zombie write rejected`, `ident: matching collect`,
  `fd: later generation fresh table`, `fd: fault closed descriptors`,
  `ident: fault collected`, `uctx: free_pages `, and
  `fd: ok (kernel-internal console descriptors only)`
- `version` reports `TanuX PC P2f`
- Preserve i386, BIOS 1.44 MB floppy, 32 MiB QEMU goal, PIT/keyboard/VGA/
  serial, P2c returning probe, P2d context checks, P2e identity checks,
  and the interactive shell
- Process record remains at most 64 static BSS bytes; descriptor table
  at most 32 static BSS bytes; still exactly two live user pages

Limitations:

- One user identity only; no process table
- Console descriptors only; no files, filesystem, or open-by-path
- No waitpid from user; collect is kernel-internal
- No blocking stdin; live stdin read is EOF
- Vector `0x30` remains diagnostic-only, not a public syscall ID
- Identity-mapped two-page window; no private address space
- QEMU success is not ThinkPad validation

Independent test commands (coordinator):

```sh
make -C x86 clean && make -C x86
make -C x86 test
# or focused:
make -C x86 userfd
```

## P2e status

Status: **PENDING coordinator qualification** — source implemented in
worktree v11-auto-x86-roadmap-3 on the P2d foundation. Adds one
kernel-internal process identity for the existing disposable user
context: logical PID 2, parent PID 1, session generation that never
repeats, ready/running/exited/faulted state, exit status 0 or internal
fault status 255, immediate page free on exit/fault, and collect only
with matching PID+generation. Unreaped create cannot replace PID 2 or
the generation. After collect, sequential relaunch may reuse PID 2 with
the next generation. P2d isolation, fault, cleanup, and two-page
ownership remain required. Vector `0x30` remains an armed diagnostic
gate, not a public syscall ID. No process table, waitpid from user,
scheduler, general ABI, or loader. Focused checks: `make -C x86
userident` plus retained smoke/memory/userprobe/userreturn/userctx.
Do not record PASS, sizes, or SHA-256 until the coordinator runs an
independent clean build and QEMU suite.

Acceptance (for qualification):

- Create assigns PID 2 and a nonzero generation; parent is 1; the live
  identity is queryable and is not a page address
- Explicit exit frees the two user pages immediately and retains exit
  status 0 until collect
- Unreaped create is rejected and does not replace PID 2 or generation
- Stale-generation collect and missing-identity collect are rejected
- Matching collect succeeds; a later create reuses PID 2 with an
  incremented generation
- Recovered ring-3 fault retains internal status 255, then collect
  succeeds; free-page count is restored
- P2d live second create, invalid entry/stack, kernel-page isolation,
  page-zero absence, repeat cleanup, second-context isolation,
  kernel-read fault, and relaunch-after-fault remain required
- Serial lines include `ident: pid 2 gen 1 parent 1`,
  `ident: live queryable`, `ident: exit status 0 after page free`,
  `ident: unreaped create rejected`,
  `ident: stale generation collect rejected`, `ident: matching collect`,
  `ident: later generation `, `ident: fault status 255 retained`,
  `ident: fault collected`, and
  `ident: ok (one kernel-internal user identity only)`
- `version` reports `TanuX PC P2e`
- Preserve i386, BIOS 1.44 MB floppy, 32 MiB QEMU goal, PIT/keyboard/VGA/
  serial, P2c returning probe, P2d context checks, and the interactive
  shell

Limitations:

- One user identity only; no process table
- No waitpid from user; collect is kernel-internal
- Fault status 255 is an internal diagnostic, not a public signal
- Identity-mapped two-page window; no private address space
- QEMU success is not ThinkPad validation

Independent test commands (coordinator):

```sh
make -C x86 clean && make -C x86
make -C x86 test
# or focused:
make -C x86 userident
```

## P2d status

Status: **PENDING coordinator qualification** — source implemented in
worktree v11-auto-x86-context on the P2d foundation. Audits the bounded
disposable user-context lifecycle: two owned PMM pages, validated
entry/stack ranges, lifetime from create through explicit `USER` exit or
ring-3 fault, rejection of a second live create, sequential reuse after
cleanup, kernel-page isolation, relaunch after fault, and cleanup that
revokes user bits and frees the pages. Repeat cleanup and a free-page
leak check run before the shell. Vector `0x30` remains an armed
diagnostic gate, not a public syscall ID. No scheduler, general ABI, or
loader. Focused checks: `make -C x86 userctx` plus retained
smoke/memory/userprobe/userreturn. Do not record PASS, sizes, or
SHA-256 until the coordinator runs an independent clean build and QEMU
suite.

Acceptance (for qualification):

- One context owns exactly two allocated user pages; kernel maps stay
  supervisor; page frame 0 stays not-present
- Out-of-range entry and stack values are rejected
- A second create while the first context is still live is rejected and
  does not replace the owned pages
- Explicit exit returns to the kernel; a ring-3 null read and a ring-3
  kernel-page read are recovered as faults rather than panics
- Cleanup and repeat cleanup restore supervisor maps and the free-page
  count; a later sequential context does not inherit the previous stack
- Serial lines include `uctx: memory owned`, `uctx: second create rejected`,
  `uctx: live maps isolated`, `uctx: invalid entry rejected`,
  `uctx: invalid stack rejected`, `uctx: explicit exit ok`,
  `uctx: repeat cleanup ok`, `uctx: first maps revoked`,
  `uctx: fault recovered`, `uctx: fault cleanup ok`,
  `uctx: repeat cycles ok`, `uctx: second context created`,
  `uctx: second context isolated`, `uctx: second context exit ok`,
  `uctx: kernel read blocked`, `uctx: relaunch after fault ok`, and
  `uctx: ok (bounded disposable user context only)`
- `version` reports `TanuX PC P2d`
- Preserve i386, BIOS 1.44 MB floppy, 32 MiB QEMU goal, PIT/keyboard/VGA/
  serial, P2c returning probe, and the interactive shell

Limitations:

- One live context only; sequential reuse after cleanup; not a process table or scheduler
- Identity-mapped two-page window; no private address space
- Kernel writes the diagnostic stub; no executable loader
- Fault recovery discards the user context; no signals or restart
- IF remains clear in ring 3; no user IRQ delivery
- QEMU success is not ThinkPad validation

Independent test commands (coordinator):

```sh
make -C x86 clean && make -C x86
make -C x86 test
# or focused:
make -C x86 userctx
```

## P2c status

Status: **PENDING coordinator qualification** — source implemented in
worktree v11-x86-p2c from qualified P2b base **a6b2504**. Adds a safe
returning privilege-changing interrupt path for one controlled ring-3
diagnostic while retaining the P2b terminal kernel-return path. ISR
common path saves/restores DS/ES/FS/GS; returning service uses integer
tokens only (no pointer args, no public syscall numbering); unknown
diagnostic ops return explicit `USER_DIAG_ERR_UNKNOWN`; user stub proves
ring-3 resume via a user-page counter then exits through the existing
terminal probe. Gate remains armed-only; kernel maps stay supervisor;
probe pages are revoked with no free-page leak. Focused checks:
`make -C x86 userreturn` and retained `userprobe`/smoke/memory. Do not
record PASS, sizes, or SHA-256 until the coordinator runs an independent
clean build and QEMU suite. Not a process scheduler, app loader, or
public ABI.

Acceptance (for qualification):

- Returning `int 0x30` restores user selectors, GP regs (result in EAX),
  flags and hardware frame; actual ring-3 resume confirmed
- Unknown diagnostic operation returns explicit error in EAX
- Terminal `USER` magic still uses the verified P2b kernel-resume path
- Serial lines include `user: returning service ok`, `user: unknown op error ok`,
  `user: ring3 resume confirmed`, and
  `user: probe ok (returning+terminal ring3 diagnostic only)`
- `version` reports `TanuX PC P2c`
- Preserve i386, BIOS 1.44 MB floppy, PIT/keyboard/VGA/serial, P2b tests

Independent test commands (coordinator):

```sh
make -C x86 clean && make -C x86
make -C x86 test
# or focused:
make -C x86 userreturn
make -C x86 userprobe
```

## P2b status

Status: **PASS** — independent clean build and QEMU suite on Kitsune,
2026-12-21, after correcting the saved INT return address, preserving
cdecl registers, restoring kernel segments, limiting the DPL3 gate to
the armed probe, and rejecting unallocated and paging-structure frames.
Smoke, user probe + shell continuity, VGA readback and 16/32/64 MiB
paging overhead all passed. Free pages 3803/7895/16079; paging overhead
5/9/17 pages; no probe leak. Kernel 18,931 bytes; floppy 1,474,560 bytes.
SHA-256: `f83b0b6d835872ef66d718c24646addebaca7012832a25a545e7bf0ad9bd0ebc`.
Qualified reference commit for this P2c worktree base: **a6b2504**.
Physical ThinkPad validation remains deferred; P2b is not a general
syscall ABI or complete process isolation.

Acceptance:

- Kernel-owned GDT with user code/data (0x1B/0x23) and a 386 TSS (0x28)
  supplying SS0/ESP0 for privilege-changing interrupts
- Isolated user-accessible probe pages only; all other identity maps remain
  supervisor; page frame 0 stays not-present
- Single controlled ring-3 diagnostic: intentional `int 0x30`, verified
  interrupt frame (CS/SS RPL=3, EIP/ESP in user pages, EAX magic), resume in
  kernel with no free-page leak
- Deterministic serial lines including
  `user: probe ok (descriptor+ring3 diagnostic only)`
- Focused QEMU regression `make -C x86 userprobe` plus existing smoke/memory
- Shell continues after the probe; `version` reports `TanuX PC P2b`
- Preserve i386, BIOS 1.44 MB floppy path, PIT/keyboard/VGA/serial, P2a paging
- Explicit non-claims: not complete process isolation, not a scheduler, not a
  general syscall ABI, not an application loader

Independent test commands (coordinator):

```sh
make -C x86 clean && make -C x86
make -C x86 test
# or focused:
make -C x86 userprobe
```

## P2a status

Status: **PASS** — independent clean build and QEMU tests on Kitsune,
2026-12-21. Repeated after correcting the inline assembly condition-code
clobber. QEMU smoke, interactive shell and VGA readback passed; measured
free pages before/after and paging overhead:
16 MiB 3808/3803 (5), 32 MiB 7904/7895 (9), 64 MiB 16096/16079 (17).
Floppy image 1,474,560 bytes; kernel 15,778 bytes; SHA-256:
`46d97f7b5b44d38f5ee91c569ff747c45f6a13e120882186268caaccf61f12db`.
Physical validation remains pending and does not block subsequent development.
Qualified reference commit for this P2b worktree base: **681153e**.

Acceptance:

- Classic 4 KiB i386 identity map from PMM-backed page directory/tables
- Supervisor-only mappings; page zero unmapped; no PSE/PAE; no `invlpg`
- CR3 load and CR0.PG enable before IDT/PIC/PIT/keyboard path
- Serial lines: `paging: selftest ok`, `paging: CR0.PG enabled`, exact
  `free_after + overhead_pages == free_before` with `overhead == 1 + tables`
- Existing shell commands still work; `version` reports `TanuX PC P2a`
- `make -C x86 test` (smoke + memory) on QEMU Pentium at 16/32/64 MiB
- Preserve P1d coverage; 1.44 MB floppy image path unchanged
- No rings, syscalls, disk access, or physical hardware claims

## P1d status

Status: **PASS** — independent clean build and repeated QEMU shell checks
on Kitsune, 2026-12-21. Source implemented by Cursor and reviewed, corrected
and tested directly by the coordinator. Verified reference: 539ebcc.

- Boot sector 512 bytes, stage2 2,048 bytes, kernel 13,506 bytes; floppy
  image 1,474,560 bytes. SHA-256:
  `bf630a61dc8adee265ef65ca1000806b83bb68d83dd56806b9eb6922179891c0`.
- `make -C x86 clean && make -C x86 test` passed twice after source corrections.
  Final qualification: real QEMU Pentium BIOS boot at 32 MiB, six E820 entries,
  PMM self-test, PIT/keyboard IRQ and breakpoint, VGA greeting, all six shell
  commands, unknown command, edited echo, Shift, Caps Lock, overflow discard
  and subsequent command, clear and repeated prompt. Actual VGA text-memory
  readback verified clear/help/prompt. No kernel success debug-exit.
- Separate QEMU test with COM1 absent verified VGA shell prompt.
- Corrected unused function build error; independent Shift keys and Caps Lock
  repeat handling; overlong line discarded through Enter; serial optional.
  Tightened test assertions to distinguish echoed input from command output.

| QEMU RAM | Free 4 KiB pages above 1 MiB (P1d) |
|---|---:|
| 16 MiB | 3808 |
| 32 MiB | 7904 |
| 64 MiB | 16096 |

The image is ready for the **owner's first removable-floppy boot test** on
IBM ThinkPad 380ED. No physical hardware or disk has been tested/written.
The OS has no disk driver or filesystem yet. Keep this image separate from
later development and do not install on the internal disk.

## P1c status

Status: **PASS** — independent clean build and repeated QEMU checks on
Kitsune, 2026-12-21. Stage1 512 bytes, stage2 2,048 bytes, kernel
11,810 bytes, floppy image 1,474,560 bytes. QEMU 32 MiB boot returned
SMOKE:OK (exit 33), including timer, keyboard and breakpoint. Six E820
entries and allocator self-test passed. The table above is from that run.

Coordinator corrected an unnecessary low-address BIOS data area
dereference rejected by GCC: the allocator already excludes all RAM below
1 MiB. Also validate E820 using 64-bit endpoints and clip valid intervals
to the 64 MiB managed window; retain rejection of malformed 64-bit wrap,
reserved overlaps and disabled usable records. Tests include the legitimate
reserved region ending at 4 GiB and high-address records. No physical disk
or hardware validation performed.

## P1b status

Status: **PASS** — clean build and repeated headless QEMU smoke test
verified on Kitsune, 2026-12-21. Cursor implemented the source; the
project coordinator ran the build and tests independently.

- Freestanding GCC i386 build produced the 1,474,560-byte floppy image.
- Boot sector: 512 bytes, valid signature; kernel ELF32 Intel 80386.
- Kernel binary: 8,546 bytes (P1 baseline: 1,997 bytes).
- Kernel ELF load segments are R-E and RW; no GNU-stack or RWX warnings.
- QEMU Pentium, 32 MiB: actual BIOS boot, TanuX greeting, IDT, PIC,
  PIT timer ticks, keyboard IRQ injection of a and b, handled breakpoint,
  VGA row-0 readback, and SMOKE:OK; expected QEMU exit status 33.

## Prior P1 measured results

The following records the earlier P1 checkpoint only. It is not a P1b
verification.

Status then: PASS — native i386 build and headless QEMU BIOS boot
verified on Kitsune, 2026-12-21. Cursor wrote the implementation; the
project coordinator ran the tests after Cursor could not invoke its shell.

- Compiler: existing GCC in freestanding 32-bit i386 mode; no packages installed.
- Boot sector: 512 bytes; signature verified.
- Kernel binary: 1,997 bytes; ELF32 Intel 80386.
- Floppy image: 1,474,560 bytes.
- QEMU ISA debug exit status: 33 (expected success).
- Serial transcript: protected mode, GDT selectors, C entry, COM1, VGA
  row-0 readback, SMOKE:OK.
- Linker warnings at that time: missing GNU-stack note and RWX load
  segment. P1b build resolved these warnings.

## Limitations already known

- No physical ThinkPad 380ED boot; QEMU shell and paging gates passed for P2a
- P2b adds descriptor/TSS groundwork and one controlled ring-3 diagnostic only
- P2c adds a returning diagnostic path only; still not a general syscall ABI
- No process table, scheduling, general syscall ABI, or application loader
- P2d is one disposable two-page context with diagnostic exit/fault cleanup
- P2e is one kernel-internal user identity; no waitpid from user
- P2f is one kernel-internal console descriptor table; no files or blocking stdin
- P3a is a read-only ramdisk with kernel-shell `ls`/`cat`
- P3b adds a public `int 0x80` ABI and ramdisk I/O
- P3c adds an i386 loader; G-Shell is not launched
- P3d adds an i386 C SDK and packed `chello`/`echo`/`cat`; G-Shell is not launched
- No GBC jump-table duplication
- QEMU success is not hardware validation
- Physical hardware and further IRQ/exception stress testing remain pending
- First physical floppy boot is eligible from the P1d image; only the owner may perform it
- P2c, P2d, P2e, P2f, P3a, P3b, P3c and P3d PASS metrics are withheld until coordinator qualification
