# GB/UNIX Alpha 0.3.2 — multi-block executable covers and link integrity

An original, native SM83 operating environment inspired by FUZIX. Not a FUZIX port or POSIX-compatible OS. This release targets Game Boy Color exclusively (CGB header 0xC0), with MBC5 + SRAM + battery, no rumble (type 0x1B). ROM is 32 KiB; the standard mapper supports up to 8 MiB ROM and 128 KiB SRAM. The ROM declares the full 128 KiB SRAM (header 0x149 = 0x04); physical cartridges must actually provide it. The kernel and ROM directory currently remain in banks 0 and 1; far-ROM resource support is future work. No custom cartridge mapper required.

## Build and run

Open `gbunix-0.3.2.gbc` in CGB mode in a Game Boy emulator. The build is reproducible with Python 3 alone:

```
python build.py
python test.py
python test_slice.py
python test_history.py
python test_chains.py
python test_save_tool.py
python test_native.py
```

The included instruction-level CPU and digital IR timing harnesses are not full emulators. Display/mapper behavior on a full emulator and real hardware, optical range, sensor response and physical IR timing have not been verified. Do not assume the IR protocol interoperates with retail games or other IR devices.

### Fresh save recommended (format 6)

Alpha releases are allowed to break save and ABI compatibility. This release introduces v7 storage with linked system covers and link-complement validation. Use a fresh save; v6 and earlier formats are refused. Old covers may have changed base fingerprints. Back up the old `.sav` and use a fresh save or the supplied demo save. Recognized `GBU` saves with another format version are refused at boot without changing their data. Do not use old save states. A raw battery save must be 128 KiB; fresh boots start in `/home`.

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

`mem` displays hardware capacity, `df` counts allocated pool blocks, and `stat` counts writable records. SRAM bank 0 contains the 48-record directory, allocation bitmap, overlay pointers, journal and history. Banks 1–15 form a shared 120 KiB pool of 240 physical 512-byte blocks. Ordinary files chain blocks of up to 255 payload bytes, with an explicit length, checksum and next-block pointer. A single ordinary file can occupy all 240 blocks (61,200 bytes, or approximately 59.8 KiB). This is the maximum payload across all files and covers, not 120 KiB: the remainder of each block is reserved, an interim limitation of the 8-bit cache/offset architecture, not a compatibility requirement. 47 records remain after the home directory. There are four concurrent descriptors; their offsets are now 16-bit. Read/write calls transfer 0–255 bytes per call; absolute seek is available. Writes can return a short count when full. `cat` streams text across blocks; binary data should use descriptor calls. Terminal output retains only the last 32 lines. Scripts, terminal hooks and IR transfers are capped at 255 bytes; other system covers may occupy up to 4,104 bytes (17 blocks). Oversized inputs are explicitly rejected. Ordinary writes remain unjournaled; activation/rollback/restore/history GC remain journaled. All public file calls restore SRAM bank 0. No memory protection.

System directories are `/bin`, `/boot`, `/lib`, `/etc`, `/home`, `/usr`, `/dev`, `/proc`. `/dev` and `/proc` contain placeholders; `/bin` contains executable ROM entry pointers with readable text manifests; `/usr/bin` holds independently installed GBX files.

### Import a larger file from a desktop

First boot the ROM and close the emulator so its raw SRAM save is flushed. The offline tool validates the allocation map, chains, ownership and checksums, and can import a file into `/home` using a new output save:

```sh
python save_tool.py check gbunix-0.3.2.sav
python save_tool.py import gbunix-0.3.2.sav demo.txt demo.txt imported.sav
python save_tool.py check imported.sav
```

Keep your original save; rename the imported save to the ROM's expected battery-save filename with the emulator closed. This is an offline utility, not an on-device filesystem checker or file-transfer protocol. It refuses to overwrite an output file or an existing destination.

## Writable system covers

The VFS resolves a valid active cover before its immutable factory ROM content. Covers are explicit, not silently created by ordinary writes. ROM file identifiers are specific to the current alpha format. Covers are full replacements, identified by ROM record ID and additive 8-bit base/payload checksums (not cryptographic integrity). Corrupt/mismatched active covers fall back to factory content on reads. A new staged cover never affects normal reads until committed.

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

Before commit, `cat` returns `GB/UNIX alpha 0.3.2`. After commit it returns `custom-v`; `patch factory` always returns the ROM original. Reboot and check persistence. Restore the original:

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

