# GBC desktop round trip — next bounded slice (development)

Branch `v11-gbc-desktop-integration`, after M4b and the TanuX splash merge.
Not released. Scope is userspace only: no kernel, ABI or format change
unless a measured defect requires one.

## Goal

One everyday task works end to end with consistent controls:
G-Shell → `desk` → Places › Home → Files → choose a file → Open → Edit →
change text → save → back in Files at the same folder → Close → Desk →
System › Exit to shell, with the change persisted in SRAM.

## Done in this step

- `tests/test_desk_edit_pyboy.py` drives exactly that path on the real
  ROM in PyBoy, on both SRAM profiles, and checks the saved bytes.
- A failed save (no free blocks) was reported by Files as "Unable to
  open". The editor now exits 3 when edits were not saved (2 still means
  it refused to open the file) and Files shows "Not saved". The test
  covers this on the 128 KiB profile and was confirmed to fail against
  the previous Files binary.

## Done in step 2: Desk › Apps › Notes

Branch `v11-gbc-notes-development` from 797b40a. Userspace only: Desk
changed; edit, Files, kernel, ABI and save format unchanged.

- (Superseded in 0.7.5: Apps › Notes now runs the graphical editor
  `/usr/bin/notes`; see [GBUI](GBUI.md) and the user manual. The record
  below describes this step as it was.)
- Apps › Notes runs `/usr/bin/edit /home/notes.txt` as before. The editor
  keeps its controls (B delete, Start save and exit, B+Start cancel) and
  its exit codes: 0 saved or cancelled, 2 refused the file, 3 not saved.
- When edit returns, Desk redraws itself as the caller, with the pointer
  where it was, and shows one status-bar line (until the next redraw):
  * **Notes saved** (normal palette) when the file's bytes changed. Exit 0
    alone cannot tell a save from a cancel, so Desk takes a fingerprint of
    notes.txt before and after the launch: two 8-bit running sums
    (Fletcher-style, order-sensitive) read a byte at a time through the
    raw open/read/close gates, 0 for an absent file. Saving identical text
    therefore shows nothing; so does a cancel.
  * **Notes not saved** (alert palette) for any nonzero edit status (2, 3
    or a signal), and **Launch failed** if the spawn itself fails, as for
    Paint and Tasks.
- The launch path and argument now come from two six-entry tables
  instead of nested conditionals; that pays for most of the new code.

**Size.** Measured from the linked SDCC area table (memory inventory),
not the GBX length. Desk code 3,810 → 3,948 bytes, BSS 55 → 63, linked
high water 3,865 → 4,011 bytes, so 85 bytes of the 4,096-byte arena
remain (231 before). GBX 4,178 → 4,389 bytes. A first draft (16-bit
rotate over a 40-byte buffer, three messages) needed 4,105 bytes and did
not link. edit (3,652 high water, 445 free) and Files (4,056, 40 free)
are unchanged. Only desk differs in the new report
[memory-desk2-0.7.4.json](benchmarks/memory-desk2-0.7.4.json); the
other 64 entries are byte-identical to desk1.

**Evidence (serial, focused tier).** `tests/test_desk_notes_pyboy.py` runs
on both SRAM profiles: create (notes.txt absent) → save → Desk shows Notes
saved with the pointer unmoved → reopen shows the saved text → insertion
then B+Start → Desk with no notice → System › Exit to shell, file = `a`.
Failure: a 47-byte notes.txt (inline) with every block allocated, so one
insertion needs a block. Desk shows Notes not saved and the file is
unchanged. The same test fails against the previous Desk (rebuilt
byte-identical from HEAD in a scratch copy): there is no notice after a save.
Also passed: quick 4/4, gbui 10/10 (includes the Files round trip),
test_memory_inventory (33), test_qualification, test_splash_pyboy. The
full suite was not run (frozen candidate is verified elsewhere).

## Step 3: Files confirms successful edits (built once; not yet measured or tested)

Branch `auto-gbc-files` from 424b1b9. Userspace only: Files and the GBUI
picker library (linked by Files alone) changed. edit, Desk, Notes,
kernel, ABI and save format unchanged.

