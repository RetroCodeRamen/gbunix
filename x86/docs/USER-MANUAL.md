# TanuX PC user manual

**Edition: PC · pre-1.0 · experimental**

This is the user manual for a person at the machine. The on-disk copy is
`/MANUAL.TXT`. Read it with `pg /MANUAL.TXT`. G-Shell `cat` prints a
whole file, so a long one runs off the screen; use `pg`, or scroll
back.

QEMU success is not ThinkPad validation. The target machine is an IBM
ThinkPad 380ED; this image has been built for QEMU i386 with 32 MiB of
RAM. Physical boot, keyboard, APM power-off and splash appearance on
that laptop are unvalidated here.

TanuX is not stable — yet. Your files live in RAM while it runs. A clean
`shutdown` or `reboot` writes them to the TanuX floppy, and the next
start loads them. If the power goes first, the changes since the last
start are lost. Section 8 explains saving and every error message.

## 1. Getting started

Boot the 1,474,560-byte floppy image. The real-mode splash shows the
TanuX artwork on cream: navy ring and wordmark, copper leaf, and
`PRESS ANY KEY` in navy. Press a key. The splash restores VGA text. The kernel
then prints boot diagnostics, including `/motd.txt`, and starts
G-Shell.

The console uses the TanuX palette: ink text on a cream field. The
first boot line is navy. When you scroll back, the `SCROLL` marker is
an inverted dark pill. Full-screen Game Boy programs colour their rows
as on the Game Boy, with cream or ink text (palette 0 is ink on
cream, 1 cream on navy). Colours on the ThinkPad screen are
unvalidated.

G-Shell prints `G-Shell ready.` then `help / exit`. The prompt shows
the directory you are in: `/home> ` at the start, `/> ` after `cd /`,
`/etc> ` after `cd /etc`. It is the PC stand-in for the Game Boy title
bar. A directory longer than 28 characters shows as `...` and its last
25 characters; `pwd` prints it whole.

G-Shell starts in `/home`, your user files, as on the Game Boy. After
the prompt, `pwd` prints `/home` and `ls` prints `(empty)` until you
save a file there. `cd /` moves to the root, `cd /usr/bin` to the programs
and `cd /etc` to the configuration files. `cd` with no argument goes
back to `/home`.

If G-Shell cannot start, the kernel shell appears with the prompt
`tanux> `. Type `gsh` there to launch `/usr/bin/gsh`.

The boot greeting motd includes `Type pg /MANUAL.TXT for the manual.`
Type that command, then read the first page and press `q` to return.
Its last line, `hwtest tests this PC.`, names the self-test
(section 10).

## 2. Keyboard

TanuX input is keyboard first. Game Boy buttons are the handheld
stand-in for that keyboard. On this PC the input set is the
keyboard. `/etc/input.conf` holds one line, `set=keyboard`. A
missing or invalid file keeps that keyboard set and leaves a bad
file on disk. Type `input` to print `set keyboard` and `map buttons`.
Keys still map onto Game Boy buttons so unchanged Game Boy programs
run. That mapping is temporary. On this PC:

| Key | Meaning |
|---|---|
| Arrows | D-pad |
| Enter | A: select or confirm, as on any PC. At a text prompt Enter submits the line. In the editor it types a newline |
| Esc | B: cancel or back. In the editor Esc deletes. At a text prompt Esc does not submit the line and does not delete; use Backspace to delete |
| Backspace | Deletes in text entry. Otherwise also acts as B. At a text prompt, Backspace deletes when you release it, or on the first auto-repeat, so Backspace held with an arrow can scroll without erasing. In the editor and other full-screen programs, Backspace acts on press |
| Ctrl | Start, only when pressed and released alone. A lone Ctrl tap opens a menu where an app has one. In the editor that saves. Holding Esc or Backspace and then tapping Ctrl is B+Start and cancels the editor |
| Alt | Select, only when pressed and released alone |
| Space | Types a space |
| Tab | Ordinary Tab key. In the editor it types nothing |
| Ctrl+D | B+Start: cancel editor, end text entry, leave G-Shell |
| Ctrl+C | SIGINT only. This kernel does not yet deliver SIGINT, so Ctrl+C currently leaves the session running |
| Up / Down at the G-Shell prompt | Command history |
| Alt held + Up / Down | Older / newer history, matching Game Boy Select+Up/Down |
| Esc or Backspace held + Up / Down | Scroll G-Shell output one line |
| Shift+PageUp / Shift+PageDown | Scroll the VGA console half a screen |
| Shift+Up / Shift+Down | Scroll the VGA console one line |
| Ctrl+Alt+Del | Reboot |
| Alt or Ctrl held + Enter | A only: types no new line and does not submit a command. Use it for the on-screen letters of Notes |
| Ctrl or Alt held + any other letter, digit, sign, Space or Tab | Types nothing |

History holds 32 nonempty submitted lines. Down past the newest line
restores the unfinished draft. `clear` clears output and keeps
history. Both history and scrollback vanish on reboot.

The VGA text console is 80×25 and keeps at least 400 lines. While you
are looking back, the last row shows `SCROLL` on columns 74–79 and
the hardware cursor is hidden. Any other key, or new output, returns
to the live bottom. Shift keys pressed while a program is printing
are dropped. Opening or leaving a tile app such as GBTop clears VGA
scrollback.

