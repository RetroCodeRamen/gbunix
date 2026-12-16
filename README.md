# GB/UNIX Alpha 0.2

Independent, FUZIX-inspired Game Boy operating-environment prototype. This is an original SM83 implementation, not a direct FUZIX port or a POSIX-compliant operating system. No PocketDesk code is used.

## Run it

Open `gbunix-0.2.gbc` in the same Game Boy Color emulator used for Alpha 0.1. The ROM is 32 KiB, MBC5+RAM+battery, with 8 KiB SRAM. This release was tested in an instruction-level harness, not a full emulator or physical Game Boy.

### Preserve your 0.1 files

Back up your old battery save first. If you want to migrate it, copy the old 8 KiB SRAM save to the new ROM's matching save filename (normally `gbunix-0.2.sav`, but emulator conventions differ). On first boot the OS recognizes the `GBU` version 1 signature and moves the old four file slots into the `/home` directory in place. This is a one-way migration. Do not use an old emulator save state with the new ROM. Fresh saves initialize automatically. A save from this version is not compatible with 0.1.

## Controls

| Control | Action |
|---|---|
| D-pad | Select keyboard character |
| A | Insert selected character |
| B | Backspace |
| Start | Run command (empty command shows help) |
| Select | Change keyboard page |
| B + Select | Clear command |
| B + Down / Up | Scroll terminal output down / up; best with empty input |

The keyboard has lowercase, uppercase and symbols/numbers pages. The underscore-like key on the first two pages is a space. Commands accept 37 characters. The terminal shows seven rows at once and buffers 32 output lines per command. Running a new command replaces the output. The working directory starts at `/home` after each boot.

## Test drive

```sh
pwd
ls /
mkdir projects
cd projects
write hello.txt hello gameboy
cat hello.txt
append hello.txt !
cat hello.txt
mkdir docs
cd docs
cat ../hello.txt
cd /
ls /home/projects
stat
abi
```

Expected final file text is `hello gameboy!`. Reset the emulator and run `cat /home/projects/hello.txt` to check persistence. `help` and `help2` list commands.

## Commands

| Command | Behavior |
|---|---|
| help, help2 | Main and directory command help |
| pwd | Print current path |
| ls [PATH] | List directory entries; directories have a trailing slash |
| cd PATH | Change directory |
| mkdir PATH | Create directory (parent must exist) |
| rmdir PATH | Remove empty directory, except root, home, or current directory |
| touch PATH | Create empty file or preserve existing regular file |
| write PATH TEXT | Create or overwrite text file |
| append PATH TEXT | Append text without adding a separator |
| cat PATH | Read regular file |
| rm PATH | Remove regular file |
| run PATH | Execute semicolon-separated shell commands in file; no recursion |
| echo TEXT | Print text |
| stat | Count used filesystem records |
| mem | Target hardware capacity, not live free memory |
| ver | Version |
| abi | ABI overview |
| clear | Clear output |

Absolute and relative paths, repeated slashes, `.` and `..` are supported. Names are case-sensitive, 1–11 characters, without spaces or slash. A new directory or file consumes one record; `/home` consumes one record permanently. Maximum 23 additional records in any combination. Each regular file holds up to 49 non-NUL bytes of text; writes longer than remaining capacity fail instead of partially appending. No quoting, globbing, rename, binary files, crash-safe writes, filesystem repair, pipes or redirection yet. Output exceeding 32 lines is truncated.

## Build and test

```sh
python3 build.py
python3 test.py
```

No external packages or assembler needed. `build.py` generates the native ROM and symbol table; `font.py` contains the bitmap font; `test.py` runs the implemented instructions in a small CPU harness. `ABI.md` describes callable entry points for future applications. `TEST-RESULTS.txt` records the current run. The harness does not model cycle-exact timing, PPU modes, VRAM/WRAM banking, or a complete emulator.

## Changes since 0.1

- Real hierarchical directory records, persistent in SRAM, with path resolution.
- 24 records instead of four, including `/home`.
- Four independent open file descriptors and fixed-address version 1 ABI.
- Shell `cat`, `write`, and `append` use the descriptor layer.
- 32-line terminal output buffer, scroll controls, extra help page.
- One-way migration from the version 1 SRAM format.

## Filesystem layout

SRAM offset 0: `GBU` and format version 2. Offset 0x10: 24 consecutive 64-byte records. Offsets within record: 0–11 NUL-terminated name (empty name marks unused slot); 12–61 NUL-terminated payload; 62 parent record index (255 denotes root); 63 type (1 regular file, 2 directory). Root is virtual. Home uses index 4. Remaining SRAM is reserved. Deletion marks a record free; it does not securely erase payloads. Save corruption and interrupted migration are not recovered automatically. Back up any data you care about.

## Next milestone

Alpha 0.3: executable format, memory allocator and loader, starting with an independently built native program that uses the published ABI. Alpha 0.2 does not yet load native programs from storage; stored scripts and ROM-resident commands are the only current execution modes.