- After Edit returns 0 and the chosen file's bytes changed, the browser
  comes back at the same folder with **Saved** on its status row (row 16,
  normal palette). This is not a modal, so no extra click is needed, and
  the next listing (any navigation, Refresh or another launch) clears it.
  Same detection as Desk: a Fletcher-style pair of 8-bit sums over the
  file, taken before and after the launch through the raw gates. It reads
  at most 255 bytes, which covers edit's 200-byte limit; edit refuses
  longer files with status 2. Cancel (B+Start) and a save of identical
  bytes therefore show nothing. A real change whose sums happen to match
  would also show nothing, but no false "Saved" can appear.
- Unchanged: editor controls and exit codes (0 saved or cancelled, 2
  refused, 3 not saved), the **Not saved** modal for status 3, **Unable
  to open** for other nonzero statuses, Run/Copy/Paint dispatch, Close to
  the caller.
- SDK: `gbui.h` exports `const char *gbui_status`, a one-shot status line
  for the next browser or picker listing. It replaces the picker's private
  `message` pointer, so `Path too long` and `Entry changed` use the same
  row as before. The redundant reset of this pointer on entry was removed:
  every path that sets it redraws, which clears it before returning.
- Compaction that pays for it (not yet measured):
  * `files.c`: the two `ui_notice` calls are merged into one with a single
    " Files" title; the Run special case is replaced by parallel
    path/argument tables (`chosen` is the Run path).
  * `file_picker.c`: `join()` computes `names[selected]` and its trailing
    slash once, instead of five and two times (u8×13 indexing), and
    terminates in one store. The two selection returns share one exit.
    "   Open" is one shared literal. The Tools palette is `manage+1`. The
    entry reset is gone.
  * New BSS: 7 bytes (three sum/scratch bytes, fd, stamp).

**Size: not yet measured.** No compiler was run in this step. Before
anything else, compile Files (compile-only `.sym` sizing, then the
linked memory inventory) and confirm the image still fits the
4,096-byte arena (40 bytes free before). If it does not link, compact
further before qualifying anything else. After the rebuild:
`apps/files`, the factory ROMs and `dist/ROM-MANIFEST.json` change. The
`files` row in [PROGRAM-CATALOG](PROGRAM-CATALOG.md) and a new
memory report (bump `CURRENT_REPORT` in `tools/memory_inventory.py`) must
be regenerated from the real binary. Only `files` should differ from
desk2.

**Rebuild 1 (gate log, not re-run here).** The factory rebuild linked
Files: GBX 4,321 → 4,324 bytes, matching `dist/ROM-MANIFEST.json`. The
independent quick gate then failed only `verify_reference`, because the
catalog row still said 4,321. The row now reads 4,324; no source changed.
Still not done: linked high water and arena bytes free (memory inventory),
`docs/RESOURCE-REPORT.json` (regenerate with `tools.resource_report`, since
later offsets move as well), and the focused PyBoy tests.

**Evidence: none yet.** `tests/test_files_save_pyboy.py` (new, both
SRAM profiles, registered in the `gbui` and `full` profiles) covers:
- the save path: Saved on row 16 at /home; Refresh clears it; an identical
  save and a cancel each show nothing; Close → Desk → Exit; the file is
  `aabc`;
- the failure path: a 47-byte file with every block allocated still shows
  the Not saved modal, OK returns with no Saved line, and the file is
  unchanged.

It needs the rebuilt ROM. Against the current ROM it is expected to fail
at the first Saved assertion, which shows that the test detects the
missing feature. The existing `tests/test_desk_edit_pyboy.py` and
`test_desk_notes_pyboy.py` are unchanged and should still pass: the
first never checks row 16, and the second does not involve Files. The
`ui_pick` regression in `tests/test_gui_pyboy.py` (Path too long on row
16) exercises the renamed status pointer.

## Step 4: controls contract audit