A G-Shell line holds at most 37 characters. The 38th character is
ignored. A submitted command shows once, after its prompt. If a
background job prints while you type, the command can show twice.
A command takes at most 7 arguments; with more it prints
`Cannot launch`.

The Game Boy emergency break (A+B+Select+Start held) is not present
on this PC.

## 3. First session

Enter each line, then press Enter:

```
help
pwd
ls
ls /usr/bin
echo Hello PC
chello
pg /MANUAL.TXT
status
```

`pwd` prints `/home` and `ls` prints `(empty)` on a fresh boot.
G-Shell built-ins run in the shell. Other bare names search
`/usr/local/bin`, then `/usr/bin`, from any directory. An explicit
path such as `/usr/bin/chello` also works. A path names exactly that
file, so `/chello` prints `Command not found`: programs live in
`/usr/bin`, not at `/`. `status` prints the previous command's numeric
result. `0` means success.

## 4. Files and directories

Names are case-sensitive. Overlay create and rename names are at most
11 characters. Packed ramdisk names may be 15 characters.

| Path | Purpose on this PC |
|---|---|
| `/` | Only `home/`, `usr/`, `etc/`, `boot/` and the factory files `MANUAL.TXT`, `README.TXT`, `motd.txt` (plus files you save there). No programs |
| `/home` | User files; the starting directory; empty after boot |
| `/etc` | System configuration. This image packs `input.conf`, `screen.conf` and `store.conf` |
| `/boot` | Read-only. `cat /boot/version` prints the release and the PC milestone |
| `/usr/bin` | Factory programs, reject fixtures and the pager test text `pgwrap.txt`. `ls /usr/bin` lists them |
| `/usr/local/bin` | Preferred PATH directory; empty after boot |
| `/usr`, `/usr/local` | Parent directories of the program folders |

`/bin` and `/rom` stay Game Boy-only and are not on this PC image.
`/lib`, `/proc` and `/dev` wait for later PC storage work.

`/etc/input.conf` holds one line, `set=keyboard`. `/etc/screen.conf`
holds one line, `scale=3`. `/etc/store.conf` holds one line,
`mode=fast`. Those are the owner defaults. The kernel reads
`/etc/input.conf`, `/etc/screen.conf` and `/etc/store.conf`. A missing
or invalid `input.conf` keeps the keyboard set and leaves a bad file
on disk. Type `input` to print the applied set and the temporary
button map. `scale=2` or `scale=3` sets how large graphics programs
draw. A missing or invalid `screen.conf` uses scale 3 and leaves a bad
file on disk so you can repair it. Type `screen` to print the native
80×25 text size, the canvas-mode sizes, and the applied scale. The live
console stays VGA text 80×25. A graphics program switches the screen to
a 640×480 picture with a cream border: the Game Boy's 160×144 picture
drawn 480×432 at scale 3 or 320×288 at scale 2. The text screen returns
when the program ends. A new scale counts from the next time a program
shows its picture. On this image `desk`, `files`, `paint`, `notes`,
`guidemo`, `filecopy` and `hwtest` draw graphics.

Graphics programs can have a pointer. Move it with a PS/2 mouse or
TrackPoint, or with the arrow keys: tap for one step, hold to go faster.
The left button or Enter clicks, the right button or Esc goes back, and
the middle button or a lone Ctrl tap opens a menu. The text screen has no
pointer. At start the kernel prints `mouse: PS/2 on IRQ12` or
`mouse: none found`. Plug the mouse in before you switch the PC on. Try
the pointer with `hwtest mouse`.

Type `desk` to start Desk, the desktop. Point at something and click it.
The top bar has three menus:

| Menu | Items |
|---|---|
| Apps | Paint, Notes, Tasks |
| Places | Home, Programs, Processes |
| System | Task Manager, About Desk, Exit to shell |

The icons are the Apps items again. The bottom bar has a Tasks shortcut and
the number of live programs. Ctrl opens Apps. Esc or the right button closes
a menu or About Desk, and does nothing on the bare desktop. **To leave Desk,
click System, then Exit to shell.** G-Shell is then back on the text screen.

The three Places open Files, in `/home`, `/usr/bin` or `/proc`. This image
has no `/proc` yet, so Processes shows `Unavailable`; Cancel returns to Desk.
Tasks and Task Manager open `gbtop` on the text screen; Esc there returns to
Desk. `cat /boot/version` prints the release.

**Files** shows a folder, nine names to a page; folders end in `/`. `files`
starts it from G-Shell in `/home`, and `files /absolute/folder` elsewhere.
Click with the mouse, or move the pointer with the arrows and press Enter.

| Click | What happens |
|---|---|
| A name | It is selected; its name appears below the list |
| **Open** | Opens the selected folder, or previews the selected file |
| **Up**, or Esc or the right button | The folder above |
| **Home**, **Root** | `/home`, `/` |
| **< Prev**, **Next >**, **Refresh** | Page back, page on, first page again |
| **Tools** | File tools for the selected item, or for the shown folder if none is selected |
| **Cancel** or **Close** | Leaves Files |

An empty folder shows `(empty)`. `Entry changed` means the item is gone or is
something else now. `Path too long` means more than 37 characters.

