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

## Remaining, in order

1. **Controls contract.** Write down one desktop rule set and check every
   desktop app against it: A activates, B is Back/Cancel, Close returns to
   the caller, Desk leaves only via System › Exit to shell. The text editor
   still uses B for delete and Start for save-and-exit; decide whether it
   follows GBUI (for example a Start menu with Save, Save and close, Discard)
   before changing it, since the shell-launched editor shares the binary.
2. **Save feedback.** The editor's "Saved." line is drawn on the text
   console and is gone once Files redraws. Decide whether success needs a
   visible confirmation, or whether returning to Files is enough.
3. **New file from Desk.** Desk › Apps › Notes edits /home/notes.txt
   directly. Check the same return path and error notice from Desk.
4. **Bank budget.** Files is 4,321 bytes as a GBX, edit 4,033. Measure
   the 4 KiB application arena (see the SDK size notes) before adding
   more UI to either.
5. **Qualification.** Run the full suite and a clean factory rebuild once
   for the candidate, then physical CGB checks of this path by the owner.

Out of scope here: graphical editor, association registry, new widgets,
kernel work, PC target.