Branch `auto-gbc-controls` from 8298130. Userspace only: one SDK library
function (`ui_notice`, linked by Files alone) changed. Desk, edit,
fileview, fileops, filecopy, Paint, GBTop, kernel, ABI and save format
are unchanged.

**The rule set.** On the GBC desktop:
1. **A activates** the control under the pointer (button, menu item,
   list row). Disabled controls do nothing.
2. **B is Back/Cancel.** It closes the open menu, modal or helper screen,
   or goes back one level. It never saves and never leaves Desk.
3. **Close** (row 0, columns 14–19, on every GBUI window) returns to the
   caller: the previous screen of the same program, or the program that
   launched it. No app returns directly to G-Shell when Desk launched it.
4. **Desk is left only by System › Exit to shell** (click System, release
   A, click again). There is no B or Start shortcut.

**Audit, from source** (`c_sdk/sdcc/*.c`, `c_sdk/sdcc/lib/*.c`):

| Screen | A | B | Close / Back | Verdict |
|---|---|---|---|---|
| Desk bare desktop | open menu / icon / Tasks | no effect | none (System › Exit) | conforms |
| Desk menu, About Desk | activate item | closes menu or About | About: X and Back row | conforms |
| Files browser (`gbui_browse`) | select row, buttons | Up one folder; nothing more at `/` | Close and Cancel return to the caller (exit 0) | conforms; B = Up is labelled "B Up" |
| File preview (`fileview`) | Edit/Run/Paint, Back | back to Files (0) | Close, Back → Files | conforms |
| File tools (`fileops`) | menu items | back to Files (0) | Close → Files | conforms |
| `gbui_dialog` (Delete, Done, Copy) | buttons | Cancel (or OK on one-button) | modal: title bar ignored by design | conforms |
| `ui_notice` (Files: Not saved, Unable to open) | OK | dismisses | **Close was drawn but ignored** | **fixed** |
| Copy (`filecopy`) | prompt, dialogs | prompt B+Start cancels; dialogs as above | modal only | conforms |
| Text prompt (`gbui_prompt`) | keyboard | B+Start cancels | text console, no title bar | conforms (shared keyboard contract) |
| Paint (`gfx`, not GBUI) | ink | rub | Start menu: A save, B quit without saving | **documented exception**: the pad edits pixels (GBUI.md) |
| Tasks (GBTop, text) | run / confirm | back to caller | text screen, no title bar | conforms |
| Text editor (`edit`, curses) | insert | delete | Start save and exit, B+Start cancel | **documented exception** (below) |

**Editor exception (no change).** `edit` is a text-console program shared
by G-Shell and the desktop. B deletes and Start saves and exits; B+Start
cancels. Its exit codes (0 saved or cancelled, 2 refused, 3 not saved)
are what Desk and Files report. Moving it onto GBUI controls (for example a
Start menu with Save, Save and close, Discard) is a redesign of a shared
binary and is out of scope here; edit has 445 bytes free.

**Fix.** `ui_notice` draws a standard window title with a Close button
but its loop accepted only OK and B, so clicking Close did nothing. It
now also ends on `gbui_close(k)`, with the same return value as OK/B.
Files already linked `gbui_close` through the picker.

**Size (memory inventory, linked areas).** Files code 3,676 → 3,690
bytes, BSS 368 unchanged, linked high water 4,044 → 4,058, so **38 bytes**
of the 4,096-byte arena remain (52 before; 52 is also the first
measurement of step 3, which the step 3 notes still listed as pending).
GBX 4,324 → 4,340. The new report is
[memory-controls-0.7.4.json](benchmarks/memory-controls-0.7.4.json);
desk3 is now a baseline. Only `files` should differ from desk3.