The **preview** shows the first 160 bytes of a file, other bytes than text as
dots. Text that you can change has **Notes** and **Edit** buttons, a Paint
picture has **Paint**. When you saved a change there, Files shows `Saved`. It
says `Not saved` if you discarded changes or saving failed, and `Unable to
open` if the program refused the file. **Back** or Esc returns to the list.
Files cannot start PC programs yet: they show as dots, without a **Run**
button. Type their name in G-Shell instead.

**File tools** has these buttons; those that do not fit the item are pale:

| Tool | What it does |
|---|---|
| New file, New folder, New picture | Makes an empty file, a folder or a blank Paint picture in the folder |
| Rename | Gives the file or folder a new name in the same place |
| Delete | Asks first, then removes the file or the empty folder |
| Copy | Copies the file with `filecopy`, which asks for the new path |

Names have at most 11 characters. Type them on the text screen and press
Enter, or Ctrl+D to stop. Then a window says `Done`, or `Failed` with
`Operation refused`, for example if the name exists. Deleted factory files
come back with `restore`. Changes reach the floppy at a clean shutdown or
reboot (section 8).

Paint opens `/home/paint.gfx`. When you come back, the bottom bar says
`Picture saved` if the picture changed, or `Picture not saved` if Paint could
not open the file. It says nothing if you quit or saved the same picture.

`paint` edits that picture from G-Shell too, and `paint /absolute/file`
another one. A picture has 16 × 16 points in four tones (68 bytes). Paint
uses the keys, not the mouse:

| Key | Action |
|---|---|
| Arrows | Move the cursor |
| Enter | Draw with the current ink |
| Esc or Backspace | Erase (background tone) |
| Alt alone | Next of the three inks; `>` marks it |
| Ctrl alone | Menu: then Enter saves and leaves, Esc leaves without saving, another button goes on drawing |

The small picture at the top right is the real size. If saving fails,
`Save failed!` appears and your drawing stays on the screen. A file that is
not a Paint picture is left as it is: Paint prints `Cannot open art` and ends
with status 2. `Picture saved` means saved in RAM; a clean shutdown or
reboot writes it to the floppy (section 8).

Notes opens `/home/notes.txt`; the first save creates it. When you come
back, the bottom bar says `Notes saved` if the file changed, or
`Notes not saved` if you discarded changes or Notes refused the file. It says
nothing if the file is the same as before.

`notes` edits that file from G-Shell too, and `notes FILE` another one: plain
text of at most 200 characters. Just type:

| Key | Action |
|---|---|
| Letters, digits, signs, Space | Go in before the cursor |
| Enter | New line |
| Backspace or Esc | Delete the character before the cursor |
| Arrows | Move the cursor |
| Ctrl alone | File menu |
| Ctrl+D | Close |

The title shows the file name, with `*` after it while there are unsaved
changes. In the **File menu**, click an item with the mouse, or move the
pointer with the arrows and press Enter. Esc closes the menu.

- **Save** writes the file and shows `Saved`, or `Not saved` if it could not.
- **Save as** asks for a new file on the text screen. Type a path of at most
  37 characters and press Enter, or Ctrl+D to stop. A name that exists is
  refused (`Not saved`). The new file is then the open one.
- **Revert** goes back to the text last opened or saved.
- **Close** leaves Notes.

Revert and Close ask `Discard changes?` first if there are unsaved changes.
Click **Discard** to go on; **Cancel** or Esc returns to the text. The `Close`
in the title bar works only while the menu is open, because Notes itself has
no pointer.

The letters at the bottom are the Game Boy's on-screen keyboard. You do not
need them, but they work: hold Alt and press Enter to go to them, choose a
letter with the arrows, and press Alt+Enter again to put it in the text. Alt
alone shows their other page. You can still type meanwhile. Esc goes back to
the text.

A folder, a device, a longer file or one that is not plain text is left as it
is: Notes prints `Cannot open text` and ends with status 2. `Notes saved`
means saved in RAM; a clean shutdown or reboot writes the file to the floppy
(section 8). `edit` is the text-screen editor for the same files.

`guidemo` is a small example of the standard window: an Edit menu that
asks for a name, an About dialog, a disabled Print item, and Close. Click
an item with the pointer. While a dialog is open, only its buttons work.
Enter clicks what the pointer is on; it does not choose OK by itself. Esc
cancels a dialog and closes the window. A name prompt uses the text
screen: type the name (at most 11 characters) and press Enter, or Ctrl+D
to keep the old one; Esc does nothing there. A longer name is ignored.
After a prompt the earlier text on the console is gone.

`mode=fast` or `mode=live` is kept as the floppy mode. A missing or
invalid `store.conf` uses `fast` and leaves a bad file as it is so you
can repair it. In `fast` mode a save is in RAM until a clean shutdown or
reboot writes it to the floppy. Live mode, which would write at once, is
not available yet: with `mode=live` TanuX works in fast mode, the start
says `store: live mode is not available yet; using fast`, and `store`
prints `mode live is not available yet`, then `mode fast`. There is no
`sync` command yet. A missing `/etc/init.conf` is normal; this image does
not read that file yet. Edits of `/etc` are saved like other files.
`/etc` stays, like `/home`.

The packed boot image is read-only. A writable RAM overlay sits on
top of it:

- `cat` of an untouched packed file reads the packed bytes
- a writable open copies those bytes into RAM
- `rm` of a packed file hides it until `restore`
- `restore PATH` removes that hide or the copied-up shadow
- `rename OLD NEW` stays in the same directory
- `mkdir` / `rmdir` create and remove empty directories
- `/`, `/home` and `/etc` stay
- nothing in `/boot` can be changed, added or removed
- all of these changes are saved at a clean shutdown or reboot

