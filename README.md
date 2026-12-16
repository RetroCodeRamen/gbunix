# GB/UNIX Alpha 0.2.3 — versioned overlays and recovery

An original, native SM83 operating environment inspired by FUZIX. Not a FUZIX port or POSIX-compatible OS. This release targets Game Boy Color exclusively (CGB header 0xC0), with MBC5 + SRAM + battery, no rumble (type 0x1B). ROM is 32 KiB; the standard mapper supports up to 8 MiB ROM and 128 KiB SRAM. The ROM declares the full 128 KiB SRAM (header 0x149 = 0x04); physical cartridges must actually provide it. The kernel and ROM directory currently remain in banks 0 and 1; the executable loader and far-ROM resource support are future work. No custom cartridge mapper required.

## Build and run

Open `gbunix-0.2.3.gbc` in CGB mode in a Game Boy emulator. The build is reproducible with Python 3 alone:

```
python build.py
python test.py
python test_slice.py
python test_history.py
```

The included instruction-level CPU and digital IR timing harnesses are not full emulators. Display/mapper behavior on a full emulator and real hardware, optical range, sensor response and physical IR timing have not been verified. Do not assume the IR protocol interoperates with retail games or other IR devices.

### Existing saves

Back up the old `.sav`; do not use a save state. Save formats 1–4 migrate to format 5. An existing 128 KiB v4 save can be copied directly to the new ROM name. Covers of changed ROM resources (notably /boot/version) deliberately fail the old base fingerprint and fall back to the new factory version; stage them again if desired. The emulator may require the file to match the new 128 KiB SRAM size. Use the included host tool to pad an old raw 8 KiB battery save without modifying the original:

```
python prepare_save.py gbunix-0.2.1.sav gbunix-0.2.3.sav
```

Use matching ROM/save names in the emulator. If the emulator writes a different save container format, export raw SRAM first. Migration is one-way; keep the backup. Do not power off during migration. Fresh boots start in `/home`.

## Controls

| Button | Action |
|---|---|
| D-pad | Select keyboard character |
| A | Insert character |
| B | Backspace; cancel initial IR wait |
| Start | Execute command |
| Select | Change keyboard page |
| B + Select | Clear command |
| B + Up / Down | Scroll output |

Commands accept 37 characters. Terminal has 32 output lines (7 visible). Help pages: `help`, `help2`, `help3`, `help4`.

## Memory and filesystem

```
mem
df
stat
mount
ls /
```

`mem` displays hardware capacity, `df` displays allocated pool blocks, `stat` counts writable records. Bank 0 holds filesystem metadata, overlay pointers, the free-block map, the activation journal and three history slots per ROM record. Banks 1–15 form a 120 KiB shared pool of 240 aligned 512-byte blocks. Files and staged/active covers allocate and release blocks from the same pool. Every block has a 4-byte header and a maximum 255-byte payload at present; the rest is reserved for a future chained block format and larger offsets. There are still 24 writable records (23 user slots on fresh boot), four file handles and one block per file or cover. The 120 KiB pool is addressable and reusable but not all its bytes are usable as payload with the current file/record limits. The ABI is binary-safe for read/write, with explicit byte counts; `cat`, `write`, `append` and scripts are still text-oriented. Ordinary file writes and stage/discard remain unjournaled; activation, rollback, factory restore and history GC are journaled. The SRAM bank is restored to 0 at return from all public file calls. No memory protection.

System directories are `/bin`, `/boot`, `/lib`, `/etc`, `/home`, `/usr`, `/dev`, `/proc`. `/dev` and `/proc` still contain placeholders, not actual device nodes. `/bin` contains manifests, not separately loaded executables. If an old user-created root directory shadows a system mount, rename it to reveal the system directory as in 0.2.1.

## Writable system covers

The VFS resolves a valid active cover before its immutable factory ROM content. Covers are explicit, not silently created by ordinary writes. ROM file identity is stable across 0.2.1 and this release; new ROM command manifests are appended. Covers are full replacements, identified by ROM record ID and additive 8-bit base/payload checksums (not cryptographic integrity). Corrupt/mismatched active covers fall back to factory content on reads. A new staged cover never affects normal reads until committed.

Try:

```
write new custom-v
patch stage /boot/version new
cat /boot/version
patch status /boot/version
patch commit /boot/version
cat /boot/version
patch factory /boot/version
patch list
```

Before commit, `cat` returns `GB/UNIX alpha 0.2.3`. After commit it returns `custom-v`; `patch factory` always returns the ROM original. Reboot and check persistence. Restore the original:

```
patch restore /boot/version
cat /boot/version
```

| Command | Purpose |
|---|---|
| `patch stage DST SRC` | Copy an ordinary SRAM file into a separate staging block |
| `patch commit PATH` | Validate and activate; retain prior active cover |
| `patch factory PATH` | Display the original ROM text |
| `patch status PATH` | Show presence of active/staged slots (not a full integrity check) |
| `patch list` | List paths with active, staged or historical covers |
| `patch discard PATH` | Remove staged cover |
| `patch restore PATH` | Retain active cover in history and use factory ROM |