**Evidence.** `tests/test_desk_controls_pyboy.py` (new, both SRAM
profiles, registered in the `gbui` and `full` profiles) drives the
contract on the real ROM: bare-desktop B stays; About Desk closes on B;
Files B goes up to `/` and stops there, Home returns; preview B, Back and
Close and File tools B and Close each return to Files at `/home`; a
201-byte text file makes edit refuse (status 2), and the Unable to open
notice is dismissed first by Close (fails without the fix: the notice
stays and row 2 never shows `/home`) and then by B; Files Cancel returns
to Desk; Desk › Paint, one ink pixel, Start then B quits without writing
`paint.gfx`; System › Exit to shell; both files unchanged.
**This test has not been run in this step** (only the rebuild,
`build.py`, memory inventory, `verify_reference` and
`test_memory_inventory` were run; the last two passed, with its two
SDCC-backed cases skipped). `docs/RESOURCE-REPORT.json` was not
regenerated.

## Step 5: Desk › Apps › Paint reports its outcome

Branch `auto-gbc-controls` from b058c54. Userspace only: `c_sdk/sdcc/desk.c`
changed. Paint, edit, Files, GBUI/SDK libraries, kernel, ABI, GBX/GBUFS
formats and save layout are unchanged.

- Paint was the last Apps launcher without feedback. Like edit, it exits
  0 after both a save (Start then A) and a quit (Start then B), and 2 when
  it refuses a malformed or unreadable file. Desk now launches it as
  `/usr/bin/paint /home/paint.gfx` (the default path, passed explicitly;
  paint.c accepts absolute paths up to 37 bytes, so its behaviour is
  unchanged) and fingerprints `args[action]` before and after the launch,
  with the same bounded reader as Notes and Files (at most 255 bytes;
  paint.gfx is 68).
- Row 17 after Paint: **Picture saved** (palette 1) for status 0 with a
  changed fingerprint, **Picture not saved** (palette 5) for any nonzero
  status, nothing otherwise (quit, a save of the same bytes, or a failed
  save that the user then quits). Notes messages and behaviour are
  unchanged. **Launch failed** for a failed spawn and for nonzero status
  from Tasks and Places is unchanged.
- The four messages are one table indexed by action (`[action]` not
  saved, `[2+action]` saved); `fingerprint()` takes the path. No new
  branch per app.

**Size (memory inventory, linked areas).** Desk code 3,948 → 3,975 bytes,
BSS 63 → 66, linked high water 4,011 → 4,041, so **55 bytes** of the
4,096-byte arena remain (85 before). GBX 4,389 → 4,420, 207 relocations.
The new report is [memory-desk5-0.7.4.json](benchmarks/memory-desk5-0.7.4.json);
controls is now a baseline. Comparing the per-executable sha256 values,
only `desk` differs from controls; the memory inventory reported
`committed match` and `manifest match` both true.

**Evidence actually run in this step:** factory rebuild, `build.py`,
memory inventory, `verify_reference` (PASS) and `test_memory_inventory`
(33 ran, OK, its two SDCC-backed cases skipped). Desk compaction was not
needed.

**Not run in this step** (the session could not run tests, git or other
tools): `tests/test_desk_paint_pyboy.py` (new, both SRAM profiles,
registered in the `gbui` and `full` profiles); its failure against the
HEAD Desk rebuilt in a git-archive scratch copy; the regressions
test_desk_notes_pyboy, test_desk_controls_pyboy, test_desk_edit_pyboy,
test_files_save_pyboy and the quick and gbui tiers.
`docs/RESOURCE-REPORT.json` was not regenerated (needs
`tools.resource_report`; its desk and files rows are stale). The new test
covers: (a) paint.gfx absent, one ink pixel, Start then A → Picture
saved, pointer unmoved, a 68-byte GBP1 file with pixel (7, 7) inked;
(b) another pixel, Start then B → no notice, file unchanged; (c) Start
then A without changes → no notice; (d) every block allocated → Save
failed! footer, Start then B → no notice, no file; (e) a malformed
68-byte file → Paint exits 2, Picture not saved, file unchanged; each
session ends with System › Exit to shell. Against the HEAD Desk it is
expected to fail at the first Picture saved assertion.

## Step 6: Files reports Paint saves

