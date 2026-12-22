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

## Remaining, in order

0. **Paint outcome (step 5).** Run the new focused test on both
   profiles, its HEAD-Desk failure check and the listed regressions;
   regenerate `docs/RESOURCE-REPORT.json`.
1. **Controls contract.** Rule set written and audited (step 4). Run the
   new focused test on both profiles. The editor's controls are a
   recorded exception until the owner decides whether it follows GBUI.
2. **Save feedback in Files.** Implemented in source (step 3 above).
   Still to do: build it, measure it and run the focused tests on both
   profiles.
3. **Bank budget.** Arena tails after step 5: Files 38, Desk 55, edit
   445 bytes. Further Desk or Files UI
   needs compaction or GBX6 segments.
4. **Qualification.** Run the full suite and a clean factory rebuild once
   for the candidate, then physical CGB checks of this path by the owner.

Out of scope here: graphical editor, association registry, new widgets,
kernel work, PC target.
