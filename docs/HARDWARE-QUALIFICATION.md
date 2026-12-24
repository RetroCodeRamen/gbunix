# TanuX hardware qualification kit

This kit matches the release named in its VERSION file and its ROM file names (`dist/gbunix-<version>.gbc`).

This is a disposable test kit. Back up the cartridge and saves first. Use a new folder and a fresh copy of the kit for each trial. Never overwrite an existing save, including a previous GBUQ trial. Leave the flashcart firmware unchanged.

## Choose one pair

Open the cartridge directory in the hardware ZIP. Copy both files from one row using the save location and naming rules for your flashcart. The files in dist are for the host reader.

| Detected usable SRAM | ROM | Matching test save |
|---|---|---|
| 32 KiB, four banks | GBUQ32.gbc | GBUQ32.sav |
| 128 KiB, sixteen banks | GBUQ128.gbc | GBUQ128.sav |

The ROMs are the ordinary release binaries under separate names. The supplied saves contain test scripts and data. A blank save will lack these files. If the console reports a geometry mismatch, stop and check the pairing. Other geometries are outside this kit. Do not force a format.

## Run on the handheld

1. Record console revision, flashcart model, selected pair and power source. Boot cold, confirm the leaf splash and press/release A to enter G-Shell. Check the display and keyboard. Enter `sh qa` and press Start.
2. Expect eight numbered rounds followed by **QA COMPLETE**. Let the shell return. If it stops early, type `status` immediately. Photograph any failure and preserve the save.
3. Type `exit` to return to ROM recovery. Allow the cartridge to finish persisting its save using its normal procedure. Power down only after writes complete. Start the same ROM again from a cold boot with the same save and press/release A at the splash. Avoid save states and instant resume.
4. Run `sh check`. Expect **CHECK COMPLETE**. Type `exit` again, wait for recovery and complete the cartridge save procedure. Copy the resulting battery save back to a computer under a new filename such as returned.sav.
5. Inspect a copy from the extracted kit root with Python 3.10 or newer. This reads the supplied image and prints JSON. It does not change the save.

```sh
python3 -m tools.qualify --check returned.sav > result.json
```

Exit code zero requires all expected files, the matching release version, eight complete rounds, the check marker, matching capacity, an inactive native session and a clean filesystem inspection. Other results return a nonzero exit code. Keep result.json and the original returned save with the hardware notes. Padded, wrapped or truncated images may fail geometry checks. Retain the original bytes for investigation.

## What the test covers

Each round copies 1,025 bytes through a pipe, sorts and deduplicates text, exercises an early reader exit and checks all three outputs using native cmp. The input chain straddles the last two SRAM banks and ends in the last allocatable block. Repeated truncation, append and reuse exercise the allocator. The second script compares saved results and reads the running ROM version. No test script starts automatically.

A successful report verifies the saved bytes. It cannot establish which device ran the scripts, whether power was removed or whether the LCD and controls worked. Record those observations separately. The check depends on unmodified fixtures. Restore a fresh copy after any failed or interrupted trial.

## Test graphics separately

A fresh blank save supports `desk` and `paint` without the QA scripts. Use a disposable save and enter `desk` from G-Shell. Check the landscape and all three icons. Move the arrow with the D-pad and click with A. Check single-pixel taps, held acceleration and diagonal movement. Press B on the desktop and confirm it stays open. Open Places and click Programs. Test Next and Prev, choose a file and click Open to preview; exit the preview with Close/B. Navigate Root and /rom, check read-only originals, and click Close to return to Desk. In Home, use a disposable text file to test Edit, save, reopen and cold-boot persistence. Test B on Files as Up, not exit. Check Notes and Tasks, then open Paint. Draw across the center in three tones using A and Select. Confirm the small preview matches. Press Start then A. Click System, then Exit to shell. Type `exit` in G-Shell before powering down normally. Check the picture after a cold boot with `paint`. Change it and press Start then B. Reopen it to check discard. Record any missing tiles, palette errors, flicker, stuck controls or failure to restore the shell.

## GBUI toolkit and file management

In Desk → Places → Home, click Tools with no selection. Create a new
folder and file through the shared text keyboard. Open the folder, select
a file, use Tools → Rename, then copy it to a new absolute path. Attempt
the same copy again; it must refuse the existing target. Delete an empty
disposable folder only after confirming; click outside the confirmation
and verify no action, then cancel with B. Check that the ordinary system
namespace is editable and /rom originals remain read-only. Create an
art file through Paint, open the GBP1 preview and select Paint. Return
to Desk with Close, then deliberately choose System → Exit to shell.
Run guidemo from G-Shell; test the disabled Print item, About modal,
outside click/B cancellation, Edit input and B+Start to cancel. Close
returns to G-Shell. Record any lost input, unexpected exit, orphaned
stage, files changed after cancellation or color/pointer artifacts.
Repeat with the 32 KiB header where supported.

## Other checks

Use fresh disposable blank saves for hwtest and storcheck. The qualification kit occupies blocks, which can cause pool checks to skip. Record the HWTest counts and hexadecimal results, palette and button behavior, both storage trace pages, and any recovery or boot anomaly. Test restart, the recovery boot chord, GBTop, command history, scrolling and editing a file across reboot. Save a photo of any unexpected screen. Do not interrupt an active write to simulate a power failure.

Record each trial in the following form.

| Observation | Value |
|---|---|
| Console revision, flashcart, firmware already installed | |
| Boot mode, power source and test pair | |
| QA complete, cold boot, check complete | |
| HWTest, display, controls, storage traces | |
| Restart, recovery, GBTop, editing and persistence | |
| Save SHA-256 and host result | |
| Reproduction steps and photos for failures | |

Test trusted factory recovery on a fresh disposable save: exit to the ROM monitor, type recovery, verify help/status and cat /boot/version, type restore yes, exit and cold boot normally. Repeat after Start + Select factory mode. Never interrupt a write or alter flashcart firmware.

For automatic native recovery, configure an invalid shell path on a disposable save and cold boot. Verify Recovery, use status, mkdir/write/append/cat and restore yes, then reboot yes. Verify G-Shell starts and repaired files remain. Hold B at boot to select the ROM monitor; Start+Select without B starts verified native recovery. Test both SRAM profiles.
