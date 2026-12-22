# GB/UNIX User Manual

**Edition 1 · Alpha v0.7.4 · Game Boy Color**

GB/UNIX is an original native, Unix-inspired operating system for the Game Boy Color, not Linux or a desktop simulator. This manual describes the released software. Keep backups: this is experimental alpha software.

## Contents

1. [Getting started](#1-getting-started)
2. [The screen and keyboard](#2-the-screen-and-keyboard)
3. [First session](#3-first-session)
4. [Files and directories](#4-files-and-directories)
5. [Editing and utilities](#5-editing-and-utilities)
6. [Jobs and GBTop](#6-jobs-and-gbtop)
7. [Installing applications](#7-installing-applications)
8. [Recovery and configuration](#8-recovery-and-configuration)
9. [Storage diagnostics](#9-storage-diagnostics)
10. [Command reference](#10-command-reference)
11. [Troubleshooting](#11-troubleshooting)
12. [Limits and further reading](#12-limits-and-further-reading)

## 1. Getting started

Download from the [release page](https://github.com/RetroCodeRamen/gbunix/releases/tag/v0.7.4). Choose the standard .gbc file for normal 128 KiB-header operation, or -32k.gbc for flashcarts requiring a 32 KiB save header. Both contain the same OS and 64 factory GBX programs. The 256 KiB ROM requires CGB mode and compatible MBC5 ROM and battery-save mapping.

**Emulator:** select Game Boy Color mode and load the ROM with a fresh battery save. The optional demo and full saves are 128 KiB raw battery images, not emulator save states; use only with full geometry. Close the emulator before replacing a save. Match its battery filename (often ROM basename + .sav; some use .ram). Never reuse emulator snapshots with a different ROM.

**Physical GBC:** back up the original cartridge files. Copy the ROM using your flashcart's documented procedure. Start with disposable storage and test persistence. See [SRAM geometry](SRAM-GEOMETRY.md). A header cannot create physical RAM. Do not flash unknown firmware. Full physical validation of this build is pending.

A normal boot starts G-Shell in /home on a fresh volume. If you see recovery instead, consult section 8.

**TanuX start screen (V11 development builds, not in the 0.7.4 release):** after power-on and the kernel's safe start-up checks, the cream TanuX screen shows the copper leaf, the TanuX wordmark and PRESS A TO START. It waits as long as needed; there is no timeout. Press and release A to continue to G-Shell. If A was already held at power-on, release it and press it again. The A press is consumed by the start screen and never types into the shell. Recovery is unchanged: hold B at power-on for one-boot recovery or Start + Select for factory recovery, and the start screen is skipped. It is also skipped when the system has already selected safe recovery (for example after an interrupted start). Turning the Game Boy off at the start screen is safe: nothing has been launched or written.

## 2. The screen and keyboard

The 160 × 144 LCD provides 20 columns × 18 text rows. G-Shell displays output, input and an on-screen keyboard. The input limit is 37 characters including spaces.

| Buttons | G-Shell / native line editor | ROM recovery |
|---|---|---|
| D-pad | Navigate keys | Navigate keys |
| A / B | Append / delete last character | Append / delete last character |
| Start | Submit | Execute |
| Select | Cycle keyboard page | Cycle keyboard page |
| B + Up / Down | Scroll output | Scroll current output |
| Select + Up / Down | Older/newer root command | No history recall |
| B + Select | Not a clear-line shortcut | Clear command |
| B + Start | Cancel / EOF; exits G-Shell | Not native EOF |

Release buttons between actions. Press modifier and direction together for chords. History holds 32 nonempty submitted commands; moving beyond the newest restores the unfinished draft. Editing is suffix/backspace only. The circular output buffer retains 32 rows of 20 cells. Both are volatile, not persistent after reboot. Child input is excluded from root history. See [console session](CONSOLE-SESSION.md).

## 3. First session

Enter each line individually, pressing Start after each:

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

G-Shell is independently compiled native software. Built-ins execute directly; other bare commands search /usr/local/bin first, then /usr/bin. Explicit executable paths work. ROM recovery built-ins are not directly executed by G-Shell. Status reports the previous command's numeric result, generally 0 for success. A foreground pipeline accepts two native commands and file redirects. Wildcards, quoting and variables are unsupported. Native argv splits on spaces; background launch accepts no arguments.

## 4. Files and directories

GBUFS combines immutable ROM and writable battery SRAM. Names are case-sensitive, 1–11 printable ASCII characters per component without spaces or slashes. / is the root, . the current directory, .. its parent.

| Path | Purpose |
|---|---|
| /home | User files |
| /etc | Configuration, including init.conf |
| /usr/bin | Factory applications and legacy writable shadows |
| /usr/local/bin | Preferred user-installed native applications (create on demand) |
| /bin | ROM recovery commands |
| /boot, /lib | Kernel information and resources |
| /proc | Generated system information |
| /dev/null, /dev/zero | Virtual character devices |

Try in G-Shell:

```text
mkdir work
cd work
pwd
edit note.txt
ls
cat note.txt
cd ..
```

For ROM file-management commands, enter exit, then at recovery:

```text
cd /home
write note.txt hello
append note.txt world
cat note.txt
rename note.txt new.txt
rm new.txt
mkdir tmp
rmdir tmp
df
stat
```

Write replaces text; append adds text without a separator; touch creates an empty file if absent; rm removes a file; rmdir removes an empty directory. Rename an existing ordinary file to a new name in the same directory. Use disposable filenames for this exercise. Enter gsh to return. G-Shell cat displays at most 608 bytes, substituting dots for nonprintable characters except LF. It is not a binary transfer utility.

## 5. Editing and utilities

### Desk and Paint

From G-Shell, enter `desk` and press Start. A blank save is enough. Tap the D-pad for precise motion or hold it to accelerate. Point the arrow tip at an icon or menu and click with A. B dismisses a window or menu and leaves the desktop running. To return to G-Shell, click **System**, release A, then click **Exit to shell**.

| Control | What it opens |
|---|---|
| Apps or Start | Paint, Notes and Tasks. Notes edits /home/notes.txt (created on first save) with the usual editor keys; closing it returns to Desk, whose status bar says Notes saved when the file changed or Notes not saved when the save failed. Cancel (B+Start) shows nothing. Paint edits /home/paint.gfx the same way: after Start then A, Desk says Picture saved when the picture changed, or Picture not saved when Paint could not open the file (for example a damaged one). Start then B (quit), a save with no changes, and a failed save that you then quit show nothing. Tasks opens GBTop. |
| Places | Open native Files in Home, Programs or Processes. Select a row and click Open. Prev/Next page, Up/B navigates to parent, Home/Root jump. Close or Cancel returns to Desk. |
| System | Task Manager, About Desk and Exit to shell. |
| Tasks on the lower panel | GBTop. The count at right shows occupied process slots when the panel was drawn. |

Apps have their own controls. Closing a child returns to Desk. If launching fails, check available process slots and workspace. A writable copy of an older Desk can shadow the factory program. Use the matching version of Desk and the kernel. See [Desk](DESK.md).

![Desk](screenshots/0.7.4/desk.png) ![Files](screenshots/0.7.4/files.png) ![Paint](screenshots/0.7.4/paint.png)

Type `files [absolute directory]` to browse directly. Open a file to preview up to 160 bytes, then explicitly choose available Edit or Run actions. The native editor validates complete text and saves conditionally. Close or Back from preview returns to Files. /rom remains read-only; normal paths retain editable overlays. From Files select Tools to create files/folders, rename, copy or delete; if no row is selected Tools acts on the displayed folder. To start a new drawing, select no row in a writable folder, then choose Tools › New picture and enter a name (for example cat.gfx). This creates a blank 16 × 16 GBP1 icon that you can open with Paint. New picture is unavailable when a file is selected, in /rom and other read-only folders, and fails if the name already exists or no free data block remains (a new picture needs one). Use the keyboard to enter names, Start to accept, B+Start to cancel. Opening a valid GBP1 icon offers Paint at the selected path. After Start then A saves a changed picture, Files returns to the same folder with Saved on its status line until the next redraw, as it does for the editor. Start then B (quit), a save with no changes, and a failed save that you then quit show nothing; if Paint refuses the file, Files shows Unable to open. Overwriting an existing picture reuses its block, so it saves even when no free blocks remain. Run guidemo to try standard GBUI controls. See [GBUI and file tools](GBUI.md).

You can also enter `paint` directly. Move with the D-pad. A draws one pixel, B erases and Select cycles the three ink tones. The small picture at top right shows the actual 16 × 16 icon. Press Start to open the menu. A saves and exits, B discards and exits, and Start resumes editing. On a save failure your edits remain on screen. The one image lives in /home/paint.gfx. A file in another format is left untouched. Keep a copy before replacing an existing picture.


The native editor (edit FILE) handles up to 200 bytes of printable ASCII and LF and can create missing files.

| Editor button | Action |
|---|---|
| Left / Right | Move cursor |
| Up / Down | Cycle character |
| A | Insert |
| B | Delete preceding character |
| Select | Insert LF |
| Start | Save and exit |
| B + Start | Cancel without saving |

The editor accepts writable text across all 112 record IDs and rejects directories, immutable resources and virtual devices. Start saves through the [replacement journal](DURABILITY.md). After an interruption, boot this release again to finish recovery. A new file may need a free record. Expanding past 47 bytes may require a free data block. An existing block can be reused even on a full volume.

If another program changes the file while you edit it, the editor reports File changed, preserves the current file and exits. Your unsaved buffer is lost. Reopen the file before trying again. The comparison checks the bytes, so an identical replacement is treated as unchanged. Save failed and No free blocks also exit without saving; the editor then exits with status 3 (2 means it refused to open the file), and when it was started from Files a Not saved notice appears. After a successful save that changed the file, Files returns to the same folder with Saved on its status line until the next redraw; cancelling (B+Start) or saving identical text shows nothing. Keep backups, especially before changing ROMs.

Capture lines using capture notes until B+Start (truncates existing file). With the optional demo save, try:

```text
wc sample.txt
head -2 sample.txt
grep alpha sample.txt
uniq -c repeat.txt
sdcp sample.txt copy.txt
cmp sample.txt same.txt
strings words.bin
```

sdcp refuses an existing destination. Utilities are bounded subsets of Unix commands. Use text filters for pipelines. Full-screen programs can draw directly on the console.

### Scripts and pipes

Try `echo hello | wc` and expect `1 1 6`. On the demo save, run `sh demo.sh` to filter sample.txt and count the original file. To make your own script, use the editor to save one command per line, then run `sh FILE`. Start a comment line with #. The runner stops at the first failure. Use `status` at the prompt to see the result.

    sort repeat.txt | uniq > unique.txt
    wc < unique.txt
    echo done >> log.txt

Use > to create or replace a file and >> to append. Back up important files first. These writes can leave partial results. The two stages together use all available process slots with the shell and runner. Finish background jobs before starting a pipe. Keep lines to 37 bytes. See [language and limits](STREAMS.md).

## 6. Jobs and GBTop

**Interrupt a foreground job** — Press Start+Select together without A or B. In M2e this ends the non-root terminal-owning job with status 130 and returns to its waiting parent; unrelated background jobs continue. Unsaved job data is lost. Since V11 M4a this is SIGINT. A program that catches SIGINT is only notified and may finish its own way; press the chord again (after releasing it) to end it anyway.

**Emergency break** — If a native program spins, hold A+B+Select+Start together for about a second, then release when “User break” appears. GB/UNIX discards the whole session and returns to the safe ROM prompt. Unsaved work is lost. The timer needs 64 eligible native samples, so this may take longer during system calls. If the prompt never returns, reset while holding B. Back up your save before further changes.

G-Shell occupies one of four cooperative task slots. Each child occupies one 4 KiB executable bank; workspace leases also reduce available slots. Background tasks must yield, sleep or block to let others run.

```text
topworker &
jobs
gbtop
```

![GBTop on v0.7.1](screenshots/0.7.1/gbtop.png)

GBTop displays real PIDs, parents, states, names, sampled CPU share/ticks/dispatches (CPU-share denominator includes observed scheduler-switch overhead), memory roles and selected path or exit status. A worker continues running while G-Shell waits for input.

| Button | Action |
|---|---|
| Up / Down | Select task |
| Left | Toggle sorting |
| Start | Cycle share, ticks and dispatches; when a non-root task action is armed, suspend/resume (M3a) |
| Select | Arm/cancel task action, or restart confirmation on PID 1 |
| A | Confirm the pending action or open the launch prompt |
| B | Return to shell |

At the launch prompt enter an exact path and optional arguments, e.g. /usr/bin/sdargs alpha beta. Start submits; empty input or B+Start cancels. Only compatible single-bank programs fit. GBTop waits for the launched child and displays its result. PID 1 and GBTop itself are protected. A stale confirmation is dismissed safely. Killing a permitted sibling sets status 143; return to G-Shell and enter wait PID (e.g. wait 2) to collect it. Unreaped exits may prevent PID reuse even when a bank is free.

**M4b development ROM:** the character after the state letter is signal state: `!` a caught signal is pending (the next one ends the process), `c` the process catches signals. GBTop's kill is unchanged: it cannot be caught (status 143).

**M3a development ROM:** Select an eligible task, press and release Select, then press Start to suspend it into SRAM (state T); repeat to resume. Do not press both buttons together. A still confirms kill. Resume can be refused if the original memory range is in use. The terminal owner, its ancestors, segmented apps and workspace leases cannot be suspended. Suspension is not persistent across power-off, and preserves at least four free filesystem blocks.

**Save your work before restarting.** In an init-launched G-Shell, type `restart` to reload the configured shell. Use `restart /usr/bin/alt` to try a different installed native shell once. In GBTop, select PID 1, press Select, then A. Select again cancels. Restart ends all jobs and clears command history. A missing or invalid target leaves you at ROM recovery. A manually launched shell lacks this permission. See [init](INIT.md).

Jobs lists known background PIDs with their state, or the exit status of a finished job; wait PID waits for a child and collects its result. On the TanuX M4b development ROM, `kill -TERM PID` asks a job to stop; if it catches the signal, `jobs` shows `pending` and a second `kill -TERM` ends it. Plain `kill PID` always ends it (status 137). G-Shell never signals PID 1 or itself, and `kill -0 PID` checks that a job exists and may be signalled. See [M4b supervision](M4B-SUPERVISION.md). G-Shell reports completed jobs and collects their status before a new external launch. Exiting G-Shell ends its jobs. In recovery use bg /usr/bin/topworker, jobs, kill 2, bgstop (ends the group). See [process supervision](PROCESS-SUPERVISION.md).

## 7. Installing applications

Factory programs are already in ROM. A compatible native GBX file can be imported without rebuilding the kernel. GBX is a native SM83 executable, not a Game Boy cartridge ROM. The host tool expects a raw initialized GBUFS v10 save with no pending journal and the matching repository ROM.

On a computer, from a checkout of the matching release, with the emulator stopped and original save backed up:

```sh
python3 -m tools.save_tool check old.sav
python3 -m tools.save_tool import old.sav hello.gbx myhello new.sav --local-bin
python3 -m tools.save_tool check new.sav
```

Install the new copy under the emulator's battery-save filename, boot, then enter myhello. Omit --local-bin to install an ordinary file in /home. --bin is retained for legacy imports. Import never modifies the input or overwrites an existing output; it refuses duplicate writable names. A writable /usr/bin program shadows a same-named factory program. To remove a shadow and reveal the factory original, use restore /usr/bin/NAME in G-Shell or verified native recovery; rm instead hides the effective path. Do not remove an unrelated file.

The offline tool can explicitly migrate intact old v8/v9 ordinary files to a new v10 save; it rejects pending recovery and unsupported overlay history. Do not reuse unsupported saves directly. See [filesystem specification](GBUFS.md) and [developer guide](../c_sdk/README.md).

## 8. Recovery and configuration

| Boot action | Result |
|---|---|
| Normal | Init selects configured shell or effective /usr/bin/gsh; shell=factory bypasses shadows. V11 development builds first show the TanuX start screen: press and release A |
| Hold B at power-on | Skip automatic native shell for this boot |
| Hold Start + Select at power-on | Verified native factory recovery; ordinary native execution and covers blocked |
| G-Shell exit or B+Start | Return to ROM recovery |

Invalid configuration, missing/invalid shell, pre-ready reset and restart-limit failure automatically start verified native recovery once. Hold B for the resident ROM monitor instead. Type recovery in that monitor to start the native program manually. It supports help, pwd, ls, cd, bounded cat, df, mkdir, rmdir, rename PATH NAME, touch, write PATH TEXT, append PATH TEXT (bounded to 224 bytes), rm PATH, restore PATH, status and restore yes. Use reboot yes to restart without erasing saves, or reset erase for a deliberate logical factory reset. Exit returns to the legacy monitor for advanced repair. It cannot launch children. To select native recovery at every boot, enter these commands from the ROM monitor:

```text
cd /etc
write init.conf shell=recovery
```

To restore the default:

```text
rm /etc/init.conf
gsh
```

An alternate installed shell can be selected using a one-line init.conf containing shell=/usr/bin/alt. Init accepts an absolute path up to 37 bytes, optional LF/CRLF, no extra lines or comments. The command editor's total line length is also 37, so use a short path or import an appropriate file through an application. Invalid configuration/load falls back once to native recovery; normal shell exit returns to the ROM monitor. A pre-ready reset triggers safe recovery; there is no post-ready watchdog or automatic restart.

Factory mode bypasses covers; patch normal re-enables native execution only when integrity permits. Repair configuration or remove an offending writable shadow before re-enabling. The advanced patch commands apply to legacy ROM resources, not versioned covers of archived /usr/bin executables. Back up before changing overlays. See [init](INIT.md) and [GBUFS](GBUFS.md).

## 9. Storage diagnostics

Enter exit to use recovery df and stat. Storage can run out of directory records even with data blocks available.

| Detected SRAM | Data blocks | Block payload |
|---|---:|---:|
| 8 KiB | 0 | Inline only |
| 32 KiB | 48 | 24,192 B |
| 64 KiB | 112 | 56,448 B |
| 128 KiB | 240 | 120,960 B |

Ordinary writes now recover completed inline, block-delta and allocation/link commits after an interrupted SRAM byte write. Large writes and redirected commands can leave a committed prefix; for an all-or-nothing small file replacement use the editor, or stage a complete larger file and publish it. Do not power off during cartridge save activity. There are 112 writable records total; fresh storage uses one for /home. Inline files up to 47 bytes use no data block. Maximum ordinary file is 65,520 bytes, additionally constrained by actual free capacity.

### Hardware qualification

For the [hardware kit](HARDWARE-QUALIFICATION.md), start from the correct disposable test save. Run `sh qa`, wait for QA COMPLETE, then type `exit`. Let the flashcart persist the save. Boot cold, run `sh check` and look for CHECK COMPLETE. Exit again before exporting a copy for offline inspection. A passing script alone cannot establish that a power cycle occurred.

### Storage and interactive diagnostics

Use a **fresh disposable save** for diagnostics. Run hwtest in G-Shell or recovery, with no background workers. Follow palette prompts (A pass, B fail, Start skip), then press all eight buttons, Start last. Photograph the final report including F/R/P/S. B returns to shell. Run storcheck separately on another fresh save; A or Right switches between raw SRAM mapping and filesystem trace, B exits. Both create scratch files and may overwrite their reserved names. Occupied pools cause SKIP, not a pass or a failure. Raw probes are not exhaustive tests of SRAM. See [hardware self-test](HARDWARE-TEST.md) and [storage trace](STORAGE-TRACE.md).

## 10. Command reference

Notation: PATH and FILE are arguments, [ ] means optional (do not type brackets), PID is a process number. Commands are case-sensitive. Each command fits within 37 input bytes.

### G-Shell built-ins

| Command | Effect |
|---|---|
| help | Short help |
| pwd | Current directory |
| cd [PATH] | Change directory; defaults to /home |
| ls [PATH] | List directory; defaults to . |
| mkdir PATH | Create directory |
| cat FILE | Bounded text display |
| echo TEXT | Print text |
| clear | Clear output, preserve history |
| status | Previous exit status |
| jobs | Known jobs: running, swapped, done N (exit status); "pending" when a caught signal waits (TanuX M4b development) |
| wait PID | Collect child status |
| kill [-INT\|-TERM\|-KILL\|-0] PID | Signal a process (M4b development). Plain kill is the uncatchable force-stop (SIGKILL, 137); -TERM (143) and -INT (130) may be caught; -0 only checks. Errors: No such job, Already done, Not permitted |
| sh FILE | Run a line-oriented script in a separate process |
| restart [ABSOLUTE_PATH] | End session and reload configuration or try one shell once |
| exit | End shell session |
| COMMAND & | Start argument-free native background job |

### ROM recovery commands

Shared commands include help, pwd, cd, ls, mkdir, cat, echo and clear, but implementation and output bounds differ.

| Command | Effect |
|---|---|
| help2, help3, help4, help5 | Additional help pages |
| write PATH TEXT / append PATH TEXT | Replace/append text |
| touch PATH / rm PATH | Create empty file/remove file |
| rmdir PATH / rename OLD NEW | Remove empty directory/rename file |
| run PATH | Limited semicolon-delimited recovery script; no nested run |
| mount / path | Mount map/search path |
| df / stat | Blocks/records |
| ver / mem / abi / pages / ps | Kernel and resource information |
| bg PATH / jobs / kill PID / bgstop | Persistent recovery background mode |
| patch stage DST SRC / patch commit PATH | Stage and activate legacy cover |
| patch history PATH / patch rollback PATH N | View history/rollback |
| patch restore PATH | Restore factory resource |
| patch safe / patch normal | Factory mode / enable covers |
| patch reset yes | Remove covers (factory mode only; destructive to cover history) |
| filter TEXT | Output through optional terminal hook |
| ir send FILE / ir recv FILE | Experimental bounded optical transfer; physical timing unverified |

### Native utilities

| Command | Purpose / restrictions |
|---|---|
| edit FILE | Small text editor; see section 5 |
| capture FILE | Console lines to file, truncates |
| wc FILE / sdwc FILE | Line, word and byte counts |
| cmp FILE FILE / sdcmp FILE FILE | Binary comparison, 0 equal, 1 different, 2 error |
| head [-N] FILE / tail [-N] FILE | First/last N lines, default 10 |
| grep TEXT FILE | Literal case-sensitive match, no regex; bounded lines |
| uniq [-c] FILE / sduniq [-c] FILE | Adjacent duplicates; one of -c/-d/-u |
| strings FILE | Printable runs of at least four characters |
| basename PATH [SUF] | Last path component; optional suffix |
| dirname PATH | Directory portion |
| sdcp SRC DST | Copy to a new file; refuses existing destination |
| sum [FILE ...] | Rotating checksum and block count; without file, interactive stdin |
| true / false | Return 0 / 1 |
| gbtop | Live task manager |
| hwtest / storcheck | Hardware/storage diagnostics; disposable saves |
| gsh | Native shell; use from recovery |
| sdhello / sdargs [ARG ...] | Native program and argument demonstrations |

Do not pass /dev/zero to utilities that read until EOF: it is infinite and can hang a cooperative task.

Other installed names are developer examples or internal diagnostic helpers; not all can run inside G-Shell. In particular, multi-bank and prelinked task demos (e.g. procdemo) require ROM recovery outside persistent background mode. See the [factory program catalog](PROGRAM-CATALOG.md) for all 64 names and [utility provenance](../c_sdk/PORTS.md) for differences from FUZIX.

## 11. Troubleshooting

| Symptom | What to do |
|---|---|
| Boots recovery instead of G-Shell | Check init.conf, ensure a compatible shell exists; remove invalid writable shadow; see section 8. |
| Native apps blocked | Factory mode or invalid journal; inspect and back up save, do not blindly reset. |
| Cannot launch | Check path/name, GBX compatibility, free task banks and workspace leases; reap completed jobs. Try standalone from recovery for multi-bank images. |
| Command not found | Check spelling and shell. ROM commands such as write and df require recovery. |
| File slots full | Directory record limit reached; back up and remove unused files. |
| Storage full or short write | Check df in recovery; preserve existing data and free space before retry. |
| Not writable text from edit | Check the path is a regular writable file, not a directory, ROM resource or virtual device. |
| Wrong save size / geometry mismatch | Preserve original save, initialize a disposable save with matching geometry. |
| Stack fault / Safe mode | The kernel abandoned active tasks. Unsaved work is lost. Back up the save, use the ROM prompt to inspect files and avoid relaunching the failing program. Use patch normal only after identifying the cause. |
| Stack fault! RESET | Timer detected an unsafe stack. The CPU stopped. Reset, hold B for recovery and preserve the save before further writes. An interrupted write may be incomplete. |
| Scheduler fault | GB/UNIX rejected inconsistent task state and returned to safe mode. Preserve the save and record the last program and actions. |
| Status 125 | Every live task was blocked. Check child waits and mailbox senders. |
| Worker appears stuck | A task may be blocked or interrupt delivery may be deferred. Try Start+Select for the foreground job, then the emergency break in section 6 if necessary. |
| No input response | Wait for the current operation; if truly hung, reset after backing up whenever possible, then hold B or factory chord. |
| Storage diagnostic FAIL | Photograph both trace pages and final hex status; retain ROM version, cart model, save geometry and reproduction steps. |

When reporting an issue, include exact ROM filename, hardware/emulator version, steps, screen photo and whether a fresh disposable save reproduces it. Do not publish private save contents unless you intend to share them.

## 12. Limits and further reading

Current alpha: 37-character command input, 32 output rows and 32 root-history entries, cooperative four-slot process model, 4 KiB single-bank children, 256-byte active stack reservation, finite GBUFS records and blocks. No preemptive task termination, hardware memory isolation, external keyboard/dock driver, window manager, network stack or native on-device compiler. Optical IR is experimental, not validated physical transfer. Ordinary writes are not fully crash-atomic. Backup before updates; cross-alpha compatibility is not guaranteed.

- [Documentation index](README.md) — current references, historical notes, and plans.
- [Architecture](ARCHITECTURE.md) — how the OS works.
- [Developer SDK](../c_sdk/README.md) — compile and install native apps.
- [Roadmap](ROADMAP.md) — planned capabilities and acceptance gates.
- [Hardware diagnostics](HARDWARE-TEST.md) — test procedure and report codes.

## Factory view and system updates (since 0.7.2.2)

GBUFS is the editable filesystem. It reads unchanged files directly from ROM, without consuming SRAM. Type `ls /rom` or `cd /rom/usr/bin` to browse the original factory files. `cat /rom/boot/version` always shows the ROM build's version. The view is read-only, including relative paths; it omits live virtual device/process contents. Normal paths such as /boot, /bin, /lib and /usr/bin can contain writable files.

To update an existing native component with a compatible GBX already staged in /home:

    install stage /usr/bin/gsh

The installer verifies the GBX header, file length, mode and bank layout; it consumes the stage only on successful atomic publication. The running executable is not modified. Restart or reboot to activate the new shell. For byte-for-byte data replacement, `install -r stage /boot/version` explicitly skips GBX validation. To copy the original file into writable storage, use `sdcp /rom/usr/bin/gsh stage`. A failed or refused publication preserves the staged source. Close descriptors, stop background jobs, and install without piping or redirection.

If an update fails, boot with the manual recovery chord, type `recovery` in the ROM monitor, and use `restore yes` to select the immutable factory G-Shell on the next boot. `reset erase` in verified recovery resets ALL writable files, settings and overlays, including invalid journals; `reset` alone displays a warning. It reboots to the original factory filesystem. It is not secure data erasure. Do not use it on a save you wish to retain.

Ordinary files are editable whether their bytes currently come from ROM or SRAM. For example, edit /boot/version or use echo updated > /boot/version. The read-only /rom/boot/version remains unchanged. Use rm PATH to delete (including hiding a factory file), rename PATH NAME to rename in the same directory, rmdir PATH to remove an empty directory, and restore PATH to recover the original factory path. Restore does not recursively reset children. A renamed factory file is copied to its new name; restoring the original does not delete that new file. Directory rename preserves children and their current-directory identity. The /home anchor and live virtual nodes cannot be removed. Stop background jobs before namespace changes. Ordinary byte writes and appends are not yet guaranteed atomic across power loss.
