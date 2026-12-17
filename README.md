# GB/UNIX Alpha 0.4.3 — Unix utilities, initialized C data, six-bank system patches

19 independently C-compiled applications (one is three banked modules), seven assembly applications (one is banked), native console input, FILE-style streams, literal printf-family formatting, and an experimental external SDCC bridge. Kernel GBX ABI v4 and filesystem v8 remain in use because they fit the current architecture; no compatibility guarantee is made before 1.0. Use the supplied fresh demo save.

Close the emulator, copy `gbunix-0.4.3-demo.sav` to `gbunix-0.4.3.sav` alongside the ROM (or the emulator's save directory), and launch `gbunix-0.4.3.gbc`.

Try:

```
fardemo
cbank hello
readline
capture notes
cat notes
streamdemo
fmtdemo
basename /home/demo.txt .txt
dirname /home/demo.txt
wc sample.txt
head -2 sample.txt
cmp sample.txt same.txt
grep alpha sample.txt
uniq -c repeat.txt
tail -2 sample.txt
strings words.bin
```

**New in this release:** `uniq` (adapted from John Woods’ public-domain FUZIX implementation), `tail` and `strings` (original GB/UNIX C utilities). The demo now has 26 native executable files (19 C applications, including cbank, and 7 assembly applications). Added eight libc functions; SDCC bridge materializes initialized data from matched linker sections, with real SDCC still unverified. Full six-bank executable covers are supported (24,584 bytes including GBX header); GBH hooks remain at 255 bytes. Run `python test_043.py` and `python test_libc043.py` for this slice. Optional `python test_sdcc_real.py` is a real compiler acceptance gate; returns exit 77 if SDCC is unavailable. No backwards compatibility requirement before 1.0.

During input (prompt `>`): D-pad chooses a key, A inserts, B deletes, Select switches keyboard page, Start submits the line, B+Start signals EOF and discards any unsubmitted text. Release the buttons between actions. `capture FILE` creates/truncates the file, reads multiple lines and stops on EOF; use a new filename for testing. Input is locally echoed. Every submitted line contains a newline, including empty lines. Up to 37 characters per line. EOF is sticky within an application and resets at the next application launch.

`streamdemo` tests binary FILE reads/writes; `fmtdemo` demonstrates signed/unsigned formatting, hex, literal percent and bounded formatting. `basename` and `dirname` are original compatible subsets informed by FUZIX source behavior; the existing `wc` and `cmp` adaptations remain. `capture` is original GB/UNIX software.

SDCC/GBDK still unavailable and the Debian mirror DNS lookup failed. This release uses the experimental compiler, with literal-format specialization, not a full C compiler. The external Intel HEX packer is tested with a native image, not actual SDCC-produced code. General signed comparisons, arbitrary variadics, buffered FILE I/O, standard POSIX flags, and redirection remain outstanding. Explicit banked executable code is implemented. Full emulator and physical hardware validation pending. See [C SDK guide](c_sdk/README.md), [ABI](ABI.md), [roadmap](ROADMAP.md), and [test results](TEST-RESULTS.txt).

---

## Prior operating environment documentation (updated release filenames)

# GB/UNIX Alpha 0.4.3 — dense SRAM, native applications and ABI v4

An original, native SM83 operating environment inspired by FUZIX. Not a FUZIX port or POSIX-compatible OS. This release targets Game Boy Color exclusively (CGB header 0xC0), with MBC5 + SRAM + battery, no rumble (type 0x1B). ROM is 32 KiB; the standard mapper supports up to 8 MiB ROM and 128 KiB SRAM. The ROM declares the full 128 KiB SRAM (header 0x149 = 0x04); physical cartridges must actually provide it. The kernel and ROM directory currently remain in banks 0 and 1; far-ROM resource support is future work. No custom cartridge mapper required.

## Build and run

Open `gbunix-0.4.3.gbc` in CGB mode in a Game Boy emulator. The build is reproducible with Python 3 alone:

```
python build.py
python test.py
python test_slice.py
python test_history.py
python test_chains.py
python test_save_tool.py
python test_native.py
python test_bankhooks.py
python test_covers.py
python test_dense.py
```

The included instruction-level CPU and digital IR timing harnesses are not full emulators. Display/mapper behavior on a full emulator and real hardware, optical range, sensor response and physical IR timing have not been verified. Do not assume the IR protocol interoperates with retail games or other IR devices.

### Fresh save required (format 8)

Alpha releases are allowed to break save and ABI compatibility. This release uses the dense v8 storage layout; earlier formats are unsupported. Old covers may have changed base fingerprints. Back up the old `.sav` and use a fresh save or the supplied demo save. Recognized `GBU` saves with another format version are refused at boot without changing their data. Do not use old save states. A raw battery save must be 128 KiB; fresh boots start in `/home`.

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

`mem` displays hardware capacity, `df` counts allocated pool blocks, and `stat` counts writable records. SRAM bank 0 holds metadata; banks 1–15 provide 240 reusable physical 512-byte blocks. Each now stores up to 504 payload bytes and eight bytes of overhead. The shared capacity is 120,960 bytes (118.125 KiB), excluding metadata and block overhead. This is aggregate capacity across ordinary files and system covers; individual ordinary files are limited to 64,512 bytes (128 blocks), keeping offsets and EOF within the 16-bit ABI. There are 48 writable records (47 after `/home`), four concurrent descriptors, 16-bit offsets, and up to 255 bytes per read/write call. Short writes report progress at either the file-size limit or storage exhaustion. `cat` streams text across blocks; use descriptor calls for binary data. ROM covers can occupy up to 24,584 bytes (49 blocks); GBH hooks, scripts and IR transfers remain limited to 255 bytes. Normal file writes remain unjournaled. All public file calls restore SRAM bank 0; native applications have no hardware memory protection.

System directories are `/bin`, `/boot`, `/lib`, `/etc`, `/home`, `/usr`, `/dev`, `/proc`. `/dev` and `/proc` contain placeholders; `/bin` contains executable ROM entry pointers with readable text manifests; `/usr/bin` holds independently installed GBX files.

### Import a larger file from a desktop

First boot the ROM and close the emulator so its raw SRAM save is flushed. The offline tool validates the allocation map, chains, ownership and checksums, and can import a file into `/home` using a new output save:

```sh
python save_tool.py check gbunix-0.4.3.sav
python save_tool.py import gbunix-0.4.3.sav demo.txt demo.txt imported.sav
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

Before commit, `cat` returns `GB/UNIX alpha 0.4.3`. After commit it returns `custom-v`; `patch factory` always returns the ROM original. Reboot and check persistence. Restore the original:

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

History slots are relative positions, not permanent revision IDs. A commit or factory restore pushes the previous active cover to slot 1, shifting older slots; if all three are occupied, slot 3 is automatically reclaimed. Rollback swaps the selected slot and active cover, so the previously active version is available in that slot. Restoring factory content does not erase history. The original ROM remains immutable. `patch show` is text-only, not a binary hex viewer. Direct ROM writes are still rejected. All activation/rollback/restore/GC operations close open descriptors. Valid GBX covers can replace execution of built-in commands.

## Recovery and power-loss behavior

Hold **Start + Select** while powering on/resetting (before the OS enters the shell) for factory-only mode. No covers are used by normal file reads, but user files remain accessible. `patch safe` and `patch normal` toggle the same setting during a normal session. Recovery uses the immutable ROM shell; no executable overlay can run. A pending valid activation journal is replayed before applying the boot chord. An invalid journal forces factory mode and blocks file/patch writes until recovery. `patch reset yes` in factory mode discards ALL overlays, staged covers and history, rebuilding the pool map from ordinary file records. It does not format user files. Back up the save first. If emergency reset is interrupted, the next boot remains in factory mode with writes blocked until reset is repeated. Normal safe mode is not persistent.

Commit/restore/rollback/GC write a desired pointer state and checksum before publishing a one-byte journal marker. Replay applies pointers before reclaiming the old block and clears the marker last. This assumes byte-granular SRAM writes; additive 8-bit integrity checks are not cryptographic and do not detect every corruption. The instruction harness tests 16 cut points for a full-history commit. It does not establish physical power-loss safety for all filesystem operations; staging and ordinary file writes can still leak or damage data if interrupted. Reset-based startup and native execution detection exist; no hardware watchdog, permanent revision IDs or differential patches yet. Executable covers can span 9 blocks; scripts, GBH hooks and IR retain their 255-byte limits.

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

## Native apps

For immediate testing copy `gbunix-0.4.3-demo.sav` beside the ROM as `gbunix-0.4.3.sav` while the emulator is closed. Back up any existing save first. Run `ls /usr/bin`, `hello`, `args hello world`, `filedemo`, `cat /home/app.txt`, `allocdemo`, `bigdemo`, or `bankdemo`. The six applications were built separately by app_sdk.py; they are not built-in kernel commands.

Build examples: `python app_sdk.py examples apps`. Pack an independently assembled flat SM83 image linked at D000: `python app_sdk.py pack program.bin program.gbx`. Install into an initialized raw save: `python save_tool.py import old.sav program.gbx program new.sav --bin`. The output is a new file; rename it to match the ROM after closing your emulator. Use `program your arguments` to launch it, or a path like `/home/program` for a program imported without --bin. `run` continues to execute text scripts. The ABI and application format are documented in ABI.md.

Native overlays: import a GBX under /home (e.g. cover), then `patch stage /bin/echo cover`, `patch commit /bin/echo`, `echo test`. `patch restore /bin/echo` restores factory behavior. Factory mode skips native execution. The first boot after an interrupted native app enters factory mode; `patch normal` explicitly allows apps again. There is no forced timeout, hardware isolation or arbitrary kernel hook support. A native program must be trusted and return normally.

## Additional quick tests

Use a fresh save or the supplied demo save. The filesystem is v8; GBX/3 executables remain rejected by ABI v4. The demo save contains six independently built apps and two hook files in /home.

- `pages` shows the new WRAM roles. `bankdemo` should print `Bank OK` after writing and reading eight bytes at the end of a separately allocated bank. It frees the page before returning.
- `filter Hello` initially prints `Hello`. With the demo save, enter `patch stage /lib/putc.hook upper` then `patch commit /lib/putc.hook`. Now `filter Hello` prints `HELLO`, and `hello` prints `HELLO FROM GBX!`. Normal `echo Hello` stays unchanged, as do kernel messages.
- Stage `identity` instead of `upper` and commit it; `filter Hello` prints `Hello` again. `patch rollback /lib/putc.hook 1` returns to uppercase. `patch restore /lib/putc.hook` restores the factory identity function.
- `patch safe` or boot holding Start+Select bypasses the hook and installed native apps. `patch normal` explicitly reenables them.

Build the ROM and demo: `python build.py`, `python app_sdk.py examples apps`, `python c_sdk/build_apps.py`, `python make_demo_save.py`. New test: `python test_bankhooks.py`. Single-bank native executable size remains 4096 bytes; multi-bank images can use up to 24 KiB across banks 1–6. Unoccupied banks 2–6 are available as data pages through copy calls. Kernel hook code is limited to 251 bytes. Executable covers support 24,584 bytes; dense file payloads support 504 bytes per block. IR and script limits are unchanged. Full emulator and hardware validation are outstanding.

## Dense-storage quick test

`df` should show 504B/block payload. For larger binary data, use `save_tool.py import` on a fresh v8 battery save. `save_tool.py check` reports file lengths and allocation integrity. `bigdemo` tests a chained native application. `patch stage /bin/echo largecover`, `patch commit /bin/echo`, then `echo test` tests a chained executable cover (expected: `Chained GBX works!`). `patch restore /bin/echo` returns to ROM behavior. The full instruction test writes 120,960 payload bytes into two files, verifies the offline map and removes both. Full emulator/physical validation is still pending.

## Banked execution (introduced in 0.4.2)

Native GBX payloads may now span banks 1–6 (up to 24,576 bytes). Each bank maps to D000–DFFF; there is no flat 24 KiB pointer space. Bank 7 remains reserved for terminal hooks. Bank 1 is the initial entry point. The loader reserves occupied code banks, rejects invalid lengths and bank counts, zeroes loaded banks and restores bank 1 after return. A multi-bank program has no primary bump heap because its first bank is fully reserved. Unoccupied banks remain available as data pages from bank 1 only. Explicit nested far calls are available at 3045; terminal hooks preserve the caller’s WRAM bank. Banked modules may use terminal and filesystem APIs with pointers valid in their own bank. No direct cross-bank pointers or arbitrary cross-bank C function linking.

Run `fardemo` and `cbank hello`. The latter exercises primary argv, nested C calls, filesystem reads from bank 3 and returning to bank 1. Rebuild with `python c_sdk/build_apps.py`, then `python make_demo_save.py`. The SDK also includes `python app_sdk.py pack-banked output.gbx bank1.bin bank2.bin ...`. See ABI.md.

The experimental SDCC adapter is `python c_sdk/sdcc_build.py c_sdk/sdcc/hello.c hello.gbx`. SDCC is not installed here; the linker-output packer, startup machine code, console bridge and argument/return convention were tested using a synthetic linked machine-code image only. The full external compiler invocation remains unverified. The first profile uses `main(void)`, no initialized mutable globals, and reserves the entire 4 KiB bank. It is not a general libc replacement.

Pre-1.0 policy: no required backward compatibility. The filesystem format did not need to change for this slice. System executable covers now support 24,584 bytes, including all six code banks. Automatic cross-bank C linking and actual SDCC validation remain planned.