The overlay holds at most 128 entries and 1 MiB of file data, but only
485 KiB of it fits on the floppy (section 8). The
packed image holds at most 80 names and 320 KiB.

`ls /` prints only `home/`, `usr/`, `etc/`, `boot/`, the three factory text
files and any files you saved at `/`. Programs are listed only by
`ls /usr/bin`, as on the Game Boy. `ls /etc` prints `input.conf`, then
`screen.conf`, then `store.conf`.

`ls` prints names in columns, down and then across, with `/` after a
directory name and no sizes. `ls -l` prints one name per line, and so
does `ls` redirected to a file (`ls / > /home/list`). An empty
directory prints `(empty)`, and a bad path prints `ls failed`. `wc FILE`
shows a file's size in bytes.

Kernel-shell `ls` and `cat` stay a flat packed-file view. They do
not see overlay files.

A spawned child inherits its parent's current directory. A relative
name opens from the current directory, so from `/home` type
`cat /motd.txt`, not `cat motd.txt`. Program names are found through
PATH from any directory.

## 5. Editing, copying, scripts and the pager

`edit FILE` is the unchanged Game Boy editor. It holds at most 200
bytes of printable text. Type to insert text at the cursor. Enter
inserts a newline, and so does a lone Alt tap (Select). Backspace or
Esc deletes the character before the cursor. Left and Right move the
cursor. A lone Ctrl tap is Start and saves (`Saved.`). Ctrl+D is
B+Start, prints `Cancelled.` and exits 0. Up and Down change the Game
Boy `Insert:` character, and Alt+Enter inserts it; you do not need them
with a keyboard. Saves go to the RAM overlay.

`copy SRC DST` copies to a new destination and prints `Copied.` It
refuses an existing destination.

`filecopy /absolute/source` asks `Copy to: /path`. Type an absolute
destination and press Enter; Ctrl+D cancels. Then a window asks
`Create new file?`: click Copy or Cancel. Esc also cancels. When it says
`File copied`, click OK.

`sh FILE` runs a script, one command per line. Redirects `<`, `>`
and `>>` work, and so do pipes, both in a script and at the G-Shell
prompt: `A | B` gives the output of A to B as its input. A pipeline has
at most two commands. `<` belongs to the first and `>` to the last:

```
ls /usr/bin | pg
ls -l / | sort
cat /MANUAL.TXT | wc
ls /usr/bin | sort > /home/names
```

If A gets no file with `<`, its input is empty: `cat | wc` counts 0. When
B ends early, as in `cat /MANUAL.TXT | head -1`, A stops too. The
status is that of B, or that of A if only A failed. Error messages of A
go into the pipe with its output. A pipeline needs three free process
slots; without them it prints `sh: command failed`.

Example script:
Example: save these lines with `edit /home/go`, then `sh /home/go`:

```
echo alpha one > /home/t
echo beta two >> /home/t
grep alpha /home/t
head -1 /home/t
tail -1 /home/t
wc /home/t
```

`grep` prints matching lines. `head -1` prints the first line.
`tail -1` prints the last line. `wc` prints line, word and byte
counts. `uniq FILE` merges adjacent duplicate lines; `uniq -c FILE`
counts them, and a flag requires FILE. `cmp FILE FILE` prints
`Files are identical` or a difference line. `sum FILE` prints the
checksum and block count. `strings FILE` prints printable runs of
at least four characters. `basename` and `dirname` split a path.
`true` exits 0. `false` exits 1. `sdwc`, `sduniq` and `sdcmp` are
the same programs under the Game Boy SDCC names. `sdargs alpha beta`
prints `3`, then `/usr/bin/sdargs`, `alpha` and `beta`. `sdcp SRC DST`
copies to a new file and prints `Copied.`; an existing DST prints
`Destination exists`, and the same path prints `Same path`. `sddata`
prints `Z`. `sdfmt` prints the same line as `formattest`. `fmtdemo`
prints `Value:-3276`, then `65535 beef BEEF % !`. `sdstream` prints
`SDCC stream OK`. `streamdemo` prints `FILE I/O OK`. `readline` prints
`Enter text:`; type a line and it prints `You typed:` plus that line.
Ctrl+D at that prompt prints `EOF`.

`pg FILE...` pages one or more text files. `pg` with no arguments
reads stdin. `pg /MANUAL.TXT` opens the packed manual from any
directory. Each screen shows 24 rows, then
`-- More -- (NN%) Space page, Enter line, b back, q quit`.
`b` appears when the file is seekable. Long lines wrap at 80
columns. Space shows the next page, Enter advances one line, and
`b` restores the previous step. After the last screen of a file
that is not last, Space or Enter opens the next file. `q` or Ctrl+D
returns to G-Shell and skips later files. End of the last file, or
of stdin, also returns. A missing file prints `Unable to open` and
leaves status 2. Stdin is held up to 4096 bytes; longer input
prints `Out of memory`. `b` remembers 32 steps. Ctrl+C is ignored
while `pg` waits for a key. `pg` clears the VGA text screen,
including scrollback. `ls /usr/bin | pg` pages a listing. For a file over
4096 bytes use `pg FILE`, not `cat FILE | pg`.

