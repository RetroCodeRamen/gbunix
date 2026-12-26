# TanuX User Manual

**Edition 2 · Game Boy Color · development build after Alpha v0.7.4**

TanuX is an original native, Unix-inspired operating system for the Game Boy Color. It is not Linux and not a desktop simulator. Until 0.7.3 it was called GB/UNIX. This manual describes what works in the current development build. The latest published download is 0.7.4.3. TanuX is alpha software, not stable: keep backups.

**Names on screen.** The ROM prompt banner, `ver` and `/boot/version` read `TanuX` and the release number. `/boot/version` has a second line, `Game Boy Color alpha`, and the About Desk card reads `TanuX`. The welcome line at the ROM prompt is `TanuX ready.` and the editor title is `TanuX EDIT`; up to 0.7.4.2 both read `GB/UNIX`. The titles of `hwtest`, `storcheck` and `termdemo` still read `GB/UNIX`, which is this same system. Release asset names keep the `gbunix-` prefix.

## Contents

1. [Getting started](#1-getting-started)
2. [The screen and buttons](#2-the-screen-and-buttons)
3. [First session](#3-first-session)
4. [Files and directories](#4-files-and-directories)
5. [Desk, Files, Paint and the editor](#5-desk-files-paint-and-the-editor)
6. [Text utilities, scripts and pipes](#6-text-utilities-scripts-and-pipes)
7. [Jobs, signals and GBTop](#7-jobs-signals-and-gbtop)
8. [Installing and updating programs](#8-installing-and-updating-programs)
9. [Recovery and configuration](#9-recovery-and-configuration)
10. [Storage and hardware diagnostics](#10-storage-and-hardware-diagnostics)
11. [Command reference](#11-command-reference)
12. [Troubleshooting](#12-troubleshooting)
13. [Limits and further reading](#13-limits-and-further-reading)

## 1. Getting started

Download the 0.7.4 release from the [release page](https://github.com/RetroCodeRamen/gbunix/releases/tag/v0.7.4). Choose the standard `.gbc` file for a normal 128 KiB save header, or `-32k.gbc` for flashcarts that need a 32 KiB save header. Both contain the same system and the same 64 factory programs. The 256 KiB ROM needs CGB mode and MBC5 ROM and battery-save mapping.

**Emulator:** choose Game Boy Color mode and load the ROM with a fresh battery save. The optional demo and full saves are 128 KiB raw battery images, not emulator save states; use them only with full geometry. Close the emulator before replacing a save, and match its battery filename (often the ROM name plus `.sav`; some emulators use `.ram`). Never reuse emulator snapshots with a different ROM.

**Physical GBC:** back up the original cartridge files. Copy the ROM using your flashcart's documented procedure. Start with disposable storage and test persistence. See [SRAM geometry](SRAM-GEOMETRY.md). A header cannot create physical RAM. Do not flash unknown firmware. Full physical validation of this build is pending.

**Start screen.** After power-on and the kernel's start-up checks, the cream TanuX screen shows the copper leaf in a navy ring, the navy TanuX wordmark and PRESS A TO START. It waits with no timeout. Press and release A to continue. If A was already held at power-on, release it and press it again. The A press never types into the shell. Holding B (one-boot recovery) or Start + Select (factory recovery) at power-on skips the start screen, and so does an automatic safe recovery. Use the normal cartridge power-off procedure; interrupted startup may select recovery on the next boot.

A normal boot then starts G-Shell in `/home`. If you see recovery instead, see section 9.

## 2. The screen and buttons

The 160 × 144 LCD shows 20 columns × 18 text rows. G-Shell shows a title bar with the current directory (`G-Shell  /home`; it follows `cd`), output, the input line and an on-screen keyboard with three pages: lowercase, uppercase, and symbols with digits. An input line holds at most 37 characters, including spaces. At 37 characters a further character key is ignored: it is not inserted and not shown.

| Buttons | G-Shell line editor | ROM monitor |
|---|---|---|
| D-pad | Move on the keyboard | Move on the keyboard |
| A / B | Type the key / delete the last character | Type / delete |
| Start | Submit the line | Execute |
| Select | Next keyboard page | Next keyboard page |
| B + Up / Down | Scroll output | Scroll output |
| Select + Up / Down | Older / newer command from history | No history |
| B + Select | Does not clear the line | Clear the line |
| B + Start | Cancel / end of input; at the prompt this exits G-Shell | Not end of input |
| Start + Select | Interrupt the foreground job (SIGINT, section 7) | — |
| A + B + Select + Start, held about 1 s | Emergency break to the ROM monitor (section 7) | — |

**Keyboard first.** TanuX is designed for a keyboard. On the Game Boy the buttons stand in for one: the on-screen keyboards and pickers emulate typing. A keyboard dock for the Game Boy is planned but does not exist yet, so on the Game Boy everything works with the buttons exactly as described in this manual. Programs that take text (Notes, the editor) read typed characters first, when a keyboard is present, and fall back to the buttons. Text prompts (the G-Shell line, the Desk and Files name and path prompts, the `gbtop` launch prompt) take their keys from the console line editor, which works the same way: typed characters first, the on-screen keyboard otherwise. On the PC edition the keys map to the buttons like this:

| PC key | Acts as |
|---|---|
| Enter | A (select, confirm); in Notes and the editor it starts a new line |
| Esc | B (cancel, back) |
| Backspace | Deletes the character before the cursor when typing text; otherwise B |
| Ctrl, pressed and released on its own | Start (menu) |
| Alt, pressed and released on its own | Select |
| Arrow keys | D-pad; Up / Down recall history at the G-Shell prompt |
| Ctrl+C | Interrupt the foreground job (SIGINT) |
| Ctrl+D | B + Start: cancel, end of input |
| Ctrl+Alt+Del | Restart the PC |
| Shift+PageUp / PageDown | Scroll output |
| Space, Tab, letters, digits | Ordinary keys; Space types a space |

The PC edition does not have this mapping yet; it still uses an older one (Enter = Start, Space = A, Tab = Select) until it is updated. Programmers: see [input](INPUT.md) for the `gb_key_char` call.

Release buttons between actions. For a chord, press the buttons together. History keeps 32 submitted lines; moving past the newest restores your unfinished line. Editing works at the end of the line only. The output buffer keeps the last 32 rows. History and output are lost at reboot. A child program's input is not added to history. `clear` clears the output and keeps history. See [console session](CONSOLE-SESSION.md).

## 3. First session

Enter each line and press Start after it:

```text
help
pwd
ls /
ls /usr/bin
echo Hello Game Boy
sdhello
sdargs alpha beta
status
```

`help` prints the built-in list. `pwd` prints `/home`. `sdargs alpha beta` prints `3` (the argument count, including the program itself), then the program's own name, `alpha` and `beta`. `status` prints the previous command's result: 0 for success.

G-Shell runs built-in commands itself (section 11.1). Any other word is a program name: G-Shell looks in `/usr/local/bin` first, then `/usr/bin`. A name with a `/` is used as a path. Arguments are split on spaces. There are no wildcards, quotes or variables. `COMMAND &` starts a background job; it takes no arguments. A line with `|`, `<` or `>` is handed to the `sh` runner (section 6). Messages you may see:

| Message | Meaning | `status` |
|---|---|---|
| `Command not found` | No such program on the search path | 2 |
| `Out of memory` / `Memory fragmented` | No free executable memory for the program | 2 |
| `Process table full` | All process descriptors are in use | 2 |
| `Cannot launch` | Any other launch failure | 2 |
| `cd failed`, `rm failed`, … | A built-in failed; nothing changed | 2 |

Otherwise `status` is the program's own exit status.

## 4. Files and directories

The filesystem, GBUFS, combines the read-only factory files in ROM with writable battery SRAM. Names are case-sensitive, 1–11 printable ASCII characters per component, with no spaces or slashes. `/` is the root, `.` the current directory and `..` its parent. File types are recognised by content (GBX header, GBP1 picture, text), not by extension.

| Path | Purpose |
|---|---|
| /home | Your files; the starting directory |
| /etc | Configuration, such as `init.conf` |
| /usr/bin | Factory programs (a writable copy here shadows the factory one) |
| /usr/local/bin | Your installed programs; searched first (create it when needed) |
| /bin | ROM recovery commands |
| /boot, /lib | Kernel information and resources, such as `/boot/version` |
| /proc | Generated system information |
| /dev/null, /dev/zero | Virtual devices |
| /rom | Read-only view of the original factory files |

Try in G-Shell:

```text
mkdir work
cd work
pwd
edit note.txt
ls
cat note.txt
rename note.txt new.txt
rm new.txt
cd ..
rmdir work
```

G-Shell `cat FILE` shows the whole file, however long, and replaces non-printable bytes (except line feeds) with dots. It runs `/usr/bin/cat -v FILE`. Long output scrolls past; the console keeps the last 32 rows, so use B+Up to scroll back, or `head`/`tail` for one part of a bigger file. Plain `cat` (no FILE) shows typed lines until B+Start. For exact bytes, use `/usr/bin/cat FILE` or `cat` inside a pipe or redirect. If `/usr/bin/cat` has been removed, G-Shell falls back to a small built-in that shows only as much as the console keeps (20 × 32 = 640 bytes) and then prints `Output limit`; `restore /usr/bin/cat` brings back the full program. `rename` renames within the same directory.

**Reading a long file.** `pg FILE` (the pager) shows a text file one screen at a time, so nothing scrolls away. It uses the whole screen: 17 lines of text and a status line at the bottom that reads `--More--` while there is more to read and `(END)` on the last page. Long lines wrap at the screen width, a tab shows as one space, and other non-printable bytes show as dots, as in `cat`. Keys:

| Button | Keyboard (PC, Game Boy keyboard dock) | Action |
|---|---|---|
| A or Right | Space | Next page (at `(END)`: next file, or quit) |
| Down | Down, Enter | Next line (Enter at `(END)`: next file, or quit) |
| Up | Up | Previous line |
| Left | `b` | Previous page |
| B | Esc, `q`, Backspace | Quit |

`pg ONE TWO` shows several files in turn. The last page of a file that is not the last reads `(END) more files`: A opens the next file, and B quits without opening it. `pg` returns to G-Shell with `status` 0. A file that cannot be opened prints `Unable to open`; the other files are still shown, and `status` is 2.

`pg` also reads a pipe or a redirect: `ls -l /usr/bin | pg`, `sort names | pg`, `pg < names`. `pg` alone takes lines you type: end them with B+Start (Ctrl+D on a PC keyboard), and `pg` shows them. Input from a pipe, redirect or typing is held in memory, at most 2,048 bytes; more prints `Out of memory` (`status` 1). A named FILE has no size limit, so use `pg FILE` for long files.

The PC image still has an earlier `pg` of its own until it is rebuilt from this one. That version shows `-- More -- (NN%)` and a key list, and returns by itself at the end of the last file.

**Listing in columns.** `ls` lists names in columns across the screen, like `ls` on a Linux terminal. Names run down each column, then on to the next one. Each column is as wide as its longest name plus two spaces. `ls` uses as many columns as fit, and every line stays shorter than the screen (under 20 characters on the Game Boy, under 80 on the PC), because a line that filled all 20 cells would wrap and leave a blank row. Folders end in `/`. Names appear in directory order; they are not sorted. An empty folder shows `(empty)`. A path that is missing or is not a folder shows `ls failed` (`status` 2). For example, a folder holding `apple`, `b/`, `cherry` and `d` lists as:

```text
apple  cherry
b/     d
```

`ls -l [PATH]` prints one name per line, as `ls` did before. It prints nothing else: no `(empty)` and no error text. `ls` also prints one name per line when its output goes to a file (`ls > names`). A pipe looks the same to `ls` as the screen, so `ls | sort` gets columns; use `ls -l | sort` in pipes and scripts that read names. `ls -l` shows names only, no sizes. `ls` is the program `/usr/bin/ls`, not a G-Shell built-in. If it has been removed, `ls` prints `Command not found`; `restore /usr/bin/ls` brings it back, and the Files app and the ROM monitor's `ls` still list folders.

**Where you are.** The G-Shell title bar always shows the current directory, so after `cd /etc` it reads `G-Shell  /etc`. The title has 20 cells, leaving 11 for the directory. A longer directory is trimmed from the left: `...` followed by its last 8 characters, so `/home/abcdefgh` shows as `G-Shell  ...abcdefgh`. `pwd` always prints the whole path. On the PC the prompt shows the same directory, as `/etc> `.

**Factory view.** Unchanged files are read straight from ROM and use no SRAM. `ls /rom` or `cd /rom/usr/bin` shows the original factory files; `cat /rom/boot/version` always shows the ROM build's version. `/rom` is read-only and has no live `/proc` or device contents. Every ordinary file elsewhere is editable whether its bytes come from ROM or SRAM: for example `edit /boot/version` or `echo updated > /boot/version`. `rm PATH` deletes a file, including hiding a factory file. `restore PATH` brings back the original factory file at that path. `restore` does not reset children of a directory. A renamed factory file is copied to its new name; restoring the original does not delete the copy. Renaming a directory keeps its children. `/home` and the live virtual nodes cannot be removed. Stop background jobs before such namespace changes. Ordinary byte writes and appends are not yet guaranteed atomic across power loss; the editor, Paint and File tools save atomically (section 5).

Commands that write text directly (`write`, `append`, `touch`) and the storage reports `df` and `stat` are not G-Shell commands. `write`, `append`, `touch` and `df` are in both native recovery and the ROM monitor; `stat` is only in the ROM monitor (sections 9 and 11.6).

## 5. Desk, Files, Paint and the editor

### Desk

Enter `desk`. A blank save is enough. The arrow is a pointer: tap the D-pad to move one step, hold it to speed up, and click with A on the arrow's tip. B closes an open menu; on the bare desktop B does nothing. Start opens the Apps menu.

| Control | What it does |
|---|---|
| Desktop icons, or **Apps** | Paint, Notes and Tasks |
| **Places** | Files in Home (`/home`), Programs (`/usr/bin`) or Processes (`/proc`) |
| **System** | Task Manager (GBTop), About Desk, Exit to shell |
| **Tasks** on the lower panel | GBTop, which lists the running processes |

The `1/1` at the right end of the lower panel is the page counter: page 1 of 1. Desk has one page, so it always reads `1/1`, also beside a notice such as `Notes saved`. Up to 0.7.4.2 a single digit there counted live processes; use Tasks, or `ps` in G-Shell, for that.

- **Notes** opens the graphical text editor [Notes](#notes) on `/home/notes.txt` (created on the first save). When you return, the Desk status bar says `Notes saved` if the file changed, or `Notes not saved` if you closed Notes with changes it had not saved (a failed save, or **Discard**). Closing with nothing changed, or after saving unchanged text, shows nothing.
- **Paint** opens `/home/paint.gfx` the same way. After Start then A, Desk says `Picture saved` if the picture changed, or `Picture not saved` if Paint could not open the file (for example a damaged one). Start then B (quit), a save with no change, or a failed save that you then quit show nothing.
- For every other action, Desk shows `Launch failed` if the program could not start **or** ended with a nonzero status (for example a killed GBTop).
- **About Desk** shows a small card; click its X or B Back, or press B.
- To leave Desk, click **System**, release A, then click **Exit to shell**. This is the only way out of Desk.

A writable copy of an older Desk can shadow the factory one; use matching Desk and kernel versions. See [Desk](DESK.md).

The colours on these screens are the [TanuX GUI guide](contract/GUI-GUIDE.md)'s palette tokens in their Game Boy Color rendering. Cream is used for window bodies and menus. Navy marks the focused item and the Desk button. The mountain navy is used for the wallpaper, icon labels and header strips. Each app icon has its own accent (amber Paint, navy Notes, red Tasks), and a red-brown copper tone marks failures such as `Launch failed` or `Save failed!`. Since 2026-12-23, Desk, Paint and the Files windows pick colours by token. They look exactly as before (C-043).

![Desk](screenshots/0.7.4/desk.png) ![Files](screenshots/0.7.4/files.png) ![Paint](screenshots/0.7.4/paint.png)

### Files

Enter `files` (starts in `/home`) or `files /absolute/folder`, or use Desk **Places**. The window shows the folder path and up to 9 names per page; folders end in `/`.

| Control | Action |
|---|---|
| Click a name | Select it; its name appears below the list |
| **Open** | Open the selected folder, or preview the selected file |
| **Up** or B | Parent folder |
| **Home** / **Root** | Jump to `/home` / `/` |
| **< Prev** / **Next >** / **Refresh** | Previous page / next page / back to the first page |
| **Tools** (bottom left) | File tools for the selected item, or for the shown folder if nothing is selected |
| **Cancel** or **Close** | Leave Files (back to Desk or G-Shell) |

An empty folder shows `(empty)`; one that cannot be read shows `Unavailable`. `Entry changed` means the item vanished or changed type since the listing; `Path too long` means the full path would exceed 37 characters.

**Preview.** Opening a file shows its first 160 bytes (non-text bytes as dots) and offers an action button: **Run** for a GBX program, **Paint** for a 68-byte GBP1 picture in a writable place, or, for writable text, two buttons: **Notes** (the graphical editor, above) and **Edit** (the text editor). The action button is disabled otherwise. **Back**, Close or B returns to the list.

- After a successful **Notes**, **Edit** or **Paint** save that changed the file, Files returns to the same folder with `Saved` on its status line until the next redraw. Cancelling or saving unchanged content shows nothing.
- If the editor could not save, or you closed Notes discarding changes, Files shows a `Not saved` notice. If an editor or Paint refused the file, or a program started with **Run** ended with a nonzero status, Files shows `Unable to open`.

**File tools** (Tools button):

| Tool | Available when | Effect |
|---|---|---|
| New file | The target is a writable folder: the selected folder, or the shown folder when no row is selected | Prompts for a name (11 max) and creates an empty file in it |
| New folder | Same | Creates a folder |
| New picture | Same | Creates a blank 16 × 16 GBP1 picture (68 bytes) that opens in Paint. Needs one free data block |
| Rename | A writable file or folder (not `/`) | New name in the same folder |
| Delete | Same | Asks first; removes a file or an empty folder |
| Copy | A file is selected | Asks for an absolute destination path, asks `Create new file?`, then copies |

Type names on the keyboard; Start accepts and B+Start cancels. A tool ends with a `Done` dialog or `Failed` / `Operation refused`. Creating fails if the name exists. Copy never overwrites: it refuses an existing destination (`Invalid or exists`), writes a temporary `.gbcopy` file in the destination folder and renames it when complete (`File copied`, or `Copy refused`). Cancelling the destination prompt or the question copies nothing. `/dev/null` and `/dev/zero` cannot be copied (`Unable to open`). Nothing in `/rom` or the virtual devices can be changed. See [GBUI and file tools](GBUI.md).

**guidemo** is a small example of the standard window: an Edit menu that asks for a name, an About dialog, a disabled Print item, and Close or B to quit.

### Paint

Enter `paint` (edits `/home/paint.gfx`) or `paint /absolute/file`. It edits one 16 × 16 four-tone picture (GBP1 format, 68 bytes).

| Button | Action |
|---|---|
| D-pad | Move the cursor |
| A | Draw with the current ink |
| B | Erase (background tone) |
| Select | Next of the three ink tones |
| Start | Menu: then A saves and exits, B quits without saving, any other button resumes drawing |

The small picture at the top right shows the real-size icon. If saving fails, `Save failed!` appears and your drawing stays on screen. A file that is not a valid GBP1 picture is left untouched: Paint prints `Cannot open art` and exits with status 2. A new file is created on the first save. Keep a copy before replacing a picture you want to keep.

### The editor

`edit FILE` edits up to 200 bytes of printable ASCII and line feeds, and creates a missing file on save. Line feeds show as `|`.

| Button | Action |
|---|---|
| Left / Right | Move the cursor |
| Up / Down | Choose the character to insert (shown after `Insert:`) |
| A | Insert that character |
| B | Delete the character before the cursor |
| Select | Insert a line feed |
| Start | Save and exit |
| B + Start | Cancel without saving (`Cancelled.`) |

With a keyboard (not on the Game Boy yet, section 2), a typed character is inserted at the cursor, Enter inserts a line feed and Backspace deletes like B; the buttons keep working.

| Message | Exit status |
|---|---|
| `Saved.` or `Cancelled.` | 0 |
| `Not writable text`, `File too large`, `Text only`, `Read failed`, `Input failed`, `edit FILE` | 2: refused, or input failed |
| `No free blocks`, `File changed`, `Save failed` | 3: nothing was saved |

The editor refuses directories, `/rom` files and virtual devices. Saving goes through the [replacement journal](DURABILITY.md), so a save is all or nothing; after an interruption, boot the same build again to finish recovery. A new file needs a free record, and a file over 47 bytes may need a free data block; an existing block is reused even on a full volume. If another program changed the file while you were editing, the editor says `File changed`, keeps the other version and exits; your edits are lost. The check compares the bytes, so an identical replacement counts as unchanged. Callers such as Desk and Files tell "saved" from "cancelled" by checking whether the file's bytes changed.

### Notes

`notes [FILE]` is the graphical text editor (default `/home/notes.txt`; Desk **Apps > Notes**, or **Notes** in a Files preview). It edits the same files as `edit`, with the same limits: up to 200 bytes of printable ASCII and line feeds, refusing folders, `/rom` files, devices and non-text files (`Cannot open text`, status 2). `edit` stays the text editor for G-Shell.

The window title shows the file name, with `*` after it while there are unsaved changes. Rows 1–13 are the text, which wraps after 20 characters and scrolls to keep the cursor (reverse video) in view; a line feed ends a line. Row 14 is the hint or the last save result. Rows 15–17 are the character picker: letters, space, common punctuation and Enter on the first page; digits and every other symbol on the second.

| Button | In the text | In the picker |
|---|---|---|
| D-pad | Move the cursor (Up/Down one screen line) | Choose a key |
| A | Go to the picker | Type the chosen key at the cursor |
| B | Delete the character before the cursor | Back to the text |
| Select | Switch picker page | Switch picker page |
| Start | File menu | File menu |
| B + Start | Close | Close |

With a keyboard (not on the Game Boy yet, section 2), typing goes straight into the text at the cursor, whether or not the picker is selected: Enter starts a new line and Backspace deletes the character before the cursor. The picker and buttons still work.

**File menu** (click with the pointer; B or Start dismisses it): **Save** writes the file (`Saved`, or `Not saved` if the save failed, for example on a full volume or when another program changed the file meanwhile); **Save as** asks for a name on the keyboard (Start accepts, B+Start cancels) and saves to a *new* file, which then becomes the open file; an existing name is refused (`Not saved`). **Revert** goes back to the last loaded or saved text. **Close** leaves Notes. Revert and Close ask `Discard changes?` first if there are unsaved changes: **Discard** goes ahead, **Cancel** or B returns to the text. Saving is all or nothing, as with `edit`.

| Result | Exit status |
|---|---|
| Closed with nothing unsaved (saved, or never changed) | 0 |
| Refused the file, or input failed | 2 |
| Closed discarding unsaved changes | 3 |

## 6. Text utilities, scripts and pipes

With the optional demo save, try:

```text
wc sample.txt
head -2 sample.txt
grep alpha sample.txt
uniq -c repeat.txt
sort repeat.txt
sdcp sample.txt copy.txt
cmp sample.txt same.txt
strings words.bin
```

The utilities are small bounded subsets of Unix commands; section 11.3 lists each one's limits. `capture FILE` writes the lines you type to FILE (replacing it) until B+Start.

**Pipes and redirection.** Try `echo hello | wc` and expect `1 1 6`. A line may join two programs with `|`, read a file with `<`, and write a file with `>` (create or replace) or `>>` (append):

    sort repeat.txt | uniq > unique.txt
    wc < unique.txt
    echo done >> log.txt

Each stage is a program found on the search path, so `cat`, `echo` and `pwd` here are the factory programs, not the G-Shell built-ins (`ls` is always the program). `ls` writes columns into a pipe; use `ls -l` there to get one name per line (section 4). Redirection writes can leave a partial file. A pipe runs the `sh` runner and both programs at once, so it needs three free process descriptors; finish background jobs first if a pipe will not start. `&` cannot be combined with pipes (`Foreground only`). A failed pipe prints `sh: command failed`. See [language and limits](STREAMS.md).

**Scripts.** Save one command per line with the editor, then run `sh FILE`. Lines starting with `#` are comments. Lines are at most 37 bytes. In scripts `cd` and `mkdir` work as commands; every other word is a program. `exit` ends the script. The script stops at the first command that fails and returns its status; check it with `status`. On the demo save, `sh demo.sh` filters `sample.txt` and counts the original file.

## 7. Jobs, signals and GBTop

**Processes.** Every program runs as a process with a PID; PID 1 is the session's shell. This build has 9 process descriptors (GBTop shows live/capacity as `Proc`). Each running program uses one descriptor and one 4 KiB executable area; workspace leases also use memory. A finished job keeps its descriptor until it is collected. Programs in the same session share the CPU by timer preemption at safe points, so a background job keeps running while you type.

```text
topworker &
jobs
gbtop
```

`topworker &` prints `N started` and returns to the prompt. The job may already be running by then, but its own output never lands inside that line. `jobs` lists this shell's background jobs as `PID running`, `PID swapped`, `PID done STATUS`, with `pending` when a caught signal is waiting. `wait PID` collects a job's status and returns it. Before each new launch, G-Shell reports and collects finished jobs (`PID exit STATUS`). Exiting G-Shell ends its jobs.

**Interrupt the foreground job.** Press Start+Select together, without A or B. This sends SIGINT. A program that does not catch it ends with status 130 and you return to the program that started it; background jobs continue. A program that catches SIGINT is only notified; press the chord again (after releasing it) to end it anyway. Unsaved data in that program is lost.

**Signals from G-Shell.** `kill PID` ends a job at once (SIGKILL, status 137; it cannot be caught). `kill -TERM PID` (143) and `kill -INT PID` (130) ask it to stop; a job that catches the signal shows `pending` in `jobs`, and a second signal ends it. `kill -0 PID` only checks that the job exists and may be signalled. G-Shell never signals PID 1 or itself. Errors: `No such job`, `Not permitted`, `Already done`, `kill failed`; a bad command line prints `kill [-SIG] PID`. See [M4b supervision](M4B-SUPERVISION.md).

**Emergency break.** If a program hangs, hold A+B+Select+Start for about a second and release when `User break` appears. TanuX discards the whole session and returns to the ROM monitor. Unsaved work is lost. During long system calls this can take longer. If the prompt never returns, reset while holding B. Back up your save before further changes.

**Automatic swap.** `swap on` lets the session move one idle job to SRAM when a launch needs memory; `swap off` turns it off and `swap` shows the state (`Auto swap on` / `Auto swap off`). Only the session shell may change it (`Swap denied`). `jobs` shows a moved job as `swapped`. See [backing integration](M3C-BACKING-INTEGRATION.md).

### GBTop

![GBTop on v0.7.1](screenshots/0.7.1/gbtop.png)

GBTop shows idle share, live processes and capacity, free memory, workspace leases, a bank map, and a list of processes with PID, state letter (one of `ZNRSBWLT`, the legend shown below the list when no action is available; `Z` is a finished process not yet collected, `W` waits for a child, `T` is suspended to SRAM), a signal marker (`!` a caught signal is pending, `c` catches signals) and name. The selected process shows its parent, what it waits for, or its exit status, and its path.

| Button | Action |
|---|---|
| Up / Down | Select the previous / next process |
| Left / Right | Move a page of processes |
| Start | Next column: share %, bytes, ticks, turns. When an action is armed on a non-root process: suspend to SRAM / resume |
| Select | Arm or cancel the action for the selected process (kill; restart on PID 1) |
| A | Confirm the armed action, or open the launch prompt |
| B | Leave GBTop (`Monitor closed.`) |

At the launch prompt (`Run path [args]`) enter an exact path and optional arguments, for example `/usr/bin/sdargs alpha beta`. Start runs it and GBTop shows `Run exit: N`, `Path not found` or `Launch failed`. Empty input or B+Start cancels. GBTop's kill cannot be caught and sets status 143; then return to G-Shell and `wait PID` to collect it. PID 1 and GBTop itself are protected. `Target changed` means the selection changed after arming; nothing was done. `Refused` means a suspend or resume was not allowed. The terminal owner, its ancestors, segmented programs and workspace leases cannot be suspended. Suspension does not survive power-off.

**Restart.** In a G-Shell started by init, `restart` ends all jobs and reloads the configured shell; `restart /usr/bin/alt` tries another installed shell once. In GBTop select PID 1, press Select, then A. Restart clears history. A missing or invalid target leaves you in recovery. A shell you started by hand prints `Restart denied`. Save your work first. See [init](INIT.md).

**Reboot and shutdown.** `reboot yes` does the same as `restart`: it ends every job and init starts the configured shell again, with a fresh screen and empty history. The word `yes` is required, so a stray `reboot` only prints `Type reboot yes`. Type it at the prompt of the G-Shell init started; elsewhere it prints `Reboot denied` (`status` 1). The Game Boy has no software reset, so `reboot` does not restart the boot screen; to start from the very beginning, switch the Game Boy off and on. `shutdown` shows `It's now safe to` / `turn off.` in the middle of a blank screen and then ignores the buttons until you switch off. There is nothing to wait for: every completed save is already in the cartridge's battery memory, so you may also switch off at the prompt at any time when no save is in progress. `shutdown` only makes that state clear. Background jobs keep running behind the message; stop them first if they write files. On the PC edition, `reboot` restarts the computer without asking for `yes`, and `shutdown` turns it off or shows the same message, after writing files held in memory to the floppy.

## 8. Installing and updating programs

Factory programs are already in ROM. A compatible native GBX file can be added without rebuilding the ROM. GBX is the TanuX executable format, not a cartridge ROM. The host tool needs a raw, initialized GBUFS v10 save with no pending journal, and the matching repository ROM.

On a computer, from a checkout of the matching build, with the emulator stopped and the original save backed up:

```sh
python3 -m tools.save_tool check old.sav
python3 -m tools.save_tool import old.sav hello.gbx myhello new.sav --local-bin
python3 -m tools.save_tool check new.sav
```

Install the new copy under the emulator's battery-save filename, boot, then enter `myhello`. Without `--local-bin` the file goes to `/home`; `--bin` is kept for older imports. Import never changes the input or overwrites an existing output, and refuses duplicate writable names. A writable `/usr/bin` program shadows the factory program of the same name; `restore /usr/bin/NAME` removes the shadow, while `rm` hides the path.

**On the Game Boy.** To update a native component with a compatible GBX already in `/home`:

    install stage /usr/bin/gsh

`install` checks the GBX header, length, mode and bank layout, then publishes atomically and consumes `stage` (`Installed`). It prints `Invalid GBX`, `Open failed` or `Install refused` otherwise, and keeps the staged file. The running program is not changed; restart to use a new shell. `install -r stage /boot/version` copies bytes without GBX checks. To get a writable copy of a factory file, use `sdcp /rom/usr/bin/gsh stage`. Close files, stop background jobs, and do not use pipes or redirection with `install`.

The offline tool can also migrate intact v8/v9 ordinary files to a new v10 save. See [filesystem specification](GBUFS.md) and [developer guide](../c_sdk/README.md).

## 9. Recovery and configuration

| Boot action | Result |
|---|---|
| Normal | Start screen (press A), then init starts the configured shell, or `/usr/bin/gsh`. `shell=factory` ignores writable shadows |
| Hold B at power-on | ROM monitor; no automatic shell this boot |
| Hold Start + Select at power-on | Verified native factory recovery; ordinary programs and shadows blocked |
| `exit` or B+Start in G-Shell | ROM monitor |

Invalid configuration, a missing or invalid shell, a reset before the shell was ready, or too many restarts start verified native recovery once. In the ROM monitor, `recovery` starts native recovery by hand and `gsh` starts G-Shell.

**Native recovery** commands: `help`, `ls [PATH]`, `cd PATH`, `pwd`, `cat FILE`, `status`, `df`, `clear`, `mkdir`, `rmdir`, `rename PATH NAME`, `write PATH TEXT`, `append PATH TEXT` (224 bytes at most), `touch PATH`, `rm PATH`, `restore PATH`, `restore yes` (use the factory G-Shell at next boot), `reboot yes` (restart without erasing), `reset erase` (erase **all** writable files, settings and overlays and reboot to the factory filesystem; `reset` alone only warns; this is not secure erasure) and `exit` (to the ROM monitor). It cannot launch programs.

**`/etc/init.conf`** holds exactly one line: `shell=factory`, `shell=recovery` or `shell=/absolute/path` (37 bytes at most), with an optional LF or CRLF and nothing else. A missing file means the default shell. Invalid content falls back once to native recovery and the file is kept so you can fix it. To use native recovery at every boot, from the ROM monitor:

```text
cd /etc
write init.conf shell=recovery
```

To restore the default:

```text
rm /etc/init.conf
gsh
```

There is no automatic restart after the shell is ready; a normal shell exit returns to the ROM monitor.

Factory mode (`patch safe`) ignores covers; `patch normal` re-enables native programs only when integrity allows. Repair the configuration or remove a bad shadow first. The `patch` commands apply to legacy ROM resources, not to `/usr/bin` programs. Back up before changing overlays. See [init](INIT.md) and [GBUFS](GBUFS.md).

## 10. Storage and hardware diagnostics

`df` (data blocks used / total) works in native recovery and the ROM monitor; `stat` (directory records) is only in the ROM monitor. Storage can run out of directory records while data blocks remain.

| Detected SRAM | Data blocks | Block payload |
|---|---:|---:|
| 8 KiB | 0 | Inline only |
| 32 KiB | 48 | 24,192 B |
| 64 KiB | 112 | 56,448 B |
| 128 KiB | 240 | 120,960 B |

There are 112 writable records; a fresh volume uses one for `/home`. Files up to 47 bytes are stored inline and use no data block. The largest ordinary file is 65,520 bytes, if space allows. Ordinary writes recover completed inline, block-delta and allocation commits after an interrupted SRAM write. Large writes and redirections can leave a committed prefix; for an all-or-nothing small replacement use the editor, or write a complete file under a new name and rename it. Do not power off while the cartridge is saving.

**Hardware qualification.** For the [hardware kit](HARDWARE-QUALIFICATION.md), start from the matching disposable test save. Run `sh qa`, wait for `QA COMPLETE`, then `exit`. Let the flashcart save. Boot cold, run `sh check` and look for `CHECK COMPLETE`. Exit again before copying the save off. A passing script alone does not prove that a power cycle happened.

**Self-tests.** Use a fresh disposable save, with no background jobs. `hwtest` (type it in G-Shell; native recovery cannot launch programs): answer the palette prompts (A pass, B fail, Start skip), then press all eight buttons, Start last; photograph the final report including F/R/P/S; B returns. `storcheck`, on another fresh save: A or Right switches between the raw SRAM map and the filesystem trace; B exits. Both create scratch files and may overwrite their reserved names. A full pool gives SKIP, not PASS or FAIL. Raw probes are not exhaustive SRAM tests. See [hardware self-test](HARDWARE-TEST.md) and [storage trace](STORAGE-TRACE.md).

## 11. Command reference

There is no `man` command yet. This section is the reference for every G-Shell built-in and every factory program. Man pages come later, after the desktop runs on the PC edition.

Notation: PATH and FILE are arguments; `[ ]` marks an optional part (do not type the brackets); PID is a process number. Commands are case-sensitive and every line fits in 37 characters. "stdin" means the program reads typed lines (end with B+Start) or a pipe/redirect when no FILE is given. Unless noted, a program exits 0 on success and 2 on a usage or file error.

### 11.1 G-Shell built-ins

| Command | Effect | Failure message |
|---|---|---|
| `help` | List the built-ins and the search path | — |
| `pwd` | Print the current directory | — |
| `cd [PATH]` | Change directory; no argument goes to `/home`. The title bar (PC: the prompt) then shows the new directory, trimmed from the left with `...` past 11 characters (section 4) | `cd failed` |
| `mkdir PATH` | Create a directory | `mkdir failed` |
| `rmdir PATH` | Remove an empty directory | `rmdir failed` |
| `rm PATH` | Remove a file (hides a factory file) | `rm failed` |
| `rename PATH NAME` | Rename within the same directory | `rename failed`; usage `rename PATH NAME` |
| `restore PATH` | Bring back the factory file at PATH | `restore failed` |
| `cat [FILE]` | Show the whole FILE (or typed lines) as text, non-printable bytes as dots; runs `/usr/bin/cat -v`. Without `/usr/bin/cat`: at most 640 bytes, then `Output limit` | `open failed`; fallback only: usage `cat FILE` |
| `echo TEXT` | Print TEXT | — |
| `clear` | Clear output; keep history | — |
| `status` | Print the previous command's status | — |
| `jobs` | List this shell's background jobs (section 7) | — |
| `wait PID` | Wait for a job and return its status | `No such job`, `wait failed`; usage `wait PID` |
| `kill [-INT\|-TERM\|-KILL\|-0] PID` | Signal a job; plain `kill` is SIGKILL (137) | `No such job`, `Not permitted`, `Already done`, `kill failed`; usage `kill [-SIG] PID` |
| `swap [on\|off]` | Show or set automatic swap (section 7) | `Swap denied`; usage `swap [on\|off]` |
| `restart [/PATH]` | End the session and reload the configured shell, or try PATH once | `Restart denied` |
| `exit` | End G-Shell (`G-Shell closed.`), ending its jobs | — |
| `COMMAND &` | Start COMMAND in the background (`N started`, always printed whole); no arguments | `BG args unsupported`, `Foreground only` |
| `A \| B`, `< FILE`, `> FILE`, `>> FILE` | Run through `sh` (section 6) | `sh: command failed` |

A failed built-in sets status 2. `help` also names `ls`, which is not a built-in: it is the program `/usr/bin/ls` (section 11.3).

### 11.2 Desktop and graphical programs

| Command | Purpose |
|---|---|
| `desk` | Desktop with Apps, Places, System and Tasks (section 5) |
| `files [/FOLDER]` | Graphical file browser; default `/home` (section 5) |
| `paint [/FILE]` | 16 × 16 four-tone picture editor; default `/home/paint.gfx`. Exit 0 after save or quit, 2 if it refused the file |
| `guidemo` | Example of the standard GBUI window, menu, dialog and prompt |
| `notes [FILE]` | Graphical text editor, 200 bytes; default `/home/notes.txt` (section 5). Takes typed characters from a keyboard when one is present, else the picker. Exit 0 closed with nothing unsaved, 2 refused, 3 closed discarding changes |
| `notesmenu` | Internal Notes helper (File menu and `Discard changes?` dialog); not for direct use |
| `fileview /FILE` | Files' preview window (normally started by Files). Exit 10 Edit, 11 Run, 13 Paint, 14 Notes, 0 Back |
| `fileops /PATH` | Files' File tools window (normally started by Files). Exit 12 asks Files to run Copy |
| `filecopy /FILE` | Files' non-overwriting copy (asks for the destination) |
| `gbtop` | Task manager and launcher (section 7) |

### 11.3 Text and file utilities

| Command | Purpose and limits |
|---|---|
| `edit FILE` | Text editor, 200 bytes (section 5; `notes` is the graphical one). Takes typed characters from a keyboard when one is present. Exit 0 saved or cancelled, 2 refused, 3 not saved |
| `capture FILE` | Write typed lines to FILE, replacing it, until B+Start; prints `Saved.` |
| `cat [-v] [FILE]` | Copy FILE (or stdin) exactly to the output; one FILE. `-v` (display mode, what G-Shell's `cat` uses) shows non-printable bytes except line feed as dots, prints `open failed` for a missing file and ends console output with a line feed. Typed bare, `cat FILE` is display mode; use `/usr/bin/cat` or a pipe for exact bytes. `/dev/zero` is refused (exit 2) |
| `echo TEXT` | Print TEXT (factory program; used in pipes and scripts) |
| `ls [-l] [PATH]` | List a directory; default `.`; folders end in `/`; directory order, no sorting. Default: columns across the screen, filled top to bottom, each as wide as its longest name plus two spaces, every line shorter than the screen width; `(empty)` for an empty folder; `ls failed` (exit 2) for a missing path or a file. `-l`, or output redirected to a file: one name per line and nothing else (exit 2, no text, on failure). A pipe gets columns, so use `ls -l` in pipes and scripts. More than 128 names: one per line. No sizes (section 4) |
| `pg [FILE …]` | Pager: show each FILE, or stdin when none is given (pipe, `<` or typed lines up to B+Start), one screen at a time, full screen, with a `--More--` / `(END)` / `(END) more files` status line; long lines wrap, a tab is one space, other non-printable bytes show as dots. A or Right next page (at the end: next FILE, or quit), Down / Up one line, Left previous page, B quits; keyboard: Space next page, Enter next line, `b` previous page, `q`, Esc or Backspace quit (section 4). Exit 0; 2 if a FILE printed `Unable to open`; 1 with `Out of memory` for more than 2,048 bytes of stdin |
| `pwd` | Print the directory (factory program; used in pipes and scripts) |
| `wc [FILE]` / `sdwc [FILE]` | Lines, words and bytes of FILE or stdin |
| `head [-N] [FILE]` | First N lines (default 10) of FILE or stdin |
| `tail [-N] FILE` | Last N lines (default 10); FILE required |
| `grep TEXT [FILE]` | Lines containing TEXT literally (case-sensitive, no patterns); lines up to 128 bytes. Exit 0 found, 1 none, 2 error |
| `sort [FILE]` | Sort lines bytewise, keeping duplicates; up to 96 lines, 1,536 bytes, 128 bytes per line |
| `uniq [FILE]` / `sduniq [FILE]`; `uniq -c\|-d\|-u FILE` / `sduniq …` | Merge adjacent duplicate lines from FILE or stdin; `-c` counts, `-d` only repeated, `-u` only unique. A flag requires FILE (`uniq -c` with no FILE exits 2). Lines up to 128 bytes |
| `cmp FILE FILE` / `sdcmp FILE FILE` | Compare bytes: `Files are identical` (0), `Differ at byte N` or `Different lengths` (1), error (2) |
| `strings FILE` | Printable runs of at least four characters |
| `sum [FILE …]` | Rotating checksum and block count; without FILE, stdin. Open failure prints `sum: can't open FILE`; a named-file read error prints `sum: read error on FILE`. Both exit 1 |
| `basename PATH [SUF]` | Last path component, minus optional suffix SUF |
| `dirname PATH` | Directory part of PATH (`.` if none) |
| `sdcp SRC DST` | Copy to a new file: `Copied.`; refuses an existing DST (`Destination exists`, `Same path`) |
| `true` / `false` | Exit 0 / 1 |
| `sh FILE` | Run a script; `sh` also runs pipe and redirect lines (section 6) |
| `install [-r] SRC DST` | Check and publish a staged program (section 8). Exit 1 on `Open failed`, `Invalid GBX` or `Install refused`; usage error exits 2 |

Do not give `/dev/zero` to a program that reads until the end: it never ends.

### 11.4 System and diagnostic programs

| Command | Purpose |
|---|---|
| `gsh` | G-Shell; from the ROM monitor type `gsh` (native recovery cannot launch it: `exit` to the monitor first) |
| `recovery` | Native recovery (section 9); started automatically after a failed boot |
| `reboot yes` | Restart the session, like `restart`: all jobs end and init starts the configured shell again (section 7). `reboot` without `yes` prints `Type reboot yes` (exit 2). Only from the G-Shell init started, typed at its prompt; from a script, a pipe or a G-Shell you started by hand it prints `Reboot denied` (exit 1) |
| `shutdown` | Clear the screen and show `It's now safe to` / `turn off.`, then ignore every button until you switch the Game Boy off (section 7) |
| `hwtest` / `storcheck` | Hardware self-test / storage trace; run from G-Shell; disposable saves only (section 10) |
| `topworker` | Endless background workload for trying jobs and GBTop; start it with `topworker &` and stop it with `kill` |
| `diagdisk`, `diagfs`, `diagpeer`, `diagsram`, `tracepool` | Internal helpers for `hwtest` and `storcheck`; not user commands |

### 11.5 Developer examples

These show the SDK; most just print a few lines. Multi-bank and prelinked demos such as `procdemo` need the ROM monitor outside persistent background mode; not every example runs inside G-Shell.

| Command | Example of |
|---|---|
| `sdhello`, `hello`, `chello` | Hello world (SDCC, native assembly, host C subset) |
| `sdargs [ARG …]`, `args` | Argument passing: `sdargs` prints the count, then each argument |
| `sddata`, `sdfmt`, `fmtdemo` | Initialized data; number formatting |
| `sdstream`, `streamdemo` | Byte streams |
| `readline`, `termdemo` | Line input; full-screen terminal drawing |
| `cfile`, `filedemo`, `cblock` | File and block I/O |
| `allocdemo`, `bankdemo`, `bigdemo` | Bump allocator; banked workspace; large image |
| `cbank`, `fardemo` | Segmented (GBX6) multi-bank programs and far calls |
| `procdemo` | Process IPC (needs the ROM monitor) |

GUI programs choose colours with the `GFX_PAL_*` palette tokens in `c_sdk/sdcc/gfx.h`, never raw palette numbers ([Graphics](GRAPHICS.md#palette-tokens-c-043), C-043). They take the size of their drawing area from `gfx_area(GFX_AREA_W/H/COLS/ROWS)`, not from the numbers 160, 144, 20 or 18. On the Game Boy that is always the whole 160 × 144 screen (20 × 18 cells) ([Graphics](GRAPHICS.md#content-area-c-051), C-051). Nothing on screen changes. The Desk pointer still stops at the screen edges, and the About and Tasks click areas are the same as before. The GBUI title row, dialogs, status line, text area and character picker, the rows of Notes, and Desk's panels, wallpaper and About card follow the same size (C-022, C-051); they also look and work as before. In programs that use `curses.h`, `LINES` and `COLS` are the size of the text screen (18 and 20 on the Game Boy); do not use them as array sizes.

The [factory program catalog](PROGRAM-CATALOG.md) lists all 69 programs with sizes; [utility provenance](../c_sdk/PORTS.md) lists differences from FUZIX.

### 11.6 ROM monitor commands

The ROM monitor is the built-in prompt reached by `exit`, B+Start, or holding B at power-on. It shares `help`, `pwd`, `cd`, `ls`, `mkdir`, `cat`, `echo` and `clear` with G-Shell, with different limits, and has:

| Command | Effect |
|---|---|
| `help2` … `help5` | More help pages |
| `write PATH TEXT` / `append PATH TEXT` | Replace / append text |
| `touch PATH` / `rm PATH` | Create an empty file / remove a file |
| `rmdir PATH` / `rename OLD NEW` | Remove an empty directory / rename |
| `run PATH` | Run a short semicolon-separated recovery script (no nesting) |
| `mount` / `path` | Mount map / search path |
| `df` / `stat` | Blocks / records |
| `ver` / `mem` / `abi` / `pages` / `ps` | Kernel and resource information |
| `bg PATH` / `jobs` / `kill PID` / `bgstop` | Persistent recovery background mode (`bgstop` ends the group) |
| `patch stage DST SRC` / `patch commit PATH` | Stage and activate a legacy cover |
| `patch history PATH` / `patch rollback PATH N` | Cover history / roll back |
| `patch restore PATH` | Restore a factory resource |
| `patch safe` / `patch normal` | Factory mode / enable covers |
| `patch reset yes` | Remove all covers (factory mode only; destroys cover history) |
| `filter TEXT` | Output through the optional terminal hook |
| `ir send FILE` / `ir recv FILE` | Experimental infrared transfer; physical timing unverified |
| `recovery` / `gsh` | Start native recovery / G-Shell |

## 12. Troubleshooting

| Symptom | What to do |
|---|---|
| Boots recovery instead of G-Shell | Check `/etc/init.conf` and that the shell exists; remove a bad writable shadow (section 9) |
| Native programs blocked | Factory mode or an invalid journal; back up the save and inspect it; do not reset blindly |
| `Cannot launch`, `Out of memory`, `Process table full`, `Memory fragmented` | Check the name; collect finished jobs (`jobs`, `wait PID`) and stop background jobs; for multi-bank demos try the ROM monitor |
| `Command not found` | Check spelling. ROM commands such as `write` and `df` need native recovery or the ROM monitor; `stat` needs the ROM monitor |
| `Launch failed` in Desk | The program could not start or ended with a nonzero status; check free process slots |
| File slots full | No directory records left; back up and remove unused files |
| Storage full or short write | Check `df` in recovery; free space before retrying |
| `Not writable text` from `edit` | The path is a folder, a `/rom` file or a device |
| Wrong save size / geometry mismatch | Keep the original save; start a disposable save with matching geometry |
| Stack fault / Safe mode | The kernel abandoned the session; unsaved work is lost. Back up the save, inspect files from the ROM monitor, and avoid relaunching the failing program. Use `patch normal` only after finding the cause |
| `Stack fault! RESET` | The timer found an unsafe stack and the CPU stopped. Reset, hold B, and preserve the save before writing |
| Scheduler fault | TanuX rejected inconsistent task state and returned to safe mode. Preserve the save and note the last program and actions |
| Status 125 | Every live task was blocked; check waits and senders |
| Job seems stuck | Try Start+Select for the foreground job, then the emergency break (section 7) |
| No input response | Wait for the current operation; if hung, back up if possible, reset and hold B or the factory chord |
| Storage diagnostic FAIL | Photograph both trace pages and the final status; note ROM, cartridge, save geometry and steps |

When reporting an issue, include the exact ROM file name, hardware or emulator version, the steps, a screen photo, and whether a fresh disposable save reproduces it. Do not publish private save contents unless you mean to share them.

## 13. Limits and further reading

Current alpha limits: 37-character input lines; 32 output rows and 32 history lines; 9 process descriptors; 4 KiB per single-bank program (larger programs use GBX6 segments); a shared 256-byte stack reservation; 112 writable records and a finite number of data blocks. Programs in a session are preempted at safe points; the kernel itself is not preemptible, and there is no hardware memory protection. There is no external keyboard or dock driver, no overlapping windows, no network and no on-device compiler. Infrared transfer is experimental. Ordinary writes are not fully crash-atomic. Saves, the ABI and file formats can change between alpha builds; back up before updating.

- [Documentation index](README.md): current references, history and plans.
- [Architecture](ARCHITECTURE.md): how the system works.
- [Developer SDK](../c_sdk/README.md): build and install native programs.
- [Roadmap](ROADMAP.md): planned features and acceptance gates.
- [Hardware diagnostics](HARDWARE-TEST.md): test procedure and report codes.
- [Platform contract](contract/CONTRACT.md): rules shared with the PC edition.