Branch `auto-gbc-roadmap-4` (requested as `auto-gbc-roadmap-3`; the
worktree was on `-4`) from a7e090d. Userspace only: `c_sdk/sdcc/files.c`
changed. Paint, fileview, edit, Desk, the GBUI/SDK libraries (including
`gbui_status` and `ui_notice`), kernel, ABI, GBX/GBUFS formats and save
layout are unchanged.

- Paint opened from Files (preview of a 68-byte GBP1 file, then the
  Paint button, fileview action 13) was the last desktop launch path
  with no save feedback. Like edit, Paint exits 0 after both a save and a
  quit, so Files now handles it like Edit: it fingerprints `chosen` before
  every fileview/fileops action launch (the `if(!h)` guard is gone),
  then `if(k)h=1; if(h!=1&&fingerprint()!=stamp)gbui_status=" Saved";`.
  This adds no branch per app and keeps nonzero `k` out of the `&&`.
- Edit and Paint show **Saved** on row 16 after status 0 with changed
  bytes. Quit, cancel, a save of identical bytes and a failed save that is
  then quit show nothing. Run (h=1) never shows Saved. Copy (h=2) never
  writes `chosen`: filecopy refuses existing destinations. Nonzero status
  still shows the `ui_notice`: **Not saved** for 3, **Unable to open**
  otherwise. Paint exits 0 or 2, never 3. The read is still bounded to
  255 bytes; GBP1 art is 68.
- Cost: a 255-byte read before Run and Copy as well (not timed).
- Compaction that pays for it: `k>=10&&k<=13` (two signed 16-bit
  comparisons) became `(unsigned int)(k-10)<4`. This also drops the one
  combined 16-bit condition left in `main`. -1 (spawn failure) and signal
  statuses stay out of range.

**Size (memory inventory, linked areas).** The first draft (guard
removed, `h!=1`, no compaction) needed code 3,706, high water 4,074 and
only 22 bytes free, below the 30-byte floor. Final: Files code 3,690 →
3,683 bytes, BSS 368 unchanged, linked high water 4,058 → 4,051, so
**45 bytes** of the 4,096-byte arena remain (38 before). GBX 4,340 →
4,331, relocations 305 → 304. The new report is
[memory-desk6-0.7.4.json](benchmarks/memory-desk6-0.7.4.json); desk5 is
now a baseline. Comparing the 65 per-executable sha256 values, only
`files` differs from desk5 (`386249d2…` → `d0c7890d…`). The memory
inventory reported `committed match` and `manifest match` both true.
`dist/ROM-MANIFEST.json` (build.py) and the `files` row of
[PROGRAM-CATALOG](PROGRAM-CATALOG.md) now say 4,331.

**No failed-save case for an existing picture.** Paint saves through
`gb_replace_if` (A6 bounded replacement). For 48–224 bytes this reuses
the old head block ([DURABILITY](DURABILITY.md), step 3), and
`tests/test_replace.py` replaces a chained file on a full pool. So
overwriting a 68-byte pic.gfx needs no free block, and "every block
allocated" cannot make it fail. The test records this rather than faking
a Save failed case. With every block allocated it asserts that the save
succeeds (no "Save failed!" footer), that Files shows Saved and that the
file holds the new pixel. Desk's step 5 case (d) still covers the
footer, because there paint.gfx is absent and creating it needs a block.

**Evidence actually run in this step:** factory rebuild (twice: draft,
then compacted), `build.py`, memory inventory, `verify_reference`
(PASS: 106 direct slots, 64 compiled/cataloged executables, ABI 6) and
`test_memory_inventory` (33 ran, OK; its two SDCC-backed cases skipped,
"SDCC unavailable").

**Not run in this step** (this session could run only the five commands
above: no PyBoy tests, git or other tools):
- `tests/test_files_paint_pyboy.py` (new, both SRAM profiles, registered
  in the `gbui` and `full` profiles). It seeds a blank 68-byte GBP1
  `/home/pic.gfx` and `note.txt` = `abc`. Session 1: (a) preview shows
  GBP1 icon and Paint; ink (7, 7), Start then A → Saved on row 16 at
  /home; Refresh clears it; (b) ink (8, 7), Start then B → nothing;
  (c) Start then A without change → nothing; (e) Edit note.txt → Saved;
  Close → Desk → System › Exit to shell; pic.gfx is the 68-byte GBP1
  image with only (7, 7) inked, and note.txt is `aabc`. Session 2: (d) as
  described above.
