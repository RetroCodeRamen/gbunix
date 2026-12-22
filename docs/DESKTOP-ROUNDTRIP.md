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

## Remaining, in order

1. **Controls contract.** Write down one desktop rule set and check every
   desktop app against it: A activates, B is Back/Cancel, Close returns to
   the caller, Desk leaves only via System › Exit to shell. The text editor
   still uses B for delete and Start for save-and-exit; decide whether it
   follows GBUI (for example a Start menu with Save, Save and close, Discard)
   before changing it, since the shell-launched editor shares the binary.
2. **Save feedback in Files.** Desk now confirms Notes saves; Files still
   returns silently after a successful edit (the editor's "Saved." line
   is gone once Files redraws). Files has only 40 bytes of arena left, so
   a matching notice needs compaction there first.
3. **Bank budget.** Arena tails: Files 40, Desk 85, edit 445 bytes.
   Further Desk or Files UI needs compaction or GBX6 segments.
4. **Qualification.** Run the full suite and a clean factory rebuild once
   for the candidate, then physical CGB checks of this path by the owner.

Out of scope here: graphical editor, association registry, new widgets,
kernel work, PC target.
