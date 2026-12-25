# TanuX v0.7.4.2 — Same shell, both machines

Fixes two problems the owner found while running 0.7.4.1 on a real
ThinkPad, and brings both editions to the same shell level. Both are built
from the same tagged commit under one shared number. The Game Boy Color
edition is alpha. The PC edition is experimental, at milestone P4c2n.

## Fixed

- **G-Shell shows where you are.** After `cd`, the Game Boy title and the
  PC prompt kept showing the old directory. Both now follow `cd`.
- **`ls /` on the PC is clean.** It listed every program at the root.
  Programs are now listed only in `/usr/bin`, as on the Game Boy, and
  G-Shell starts in `/home`.

## Both editions

- `cat` prints whole files. G-Shell's `cat` used to stop after 608 bytes.
- `ls` lists names in columns across the screen; `ls -l` prints one name
  per line.
- TanuX input is now keyboard first. Shared programs can take typed text
  directly. On the PC you type into the editor; the Game Boy keeps its
  on-screen keyboard until there is a keyboard dock.
- One palette from the new GUI guide, with the boot splash and logo in
  mountain navy.

## Game Boy Color (alpha)

- New programs `pg` (pager; reads files, pipes and typed input), `reboot`
  and `shutdown`. `shutdown` shows when it is safe to switch off. ROM now
  holds 69 factory programs (66 in 0.7.4.1).
- `/boot/version` has a second line, `Game Boy Color alpha`, and the About
  Desk card reads `TanuX`. The welcome line and the editor title still read
  `GB/UNIX`; they name this same system. Asset names keep the `gbunix-`
  prefix.

## Experimental PC image (P4c2n)

- `hwtest` checks the machine it runs on, prints PASS, FAIL or SKIP for
  each item, and writes `/home/hwtest.log`.
- `/etc` with `screen.conf`, `input.conf` and `store.conf`, and the
  programs `screen`, `input` and `store` that show the settings in use.
- More shared command-line programs from the Game Boy: `uniq`, `cmp`,
  `sum`, `strings`, `basename`, `dirname`, `true`, `false`, `readline` and
  SDK examples.
- The console uses the TanuX colours: ink on cream.
- The kernel shell `version` prints `TanuX 0.7.4.2` and
  `PC P4c2n experimental`.

Not on the PC yet: graphics, mouse, Desk, Files, Paint and Notes; pipes;
Ctrl+C for foreground programs; mailbox calls, so `procdemo` cannot
complete. **Files you create are kept in RAM and are lost at power off or
reboot**: nothing is written back to the floppy, whichever mode
`store.conf` names. No hard disk support. See
[PLATFORM-PARITY.md](https://github.com/RetroCodeRamen/tanux/blob/v0.7.4.2/docs/PLATFORM-PARITY.md).

## Known limits

- Game Boy: `pg` accepts at most 2,048 bytes from a pipe or typed input;
  more prints `Out of memory`. Files have no such limit.
- PC: Ctrl or Alt with a letter that has no shortcut still types the letter.
- PC: `hwtest` skips the Ctrl+C check, which the kernel does not support yet.

## Writing and booting the floppy image

The image `tanux-pc-p4c2n-0.7.4.2.img` is exactly 1,474,560 bytes, a raw
1.44 MB floppy. Check its SHA-256 against `gbunix-0.7.4.2-SHA256SUMS.txt`
first.

- Linux: `sudo dd if=tanux-pc-p4c2n-0.7.4.2.img of=/dev/fd0 bs=512 conv=fsync`
  (or the device of your USB floppy drive, for example `/dev/sdX`; check
  the device name carefully, `dd` overwrites the whole target).
- Windows: write it with a raw-image floppy writer such as RawWrite for
  Windows, choosing the floppy drive as the target.
- Emulator: `qemu-system-i386 -fda tanux-pc-p4c2n-0.7.4.2.img`.

Boot the PC from the floppy (BIOS boot order: floppy first). At the splash
press any key; G-Shell starts after the diagnostics. Type `pg /MANUAL.TXT`
for the PC manual and `hwtest` to test the machine. Type `exit` for the
kernel shell, `gsh` to return, and `shutdown` or `reboot` when done. Do not
write the image to a hard drive.

## Hardware validation

- PC: the last image recorded as validated by the owner on the ThinkPad
  380ED is P4b3c (commit `a7c8104`, 2026-12-23). The two fixes above come
  from the owner's ThinkPad reports on 0.7.4.1 (P4c2c). This image, P4c2n,
  including both fixes and `hwtest`, is tested in QEMU only.
- Game Boy Color: physical validation of current builds is still pending.
  The hardware kit supplies isolated test pairs, not evidence of physical
  testing.

## Qualification

The full Game Boy suite on both cartridge profiles, the clean PC build and
QEMU test, and an independent clean rebuild comparing both ROMs, the saves
and the floppy byte for byte. Results and SHA-256s are in
[QUALIFICATION-0.7.4.2.md](https://github.com/RetroCodeRamen/tanux/blob/v0.7.4.2/docs/QUALIFICATION-0.7.4.2.md).

This is an alpha and nothing is stable before 1.0: use matching ROM and
GBX components, back up existing saves, and start with a fresh disposable
save. Historic filenames and technical identifiers are preserved.

## Downloads

Choose the standard 128 KiB or the 32 KiB Game Boy Color ROM according to
cartridge SRAM geometry. Individual GBX files and the GBX zip hold the
factory executables already in the ROM. The PC image is
`tanux-pc-p4c2n-0.7.4.2.img`. Verify downloads with
`gbunix-0.7.4.2-SHA256SUMS.txt`.
