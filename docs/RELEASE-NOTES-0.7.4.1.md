# TanuX v0.7.4.1 — The PC catches up

The first development sub-release after 0.7.4. Both editions are built from
the same tagged commit under one shared number. The Game Boy Color edition
is alpha. The PC edition is experimental, at milestone P4c2c: it now runs
the same G-Shell and shared command-line programs as the Game Boy, from a
1.44 MB floppy.

## Game Boy Color (alpha)

- New graphical Notes editor, opened from Desk and from Files.
- Desk and Files report the result of Notes and Paint saves, and Desk
  round trips (open, edit, save, return) are covered end to end.
- Files: File tools > New picture creates an empty Paint picture.
- The title-bar Close button dismisses notices. Controls were audited
  across the desktop programs.
- The user manual is refreshed for the current build.
- 66 factory native executables (64 in 0.7.4, now with `notes` and
  `notesmenu`), independently built and included in ROM.
- The ROM banner, `ver` and `/boot/version` now read `TanuX 0.7.4.1`
  (contract C-027f). The welcome line, the editor title and the About Desk
  card still read `GB/UNIX` (the card still says `GB/UNIX 0.7.4`); they
  name this same system. Asset names keep the `gbunix-` prefix.

## Experimental PC image (P4c2c)

Since the P2a image in 0.7.4, the PC has gained:

- Ring-3 user processes, an i386 GBX loader and the shared C SDK. The PC
  builds the Game Boy's `c_sdk/` sources unchanged.
- G-Shell, the same shell as the Game Boy, with the shared command-line
  programs, including `grep`, `head`, `tail` and `wc`.
- A process table (4 slots), preemptive scheduling, signals, `kill` and
  background jobs.
- Writable files and directories in RAM. Changes are lost at power off or
  reboot; nothing is written back to the floppy yet.
- `reboot` and `shutdown`, a 400-line console scrollback, the `pg` pager
  and an on-disk manual (`MANUAL.TXT`), and a boot splash.
- Game Boy keys on a PC keyboard: Enter = A, Esc = B, Ctrl alone = Start,
  Alt alone = Select.
- The kernel shell `version` prints `TanuX 0.7.4.1` and
  `PC P4c2c experimental`.

Not on the PC yet: graphics, Desk, Files, Paint and Notes; pipes are
partial; `send`/`recv` mailbox calls are stubs, so `procdemo` cannot
complete; no hard disk, no floppy write-back. See
[PLATFORM-PARITY.md](https://github.com/RetroCodeRamen/tanux/blob/v0.7.4.1/docs/PLATFORM-PARITY.md).

### Writing and booting the floppy image

The image `tanux-pc-p4c2c-0.7.4.1.img` is exactly 1,474,560 bytes, a raw
1.44 MB floppy. Check its SHA-256 against `gbunix-0.7.4.1-SHA256SUMS.txt` first.

- Linux: `sudo dd if=tanux-pc-p4c2c-0.7.4.1.img of=/dev/fd0 bs=512 conv=fsync`
  (or the device of your USB floppy drive, for example `/dev/sdX`; check
  the device name carefully, `dd` overwrites the whole target).
- Windows: write it with a raw-image floppy writer such as RawWrite for
  Windows, choosing the floppy drive as the target.
- Emulator: `qemu-system-i386 -fda tanux-pc-p4c2c-0.7.4.1.img`.

Boot the PC from the floppy (BIOS boot order: floppy first). At the splash
press any key; G-Shell starts after the diagnostics. Type `pg MANUAL.TXT`
for the PC manual. Type `exit` for the kernel shell, `gsh` to return, and
`shutdown` or `reboot` when done. Do not write the image to a hard drive.

## Hardware validation

- PC: the owner validated the earlier P4b3c image (commit `a7c8104`) on a
  real ThinkPad 380ED on 2026-12-23. P4c1 through P4c2c, including this
  image, are tested in QEMU only.
- Game Boy Color: physical validation of current builds is still pending.
  The hardware kit supplies isolated test pairs, not evidence of physical
  testing.

## Qualification

The full Game Boy suite on both cartridge profiles, the clean PC build and
QEMU test, and an independent clean rebuild comparing both ROMs, the saves
and the floppy byte for byte. Results and SHA-256s are in
[QUALIFICATION-0.7.4.1.md](https://github.com/RetroCodeRamen/tanux/blob/v0.7.4.1/docs/QUALIFICATION-0.7.4.1.md).

This is an alpha and nothing is stable before 1.0: use matching ROM and
GBX components, back up existing saves, and start with a fresh disposable
save. Historic filenames and technical identifiers are preserved.

## Downloads

Choose the standard 128 KiB or the 32 KiB Game Boy Color ROM according to
cartridge SRAM geometry. Individual GBX files and the GBX zip hold the
factory executables already in the ROM. The PC image is
`tanux-pc-p4c2c-0.7.4.1.img`. Verify downloads with `gbunix-0.7.4.1-SHA256SUMS.txt`.
