# TanuX v0.7.4.3 — Desk on the PC

The PC edition gets the Game Boy's desktop: Desk, Files, Notes and Paint,
built from the same source, at 640 × 480 with a mouse. It also keeps your
files: a clean shutdown saves them to the floppy. Both editions are built
from the same tagged commit under one shared number. The Game Boy Color
edition is alpha. The PC edition is experimental, at milestone P4f3.

> **Use a spare floppy for the PC edition.** From this release on, TanuX
> writes your saved files back to the floppy it started from. This has been
> tested in QEMU only, never on a real drive.

## Experimental PC image (P4f3)

- **Desk.** Type `desk` in G-Shell. It is the Game Boy desktop drawn at 3×
  (or 2×, set in `/etc/screen.conf`). To leave, choose System, then Exit to
  shell.
- **Mouse.** A PS/2 mouse or TrackPoint moves the pointer; the arrow keys do
  too. Paint draws with the keys only.
- **Files, Notes and Paint** open from Desk or by name. In Notes you just
  type. Files can create, rename, delete and copy.
- **Files survive a restart.** `shutdown`, `reboot` and Ctrl+Alt+Del save
  changed files, up to 485 KiB, to the TanuX floppy, and the next start
  loads them. Wait for `store: files saved` before you switch off.
- **Pipes.** `ls /usr/bin | pg` and other two-program pipes work, also in
  scripts.
- `/boot/version`, `topworker` and `guidemo` are new, and `hwtest` also
  checks graphics, the mouse, pipes and the desktop programs.
- Fixed: a submitted command showed twice, and Ctrl or Alt with a letter
  that has no shortcut typed the letter. A full process table now says
  `Process table full`.

## Game Boy Color (alpha)

The welcome line and the editor title now say `TanuX`. The titles of
`hwtest`, `storcheck` and `termdemo` still say `GB/UNIX`; they name this
same system. Other changes are inside the sources, so that both editions can
share them. The ROM still holds 69 factory programs.

## Known limits

PC:

- **Changes are in RAM until a clean shutdown.** If you switch off or lose
  power first, everything since the last start is lost; the last saved copy
  is kept. There is no `sync` command and no live saving yet.
- If saving fails, TanuX says why and does not stop, so you can fix the
  cause and try again. The floppy must be in the drive and not
  write-protected.
- Files has no Run button for PC programs. Type their name in G-Shell.
- Places > Processes in Desk shows `Unavailable`, because the PC has no
  `/proc` yet.
- Ctrl+C does not stop a running program yet. Use `kill` for background
  jobs.
- Five programs can exist at once. A background job can keep the File menu
  of Notes from opening.
- `procdemo`, `proc_root` and `proc_peer` cannot complete.
- No hard disk support.

Game Boy:

- `pg` accepts at most 2,048 bytes from a pipe or typed input. Files have no
  such limit.

The [parity table](https://github.com/RetroCodeRamen/tanux/blob/v0.7.4.3/docs/PLATFORM-PARITY.md)
compares the two editions.

## Writing and booting the floppy image

The image `tanux-pc-p4f3-0.7.4.3.img` is exactly 1,474,560 bytes, a raw
1.44 MB floppy. Check its SHA-256 against `gbunix-0.7.4.3-SHA256SUMS.txt`
first. Writing it erases the floppy, including files saved by an earlier
TanuX.

- Linux: `sudo dd if=tanux-pc-p4f3-0.7.4.3.img of=/dev/fd0 bs=512 conv=fsync`
  (or the device of your USB floppy drive, for example `/dev/sdX`; check
  the device name carefully, `dd` overwrites the whole target).
- Windows: write it with a raw-image floppy writer such as RawWrite for
  Windows, choosing the floppy drive as the target.
- Emulator: `qemu-system-i386 -drive file=tanux-pc-p4f3-0.7.4.3.img,format=raw,if=floppy -boot a`.
  TanuX saves into the image file, so keep a copy of the original.

Boot the PC from the floppy (BIOS boot order: floppy first), with the mouse
plugged in and the floppy not write-protected. At the splash press any key;
G-Shell starts after the diagnostics. Type `desk` for the desktop,
`pg /MANUAL.TXT` for the PC manual and `hwtest` to test the machine. Leave
with `shutdown`, and leave the floppy in the drive until it has finished. Do
not write the image to a hard drive.

## Hardware validation

- PC: the last image recorded as validated by the owner on the ThinkPad
  380ED is P4b3c (commit `a7c8104`, 2026-12-23). That covers only P4b3c.
  This image, P4f3, is tested in QEMU only. Graphics, the mouse, the desktop
  and saving to the floppy have never run on a real PC.
- Game Boy Color: physical validation of current builds is still pending.
  The hardware kit supplies isolated test pairs, not evidence of physical
  testing.

## Qualification

The full Game Boy suite on both cartridge profiles, the clean PC build and
QEMU test, and an independent clean rebuild comparing both ROMs, the saves
and the floppy byte for byte. The PC test includes saving to a full,
write-protected, missing, exchanged and failing floppy, and power cuts.
Results and SHA-256s are in
[QUALIFICATION-0.7.4.3.md](https://github.com/RetroCodeRamen/tanux/blob/v0.7.4.3/docs/QUALIFICATION-0.7.4.3.md).

This is an alpha and nothing is stable before 1.0: use matching ROM and
GBX components, back up existing saves, and start with a fresh disposable
save. Historic filenames and technical identifiers are preserved.

## Downloads

Choose the standard 128 KiB or the 32 KiB Game Boy Color ROM according to
cartridge SRAM geometry. Individual GBX files and the GBX zip hold the
factory executables already in the ROM. The PC image is
`tanux-pc-p4f3-0.7.4.3.img`. Verify downloads with
`gbunix-0.7.4.3-SHA256SUMS.txt`.
