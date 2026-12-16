# GB/UNIX Alpha 0.2.1 — unified filesystem

Original native SM83 operating-environment prototype inspired by FUZIX. This is not a FUZIX port, a POSIX-compliant OS or a PocketDesk derivative.

## Run

Open `gbunix-0.2.1.gbc` in a Game Boy Color emulator. The ROM is 32 KiB, MBC5+RAM+battery, with 8 KiB SRAM. Full emulator and physical hardware testing are pending; the included instruction-level tests pass.

Back up your 0.1 or 0.2 battery save, then copy it to the new ROM's matching `.sav` filename. On boot, format 1 is migrated to format 3 via format 2 metadata; format 2 is migrated directly to 3. Keep the backup: the migration is one-way and not power-loss-safe. Do not load an old emulator save state. The working directory starts at `/home`.

## Controls

| Button | Action |
|---|---|
| D-pad | Select keyboard character |
| A | Insert character |
| B | Backspace |
| Start | Run command |
| Select | Change keyboard page |
| B + Select | Clear command |
| B + Up / Down | Scroll output |

Commands accept up to 37 characters. Output has 32 buffered lines, seven visible at once. Press Start with no command for help. `help2` and `help3` list additional commands.

## New in this release

- A merged namespace and backend-aware path, directory and descriptor routines. ROM entries and SRAM entries share the same path API.
- Real read-only ROM-resident directory records, system information files and built-in command manifests. The manifests are text descriptors, not standalone executable code; the shell still dispatches built-in commands directly.
- Writable `/etc`, `/usr` and `/usr/bin` mount points, with immutable directory metadata. `/home` and existing SRAM files remain writable. `/dev` and `/proc` are reserved ROM directories with README files; real device and live process files are not implemented.
- Each SRAM record now has a separate four-block, 256-byte extent (255 non-NUL bytes plus terminator). No general free-block allocator or binary file support yet.
- `mount`, `help3`, and `rename PATH NAME` (same-parent rename, not a move).
- Existing ABI v1 addresses preserved. Descriptor writes and truncation to ROM are rejected. ROM records do not consume SRAM slots.

## Try it

```
ls /
ls /bin
cat /bin/ls
cat /boot/version
cat /lib/abi
mount
write /etc/config hello
cat /etc/config
write /usr/bin/demo echo hello
run /usr/bin/demo
write /boot/version test
rm /bin/ls
```

The last two commands should return `Read-only ROM.` Reboot and verify the config and script persist. Use B+Down to scroll long listings. `cat /bin/ls` displays `builtin ls`, not native machine code. `run /bin/ls` is not supported; use `ls` directly.

### Existing root name conflicts

Alpha 0.2 permitted user-created root entries such as `/bin`. A legacy SRAM entry retains precedence over a same-named new ROM directory to avoid silently hiding user data. `ls` does not duplicate that name. Rename the old entry (e.g. `rename /bin oldbin`) to reveal the ROM directory; the old directory contents remain intact. If the new name already exists, choose another. This is a compatibility exception, not the future patch mechanism.

## Commands

| Command | Behavior |
|---|---|
| help, help2, help3 | Help pages |
| pwd, cd PATH, ls [PATH] | Navigate and list merged namespace |
| mkdir PATH, rmdir PATH | Create/remove writable directories |
| touch PATH, write PATH TEXT, append PATH TEXT | Create/write/append writable text files |
| cat PATH, rm PATH | Read regular file, remove writable regular file |
| rename PATH NAME | Rename a writable file/directory within its existing parent |
| run PATH | Execute semicolon-delimited commands from writable text file |
| echo TEXT, clear | Terminal output |
| stat, mem, ver, abi, mount | System information |

Names are case-sensitive, 1–11 chars, no spaces/slashes. Relative and absolute paths, repeated slashes, `.` and `..` are supported. There are 24 SRAM records (one reserved for `/home`); directories also consume records. Scripts can hold 255 bytes but individual commands are limited to 37 bytes; an oversized command stops the script (earlier commands may have executed). No quotes, globs, pipes, binary files, dynamic executables or crash-safe metadata yet. `stat` reports SRAM record usage only.

## Storage format 3

8 KiB cartridge SRAM, bank 0:

- `0000–0003`: `GBU` + version byte 3.
- `0010–060F`: 24 metadata records, 64 bytes each. Name at 0–11, old inline text at 12–61 (unused by format 3), parent index at 62, type at 63. Root index 255; home index 4; ROM IDs start at 24. Mount IDs are stable for this release and should be preserved by future versions.
- `0700–1EFF`: 24 non-overlapping 256-byte data extents, four 64-byte blocks each. A file payload is NUL-terminated. An empty name marks a free record; creation initializes the first payload byte to zero. Deletion does not securely erase data.
- Remaining bytes reserved. No allocation journal or CRC yet.

ROM catalog starts at 0x4000 in cartridge bank 1. ROM entries share metadata format and keep up to 49 bytes of inline text. ROM bank 1 and SRAM bank 0 must stay mapped for current ABI calls. The kernel itself is not yet exported as a file.

## Build/test

```
python3 build.py
python3 test.py
```

No external dependencies. See `ABI.md`, `ROADMAP.md`, and `TEST-RESULTS.txt`. Test harness models implemented instructions and simple hardware registers, not cycle accuracy, full banking, or real PPU timing.