- Its failure against the HEAD Files rebuilt byte-identical in a
  git-archive scratch copy. It is expected at the first Saved assertion
  after Paint in (a), because HEAD stamps only for Edit.
- Regressions: test_files_save_pyboy, test_desk_controls_pyboy,
  test_desk_paint_pyboy, test_desk_notes_pyboy, test_desk_edit_pyboy,
  test_gui_pyboy and the quick and gbui tiers. So the unrun evidence for
  steps 3–5 is **still open**, not closed.
- `docs/RESOURCE-REPORT.json` was not regenerated (`tools.resource_report`
  was not an allowed command). Its rows are still stale: files 4,321 /
  4,056 / 292 relocations against the real 4,331 / 4,051 / 304, and desk
  4,389 / 4,011 / 205 against 4,420 / 4,041 / 207. The ROM offsets of
  later entries are probably stale too.

## Step 7: Files › Tools › New picture

Branch `auto-gbc-roadmap-5` (requested as `auto-gbc-roadmap-4`; the
worktree was on `-5`) from 31e9443. Userspace only: `c_sdk/sdcc/fileops.c`
changed. files.c, fileview, Paint, edit, Desk, filecopy, the GBUI/SDK
libraries (gbui_menu, gbui_prompt, gbui_dialog, gbui_status), kernel,
ABI, GBX/GBUFS formats and save layout are unchanged.

- Before this step the desktop could open and save existing GBP1 art
  (step 6) but could not create a picture. New file makes an empty file,
  which previews as text, so Desk's fixed /home/paint.gfx was the only
  picture. File tools now has a sixth action, **New picture**
  (`{15,2,16,6,1,"  New picture"}`). Rows 5–13 and action numbers 1–5 are
  unchanged, and the Folder/File label moved from row 15 to row 16.
  Rows 1, 3 and 17 are unchanged.
- Enabled exactly like New file and New folder (`w&&directory`, in the
  same chained assignment): a writable folder with nothing selected. It
  is disabled when a file is selected, under /rom, and on the devices.
- It reuses the "Name (11 max)" prompt, `valid_name`, the `original_id`
  re-check and `create()`. `create(a)` now takes the action number:
  `a==2` calls mkdir. Otherwise it calls
  `gb_replace_if(dest,blank,sizes[a>>2],0,GB_ABSENT)`: length 0 for New
  file (a=1) and 68 for New picture (a=6). `blank` is a static const
  `"GBP1"` + 64 × 0xFF (the bytes Paint's `load()` uses; the literal's
  NUL is never written). Only the length comes from the table: New file
  passes the (valid) blank pointer with length 0 instead of `""`, which
  still requests an empty file. This was not checked against the kernel
  replace code or run in PyBoy here; test_gbui_pyboy's New file case
  (`renamed == b''`) covers it. The Done/Saved and
  Failed/Operation refused dialogs and the return-0-on-success relist are
  unchanged. Copy is still a==5 (status 12), Delete a==4. No combined
  16-bit condition was added.
- Not a dynamic association: the new file simply matches the fixed
  68-byte GBP1 rule in fileview (see [GBUI](GBUI.md)).
- A new picture is 68 bytes, more than the 47-byte inline limit, so
  unlike New file it needs one free data block. With every block
  allocated, gb_replace_if refuses and Failed appears. Test case (e)
  checks this; nothing was faked.

- Gate fix (attempt 2): after the name prompt returns, fileops now calls
  `gb_clear();gb_refresh();` before `ui_start()`. gbui_prompt clears the
  text console *before* it draws, but not after, so "Name (11 max)" from
  an earlier prompt stayed in the 0x9800 text map under the GUI. That
  stale text failed the gate (attempt 1) in case (d): `NAME not in
  tiles(g)` at test line 212, which runs after the case (c) cancelled
  prompt, in the first (128k) session. Cases (a)–(c) had already passed
  there. The test itself is unchanged.