Commit/restore/rollback/GC write a desired pointer state and checksum before publishing a one-byte journal marker. Replay applies pointers before reclaiming the old block and clears the marker last. This assumes byte-granular SRAM writes; additive 8-bit integrity checks are not cryptographic and do not detect every corruption. The instruction harness tests 16 cut points for a full-history commit. It does not establish physical power-loss safety for all filesystem operations; staging and ordinary file writes can still leak or damage data if interrupted. No boot-success watchdog, permanent revision IDs or differential patch format yet. Chained ordinary files and system covers are implemented; scripts, hooks and IR frames retain the 255-byte limit. Each block link has a stored complement to detect a mismatched link. This is not a substitute for a full filesystem journal.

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

## Native apps (0.3.2)

For immediate testing copy `gbunix-0.3.2-demo.sav` beside the ROM as `gbunix-0.3.2.sav` while the emulator is closed. Back up any existing save first. Run `ls /usr/bin`, `hello`, `args hello world`, `filedemo`, `cat /home/app.txt`, `allocdemo`, `bigdemo`, or `bankdemo`. The six applications were built separately by app_sdk.py; they are not built-in kernel commands.

Build examples: `python app_sdk.py examples apps`. Pack an independently assembled flat SM83 image linked at D000: `python app_sdk.py pack program.bin program.gbx`. Install into an initialized raw save: `python save_tool.py import old.sav program.gbx program new.sav --bin`. The output is a new file; rename it to match the ROM after closing your emulator. Use `program your arguments` to launch it, or a path like `/home/program` for a program imported without --bin. `run` continues to execute text scripts. The ABI and application format are documented in ABI.md.

Native overlays: import a GBX under /home (e.g. cover), then `patch stage /bin/echo cover`, `patch commit /bin/echo`, `echo test`. `patch restore /bin/echo` restores factory behavior. Factory mode skips native execution. The first boot after an interrupted native app enters factory mode; `patch normal` explicitly allows apps again. There is no forced timeout, hardware isolation or arbitrary kernel hook support. A native program must be trusted and return normally.

## Alpha 0.3.2 quick test

Use a fresh save or the supplied demo save. The v7 save layout intentionally rejects older formats. ABI v4 remains unchanged because the existing calls are adequate. The demo save contains six independently built apps and two hook files in /home.

- `pages` shows the new WRAM roles. `bankdemo` should print `Bank OK` after writing and reading eight bytes at the end of a separately allocated bank. It frees the page before returning.
- `filter Hello` initially prints `Hello`. With the demo save, enter `patch stage /lib/putc.hook upper` then `patch commit /lib/putc.hook`. Now `filter Hello` prints `HELLO`, and `hello` prints `HELLO FROM GBX!`. Normal `echo Hello` stays unchanged, as do kernel messages.
- Stage `identity` instead of `upper` and commit it; `filter Hello` prints `Hello` again. `patch rollback /lib/putc.hook 1` returns to uppercase. `patch restore /lib/putc.hook` restores the factory identity function.
- `patch safe` or boot holding Start+Select bypasses the hook and installed native apps. `patch normal` explicitly reenables them.

Build the ROM and demo: `python build.py`, `python app_sdk.py examples apps`, `python make_demo_save.py`. New test: `python test_bankhooks.py`. Native executable size remains 4096 bytes; five separate 4096-byte data pages are accessible via copy calls. Kernel hook code is limited to 251 bytes. Executable covers now support the entire 4 KiB GBX image plus its header. Storage density, native executable banking and broader hook dispatch remain separate engineering tasks. IR and script limits are unchanged. Full emulator and hardware validation are outstanding.

## Multi-block executable cover demo

The demo save includes `/home/largecover` (a 635-byte independently built GBX).

```sh
echo factory
patch stage /bin/echo largecover
patch commit /bin/echo
echo test
patch restore /bin/echo
echo factory
```

The patched invocation prints `Chained GBX works!`. Covers are independent copies; the source file can be deleted. A bad block checksum or link complement causes fallback to the factory resource. The ABI supports random access to large covers, and refuses writes. All retained revisions consume storage. Staging, normal file writes and a link/complement update are not journaled; corruption can require offline checking or factory reset.

## Alpha development policy

No backward compatibility requirement until the 1.0 review. Change any internal layout, ABI, executable format, tools or architecture when it improves the current system. Keep the current release internally coherent, update tests and tools together, and never silently overwrite recognized old saves. Do not spend development effort on migrations unless needed.

Run `python test_covers.py` for max-size executable cover, cross-block ABI, rollback, corruption, and multi-block eviction recovery tests.