The on-disk manual is 80-column plain text with no tables. The
pager's long-line wrap check uses a separate test-only file,
`/usr/bin/pgwrap.txt` (source `x86/tests/fixtures/pgwrap.txt`), so
the manual holds no test text. `pg /usr/bin/pgwrap.txt` shows one
line longer than 80 columns split across two rows.

## 6. Jobs and GBTop

```
chello &
jobs
gbtop
```

`COMMAND &` takes no arguments (`BG args unsupported`) and refuses
pipes and redirects (`Foreground only`). It prints `N started`.
The child can keep running while G-Shell waits for the next key.
`jobs` lists held children as `PID running`, `PID swapped`, or
`PID done STATUS`, with `pending` when a caught signal is waiting.
`wait PID` collects a child. `kill PID` ends a job at once
(SIGKILL, status 137). `kill -TERM PID` (143) and `kill -INT PID`
(130) ask it to stop. `kill -0 PID` only checks that the job exists
and may be signalled. A bad `kill` line prints `kill [-SIG] PID`.
Errors: `No such job`, `Not permitted`, `Already done`, `kill failed`.
This G-Shell has no `fg` or `bg` built-in. GBTop forced kill reports
143. If a running program faults, its children stop at once.

`gbtop` draws the 20×18 tile map. Esc or Backspace returns
(`Monitor closed.`). Suspend and SRAM backing are not available.
To see it list several running programs, start `topworker &` once or
twice first; end each with `kill PID`.

G-Shell occupies one of five held identities, including unreaped
children. When all five are used, starting a program prints
`Process table full`, status 2. Use `kill PID` or `wait PID` to free one.
Desk, Files, Notes and its File menu need the other four together. While a
background job runs, the File menu of Notes cannot open if you started Notes
from Files in Desk; end the job first. `A | B` needs three free slots, so
at most one background job can run beside it.

## 7. Kernel shell

`exit` or Ctrl+D at the G-Shell prompt prints `G-Shell closed.` and
falls back to the kernel shell. The kernel then prints
`Type gsh to return to G-Shell, or shutdown / reboot.`

Kernel-shell commands: `help`, `echo`, `clear`, `mem`, `uptime`,
`version`, `ls`, `cat`, `run`, `gsh`, `reboot`, `shutdown`.
`version` prints the release (`TanuX 0.7.4.2`) and the PC
milestone (`PC P4c2n experimental`), the same two lines as
`/boot/version`. `run NAME` loads a packed ramdisk
name. Kernel-shell `ls` lists packed names and sizes. The kernel
shell and its `run` programs start at `/` (G-Shell starts at
`/home`) and accept a line of at most 72 bytes.

## 8. Reboot and shutdown

`reboot` restarts the machine. `shutdown` powers off, or prints
`It's now safe to turn off your computer.` and halts if no
power-off method works. On a ThinkPad the expected path is APM,
then that message; that path is unvalidated on hardware. QEMU
test ports are not used on a normal boot. Both commands run as
programs in `/usr/bin`. The kernel shell also accepts `reboot`
and `shutdown`. Ctrl+Alt+Del reboots. None of these commands asks
for a Game Boy `yes` confirmation word.

### Saving your files

Your files are in RAM while TanuX runs. `shutdown`, `reboot` and
Ctrl+Alt+Del write them to the TanuX floppy, and the next start loads
them. That covers new and changed files, folders, removed factory files
and `/etc`.

- Leave the TanuX floppy in the drive, and not write-protected.
- Wait for `store: files saved` before you switch off.
- The first change after a start marks the floppy. That can take a second
  or two.
- The floppy holds 485 KiB of changed files.

If you switch off without a shutdown, the changes since the start are lost.
The next start loads the last saved files and prints
`store: TanuX was not shut down; unsaved changes are lost`.

If saving fails, TanuX does not stop. It prints `store: not saved: ` and the
reason, then `store: the last saved copy is kept`. Your files are still in
RAM. Put the cause right and type `shutdown` again:

| Reason | What to do |
|---|---|
| `the floppy is full; delete some files` | Delete files you do not need |
| `the floppy is write-protected` | Take the floppy out, close its tab, put it back |
| `there is no floppy in the drive` | Put the TanuX floppy back |
| `this is not the floppy TanuX started from` | Put the right one back. Other floppies are not written |
| `the floppy could not be read or written` | Try again. If it fails again, the floppy is bad |
| `the saved files could not be read at the start` | Nothing is saved in this session. You must switch off to start again; new changes are lost |

If the floppy cannot be marked at the first change, you see
`store: changes stay in RAM: ` and one of these reasons. You can go on
working and put it right before the shutdown.

The floppy keeps the last two saved copies. At the start you may also see:

| Message | Meaning |
|---|---|
| `store: saved files loaded` | All is well |
| `store: a saved copy is damaged; the other one was loaded` | Check your newest changes; they may be missing |
| `store: the saved files are damaged and were not loaded` | No good copy is left. TanuX starts with factory files, and can save again |
| `store: saved files not loaded: ` and a reason | The floppy could not be read. TanuX will not save in this session, to protect what is there. Restart to try again |

Saving has been tested in QEMU only, not on the ThinkPad.

## 9. Command reference

There are no man pages yet. This list is the command reference.

### G-Shell built-ins

Unchanged `c_sdk/sdcc/gsh.c` supports these names. PC status is
what this image actually does.

