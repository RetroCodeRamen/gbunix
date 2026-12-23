# TanuX PC user manual

**Edition: PC · pre-1.0 · P4b RAM overlay with reboot and shutdown**

This is the PC user manual. The on-disk copy is `/MANUAL.TXT`.
Read it with `pg /MANUAL.TXT`. `cat /MANUAL.TXT` still prints the
whole file.

QEMU success is not ThinkPad validation. Overlay writes live in RAM and
are lost on reboot. Persistence is a later step. A clean `shutdown` or
`reboot` runs the shutdown hooks; floppy write-back is not hooked yet.

## Getting started

Boot the 1,474,560-byte floppy image. Press a key at the splash.
G-Shell starts and prints `G-Shell ready.` then `help / exit`.
The PC prompt drops the Game Boy title bar and shows the current path
with `> `, for example `/usr/bin> `.

`exit` closes G-Shell and falls back to the kernel shell. The kernel
shell prints `Type gsh to return to G-Shell, or shutdown / reboot.`
Type `gsh` there to relaunch `/usr/bin/gsh`. `run gsh` still loads the
packed image if you prefer that path.

## Keys

Applications see Game Boy buttons. On this PC:

| Key | Meaning |
|---|---|
| Arrows | D-pad |
| Enter | Start |
| Space | A for button input; Space still types a space at text prompts |
| Esc or Backspace | B. At a text prompt, Backspace deletes when you release it, or on the first auto-repeat, so Backspace held with an arrow can scroll without erasing. In the editor and other button apps, Backspace still acts as B on press |
| Tab | Select |
| Ctrl+D | B+Start: cancel editor, end text entry, leave G-Shell |
| Ctrl+C | SIGINT only |
| Up / Down at the G-Shell prompt | Command history; `clear` keeps history |
| Tab held + Up / Down | Older / newer history, matching Game Boy Select+Up/Down |
| Esc or Backspace held + Up / Down | Scroll G-Shell output one line |
| Shift+PageUp / Shift+PageDown | Scroll the VGA console half a screen |
| Shift+Up / Shift+Down | Scroll the VGA console one line |
| Ctrl+Alt+Del | Reboot |

The VGA text console keeps at least 400 lines. While you are looking
back, the last row shows `SCROLL` on its right-hand columns and the
hardware cursor is hidden. Any other key, or new output, returns to
the live bottom. Shift keys pressed while a program is printing are
dropped, because new output already returns to the live bottom.
Shift-scroll also works while a text program is waiting for a key.
If you type another key while Backspace is still held, the delayed
delete is applied first. GBTop and other tile apps still draw the
same 20×18 cells. The hardware cursor is hidden while a tile app
owns the screen, then restored when you leave. Opening or leaving
a tile app clears the VGA scrollback, so earlier text is gone after
GBTop returns to G-Shell.

## Reboot and shutdown

`reboot` restarts the machine. `shutdown` powers off, or prints
`It's now safe to turn off your computer.` and halts if no power-off
method works. On a ThinkPad the expected path is APM, then that
message. QEMU test ports are not used on that hardware. Both commands
run as programs in `/usr/bin`. The kernel shell also accepts `reboot`
and `shutdown`. After kernel-shell `gsh` returns and G-Shell exits,
the kernel again prints `Type gsh to return to G-Shell, or shutdown / reboot.`
Ctrl+Alt+Del reboots.

Save files before reboot or shutdown. RAM overlay writes vanish unless
a later persistence step writes them back.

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
The packed image holds at most 32 names, including `reboot`,
`shutdown`, and `pg`. Overlay writes stay in RAM until a later persistence step.

## Editing

`edit FILE` is the unchanged Game Boy editor. Space is A and inserts.
Enter is Start and saves. Esc or Backspace is B. Ctrl+D is B+Start and
cancels.

`copy SRC DST` and `filecopy SRC` copy files. After a destination
prompt, Enter accepts the path (Start) and Space confirms a dialog (A).
`sh FILE` runs a script that can redirect one staged child into a
writable file. A pipe such as `cat /motd.txt | cat` is not available
on this PC checkpoint: `sh` prints `sh: command failed`. Packed `/ls`
still lists every visible packed name after `edit` saves a factory
file or program.

`pg FILE...` pages one or more text files. `pg` with no arguments
reads stdin. Each screen shows 24 rows, then the status line
`-- More -- (NN%) Space page, Enter line, b back, q quit`.
`b` appears when the file is seekable. Long lines wrap at the
80-column VGA width. Space shows the next page, Enter advances one
line, and `b` restores the previous step. After the last screen of
a file that is not last, Space or Enter opens the next file.
`q` returns to G-Shell and skips any later files. End of the last
file, or of stdin, also returns. A missing file prints
`Unable to open` and leaves status 2. Stdin is held up to 4096
bytes; longer input prints `Out of memory`. `b` remembers 32 steps.
Ctrl+C is ignored while `pg` waits for a key. `pg` clears the VGA
text screen, including scrollback. `ls | pg` arrives later, when
pipes exist.

## Command reference

Man pages wait until Desk runs on the PC. This list is the command
reference.

### G-Shell built-ins

Same names as the Game Boy G-Shell: `help`, `pwd`, `cd`, `ls`,
`mkdir`, `cat`, `echo`, `clear`, `status`, `jobs`, `wait`, `exit`,
and `COMMAND &`. Up/Down at the prompt recall history. Tab held
with Up/Down also recalls history. Esc or Backspace held with
Up/Down scrolls output. Shift+PageUp/PageDown and Shift+Up/Down
scroll the VGA console. Backspace at the prompt deletes on release
or the first auto-repeat, and that delayed delete is queued before a
later key. `clear` keeps history. Ctrl+D at the prompt
leaves G-Shell. `restart`
is denied on this PC checkpoint (`Restart denied`). Use `reboot`
instead.

### PC programs in `/usr/bin`

| Command | Effect |
|---|---|
| `reboot` | Restart through the kernel shutdown path |
| `shutdown` | Power off, or show the safe-to-turn-off message |
| `pg` | Page a text file or stdin; PC-only until a shared pager exists |

Other packed names match the Game Boy catalog where the same source
exists, plus PC loader examples `hello`, `fault`, and helper `ovfill`.

### Kernel-shell commands

`help`, `echo`, `clear`, `mem`, `uptime`, `version`, `ls`, `cat`,
`run`, `gsh`, `reboot`, `shutdown`.

## Limits

- Overlay data is RAM-only
- No floppy write-back yet
- No pipes yet; redirects with `<`, `>`, and `>>` work
- One mapped user program at a time
- Ctrl+C does not yet deliver SIGINT
- `pg` ignores Ctrl+C while it waits for a key
- QEMU is not ThinkPad validation