**Size (memory inventory, linked areas).** fileops code 3,352 → 3,464
bytes (3,458 before the gate fix), initialized data 35 → 42 (the sixth
7-byte `actions[]` entry; its initializer shadow is 35 → 42 too), BSS
(`_DATA`) 236 unchanged. Loaded high water 3,623 → **3,742** of the
4,096-byte arena (3,736 before the gate fix), so 354 bytes free (473
before; budget ≤ 3,760, met with 18 to spare). The `linked_high_water_bytes`
field, which also counts the dead initializer shadow, is 3,658 → 3,784.
GBX 4,103 → 4,228 bytes, relocations 222 → 225. The blank is in
`_CODE`, not BSS. A first build declared `blank[68]` from a 69-byte
literal (SDCC warning 147, GBX 4,221); the final unsized array costs one
byte and builds without that warning. No compaction was needed.

The new report is [memory-desk7-0.7.4.json](benchmarks/memory-desk7-0.7.4.json);
desk6 is now a baseline. Comparing the 65 per-executable sha256 values,
only `fileops` differs from desk6 (`e6eb24a4…` → `e1882955…`; it was `88a5c4de…` before the gate fix). The memory
inventory reported `committed match` and `manifest match` both true.
The only residency scenario that lists fileops, `desktop` (gsh, desk,
files, fileview, fileops), still admits all 5 programs at every
granularity and policy:

| Policy | free_bytes before → after | largest_hole before → after |
|---|---|---|
| g16 first / best | 2,000 → 1,888 | 1,456 → 1,456 |
| g64 first / best | 1,856 → 1,728 | 1,408 → 1,408 |
| g256 first / best | 1,536 → 1,536 | 1,280 → 1,280 |

The report's `sdk_proc_max_or_fixed_5_arrays` grep now also lists
`c_sdk/sdcc/fileops.c:34`. This is a false positive: `actions[5]` is
the sixth menu entry, not a process-slot array.

`dist/ROM-MANIFEST.json` (build.py) and the `fileops` row of
[PROGRAM-CATALOG](PROGRAM-CATALOG.md) now say 4,228.

**Test.** `tests/test_files_newpic_pyboy.py` is new. It runs on both SRAM
profiles and is registered in the `gbui` and `full` profiles.
Session 1 covers: (a) Files at /home with nothing selected › Tools: row 15
is the enabled New picture, row 16 is Folder. New picture › cat.gfx ›
Done/Saved › OK › cat.gfx is listed › Open shows GBP1 icon and Paint ›
Paint › ink (7, 7) › Start then A › Files at /home with Saved on row 16.
(b) The duplicate cat.gfx shows Failed/Operation refused › OK › File tools
› Close. (c) B+Start at the prompt returns to File tools.
(d) With cat.gfx selected, row 15 is disabled (palette 0) and clicking it
does nothing; under /rom/boot it is disabled too. Then Exit to shell; cat.gfx
must be the 68-byte GBP1 image with only (7, 7) inked, and /home must have
no other new entries. Session 2 is (e): with every block allocated,
full.gfx shows Failed and no entry exists after Exit.
Against the HEAD fileops, the first failing check is expected to be the
row 15 label assertion just before the first New picture prompt wait,
because HEAD draws " Folder" on row 15 and has no sixth item. If that
assertion were removed, the failure would be at the prompt wait.

**Evidence actually run in this step:** factory rebuild (twice: the
`blank[68]` draft, then final), `build.py`, memory inventory,
`verify_reference` (PASS: 106 direct slots, gate at 313E with 2
extended IDs, 64 compiled/cataloged executables, ABI 6) and
`test_memory_inventory` (33 ran, OK; its two SDCC-backed cases skipped,
"SDCC unavailable").

**Not run in this step.** This session could run only those five
commands: no PyBoy tests, no git, no `tools.resource_report`.
- `tests/test_files_newpic_pyboy.py` itself, and its failure against the
  HEAD fileops rebuilt byte-identical in a git-archive scratch copy.