| `patch history PATH` | Show active and three relative history slots, with validation |
| `patch show PATH N` | Preview historical text (0=factory, 1–3=history) |
| `patch rollback PATH N` | Validate and swap selected history slot with active (0=factory) |
| `patch verify PATH` | Validate active, stage and history slots |
| `patch gc PATH` | Remove the highest-numbered occupied history slot |
| `patch safe` / `patch normal` | Toggle factory-only reads for this session |
| `patch reset yes` | In factory mode, remove all covers and rebuild allocation metadata from user file records |

For example, after committing the first replacement above:

```
write new second-v
patch stage /boot/version new
patch commit /boot/version
patch history /boot/version
patch show /boot/version 1
patch rollback /boot/version 1
cat /boot/version
```

History slots are relative positions, not permanent revision IDs. A commit or factory restore pushes the previous active cover to slot 1, shifting older slots; if all three are occupied, slot 3 is automatically reclaimed. Rollback swaps the selected slot and active cover, so the previously active version is available in that slot. Restoring factory content does not erase history. The original ROM remains immutable. `patch show` is text-only, not a binary hex viewer. Direct ROM writes are still rejected. All activation/rollback/restore/GC operations close open descriptors. Covers do not change execution of built-in commands.

## Recovery and power-loss behavior

Hold **Start + Select** while powering on/resetting (before the OS enters the shell) for factory-only mode. No covers are used by normal file reads, but user files remain accessible. `patch safe` and `patch normal` toggle the same setting during a normal session. Recovery uses the immutable ROM shell; no executable overlay can run. A pending valid activation journal is replayed before applying the boot chord. An invalid journal forces factory mode and blocks file/patch writes until recovery. `patch reset yes` in factory mode discards ALL overlays, staged covers and history, rebuilding the pool map from ordinary file records. It does not format user files. Back up the save first. If emergency reset is interrupted, the next boot remains in factory mode with writes blocked until reset is repeated. Normal safe mode is not persistent.

Commit/restore/rollback/GC write a desired pointer state and checksum before publishing a one-byte journal marker. Replay applies pointers before reclaiming the old block and clears the marker last. This assumes byte-granular SRAM writes; additive 8-bit integrity checks are not cryptographic and do not detect every corruption. The instruction harness tests 16 cut points for a full-history commit. It does not establish physical power-loss safety for all filesystem operations; staging, ordinary files and migration can still leak or damage data if interrupted. No boot-success watchdog, permanent revision IDs or differential patch format yet. Larger/chained files and expanded record capacity move to 0.2.4 before the loader. The current 255-byte file and IR limit remains.

## Experimental infrared file transfer

Use two Game Boy Colors running this ROM, in normal speed, with matching IR ports facing each other at close range. The receiver must start first; prepare the sender command before starting the receiver. On receiver:

```
ir recv incoming
```

On sender, after creating a file:

```
write hello hello gbc
ir send hello
```

Then `cat incoming` on receiver. Receive creates a NEW file only after magic, length and CRC-8 verification. Existing file names are refused; bad frames do not create a file. The receiver waits about 20–25 seconds for the first pulse; B is checked during initial wait chunks. Later symbol timeouts are bounded. The sender reports frame sent, not acknowledged; check the receiver. One file (0–255 bytes) per transfer. No ACK/retries, filename exchange, security/authentication, or multi-file protocol. Never automatically activate an incoming patch. Both `ir` (sensor check) and `ir pulse` (single short LED pulse) are available. Actual optical timing needs physical validation. Most emulators will not connect IR automatically; digital loopback in `test_slice.py` is a separate software test.

Protocol: 0xA7 magic, 8-bit payload length, payload, CRC-8 (poly 0x07, init 0, over length and payload). MSB-first pulse pairs with short/long dark gap, ~80 us LED pulses, longer gap between pairs; exact timing in `infrared.py`. Receiver uses RP (FF56), active-low bit 1, warms sensor before polling. Source references: https://gbdev.io/pandocs/MBC5.html and https://gbdev.io/pandocs/CGB_Registers.html#ff56--rp-cgb-mode-only-infrared-communications-port ; https://eldred.fr/pandocs/IR.html.

## Other commands

`pwd`, `cd PATH`, `ls [PATH]`, `mkdir PATH`, `rmdir PATH`, `touch PATH`, `write PATH TEXT`, `append PATH TEXT`, `cat PATH`, `rm PATH`, `rename PATH NAME`, `run PATH` (semicolon-separated text scripts), `echo TEXT`, `clear`, `mem`, `df`, `stat`, `ver`, `abi`, `mount`. Names up to 11 characters. See ABI.md for machine-code interface and ROADMAP.md for next slices.
