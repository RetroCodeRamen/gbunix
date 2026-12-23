# TanuX PC user manual

**Edition: PC · pre-1.0 · P4b RAM overlay**

This is the PC user manual. The on-disk copy is the shorter
`/MANUAL.TXT`, sized so G-Shell `cat` can print it in full.
A `more` pager is not packed yet.

QEMU success is not ThinkPad validation. Overlay writes live in RAM and
are lost on reboot. Persistence is a later step.

## Getting started

Boot the 1,474,560-byte floppy image. Press a key at the splash.
G-Shell starts and prints `G-Shell ready.` then `help / exit`.
The PC prompt drops the Game Boy title bar and shows the current path
with `> `, for example `/usr/bin> `.

`exit` closes G-Shell and falls back to the kernel shell. Type `run gsh`
there to return if G-Shell is packed.

## Files and directories

The packed boot image is read-only. A writable RAM overlay sits on top
of it and follows Game Boy overlay semantics where those semantics fit
a volatile store:

- `cat` of an untouched packed file reads the packed bytes
- a writable open copies those bytes into RAM
- `rm` of a packed file hides it (whiteout) without rewriting the image
- `restore PATH` removes the whiteout or the copied-up shadow.
  Restoring a factory directory fails if that original path is now a
  live file or directory
- `rename OLD NEW` stays in the same directory; renaming a directory
  keeps children and updates a live current directory inside it.
  After renaming a factory directory, the old path no longer opens.
  G-Shell has no `mv` command; use `rename`
- Overlay names are at most 11 characters, matching Game Boy names
- `mkdir` / `rmdir` create and remove empty directories. `/` and
  `/home` stay. An empty `/usr/local/bin` can be removed and restored
- G-Shell `ls` prints `/` after a directory name

Default G-Shell directory is still `/`. `cd /home` moves to user files.

Factory text files live at `/README.TXT`, `/motd.txt`, and `/MANUAL.TXT`.
Programs live under `/usr/bin`. Bare commands still search
`/usr/local/bin` then `/usr/bin`. `rm` of a program hides it until
`restore`. A replacement file at a program path is what runs; if
those bytes are not a valid i386 program, G-Shell prints
`Cannot launch`.

The overlay holds at most 128 entries and 1 MiB of file data. Hitting
either bound fails the command (`mkdir failed`, `rm failed`, and so on).

## Editing

`edit FILE` is the unchanged Game Boy editor. Space is A and inserts.
Enter is Start and saves. Esc or Backspace is B.

`copy SRC DST` and `filecopy SRC` copy files. `sh FILE` runs a script
that can redirect one staged child into a writable file. A pipe such
as `cat /motd.txt | cat` is not available on this PC checkpoint:
`sh` prints `sh: command failed`. Packed `/ls` still lists every
visible packed name after `edit` saves a factory file or program.

## Limits

- Overlay data is RAM-only
- No floppy write-back yet
- No pipes yet; redirects with `<`, `>`, and `>>` work
- One mapped user program at a time
- QEMU is not ThinkPad validation