| Command | PC status |
|---|---|
| `help` | Works. Prints the Game Boy help text |
| `pwd` | Works. Prints the live directory; `/home` right after `G-Shell ready.` |
| `cd [PATH]` | Works. No PATH means `/home` |
| `ls [-l] [PATH]` | Runs `/usr/bin/ls`. Defaults to `.`. Names in columns; `-l` prints one per line |
| `mkdir PATH` | Works on the RAM overlay |
| `cat FILE` | Runs `/usr/bin/cat`. Prints the whole file, with `.` for unprintable bytes, then a newline. A missing file prints `open failed` (status 2) |
| `echo TEXT` | Works |
| `clear` | Works. Keeps history |
| `status` | Works |
| `jobs` | Works. Lists this shell's children as `running`, `swapped`, or `done STATUS`, with `pending` when a caught signal is waiting |
| `kill [-INT\|-TERM\|-KILL\|-0] PID` | Works. Plain `kill` is SIGKILL (137). `kill` of G-Shell itself prints `Not permitted`. `kill 1` prints `No such job` because PID 1 is the kernel session |
| `wait PID` | Works for this shell's children |
| `exit` | Works. Returns to the kernel shell |
| `rm PATH` | Works. Packed files hide until `restore` |
| `rmdir PATH` | Works for an empty directory |
| `rename PATH NAME` | Works in the same directory. There is no `mv` |
| `restore PATH` | Works for a hidden or copied-up packed path |
| `restart [PATH]` | Does not restart. Prints `Restart denied` |
| `swap [on\|off]` | Prints `Auto swap on` or `Auto swap off`. The kernel ignores the setting; there is no SRAM backing |
| `sh FILE` | Runs as a packed program, not a G-Shell built-in |
| `COMMAND &` | Starts the child and prints `N started`. The child can run while the prompt waits for a key |

### Programs in `/usr/bin`

One example each. Diagnostic names are marked.

