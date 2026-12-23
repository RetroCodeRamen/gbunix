<p align="center">
  <img src="docs/assets/tanux-logo.png" alt="TanuX — copper leaf and forest-green wordmark" width="620">
</p>

# TanuX

**One OS. Many Machines.**

A small, native, Unix-inspired operating system from [Retro Code Ramen](https://retrocodera.men/), my workshop for computers from timelines that never quite happened.

[Download TanuX v0.7.4.1](https://github.com/RetroCodeRamen/tanux/releases/tag/v0.7.4.1) · [User manual](docs/USER-MANUAL.md) · [Documentation](docs/README.md) · [Roadmap](docs/ROADMAP.md) · [Develop applications](c_sdk/README.md)

> [!WARNING]
> **TanuX is not stable — yet.** I'm still building the contract for this OS. System calls, executable and file formats, the SDK, the filesystem layout, the shell and the PC edition's interfaces are all still being designed, and anything and everything is up for change at any time. At this point I'd consider TanuX too unstable for anyone to take seriously as a platform. Try it, poke at it and have fun with it, but don't build anything you depend on against it until 1.0.

## A little computer with bigger ideas

This started with [PocketDesk 98](https://github.com/RetroCodeRamen/PocketDesk98), my attempt to squeeze the comforts of a late-'90s desktop into 160 × 144 pixels. PocketDesk is a desktop simulator, exactly as intended. Somewhere between the Start menu and the notepad, though, I wondered what it would take to build a real operating system for the Game Boy Color.

Not a collection of built-in applications pretending to be a computer. A kernel, a filesystem, system calls, processes, and programs you can compile and install independently of the OS.

Naturally, the sensible thing to do was start another operating system.

That system was **GB/UNIX**, an original native SM83 OS inspired by Unix and projects such as [FUZIX](https://github.com/EtchedPixels/FUZIX). It was never a port of Linux or the FUZIX kernel, nor a Unix-certified system. The name captured its origins: a Unix-inspired tiny computer on a cartridge. As the kernel grew and work on a native 32-bit x86 edition began, the name stopped fitting the whole project.

**Enter TanuX.** Same project, bigger ambition. The name draws on the tanuki behind Retro Code Ramen: a nod to transformation, curiosity and machines that turn out to be more capable than they look. The copper leaf and forest-green wordmark are a little love letter to the computer makers of the 1980s and 1990s.

I'm building a family of native operating-system targets that share application-facing semantics and, where practical, source code and documents. The Game Boy remains the original target, not an abandoned experiment; the PC edition is a second, independently bootable target. A real 32-bit x86 PC is vastly different from a Game Boy, and TanuX should respect the differences rather than pretend they are the same machine. Source-portable applications come first; running existing SM83 GBX executables on x86 would require a compatibility environment, a separate future milestone.

| Target | Status |
| --- | --- |
| Game Boy Color (SM83) | Native OS with published alpha ROMs; ongoing kernel, GUI and hardware qualification work. |
| PC (32-bit x86, BIOS) | Experimental P4c2c BIOS floppy image: G-Shell and the shared command-line programs, user processes, preemptive scheduling, signals and writable RAM files. QEMU verified; the earlier P4b3c image was validated on a real ThinkPad 380ED. |

See the [PC and Dock roadmap](docs/PORTABILITY-PC-DOCK.md), [desktop workstation vision](docs/DESKTOP-VISION.md) and [long-term application ecosystem](docs/LONG-TERM-APPLICATIONS.md). G-Shell, GBUI, GBX, GBUFS and the historical release names remain useful identifiers; the brand change does not retroactively rename old artifacts or promise binary compatibility.

**Alpha policy:** until version 1.0 there are no guarantees of backward compatibility or cross-build save preservation. File formats, APIs and executables may change; use matching release components and a fresh save when instructed. GBUFS is the normal editable filesystem, with factory-backed overlays, a read-only /rom view and deliberate recovery. The emulator is a development tool, not part of the native OS.

## The Game Boy edition: released and in development

**Alpha 0.7.3** pivots to the native desktop: [Files, previews, reusable UI controls and file picker](docs/DESKTOP-0.7.3.md) run as independently compiled native applications. Type `desk` in G-Shell, choose Places, and click Home, Programs or Processes. Navigate folders, select Open to preview a file, and explicitly choose Edit or Run when available. D-pad controls the pointer; A clicks. B on the bare desktop does not exit: choose **System → Exit to shell**. The [unified input contract](docs/INPUT.md), [durable writes](docs/BLOCK-DURABILITY.md), [editable GBUFS overlays](docs/OVERLAY-LIFECYCLE.md), read-only /rom, in-cart component publication and deliberate factory reset remain intact. Kernel development remains open as we prioritize the desktop.

**TanuX 0.7.4 alpha** introduces [GBUI, the native desktop toolkit](docs/GBUI.md): standardized full-screen windows, title bars, bounded menus, modal dialogs and unified text entry. Type desk in G-Shell, choose Places and Home. Files now offers Tools for creating files/folders, renaming, deleting and staged copying; preview offers Edit, Run or Paint as appropriate. Try guidemo for the independent toolkit example. D-pad moves the pointer; A clicks. Choose **System → Exit to shell** to leave Desk. Writable GBUFS overlays, original read-only /rom, in-cart component publication and deliberate factory reset remain intact. Kernel development remains open as desktop requirements justify it.

**TanuX 0.7.4.1** ([release notes](docs/RELEASE-NOTES-0.7.4.1.md)) adds the graphical Notes editor, Desk and Files save feedback and File tools > New picture on the Game Boy, and brings the PC edition from P2a to P4c2c: the same G-Shell and command-line programs, user processes, preemptive scheduling, signals and background jobs, and writable files in RAM.

G-Shell supports [scripts, native byte pipes and file redirection](docs/STREAMS.md). Try `echo hello | wc` on a new save. On the demo save try `sh demo.sh` or `sort repeat.txt | uniq > unique.txt`. See [benchmarks and tests](docs/STREAM-RESULTS.md).

[Supervised restart and recovery](docs/INIT.md) remain available. Run `restart` to reread the boot configuration or `restart /usr/bin/alt` to try an installed shell once. Both end the current session and its jobs. GBTop can request a confirmed restart by selecting PID 1. Use the matching ROM for both programs. Physical validation is pending.

| Component | Current capabilities |
| --- | --- |
| Kernel and applications | Native system calls, GBX executable loader, banked code and data; 64 factory executables in ROM under /usr/bin. |
| Shell | Independent G-Shell native executable; verified native recovery plus the ROM repair monitor; local-first PATH lookup, joypad keyboard and 32-line per-command output buffer. |
| Processes | Nine logical process descriptors with bank-dependent residency, bounded application preemption, background jobs, timed sleep, blocking receive, parent/child relationships, foreground execution with arguments, exit status, terminal ownership handoff and byte-mailbox IPC. |
| Storage | [GBUFS](docs/GBUFS.md), a hierarchical filesystem combining immutable ROM resources and writable SRAM; binary files, inline data, chained blocks and journaled file publication, replacement and bounded ordinary writes. |
| Recovery | Writable overlays for supported system resources, revision history, rollback and immutable factory recovery. |
| Display | Full-screen text and graphics, eight CGB palettes, per-cell color, shared button/keyboard/pointer events and small native UI libraries. |
| Development | Host-side SDCC SM83 toolchain, partial libc and POSIX-style I/O, experimental host C-subset compiler. |
| Utilities | Native text editor, GBTop process monitor, file utilities and selected FUZIX adaptations. |
| Devices | Live /proc resource and process views, null/zero devices, experimental 255-byte infrared file transfer (digital loopback tested). |

The table describes TanuX 0.7.4 (the historical GB/UNIX 0.7.3 alpha ships 61 factory executables). Native code is trusted and the Game Boy has no hardware memory protection. G-Shell is independently executable; normal boot displays the TanuX leaf screen, then a fresh A press and release starts G-Shell.

## Under the hood: V11 foundations

The V11 Game Boy foundations now ship in this alpha. The historical M4a checkpoint added generation-checked process signals, opt-in polled catching, and the following foundations:

- Nine process descriptors, relocatable and segmented executable images, pinned stack contexts, bounded timer-driven application preemption and process accounting.
- Explicit SRAM backing plus opt-in automatic backing, with G-Shell job visibility and exact-range restore.
- Protected root identity, wait/exit status, orphan cleanup and default actions for SIGINT, SIGTERM and SIGKILL.
- 117/117 regression modules and 76/76 independently rebuilt artifacts matched, with 106 system-call slots and 64 compiled factory executables at M4a. These are historical checkpoint measurements; ABI 6 and M4b are included in this release.
- Physical Game Boy validation is still pending for this development line.

M4b, builds on system-call ABI 6. It makes those signals usable from userspace. G-Shell gains `kill [-INT|-TERM|-KILL|-0] PID`: the generation is checked in the same call, the kernel decides authority, and plain kill is the uncatchable force-stop. `jobs` shows exit statuses and pending signals. GBTop marks pending and catching processes and keeps its forced kill. There is no kernel change. Focused tests pass on both cartridge profiles; see the complete release qualification below. Physical testing is pending. See [M4b supervision](docs/M4B-SUPERVISION.md).

The first TanuX release includes the [TanuX boot splash](docs/TANUX-SPLASH.md): press and release A to continue; recovery key combinations bypass it.

<p align="center">
  <img src="docs/screenshots/tanux/splash.png" alt="Actual TanuX Game Boy Color startup screen showing the copper leaf and PRESS A TO START" width="480">
  <br><em>Actual 160 × 144 Game Boy Color LCD frame captured in PyBoy.</em>
</p>

[Release qualification](docs/QUALIFICATION-0.7.4.md): 123 of 124 modules passed the original full run; the sole timing-test correction passed on both SRAM profiles without changing the ROM. All 64 factory executables and 71 compared files were byte-identical on a clean rebuild. The independent PC P2a image also matched and passed QEMU. Physical hardware validation remains pending.

See [development state](docs/DEVELOPMENT_STATE.md), [V11 architecture](docs/ARCHITECTURE-V11.md) [M4a signals](docs/M4A-SIGNALS.md) and [M4b supervision](docs/M4B-SUPERVISION.md) for the details. Later experimental checkpoints are not included in this release.

The Game Boy is still doing a frankly unreasonable amount of work. On the PC side, we are going to find out what the same idea looks like with a few more bytes to spare.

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

Actual 160 × 144 LCD frames captured in PyBoy from 0.6.0, 0.7.1 and the 0.7.4 release. See the [full screenshot archive](docs/screenshots).

## Run the Game Boy alpha

TanuX 0.7.4.1 targets the **Game Boy Color**, in CGB mode, with a non-rumble MBC5 cartridge supporting battery-backed SRAM. It also runs in a compatible emulator.

| Download | When to use it |
| --- | --- |
| [Hardware kit](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/gbunix-0.7.4.1-hardware.zip) | Isolated 32 and 128 KiB test pairs, instructions and offline save reader. |
| [Standard ROM](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/gbunix-0.7.4.1.gbc) | Default 128 KiB SRAM header; detects supported smaller mappings at boot. |
| [32 KiB ROM](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/gbunix-0.7.4.1-32k.gbc) | Flashcarts that require a 32 KiB save header. |
| [Desk GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/desk-0.7.4.1.gbx) | Desktop for the matching pointer-enabled kernel. |
| [Files GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/files-0.7.4.1.gbx) | Graphical browser and picker; use with fileview. |
| [File preview GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/fileview-0.7.4.1.gbx) | Native Files preview/action helper. |
| [Paint GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/paint-0.7.4.1.gbx) | Native 16 × 16 icon editor. |
| [Editor GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/edit-0.7.4.1.gbx) | Journaled text editor for this kernel. |
| [Installer GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/install-0.7.4.1.gbx) | Validates a staged GBX and publishes it to the canonical path. |
| [Recovery GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/recovery-0.7.4.1.gbx) | Compact factory recovery for this kernel; the trusted copy is already mounted in ROM. |
| [G-Shell GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/gsh-0.7.4.1.gbx) | Use with the matching kernel and /usr/bin/sh. Older writable overlays can hide updated programs. |
| [Script runner GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/sh-0.7.4.1.gbx) | Native script and pipeline runner. |
| [GBTop GBX](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/gbtop-0.7.4.1.gbx) | Native live monitor and launcher; requires the 30FC syscall. |
| [Demo save](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/gbunix-0.7.4.1-demo.sav) | Optional sample files, for full 128 KiB geometry only. |
| [All factory GBX executables](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/gbunix-0.7.4.1-gbx.zip) | 66 applications plus the factory hook, independently packaged. |
| [SHA-256 checksums](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/gbunix-0.7.4.1-SHA256SUMS.txt) | Verify the downloaded release assets. |
| [PC P4c2c floppy image](https://github.com/RetroCodeRamen/tanux/releases/download/v0.7.4.1/tanux-pc-p4c2c-0.7.4.1.img) | Experimental 1.44 MB BIOS image, QEMU verified; files are kept in RAM only, no hard disk support yet. See the release notes for writing it to a floppy. |

All factory programs are already in the ROM. A fresh save is enough to get started. To use the demo save in an emulator, close it and place a copy beside the standard ROM, renamed to match its battery-save naming convention (often gbunix-0.7.4.1.sav).

Back up existing saves. Use a fresh save for a different SRAM geometry and do not reuse old emulator save states. A mismatched signed filesystem is refused rather than silently reformatted.

### G-Shell

Press and release A at the startup screen; G-Shell then launches automatically. From the ROM recovery prompt, type `gsh` (or `/usr/bin/gsh`) and press Start. Use `help`, `pwd`, `cd`, `ls`, `mkdir`, `cat`, `echo`, `clear`, `status`, `jobs`, `wait PID`, and `exit`. Bare external commands try `/usr/local/bin` then `/usr/bin`; explicit paths also work. Use `command &` for an argument-free background job. B + Start exits on EOF. The 37-byte line limit, whitespace-only argument splitting, bounded cat output, and per-command scroll buffer are current alpha restrictions. Foreground expressions support two programs and file redirects. Quoting and environment expansion remain future work.

The factory G-Shell is a flag-3 leader. Native install STAGE TARGET atomically replaces an existing component; /rom is the read-only original factory view. Install alternatives into /usr/local/bin and choose their explicit path in /etc/init.conf using the native editor or offline import. Default init follows the editable /usr/bin/gsh; choose shell=factory to bypass shadows. With a matching development save and the standalone release GBX:

```sh
python3 -m tools.save_tool import old.sav gsh-0.7.4.gbx gsh new.sav --local-bin
```

The import creates a new save and refuses to overwrite an existing output. The package needs the 0.6.5.7 console session ABI; installing it on an older kernel is unsupported.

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
python3 -m tools.save_tool import dist/gbunix-0.7.4.1-demo.sav hello.gbx myhello new.sav --local-bin
```

Close the emulator, install new.sav under the standard ROM's battery-save filename, then boot and run `myhello`. The program is native machine code loaded by the OS, with no kernel rebuild.

See the [C SDK guide](c_sdk/README.md) for rebuilding factory applications, the experimental Python-based C compiler and runtime constraints. [Utility provenance](c_sdk/PORTS.md) distinguishes adapted FUZIX code from original implementations.

## Where this is going

I want the Game Boy edition to feel less like a ROM that happens to have a shell and more like a little computer that happens to have a cartridge slot. And I want the PC edition to feel like the operating system that might have shipped on a beige computer from the same era. Different hardware, same curious spirit.

| Milestone | Direction |
| --- | --- |
| 0.6.5.x | Structural audit: component separation, 128-line scrollback target, command history, memory ownership and a replaceable native shell (gsh). |
| 0.7 | Tile graphics, Desk, Paint and the D-pad pointer are shipped. Consolidation phase 1 shipped. Next: editable merged filesystem, streamlined overlays, factory reset and a native system-update foundation, plus monitor retirement, shared input events, durable storage and reusable controls/file selection. |
| 0.8 | Hardware control: link port, programmable IR, wireless GBC-to-GBC transfers and the optional ESP32-based GB Dock using shared input events. |
| 0.9 | Offline SM83 assembler, linker and GBX packaging; measured lightweight Lua-subset vs structured BASIC interpreter feasibility; incremental native C-subset compiler and integrated programming environment. |
| 1.0 | Stable offline operating system and native development workflow, working optional dock, hardware validation and compatibility review. |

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
| x86/ | Independent PC implementation (on the active PC development branch until integration) |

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