- Regressions: test_gbui_pyboy (File tools rows 5–13, readonly palettes,
  New file/New folder/Rename/Delete/Copy), test_desk_controls_pyboy
  (File tools B and Close), test_files_paint_pyboy,
  test_files_save_pyboy, test_desk_paint_pyboy, test_desk_notes_pyboy,
  test_desk_edit_pyboy, test_gui_pyboy, and the quick and gbui tiers.
  The open evidence for steps 3–6 therefore **stays open**: no result
  could be recorded for any of them.
- `docs/RESOURCE-REPORT.json` was not regenerated. Its desk and files
  rows stay stale (step 6), and its fileops row is now stale as well:
  4,103 against the real 4,228.

**Independent gate, attempt 1 (coordinator, before the gate fix; fileops
4,222).** factory rebuild, build.py and memory inventory: exit 0. Quick
tier: verify_reference, test_abi_gate, test_state, test_compact PASS
(4/4). gbui tier: 14 of 15 PASS: test_gbui_pyboy, test_gbui_copy_fail_pyboy,
test_gui_pyboy, test_graphics, test_graphics_pyboy, test_input_events,
test_input_events_pyboy, test_editor_pyboy, test_desk_edit_pyboy,
test_desk_notes_pyboy, test_files_save_pyboy, test_desk_controls_pyboy,
test_desk_paint_pyboy, test_files_paint_pyboy. test_files_newpic_pyboy
FAILED at line 212 (stale prompt text, fixed above). These results were
for the 4,222 binary. The gate fix changed only fileops, so they still
need a rerun against 4,228.

**Evidence run after the gate fix (this session):** factory rebuild,
`build.py`, memory inventory (`committed match` and `manifest match`
true), `test_memory_inventory` (33 ran, OK, 2 SDCC cases skipped), and
`verify_reference`. The first verify_reference run failed (catalog still
said 4,222). After the catalog row was corrected it PASSED (106 direct
slots, gate at 313E, 2 extended IDs, 64 executables, ABI 6). No PyBoy
test was run in this session, including test_files_newpic_pyboy, so case
(d) passing is not yet shown, and neither is the HEAD failure check.
`docs/RESOURCE-REPORT.json` is still not regenerated.

## Remaining, in order

0. **Run the open evidence for steps 3–7, serially with
   OPENBLAS_NUM_THREADS=1.** Run test_files_newpic_pyboy,
   test_files_paint_pyboy and test_desk_paint_pyboy on both profiles,
   each with its failure check against the HEAD binary (fileops at
   31e9443, Files at a7e090d, Desk at b058c54) rebuilt in a git-archive
   scratch copy. Then run test_gbui_pyboy, test_files_save_pyboy,
   test_desk_controls_pyboy, test_desk_notes_pyboy, test_desk_edit_pyboy,
   test_gui_pyboy, the quick and gbui tiers, test_memory_inventory and
   verify_reference. Record each result here, and regenerate
   `docs/RESOURCE-REPORT.json` with `tools.resource_report` (desk, files
   and fileops rows are stale).
1. **Controls contract.** Rule set written and audited (step 4). Its
   test is part of item 0. The editor's controls are a recorded exception
   until the owner decides whether it follows GBUI.
2. **Save feedback in Files.** Built and measured: Edit in step 3, Paint
   in step 6. Every desktop launch path that saves now reports it. Its
   tests (test_files_save_pyboy, test_files_paint_pyboy) are part of
   item 0.
3. **Bank budget.** Arena tails after step 7: Files 45, Desk 55,
   fileops 354, edit 445 bytes. Further Desk or Files UI
   needs compaction or GBX6 segments.
3a. **Creating pictures.** Built and measured in step 7 (File tools ›
   New picture). Its test is part of item 0.
4. **Qualification.** Run the full suite and a clean factory rebuild once
   for the candidate, then physical CGB checks of this path by the owner.

Out of scope here: graphical editor, association registry, new widgets,
kernel work, PC target.