| Name | Example | What happens |
|---|---|---|
| `gsh` | `gsh` from the kernel shell | Starts G-Shell |
| `pg` | `pg /MANUAL.TXT` | Pages the manual; `q` returns |
| `input` | `input` | Prints `set keyboard` and `map buttons` |
| `screen` | `screen` | Prints `text 80x25`, `canvas 160x144`, `cells 20x18`, and `scale` 2 or 3 |
| `store` | `store` | Prints `mode fast`; with `mode=live` in `/etc/store.conf` first `mode live is not available yet` |
| `hwtest` | `hwtest` | Tests this PC and writes `/home/hwtest.log`; see section 10 |
| `hwtest` | `hwtest canvas` | Tests only the graphics picture; press Enter if it is good, `n` if not |
| `hwtest` | `hwtest mouse` | Tests only the pointer, first with the arrow keys, then with the mouse |
| `hwtest` | `hwtest gbui` | Tests only the window, menu and dialog |
| `hwtest` | `hwtest desk` | Tests only Desk |
| `hwtest` | `hwtest paint` | Tests only Paint |
| `hwtest` | `hwtest notes` | Tests only Notes |
| `hwtest` | `hwtest files` | Tests only Files, its preview and Notes from it |
| `desk` | `desk` | The desktop; leave it with System, Exit to shell |
| `files` | `files [/FOLDER]` | File browser; default `/home`. Exit 0 after Cancel or Close, 2 if it could not start |
| `fileview` | started by `files` | Its preview; `fileview /FILE` works too. Exit 0 Back, 2 failed, 10 Edit, 13 Paint, 14 Notes |
| `fileops` | started by `files` | Its File tools; `fileops /PATH` works too. Exit 0 done or closed, 2 failed, 12 Copy |
| `paint` | `paint [/FILE]` | 16 × 16 picture editor; default `/home/paint.gfx`. Exit 0 after save or quit, 2 if it refused the file |
| `notes` | `notes [FILE]` | Graphical text editor, 200 characters; default `/home/notes.txt`. Exit 0 closed with nothing unsaved, 2 refused, 3 closed discarding changes |
| `notesmenu` | started by `notes` | Its File menu and `Discard changes?` dialog; not for direct use |
| `guidemo` | `guidemo` | Example of the standard GBUI window, menu, dialog and prompt; Close or Esc returns |
| `conprobe` | `conprobe` | Diagnostic. Prints `cols 80`, `rows 25`, `kept 400`, `bad 400` (an unknown size field), `text ....rrr..rr h\|xy` (a fixed text-entry check), then `keys`; then prints `key N` for each typed key (Enter is `key 13`, Backspace `key 8`) and returns after Enter |
| `reboot` | `reboot` | Saves changed files to the floppy and restarts. `Reboot denied` if saving fails |
| `shutdown` | `shutdown` | Saves changed files to the floppy, then powers off or shows the safe halt. `Shutdown denied` if saving fails |
| `chello` | `chello` | Prints `Hello from C!` |
| `echo` | `echo hello` | G-Shell `echo` is a built-in. `/usr/bin/echo hello` runs the packed program and prints `hello` |
| `cat` | `cat /motd.txt` | Prints the motd |
| `ls` | `ls /usr/bin` | Lists that directory in columns. `ls -l /usr/bin` prints one name per line |
| `pwd` | `pwd` | Prints the live directory |
| `sort` | `sort /motd.txt` | Prints the motd lines in order |
| `grep` | `grep TanuX /motd.txt` | Prints motd lines that contain `TanuX`. Exit 0 found, 1 none, 2 error |
| `head` | `head -1 /motd.txt` | Prints the first line of the motd |
| `tail` | `tail -1 /motd.txt` | Prints the last line. FILE is required |
| `wc` | `wc /motd.txt` | Prints lines, words and bytes |
| `uniq` | `uniq /home/u` | Merges adjacent duplicate lines. `uniq -c FILE` counts them. A flag requires FILE |
| `cmp` | `cmp /home/a /home/b` | Prints `Files are identical`, `Differ at byte N`, or `Different lengths` |
| `sum` | `sum /home/t` | Prints the rotating checksum and block count |
| `strings` | `strings /motd.txt` | Prints printable runs of at least four characters |
| `basename` | `basename /motd.txt` | Prints `motd.txt` |
| `dirname` | `dirname /home/t` | Prints `/home` |
| `true` | `true` | Exits 0 |
| `false` | `false` | Exits 1 |
| `sdwc` | `sdwc /motd.txt` | Same counts as `wc`. A wrong argument count still prints `wc FILE` |
| `sduniq` | `sduniq /home/u` | Same adjacent-line merge as `uniq`. `sduniq -c FILE` counts them. A flag requires FILE |
| `sdcmp` | `sdcmp /home/a /home/b` | Same compare as `cmp`. A wrong argument count still prints `cmp FILE FILE` |
| `sdargs` | `sdargs alpha beta` | Prints `3`, then `/usr/bin/sdargs`, `alpha` and `beta` |
| `sdcp` | `sdcp /motd.txt /home/cp` | Prints `Copied.`; an existing DST prints `Destination exists`; the same path prints `Same path` |
| `args` | `args one two` | Prints argc, then argv |
| `sdhello` | `sdhello` | Prints `Hello from SDCC!` |
| `sddata` | `sddata` | Prints `Z` |
| `sdfmt` | `sdfmt` | Prints `C -32768 65535 BEEF % !` |
| `fmtdemo` | `fmtdemo` | Prints `Value:-3276`, then `65535 beef BEEF % !` |
| `sdstream` | `sdstream` | Prints `SDCC stream OK` |
| `streamdemo` | `streamdemo` | Prints `FILE I/O OK` |
| `readline` | `readline` | Prints `Enter text:`; a typed line prints `You typed:` plus that line; Ctrl+D prints `EOF` |
| `formattest` | `formattest` | Prints `C -32768 65535 BEEF % !` |
| `termdemo` | `termdemo` | Tile menu. Enter chooses; Esc prints `Menu closed.` |
| `gbtop` | `gbtop` | Task list. Esc prints `Monitor closed.` |
| `edit` | `edit /home/note.txt` | Opens the editor. Type text; a lone Ctrl tap saves, Ctrl+D cancels |
| `copy` | `copy /motd.txt /home/a` | Prints `Copied.` |
| `filecopy` | `filecopy /motd.txt` | Asks for a destination path, then to confirm in a window |
| `sh` | `sh /home/s` | Runs a script you saved |
| `hello` | `hello` | PC loader example. Prints argc and argv |
| `fault` | `fault` | Diagnostic. Recovers with status 255 |
| `spawn` | `spawn` | Diagnostic spawn/wait probe |
| `sched` | `sched` | Diagnostic scheduler probe |
| `jobloop` | `jobloop &` | Diagnostic looping job. Prints `jobloop: live`, then `jobloop: tick` while it runs |
| `jobloop` | `jobloop PID` | Diagnostic SIGKILL helper. Prints `jobloop: killed` |
| `procdemo` | `procdemo` | Relocatable IPC demo. Mailbox send/recv is not built on this image yet |
| `proc_root` | `proc_root` | Prelinked IPC root. This image's PID 1 is the kernel session, so the Game Boy start check fails |
| `proc_peer` | `proc_peer` | Prelinked IPC peer. Same PID 1/2 assumption as `proc_root` |
| `nest` | `nest` | Diagnostic nested-spawn probe |
| `orphan` | `orphan` | Diagnostic unreaped-child probe |
| `ovfill` | `ovfill` | Diagnostic overlay-bound helper. Fills RAM files. `ovfill disk` leaves a 512 KiB `/home/big`, too big for the floppy; remove it with `rm` |
| `badhdr` | `badhdr` | Reject fixture; `Cannot launch` |
| `sm83gbx` | `sm83gbx` | SM83 image. Loader prints `loader: SM83 GBX rejected` |
| `badarch` | `badarch` | Reject fixture |
| `toobig` | `toobig` | Reject fixture |
| `pgwrap.txt` | `pg /usr/bin/pgwrap.txt` | Pager test text, not a program. Shows one line longer than 80 columns wrapped onto two rows |
| `topworker` | `topworker &` | Endless job for `jobs` and `gbtop`. End it with `kill PID` |

## 10. Self-test: `hwtest`

`hwtest` checks what this build supports on the machine in front of
you. Each check prints `PASS`, `FAIL` or `SKIP`. End background jobs
first (`jobs`, then `kill PID`); otherwise it prints
`Stop other jobs first` and exits 1.

