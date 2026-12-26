<p align="center">
  <img src="docs/assets/tanux-logo.png" alt="TanuX — copper leaf and navy wordmark" width="620">
</p>

# TanuX

**One OS. Many Machines.**

A small, native, Unix-inspired operating system from [Retro Code Ramen](https://retrocodera.men/), my workshop for computers from timelines that never quite happened. It runs on a **Game Boy Color** and boots on a **32-bit x86 PC** from a 1.44 MB floppy, and both editions run the same shell and the same programs, built from the same C source.

[Download TanuX v0.7.4.3](https://github.com/RetroCodeRamen/tanux/releases/tag/v0.7.4.3) · [User manual](docs/USER-MANUAL.md) · [PC manual](x86/docs/USER-MANUAL.md) · [Documentation](docs/README.md) · [Roadmap](docs/ROADMAP.md) · [Develop applications](c_sdk/README.md)

> [!WARNING]
> **TanuX is not stable — yet.** I'm still building the contract for this OS. System calls, executable and file formats, the SDK, the filesystem layout, the shell and the PC edition's interfaces are all still being designed, and anything and everything is up for change at any time. At this point I'd consider TanuX too unstable for anyone to take seriously as a platform. Try it, poke at it and have fun with it, but don't build anything you depend on against it until 1.0.

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/tanux/splash.png" alt="TanuX Game Boy Color boot screen: navy ring and wordmark with a copper leaf" width="320"><br>Game Boy Color</td>
    <td align="center"><img src="docs/screenshots/pc/splash.png" alt="TanuX PC boot screen: navy ring and wordmark with a copper leaf, PRESS ANY KEY" width="400"><br>PC (32-bit x86)</td>
  </tr>
</table>

## Where things stand

| Edition | Status |
| --- | --- |
| **Game Boy Color** (SM83) | Alpha. A real kernel, filesystem, processes and signals, G-Shell, and a pointer-driven desktop (Desk) with Files, Paint, Notes, an editor, GBTop and the GBUI toolkit. 69 native programs ship in ROM. Runs on real hardware from a flashcart. |
| **PC** (32-bit x86, BIOS) | Experimental, catching up fast. Boots from a floppy into protected mode with ring-3 processes, preemptive scheduling, signals and jobs, and runs **the same G-Shell and command-line programs as the Game Boy**, compiled unchanged from the shared C sources. Since 0.7.4.3 it also runs **the same desktop**: Desk, Files, Notes and Paint at 640 × 480 with a mouse. Files are saved to the floppy at a clean shutdown. Verified in QEMU; the last build confirmed on a real ThinkPad 380ED is older (P4b3c) and has no graphics. |

The two editions are built side by side against a written [contract](docs/contract/CONTRACT.md): shared names, messages, formats and behaviour, with the Game Boy as the reference and every PC difference recorded in [PLATFORM-DIFFERENCES](x86/docs/PLATFORM-DIFFERENCES.md). The [GUI guide](docs/contract/GUI-GUIDE.md) does the same for the desktop: one palette, one look, scaled to each machine.

## A little computer with bigger ideas

This started with [PocketDesk 98](https://github.com/RetroCodeRamen/PocketDesk98), my attempt to squeeze the comforts of a late-'90s desktop into 160 × 144 pixels. PocketDesk is a desktop simulator, exactly as intended. Somewhere between the Start menu and the notepad, though, I wondered what it would take to build a real operating system for the Game Boy Color.

Not a collection of built-in applications pretending to be a computer. A kernel, a filesystem, system calls, processes, and programs you can compile and install independently of the OS.

Naturally, the sensible thing to do was start another operating system.

That system was **GB/UNIX**, an original native SM83 OS inspired by Unix and projects such as [FUZIX](https://github.com/EtchedPixels/FUZIX). It was never a port of Linux or the FUZIX kernel, nor a Unix-certified system. As the kernel grew and a native 32-bit x86 edition began, the name stopped fitting the whole project.

**Enter TanuX.** Same project, bigger ambition. The name draws on the tanuki behind Retro Code Ramen: a nod to transformation, curiosity and machines that turn out to be more capable than they look. The copper leaf and mountain-navy wordmark are a little love letter to the computer makers of the 1980s and 1990s.

The Game Boy remains the original target, not an abandoned experiment; the PC is a second, independently bootable target. A real PC is vastly different from a Game Boy, and TanuX respects the differences rather than pretending they are the same machine. Source-portable applications come first: the PC builds the Game Boy's `c_sdk/` programs unchanged through a thin SDK shim. Running Game Boy GBX binaries on x86 would need a compatibility layer, which is a separate, later idea.

## The PC edition

In 0.7.4, a few days ago, the PC image printed a banner and offered four commands. Now it boots to the TanuX splash, starts G-Shell, and has a desktop. Type `desk`: it is the Game Boy's Desk, built from the same source and drawn at 3× on a 640 × 480 screen, with a PS/2 mouse or the arrow keys. Files, Notes, Paint and GBTop open from it. A clean `shutdown` or `reboot` saves your files to the TanuX floppy, and the next start loads them.

The shell runs the shared userland: `ls`, `cat`, `grep`, `head`, `tail`, `wc`, `sort`, `uniq`, `sum`, `strings`, `cmp`, the editor, the `pg` pager, scripts, `<`, `>` and `>>`, two-program pipes, background jobs and `kill`. Configuration lives in `/etc`, the manual is on the disk, and the Game Boy buttons map to the keyboard (Enter = A, Esc = B, Ctrl = Start, Alt = Select) for the shared Game Boy programs. `hwtest` tests the machine you are on.

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/pc/desk.png" alt="Desk on the PC: landscape and the Paint, Notes and Tasks icons at 640 by 480" width="400"><br>Desk</td>
    <td align="center"><img src="docs/screenshots/pc/files.png" alt="Files on the PC listing the programs in /usr/bin" width="400"><br>Files</td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/pc/gshell.png" alt="G-Shell on the PC listing its built-in commands" width="400"><br>G-Shell's built-in commands</td>
    <td align="center"><img src="docs/screenshots/pc/programs.png" alt="ls /usr/bin on the PC listing native programs and their sizes" width="400"><br>Native programs in <code>/usr/bin</code></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/pc/files-etc.png" alt="G-Shell on the PC: cat the message of the day, list /etc, write and read a file" width="400"><br>Files, <code>/etc</code> and redirection</td>
    <td align="center"><img src="docs/screenshots/pc/text-tools.png" alt="wc, grep, sort, tail and sum on the PC" width="400"><br>Shared text tools</td>
  </tr>
  <tr>
    <td align="center" colspan="2"><img src="docs/screenshots/pc/manual-pager.png" alt="The PC manual open in the pg pager" width="400"><br>The on-disk manual in <code>pg</code></td>
  </tr>
</table>

<sub>Captured in QEMU: Desk and Files at 640 × 480 from this release (P4f3); the 640 × 400 boot splash and the 720 × 400 text screens from an earlier build (P4c2j).</sub>

Next on the PC: Ctrl+C for running programs and the rest of job control, then a parity sweep that brings both editions to the same level, and then the serial console. After that come native-resolution modes, live floppy writes and a hard-disk install.

## The Game Boy edition

**TanuX 0.7.4** introduced [GBUI, the native desktop toolkit](docs/GBUI.md): full-screen windows, title bars, menus, modal dialogs and text entry. **0.7.4.1** ([release notes](docs/RELEASE-NOTES-0.7.4.1.md)) added the graphical Notes editor, save feedback in Desk and Files, and File tools > New picture. **0.7.4.2** ([release notes](docs/RELEASE-NOTES-0.7.4.2.md)) added whole-file `cat`, keyboard-first input with typed text entry (ready for the planned dock keyboard), a terminal-size API shared with the PC, the GUI guide's palette across the desktop apps, the mountain-navy boot splash, a G-Shell prompt that follows `cd`, `ls` in columns, and the PC's `pg`, `reboot` and `shutdown`. **0.7.4.3** ([release notes](docs/RELEASE-NOTES-0.7.4.3.md)) is mainly a PC release; on the Game Boy the welcome line and the editor title now say TanuX.

Type `desk` in G-Shell, choose Places and Home. Files offers Tools for creating, renaming, deleting and copying; previews offer Edit, Run or Paint. The D-pad moves the pointer and A clicks. Choose **System → Exit to shell** to leave Desk.

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/0.7.4/desk.png" alt="Desk with landscape and three app icons" width="320"><br>Desk</td>
    <td align="center"><img src="docs/screenshots/0.7.4/paint.png" alt="Paint with a four-tone face and live preview" width="320"><br>Paint</td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/0.7.4/files.png" alt="Files graphical browser" width="320"><br>Files browser</td>
    <td align="center"><img src="docs/screenshots/0.7.1/gbtop.png" alt="GBTop process monitor" width="320"><br>GBTop process monitor</td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/0.7.4/guidemo.png" alt="Native GBUI demo with modal message" width="320"><br>GBUI toolkit demo</td>
    <td align="center"><img src="docs/screenshots/0.7.4/file-tools-modal.png" alt="File tools with delete confirmation" width="320"><br>File operations</td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/0.6.0/editor.png" alt="Native text editor" width="320"><br>Native editor</td>
    <td align="center"><img src="docs/screenshots/0.7.1/hwtest.png" alt="Integrated hardware self-test" width="320"><br>Hardware diagnostics</td>
  </tr>
</table>

<sub>Actual 160 × 144 LCD frames captured in PyBoy. See the [full screenshot archive](docs/screenshots).</sub>

| Component | Current capabilities |
| --- | --- |
| Kernel | Native system calls, GBX executable loader, banked code and data, relocatable and segmented executables. |
| Processes | Nine process descriptors, bounded preemption for applications, background jobs, parent/child wait and exit status, byte-mailbox IPC, and signals (`kill -INT`, `-TERM`, `-KILL`). |
| Shell | G-Shell, a separate replaceable program: PATH lookup, scripts, [native byte pipes and redirection](docs/STREAMS.md) (`echo hello \| wc`), `jobs` and `kill`. |
| Desktop | Desk, Files, file preview, Paint, Notes, the editor and GBTop, each an independent native program, on the GBUI toolkit. |
| Storage | [GBUFS](docs/GBUFS.md): a hierarchical filesystem over read-only ROM and writable SRAM, with journaled writes, revision history, rollback and factory recovery. This is the shipping v10 format; the [V11 architecture](docs/ARCHITECTURE-V11.md) document describes a proposed redesign that has not shipped. |
| Recovery | The TanuX boot screen, [supervised restart](docs/INIT.md), automatic fallback to a verified recovery program, and a key combination for full factory recovery. |
| Devices | Live `/proc`, null and zero devices, and experimental infrared file transfer. |
| Development | SDCC SM83 toolchain, partial libc and POSIX-style I/O, and an experimental host C-subset compiler. |

Native code is trusted, and the Game Boy has no memory protection. It's 1998 in there. See [development state](docs/DEVELOPMENT_STATE.md), [V11 architecture](docs/ARCHITECTURE-V11.md), [signals](docs/M4A-SIGNALS.md) and [supervision](docs/M4B-SUPERVISION.md) for the details.

**Alpha policy:** until 1.0 there are no guarantees of backward compatibility or save preservation between builds. Use matching release components and a fresh save when told to.

## Built carefully

Every step on both editions goes through a written task, an independent code review and a full test gate before it is committed, and releases are rebuilt from clean to prove the output is byte-identical. The [0.7.4 qualification](docs/QUALIFICATION-0.7.4.md) passed 123 of 124 modules on the first full run (the one failure was the test pressing A too early), and all 64 factory programs rebuilt byte-for-byte. The PC is tested headless in QEMU on every step, with a serial transcript and screen captures, and then on real hardware.

## Run the Game Boy alpha

TanuX 0.7.4.3 targets the **Game Boy Color**, in CGB mode, with a non-rumble MBC5 cartridge supporting battery-backed SRAM. It also runs in a compatible emulator.

| Download | When to use it |
| --- | --- |
| [Hardware kit](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/gbunix-0.7.4.3-hardware.zip) | Isolated 32 and 128 KiB test pairs, instructions and offline save reader. |
| [Standard ROM](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/gbunix-0.7.4.3.gbc) | Default 128 KiB SRAM header; detects supported smaller mappings at boot. |
| [32 KiB ROM](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/gbunix-0.7.4.3-32k.gbc) | Flashcarts that require a 32 KiB save header. |
| [Desk GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/desk-0.7.4.3.gbx) | Desktop for the matching pointer-enabled kernel. |
| [Files GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/files-0.7.4.3.gbx) | Graphical browser and picker; use with fileview. |
| [File preview GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/fileview-0.7.4.3.gbx) | Native Files preview/action helper. |
| [Paint GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/paint-0.7.4.3.gbx) | Native 16 × 16 icon editor. |
| [Editor GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/edit-0.7.4.3.gbx) | Journaled text editor for this kernel. |
| [Installer GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/install-0.7.4.3.gbx) | Validates a staged GBX and publishes it to the canonical path. |
| [Recovery GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/recovery-0.7.4.3.gbx) | Compact factory recovery for this kernel; the trusted copy is already mounted in ROM. |
| [G-Shell GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/gsh-0.7.4.3.gbx) | Use with the matching kernel and /usr/bin/sh. Older writable overlays can hide updated programs. |
| [Script runner GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/sh-0.7.4.3.gbx) | Native script and pipeline runner. |
| [GBTop GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/gbtop-0.7.4.3.gbx) | Native live monitor and launcher, for the matching 0.7.4.3 kernel. |
| [Demo save](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/gbunix-0.7.4.3-demo.sav) | Optional sample files, for full 128 KiB geometry only. |
| [All factory GBX executables](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/gbunix-0.7.4.3-gbx.zip) | 69 applications plus the factory hook, independently packaged. |
| [SHA-256 checksums](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/gbunix-0.7.4.3-SHA256SUMS.txt) | Verify the downloaded release assets. |
| [PC P4f3 floppy image](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/tanux-pc-p4f3-0.7.4.3.img) | Experimental 1.44 MB BIOS image, QEMU verified; Desk, mouse, and files saved to the floppy at shutdown. No hard disk support yet. See the release notes for writing it to a floppy. |

All factory programs are already in the ROM. A fresh save is enough to get started. To use the demo save in an emulator, close it and place a copy beside the standard ROM, renamed to match its battery-save naming convention (often gbunix-0.7.4.3.sav).

Back up existing saves. Use a fresh save for a different SRAM geometry and do not reuse old emulator save states. A mismatched signed filesystem is refused rather than silently reformatted.

### G-Shell

Press and release A at the startup screen; G-Shell then launches automatically. From the ROM recovery prompt, type `gsh` (or `/usr/bin/gsh`) and press Start. Use `help`, `pwd`, `cd`, `ls`, `mkdir`, `cat`, `echo`, `clear`, `status`, `jobs`, `wait PID`, and `exit`. Bare external commands try `/usr/local/bin` then `/usr/bin`; explicit paths also work. Use `command &` for an argument-free background job. B + Start exits on EOF. The 37-byte line limit, whitespace-only argument splitting, and per-command scroll buffer are current alpha restrictions. Foreground expressions support two programs and file redirects. Quoting and environment expansion remain future work.

The factory G-Shell is a flag-3 leader. Native install STAGE TARGET atomically replaces an existing component; /rom is the read-only original factory view. Install alternatives into /usr/local/bin and choose their explicit path in /etc/init.conf using the native editor or offline import. Default init follows the editable /usr/bin/gsh; choose shell=factory to bypass shadows. With a matching development save and the standalone release GBX:

```sh
python3 -m tools.save_tool import old.sav gsh-0.7.4.gbx gsh new.sav --local-bin
```

The import creates a new save and refuses to overwrite an existing output. Use programs and kernel from the same release: a program built for an unsupported system-call ABI is refused when it starts.

### Boot configuration and recovery

A failed configured boot, interrupted startup or explicitly requested recovery automatically launches the verified factory-only recovery GBX. Use `exit` from G-Shell to enter the ROM monitor, then `recovery` to launch it manually. `restore yes` resets the configuration to factory G-Shell; `reboot yes` applies it without erasing files, and `exit` returns to the monitor. To select a different installed shell, enter `cd /etc`, then `write init.conf shell=/usr/bin/alt`. Use `write init.conf shell=recovery` from /etc to boot recovery by default. Remove the configuration with `rm /etc/init.conf` to restore G-Shell startup. Hold B at power-on for one-boot recovery, or Start + Select for factory mode. No dock driver yet; handheld input remains available.

### First commands in ROM recovery

```sh
help
ls /
ls /usr/bin
df
cat /proc/meminfo
pages
gbtop
edit notes.txt
```

With the demo save, try `wc sample.txt`, `uniq -c repeat.txt` or `sdcp sample.txt copy.txt`. For interactive text input, try `capture notes`, enter a few lines, and finish with B + Start.

From G-Shell, start a background worker:

```sh
topworker &
jobs
gbtop
```

Press B to leave GBTop; the worker continues while G-Shell waits for input, until the job or shell exits. In ROM recovery, use bg /usr/bin/topworker, gbtop, kill 2 or bgstop. Select a permitted job and press Select, then A to terminate it. Nested GBTop can terminate direct G-Shell sibling background jobs but not its shell or itself. Press A without a kill confirmation to enter an executable path and optional arguments, e.g. /usr/bin/sdargs alpha beta. START submits; B+START cancels the input. A completed child returns to the monitor with its exit status. If the killed job occupied the last available slot, return to G-Shell and wait for the job before relaunching.

There is something wonderfully unnecessary about running a process monitor on a Game Boy. That's rather the point.

### Controls

| Button | Shell function |
| --- | --- |
| D-pad | Navigate the on-screen keyboard |
| A / B | Insert / delete character |
| Start | Submit command or input line |
| Select | Switch keyboard page |
| B + Select | Clear command |
| B + Up / Down | Scroll current command output |
| B + Start | EOF during application line input |
| Start + Select at boot | Immutable factory recovery |

The shell accepts up to 37 characters per command. The root console retains 32 history entries. External keyboard input remains planned.

## Run the PC edition

Download the [PC floppy image](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.3/tanux-pc-p4f3-0.7.4.3.img) from the latest release. It is a 1,474,560-byte BIOS boot floppy.

```sh
qemu-system-i386 -machine pc -cpu pentium -m 32 -drive file=tanux-pc-p4f3-0.7.4.3.img,format=raw,if=floppy -boot a
```

On real hardware, write it to a 1.44 MB floppy and boot from it (the release notes show how). Use a spare floppy, not your only copy: TanuX writes your files back to it at shutdown, and that has been tested only in QEMU. Leave it in the drive and not write-protected, and leave TanuX with `shutdown` or `reboot`; if you just switch off, changes since the start are lost. Don't install it to a hard drive: there's no hard disk support yet. At the splash press any key, then try `desk`, `help`, `ls /usr/bin`, `cat motd.txt`, `pg MANUAL.TXT`, `wc MANUAL.TXT` and `shutdown`.

## Every Game Boy byte has a job

Some of those bytes have two jobs and would probably like a union.

| Resource | Current budget |
| --- | --- |
| CPU | Native SM83, normal-speed CGB |
| Display | 160 × 144 pixels; 16 KiB VRAM |
| Cartridge ROM | 256 KiB, 16 banks; MBC5 supports up to 8 MiB |
| Working RAM | 32 KiB total, including kernel and application banks |
| Cartridge SRAM | Supported detected capacities: 8, 32, 64 or 128 KiB |
| Native program size | Up to six 4 KiB banks, not a flat 24 KiB address space |

GBUFS v10 reserves the first SRAM bank for metadata, with 112 writable records and inline files of up to 47 bytes. At 32 KiB SRAM it exposes 48 data blocks (24,192 bytes of block payload); at 128 KiB it exposes 240 blocks (120,960 bytes). Ordinary files are capped at 65,520 bytes, subject to available capacity.

The ROM header cannot conjure extra RAM out of a cartridge. Run `df` to see the detected filesystem capacity. See [SRAM geometry](docs/SRAM-GEOMETRY.md), [memory ownership](docs/MEMORY.md) and the [resource report](docs/RESOURCE-REPORT.json).

## Build and write Game Boy programs

Python 3 is enough to rebuild the ROM and sample saves using the tracked factory binaries. The kernel uses its own deterministic SM83 emitter; no external assembler is required.

```sh
python3 build.py
python3 -m tools.make_demo_save
```

For independent C applications, the verified desktop toolchain is SDCC 4.6.2 with SM83 support. The freestanding runtime supplies console and file I/O, strings, FILE streams and formatting. It is not a complete ISO C or POSIX environment.

Save this as hello.c:

```c
#include <stdio.h>

int main(void) {
    puts("Hello from a Game Boy.");
    return 0;
}
```

From the repository root:

```sh
python3 -m c_sdk.sdcc_build hello.c hello.gbx --sdcc /path/to/sdcc
python3 -m tools.save_tool import dist/gbunix-0.7.4.3-demo.sav hello.gbx myhello new.sav --local-bin
```

Close the emulator, install new.sav under the standard ROM's battery-save filename, then boot and run `myhello`. The program is native machine code loaded by the OS, with no kernel rebuild.

See the [C SDK guide](c_sdk/README.md) for rebuilding factory applications, the experimental Python-based C compiler and runtime constraints. [Utility provenance](c_sdk/PORTS.md) distinguishes adapted FUZIX code from original implementations.

## Where this is going

I want the Game Boy edition to feel less like a ROM that happens to have a shell and more like a little computer that happens to have a cartridge slot. And I want the PC edition to feel like the operating system that might have shipped on a beige computer from the same era. Different hardware, same curious spirit.

| Milestone | Direction |
| --- | --- |
| 0.7.4.x | Parity: the PC catches up with 640 × 480 graphics, mouse, GBUI and **Desk on the PC**, then Paint, Files, pipes and job control, while the Game Boy pauses new features. From then on both editions move in step, with one version number that means the same thing on each. |
| 0.7.5 | Desktop polish on both editions, Game Boy file and script utilities, shell scripting, app registration, then the PC serial console and `hwinfo`. |
| 0.8 | Hardware control: link port, programmable IR, wireless GBC-to-GBC transfers and the optional ESP32-based GB Dock with a real keyboard. On the PC: native-resolution Compact mode and live floppy writes. |
| 0.9 | **Assemble on the device:** edit, assemble and run a single-file native program on the Game Boy, offline. On the PC: a FAT32 hard-disk install. |
| 0.10 | **Link on the device:** object files, a small library and multi-file programs. |
| 0.11 | **A scripting language:** one small interpreter, chosen after measuring a Lua subset against structured BASIC. |
| 0.12 | **C on the device:** a restricted C compiler built on the assembler and linker. |
| 1.0 | Stable offline operating system and native development workflow on both editions, the optional dock, hardware validation and a compatibility review. |

The [agreed design direction](docs/DESIGN-DIRECTION.md) keeps TanuX Unix-inspired, with a native core, G-Shell automation, an approachable userspace scripting language (Lua preferred; structured BASIC fallback), and genuine native assembly/C development. Desk remains an original early GNOME 2-inspired, pointer-driven desktop with intentional System → Exit to shell, full-screen apps and lightweight controls rather than a general window compositor. Phase 1 is shipped; further consolidation and the interpreter remain planned.

The planned **GB Dock** will provide external keyboard and mouse input, extra storage and network offload through the link port. Connecting a physical keyboard should reclaim the screen space used by the on-screen keyboard and free the Game Boy buttons for application shortcuts. Docked arrow keys should recall commands, with separate scrollback controls. Disconnecting the keyboard should restore handheld controls.

The dock is a 1.0 release goal, not a requirement to run the Game Boy edition. The handheld must be able to edit, compile, link, save and execute native programs without a PC, network or dock. Programmable use of the built-in IR port and wireless file exchange are also planned. Custom cartridges and flashcart firmware research can wait.

In parallel, the [native PC track](docs/PORTABILITY-PC-DOCK.md) targets BIOS-bootable i386, VGA and serial, protected-mode processes and a scalable filesystem with equivalent logical semantics, followed by a shared application SDK and desktop. The GB Dock remains an optional path between the handheld, vintage PC and authorized serial-console equipment.

Until 1.0, the ABI, filesystem and internal layout are free to change. Historical release tags keep the corresponding source and binaries together.

## Project layout

| Location | Purpose |
| --- | --- |
| kernel/ | Game Boy ROM emitter and kernel components |
| dist/ | ROMs, sample saves and build manifests |
| apps/ | Factory GBX binaries |
| c_sdk/ | C compiler, runtime and application sources |
| tests/ | Regression tests and instruction harness |
| tools/ | Build, diagnostics and reporting utilities |
| docs/ | Architecture, artwork and screenshot archive |
| x86/ | The PC edition: kernel, SDK shim, tests and PC documentation |
| docs/contract/ | The contract and GUI guide shared by both editions |

See the [test guide](tests/README.md) for commands and dependencies.

## Testing and technical documentation

The [Desk report](docs/DESK.md) covers regression tests, performance and both SRAM profiles. The owner reported a successful pre-graphics handheld test. Physical verification of this graphics build and optical IR remains open.

Run `hwtest` or `storcheck` on a fresh disposable save to investigate cartridge behavior. These diagnostics may create scratch files. Ordinary file writes are not fully power-loss safe, and the raw IR timing has not been physically validated.

| Reference | What it covers |
| --- | --- |
| [Development state](docs/DEVELOPMENT_STATE.md) / [Roadmap](docs/ROADMAP.md) | Current work and upcoming milestones |
| [Structural audit](docs/STRUCTURAL-AUDIT.md) | Component boundaries and remaining coupling |
| [ABI](docs/ABI.md) / [C SDK](c_sdk/README.md) | System calls, executable format and application development |
| [GBUFS](docs/GBUFS.md) | Filesystem format, allocation and recovery |
| [Resource plan](docs/RESOURCE-PLAN.md) | Hardware ownership and resource budgets |
| [Agreed design direction](docs/DESIGN-DIRECTION.md) | Kernel consolidation, input/storage/UI direction and acceptance gates |
| [Native toolchain plan](docs/NATIVE-TOOLCHAIN.md) | On-device native programming and interpreted language feasibility |
| [Hardware test](docs/HARDWARE-TEST.md) / [Storage trace](docs/STORAGE-TRACE.md) | On-device diagnostics |
| [Test results](docs/TEST-RESULTS.txt) | Recorded verification and limitations |

---

Built because the computer that could have been is sometimes more interesting than the one that actually was.

**TanuX** — One OS. Many Machines.

[Retro Code Ramen](https://retrocodera.men/) 🍜
