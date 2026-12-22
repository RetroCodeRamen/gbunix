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

## Remaining, in order

1. **Controls contract.** Write down one desktop rule set and check every
   desktop app against it: A activates, B is Back/Cancel, Close returns to
   the caller, Desk leaves only via System › Exit to shell. The text editor
   still uses B for delete and Start for save-and-exit; decide whether it
   follows GBUI (for example a Start menu with Save, Save and close, Discard)
   before changing it, since the shell-launched editor shares the binary.
2. **Save feedback in Files.** Implemented in source (step 3 above).
   Still to do: build it, measure it and run the focused tests on both
   profiles.
3. **Bank budget.** Arena tails before step 3: Files 40, Desk 85, edit
   445 bytes. Files after step 3 is unmeasured. Further Desk or Files UI
   needs compaction or GBX6 segments.
4. **Qualification.** Run the full suite and a clean factory rebuild once
   for the candidate, then physical CGB checks of this path by the owner.

Out of scope here: graphical editor, association registry, new widgets,
kernel work, PC target.