It clears the screen, then runs these checks by itself: `Pager pg`,
`Console size`, `Memory` (including `malloc`, the memory call for
programs), `Ramdisk` (reads every packed program twice), `Files`,
`Restore`, `Directories`, `Child CWD`, `Spawn and wait`,
`Process table`, `Timer sleep`, `Background job`, `Signals`,
`Pipes`, `FD limits`, `Text utilities`, `Config files`, `Boot version`,
`Graphics calls` and `GBUI calls` (window functions). `Graphics calls`
shows an empty graphics screen for a moment. `Config files` only reads your
`/etc` files. `Restore` changes and restores `/usr/bin/pgwrap.txt`, so
your own edit of that file is lost.

Then it asks for keys: Enter, Esc, Backspace, Space, a lone Ctrl tap, a
lone Alt tap, the four arrows, Ctrl+D, Alt+Enter, Ctrl+C, `Key chords`,
`Command line` and Shift+PageUp. Do what
each line asks. After three wrong keys the check fails. Type `s` to
skip a check or `n` to mark it failed. For Shift+PageUp, press Enter if
`SCROLL` and earlier lines appeared, or `n` if not. Ctrl+C shows `SKIP`
on this build, because the signal is not delivered to programs yet; it
fails if Ctrl+C types something or acts as a button. For `Key chords`,
press Ctrl+K, Alt+K and then Enter: the two chords must type nothing.
For `Command line`, type `hello` and press Enter. Then press Enter if
`/test> hello` shows once, or `n` if `hello` shows again below it.

The next check, `Canvas`, shows a picture: a title, five rows of four
colour blocks, a small pattern, and a frame corner in each corner. Press
Enter if the edges and colours are clean, `n` if not, or `s` to skip. The
text screen must then return. `hwtest canvas` runs only this check and
writes no report.

Then come `Arrow pointer` and `Mouse`. Move the pointer into
the dark box at the left. The first time use the arrow keys and press
Enter; the second time use the mouse and click its left button. Type `s`
if there is no mouse, or `n` if the pointer does not follow. A click
anywhere else is listed on the text screen with its place, buttons and
source (1 keys, 3 mouse). `hwtest mouse` runs only these two checks and
writes no report.

`GBUI window` shows a window with three buttons. Click
`Off`: nothing may happen. Click `Good` if the window looks right, then
`Yes` in the dialog that opens. `Bad`, `Close` and `No` mark the check
failed. In the window you can also type `s` or `n`. `hwtest gbui` runs only
this check and writes no report.

The next check, `Desk`, starts Desk when you press Enter. Open each menu,
then leave with System, Exit to shell. Back on the text screen, press Enter
if Desk looked right or `n` if not. `s` or `n` instead of the first Enter
skips or fails the check. `hwtest desk` runs only this check and writes no
report.

The next check, `Paint`, starts Paint when you press Enter (`s` skips, `n`
fails). Press Enter to draw a dot, tap Ctrl, then press Enter to save. It
passes when Paint saved a picture. It uses its own file and removes it, so
your `/home/paint.gfx` is safe. `hwtest paint` runs only this check.

The next check, `Notes`, starts Notes when you press Enter (`s` skips, `n`
fails). Type a word, tap Ctrl, click Save, then press Ctrl+D. It passes when
Notes saved some text. It uses its own file and removes it, so your
`/home/notes.txt` is safe. `hwtest notes` runs only this check.

The last check, `File browser`, starts Files when you press Enter (`s` skips,
`n` fails). Click `hwfiles.txt`, Open, then Notes. Type a word, tap Ctrl, click
Save and press Ctrl+D; then click Close in Files. It passes when the file
changed, and removes the file. `hwtest files` runs only this check.

The summary fits one screen and ends with `ALL TESTS PASSED`,
`DONE; SOME SKIPPED` or `TESTS FAILED`. A failed automatic check names
the step that failed; include that number when you report it. Read the
full report with `pg /home/hwtest.log`.

Last, `r` reboots, `o` powers off and Enter returns to the shell.
Reboot and power off are not counted as checks: watch what the machine
does. Both save the report to the floppy: `/home/hwtest.log` must be there
at the next start.
`status` then prints `0`, or `1` if a check failed. `hwtest` works in
`/home/hwt.d` and removes that directory.

## 11. Limits

- Pre-1.0 experimental PC image
- QEMU is not ThinkPad validation; 32 MiB QEMU RAM is the current goal
- Files are saved only at a clean shutdown or reboot, at most 485 KiB; a power cut loses newer changes
- A pipeline has at most two commands
- One mapped user program at a time; five held identities; the PIT
  switches among runnable programs
- Floating-point state is not saved when the PIT switches programs
- Ctrl+C does not yet deliver SIGINT
- `pg` ignores Ctrl+C while it waits for a key
- Files cannot start PC programs, and there is no `/proc` for Places, Processes
- Only `desk`, `files`, the menu of `notes`, `guidemo`, `filecopy` and `hwtest` use the mouse
- The graphics picture and the mouse have been tested in QEMU only, not on the ThinkPad
- `/etc/input.conf` is read; `input` shows the keyboard set. Keys still map onto Game Boy buttons
- `/etc/screen.conf` is read; `screen` shows the applied scale. Scale changes graphics only, not text
- `/etc/store.conf` is read; `store` shows the applied mode. Live mode and `sync` are not available yet
- SM83 Game Boy programs do not run
- The console and full-screen text programs (`gbtop`, `edit`) use VGA text 80×25, not graphics
- G-Shell command lines are 37 characters; kernel-shell lines are 72 bytes
