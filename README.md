# GB/UNIX

**Unix, if it had wandered into a toy store in 1998 and come home on a Game Boy cartridge.**

*(No touchscreen. No keyboard. No hard drive. There is, however, a filesystem. I may have taken this a little too far.)*

Part of [**Retro Code Ramen**](https://retrocodera.men/), my little workshop for technology from timelines that never quite happened.

## Why does this exist?

I have a particular weakness for anachronistic computers. Not just old computers doing old things, but old hardware doing things it was never really intended to do. The kind of machine that makes you wonder what might have happened if somebody in 1998 had taken a slightly different turn.

That tickles a very specific part of my anachronistic brain.

This started with [PocketDesk 98](https://github.com/RetroCodeRamen/PocketDesk98), my attempt to squeeze a Windows 98-style desktop into a Game Boy Color. Windows, a Start menu, a notepad, Solitaire, a little BASIC environment. All the comforting trappings of a late-'90s computer, lovingly crammed into 160×144 pixels.

PocketDesk 98 is a desktop simulator, and that's exactly what I wanted it to be. But somewhere in the middle of building it, I started wondering what it would take to make a **real operating system** for the Game Boy instead.

Not a more convincing desktop. Not a collection of built-in apps with a pretty launcher. A kernel, a filesystem, system calls, a shell, and programs that can be compiled separately, installed, and run without rebuilding the OS.

Naturally, the sensible thing to do was start another operating system.

GB/UNIX is that spin-off. PocketDesk gets the teal taskbar. This one gets the dollar-sign prompt.

> The Game Boy was sold as a games console. I'm interested in the little general-purpose computer hiding inside it.

## What this is

GB/UNIX is an original, native SM83 operating system for the **Game Boy Color**. It borrows ideas from Unix and [FUZIX](https://github.com/EtchedPixels/FUZIX), particularly the idea that modest hardware can still provide a useful, coherent programming environment.

It is not Linux, a direct FUZIX kernel port, or a Unix-certified system. It does not emulate a Z80 or run a desktop OS on a host computer. The kernel and its applications execute Game Boy machine code. An emulator is useful for testing, but it isn't part of the operating system.

The ambition is a small, self-contained computer with a proper application ecosystem. The hardware is just considerably less enthusiastic about that ambition than I am.

## Status: Alpha 0.6.5.1 — structural audit (based on 0.6.9)

| Piece | What it does today |
| --- | --- |
| Kernel | Boots directly from ROM, exposes a native system-call ABI, and manages memory, files and application loading. |
| Shell | Text commands, directories, PATH lookup, scripts, and an on-screen keyboard. |
| Filesystem | [GBUFS](docs/GBUFS.md), our custom filesystem: hierarchical ROM and SRAM files, inline storage, chained blocks, binary I/O, and journaled publication. |
| Applications | Independently built GBX executables in `/usr/bin`. Up to six 4 KiB executable banks with explicit far calls. |
| C environment | Verified SDCC 4.6.2, compact GBX images, linked libc, descriptor I/O, FILE streams and variadic formatting; separate experimental C compiler remains available. |
| Processes | Four-task foreground groups, dynamic single-bank child loading, process inspection and termination, explicit yields, blocking receive, child wait, timed sleep and byte mailboxes. |
| Full-screen terminal | 20×18 cells, eight CGB hardware palettes, positioned text, inverse highlighting, refresh and joypad input; a small curses-style header. |
| Unix utilities | `wc`, `cmp`, `uniq`, `head`, `tail`, `grep`, `strings` and friends. Some are FUZIX adaptations; others are original, smaller implementations. |
| System updates | Writable overlays can replace ROM resources and commands. Staging, revision history, rollback and factory restoration are implemented. |
| Recovery | Immutable factory boot and reset-based detection of interrupted startup or native execution. |
| Infrared | Experimental single-file transfer, up to 255 bytes. Digital loopback works; actual optical hardware remains untested. |

All **48 native factory executables** are now available directly from cartridge ROM under /usr/bin, including GBTop and its worker. No prepopulated save is required. The utilities aren't shell commands pretending to be separate programs. They live in the filesystem and the kernel loads them.

Cooperative multitasking has arrived: up to four separately linked tasks can yield, exchange messages, and exit independently. No preemption or memory protection, though. The hardware and I have agreed to trust one another, which is a generous arrangement on its part.

## Screenshots — Alpha 0.6.0

Actual CGB LCD frames captured from the release ROM in PyBoy at 160×144, with normal joypad input. No mockups.

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/0.6.0/gbtop.png" alt="GBTop attached to background jobs" width="320"><br><b>GBTop attached to background jobs</b></td>
    <td align="center"><img src="docs/screenshots/0.6.0/gbtop-kill.png" alt="Selective termination" width="320"><br><b>Selective termination</b></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/0.6.0/ps.png" alt="Live process table" width="320"><br><b>Live process table</b></td>
    <td align="center"><img src="docs/screenshots/0.6.0/proc-status.png" alt="Live process status file" width="320"><br><b>Live process status file</b></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/0.6.0/meminfo.png" alt="Live storage and directory usage" width="320"><br><b>Live storage and directory usage</b></td>
    <td align="center"><img src="docs/screenshots/0.6.0/rominfo.png" alt="Cartridge mapper and ROM banks" width="320"><br><b>Cartridge mapper and ROM banks</b></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/0.6.0/shell-ipc.png" alt="Native IPC" width="320"><br><b>Native IPC</b></td>
    <td align="center"><img src="docs/screenshots/0.6.0/filesystem.png" alt="Root filesystem" width="320"><br><b>Root filesystem</b></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/0.6.0/editor.png" alt="Native text editor" width="320"><br><b>Native text editor</b></td>
    <td align="center"><img src="docs/screenshots/0.6.0/terminal-menu.png" alt="Native full-screen menu" width="320"><br><b>Native full-screen menu</b></td>
  </tr>
</table>

Previous captures remain in [the screenshot archive](docs/screenshots/). The complete gallery is refreshed at each minor milestone.

## The machine

| Resource | Budget |
| --- | --- |
| CPU | SM83, native Game Boy Color instructions |
| Screen | 160×144 pixels |
| Cartridge ROM | 256 KiB (16 banks) in the current build |
| Mapper | MBC5 + battery-backed SRAM, non-rumble |
| Working RAM | 32 KiB total, including kernel and banked application memory |
| Cartridge SRAM | 8/32/64/128 KiB detected at boot; up to 120,960 bytes of block payload, plus inline file data |
| Native executable capacity | Up to 24 KiB across six banks, not a flat address space |

Every byte has a job. Some of those bytes have two jobs and would probably like a union.

The filesystem uses 512-byte physical blocks with 504 bytes of payload. The application loader maps executable code into switchable WRAM, and the unused application banks can hold data. One bank remains reserved for kernel hooks.

The current ROM packs the entire 48-executable factory collection starting in bank 2 using a deterministic RFS1 archive. The first two banks hold the kernel and legacy directory. The archive is mounted through ordinary VFS descriptors and the native loader; demo saves no longer contain factory executable duplicates. The [resource architecture plan](docs/RESOURCE-PLAN.md) prioritizes banked ROMFS, factory executables, efficient writable storage and explicit hardware ownership in the 0.6 cycle. The two-bank limit is not a design goal. A suitably equipped MBC5 cartridge is required for the full SRAM capacity; the ROM header cannot conjure extra RAM out of a cartridge that doesn't have it.

### Banked factory filesystem (0.6.2)

The ROM is sized to the smallest supported power-of-two cartridge capacity that fits the actual contents: 256 KiB in 0.6.9. The archive starts at physical ROM offset 32768 (bank 2). Its 48 executable payloads occupy 104,452 bytes; the index is 968 bytes and padding 123,956 bytes. See [ROM-MANIFEST.json](ROM-MANIFEST.json) for exact offsets, lengths and SHA-256 hashes.

The fixed-bank reader selects both MBC5 ROM registers and restores kernel bank 1 before returning, without changing SRAM or WRAM selection. Calls can cross a 16 KiB boundary. It masks interrupts only during the bounded copy; timer interrupts may be delayed. Tests exercise all archive bytes in the instruction harness and both the actual release ROM and a synthetic 512-bank fixture in PyBoy. 0.6.5 boot was confirmed on a real GBC with a Game Boy Pro Max; full self-test on physical hardware is pending. All 48 factory programs are loaded from ROM into WRAM. A fresh save has zero allocated blocks and 111 free records (the home directory occupies one). Demo and full saves are identical sample-data images: eight files, seven inline files, two blocks, 238 free blocks (119,952 block payload bytes), 103 free records.

Factory executables are immutable. The offline importer can deliberately install a writable same-name replacement in /usr/bin; it takes precedence, and deleting it reveals the factory file. Existing v8 saves are not silently rewritten. Legacy versioned overlays remain supported; archive-specific versioned patching is deferred. Factory recovery mode still blocks all native execution.

### GBUFS — the GB/UNIX File System

GB/UNIX has its own filesystem, **GBUFS**, designed specifically for the Game Boy Color and banked MBC5 cartridge storage. It is not a port of FAT, ext2 or another existing filesystem. GBUFS combines writable battery-backed SRAM, immutable factory ROM resources and live virtual files in one hierarchical namespace. Its custom format supports inline small files, cross-bank allocation chains, versioned system overlays and journaled replacement of completed files.

The current GBUFS v10 format provides 112 writable records, 240 data blocks, 47-byte inline files, and 65,520-byte individual files. The entire collection of 48 factory executables lives in ROM. See the [GBUFS filesystem specification](docs/GBUFS.md) for byte-level layouts, mapper addressing, allocation, journals, recovery, and offline tooling. The format remains experimental until the 1.0 compatibility review.

### Writable filesystem v10 (0.6.4)

112 writable records and all 240 physical data blocks remain available. New files of 0–47 bytes live inside their directory records, with length and additive checksum. Growing beyond 47 bytes promotes to a normal block chain. Failed allocation leaves the previous inline content and offset unchanged. Already chained files retain their first block on truncate. The maximum ordinary file size is 65,520 bytes; block-pool capacity is 120,960 bytes plus inline payload.

gb_publish(temp,target) journal-replaces an existing writable ordinary file with a completed temporary file. Close all descriptors first; no process group may be active. It validates storage integrity, commits replacement, removes the temporary record and reclaims the previous chain. The compiler must verify its output and successful writes before publishing. This is not general crash-atomic storage; ordinary writes, promotion, rename and unlink are not journaled.

**Save format:** v10. Older signed saves are refused unchanged. Convert intact v8 or v9 ordinary saves using save_tool.py migrate-v8 or migrate-v9, supplying an input and a new output path. Example: python3 save_tool.py migrate-v9 old.sav converted.sav. The original remains untouched. Pending recovery, patch revisions and corruption are refused. Keep the original ROM/save for recovery. Pre-1.0 compatibility is not promised.

### WRAM ownership (0.6.5)

The kernel reports actual bank roles through `pages`, `cat /proc/meminfo`, and the new SDCC memory.h API. A standalone single-bank app can allocate five 4 KiB workspaces (20 KiB), minus any banks occupied by its own code. Cooperative tasks can exclusively lease bank 5 (4 KiB); banks 1–4 are task slots, bank 6 snapshots, bank 7 hooks. Vacant task slots remain reserved, not allocatable. Leases survive yields/sleeps and are released on task exit, kill, attached foreground return or bgstop. Reallocated pages are zeroed. All bank copies restore the caller mapping. This is software ownership for trusted code, not hardware memory protection.

GBTop 0.6 counts assigned/reserved banks from the kernel, including vacant reserved task slots, rather than estimating from live processes. The count is not measured byte usage. mem_info(MEM_STACK_MARGIN) samples the current stack position relative to CF00; it is not a peak stack watermark or an overflow guard. See [memory ownership](docs/MEMORY.md).

<table><tr><td align="center"><img src="docs/screenshots/0.6.5/pages.png" alt="Live WRAM roles" width="320"><br><b>Live bank inventory</b></td><td align="center"><img src="docs/screenshots/0.6.5/gbtop.png" alt="GBTop 0.6" width="320"><br><b>GBTop 0.6</b></td></tr></table>

Actual 160×144 PyBoy captures from the 0.6.5 release. GBUFS v10 is unchanged.

## Give it a go

Grab the ROM (a blank save is sufficient) and optional matching demo save from [**Alpha 0.6.5.1**](https://github.com/RetroCodeRamen/gbunix/releases/tag/v0.6.5.1), or browse [all the releases](https://github.com/RetroCodeRamen/gbunix/releases).

1. Close your Game Boy emulator.
2. Rename a copy of `gbunix-0.6.5.1-demo.sav` to `gbunix-0.6.5.1.sav`.
3. Put it beside `gbunix-0.6.5.1.gbc` (or in your emulator's configured battery-save directory).
4. Boot the ROM in Game Boy Color mode.

Back up any existing battery saves first. This is alpha software, and the filesystem layout is allowed to change between releases. Don't reuse old save states.

### The first few commands

```sh
help
ls /
ls /usr/bin
mem
df
chello hello
wc sample.txt
uniq -c repeat.txt
tail -2 sample.txt
cbank hello
sdargs one two
sdwc sample.txt
sdcp sample.txt copy.txt
sdcmp sample.txt copy.txt
sum sample.txt
sdhello
sddata
termdemo
```

Want to write something? Run `capture notes`, enter a few lines, then press B + Start to finish. `cat notes` reads it back from the cartridge.

There's something wonderfully unnecessary about counting words in a text file on a Game Boy. That's rather the point.

### How you drive it

| Button | Job |
| --- | --- |
| D-pad | Choose a character on the on-screen keyboard |
| A | Insert the character |
| B | Backspace |
| Start | Run the command, or submit an input line |
| Select | Switch keyboard page |
| B + Select | Clear the shell command |
| B + Up / Down | Scroll terminal output |
| B + Start | End input (EOF) when an app is reading stdin |
| Start + Select at boot | Enter immutable factory recovery mode |

The terminal retains 32 output lines, with seven visible at a time. Command and input lines are limited to 37 characters. A full-size keyboard would be lovely. For now, the D-pad has been promoted.

## An operating system you can tinker with

One of my favorite parts is that the factory ROM is immutable, but the running system doesn't have to stay that way.

The filesystem can store versioned replacements for system resources, including native executable commands. Try this with the demo save:

```sh
patch stage /bin/echo largecover
patch commit /bin/echo
echo test
patch history /bin/echo
patch restore /bin/echo
```

The original ROM version is always there. Staged patches don't affect the running system until committed, and factory mode lets you bypass them if your latest improvement turns out to be an improvement in the abstract sense only.

Ordinary filesystem writes are not fully power-loss safe, and native code is trusted, not sandboxed. Back up the save before experimenting.

## Build it

The kernel is assembled by a Python build tool. No external Game Boy assembler is required for the current build.

```sh
python3 build.py
python3 app_sdk.py examples apps
python3 -m pip install -r c_sdk/requirements.txt
python3 c_sdk/build_apps.py
python3 make_demo_save.py
```

The C tools require Python, pycparser and a host C preprocessor (`cpp`). The resulting ROM and demo save are in the project directory.

A tiny native C program looks reassuringly familiar:

```c
#include <stdio.h>

int main(void) {
    puts("Hello from a Game Boy.");
    return 0;
}
```

Save that as `hello.c`, then compile and install it separately:

```sh
python3 c_sdk/cc.py hello.c hello.gbx --name hello
python3 save_tool.py import gbunix-0.6.5.1-demo.sav hello.gbx myhello new.sav --bin
```

Copy the new save to the emulator's battery-save location with the emulator closed, boot the ROM, and run `myhello`. No kernel rebuild involved.

The in-tree C compiler is a restricted native-code compiler, not full ISO C. The freestanding SDCC 4.6.2 SM83 profile now compiles, links and executes real C applications, including initialized globals. It is not yet a full libc or POSIX target. The goal is to make a conventional toolchain the normal way to develop applications, rather than maintaining a language implementation just because I accidentally built one.

### A more ordinary C environment

The SDCC profile now accepts main(argc, argv) and familiar open/read/write/close calls. The old wc and cmp adaptations also build with SDCC as sdwc and sdcmp, and sum is a newly adapted public-domain FUZIX utility. The copy program sdcp refuses existing destinations. The sample saves leave 238 free blocks (119,952 block payload bytes) and 103 free directory records. Fresh saves have all 240 blocks free and all factory applications available. Compact SDCC images store code and initialized data only; the kernel zeroes the rest of the bank at load time.

Compile a program that uses argc and argv:

```sh
python3 c_sdk/sdcc_build.py source.c app.gbx --argv --sdcc /path/to/sdcc
```

This is a small freestanding libc/POSIX-style subset, not a full standard library. See the SDK guide for restrictions, particularly the small shared kernel/application stack.

### A slightly more civilized terminal

There is now a small native text editor, too. Run `edit notes.txt` to open or create a text document (up to 200 printable ASCII characters and newlines). The editor uses a fixed-width byte grid; a vertical bar represents a newline. Left/right moves the insertion point, up/down changes the selected character, A inserts it, B backspaces, Select inserts a newline, Start saves and exits, and B+Start cancels without saving. It refuses oversized and binary files. Saves are not atomic; keep backups of important text.

Try `sdstream`, `sdfmt`, or `sduniq -c repeat.txt`. The first two exercise real linked SDCC FILE streams and variadic formatting. The third is the existing FUZIX-derived uniq application rebuilt with SDCC.


Run `termdemo`. The entire screen belongs to the application: D-pad changes the highlighted option, A accepts it, B exits. Twenty columns, eighteen rows, and a tiny `curses.h` that knows about positioned text and reverse video. A rather small terminal, even by my standards.

Build the SDCC programs and two-task demo with an installed SM83-capable compiler:

```sh
python3 c_sdk/build_sdcc_apps.py --sdcc /path/to/sdcc
python3 make_demo_save.py
python3 make_demo_save.py --full
```

The precompiled binaries are tracked, so the demo save can also be built without SDCC.

### Two programs, one little CPU

Run `procdemo`. Two independently compiled C programs take turns on the same SM83 CPU:

```text
P1: start
P2: start
P1: reply 43
P2: exit
P1: peer exit 7
```

The first sends 42, the second sends 43 back, and both explicitly yield. The kernel preserves their stacks, register state (apart from the syscall result), descriptor offsets and working directories. Each has its own 4 KiB code/data bank. The group ends when both have exited. I rather enjoy the idea of two little processes politely negotiating whose turn it is to run on a Game Boy.

The scheduler supports prepackaged pairs and a group leader that can dynamically load up to three ordinary single-bank children from the filesystem. Blocking receive, child waiting and timer-driven sleep now work. Persistent background shell jobs are now supported; no fork, exec or preemption yet. The group leader may use the full-screen terminal and frame-paced joypad polling; line input, heap/banked allocation and far calls remain disabled in groups. Native programs remain trusted.

### GBTop: a little color in the process table

Run `gbtop` for a live process monitor with three independently loaded cooperative worker processes, or `gbtop /usr/bin/sdhello` to watch another single-bank executable. Up/down selects a process; Select requests child termination, A confirms or consumes an IPC message, B closes the monitor (terminating demo children in standalone mode, leaving existing jobs alive in attached mode). Start cycles through sampled active-time percentages (the default), hardware-timer ticks and scheduler dispatches. Left toggles PID/CPU sorting; Right toggles details for the selected PID. Selection follows the PID when rows move. The title and selected rows use actual CGB background palettes. Individual tile palettes provide CPU, SRAM and reserved WRAM-bank utilization bars, colored process-state indicators and a red confirmation row. Names come from kernel-maintained launch paths, rather than hardcoded task labels.

[See the actual GBTop 0.4 screen](docs/screenshots/0.5.4/gbtop.png). GBTop 0.6 shows all four process slots in the default demo. A 64 Hz timer interrupt accounts elapsed active time, including synchronous kernel work and frame waits. Tasks can now sleep, block on a mailbox or wait for a child to exit. When no task is runnable but at least one is sleeping, the CPU halts until the timer wakes one. The monitor measures idle ticks separately and displays each process's share of the sampled interval, alongside the idle percentage. These are sampled active/idle time shares, not instruction-level profiling. Counters wrap after 32768 ticks (512 seconds); dispatch counts saturate at 32767.

The workers perform bounded synthetic work, keep independent descriptors open, send mailbox heartbeats and sleep between bursts. The kernel detects a group with no runnable tasks or pending timer wakeups and aborts it with exit status 125 rather than spinning forever. An application that never yields, blocks or returns can still monopolize the CPU.

### Background jobs: the shell is part of the scheduler

This is the bit I've been waiting for. Start two real native programs, return to the shell, and open the monitor without stopping either of them:

```sh
bg /usr/bin/topworker
bg /usr/bin/topworker
jobs
echo shell alive
gbtop
```

GBTop attaches to the existing process table automatically. Press B to return to the shell; the workers keep running. Use `jobs` to inspect their states, `kill 2` to terminate PID 2, and `bgstop` to shut down the persistent scheduler and all remaining jobs. Without background mode, GBTop still runs its original demonstration.

PID 1 is the shell or its current foreground application; PIDs 2–4 are background workers. Jobs retain independent code/data banks, saved stacks, descriptors and launch directories. They must cooperate by yielding, sleeping or blocking. Background commands take an exact executable path, without arguments. Background terminal output is discarded; the foreground owns the display. Banked native applications, blocking foreground input, and destructive directory/system changes are restricted until `bgstop`. Single-bank foreground programs can run, but a long synchronous command can delay scheduling. CPU sampling counts shell polling as active time. Jobs survive shell commands, not a power cycle.

### Live devices and resource files

```sh
ls /dev
ps
cat /proc/cpuinfo
cat /proc/meminfo
cat /proc/rominfo
cat /proc/schedstat
cat /proc/2/status
```

These read-only proc files are generated from kernel state on each read. Multi-read results are not atomic snapshots. Four process slot directories exist even when unused; unused slots have state "-" and zero counters. CPU information describes normal-speed CGB operation. /dev/null returns EOF; /dev/zero returns zero bytes indefinitely on bounded reads. Both discard writes without using SRAM. The shell refuses unbounded cat of zero. Virtual nodes do not support overlays.

Font storage is now 1 KiB ROM rather than 4 KiB, with identical 4 KiB VRAM output. See the measured [resource report](RESOURCE-REPORT.json), generated by tools/resource_report.py. Banked ROMFS is mounted; v10 adds inline files and journaled publication.

### Hardware smoke test

0.6.5 has booted on a physical Game Boy Color. Full 0.6.6 self-test validation is pending. Use a compatible MBC5 cartridge/flashcart supporting 128 KiB battery SRAM and a matching, backed-up demo save. Run `procdemo`, then `gbtop`. Confirm four task rows, advancing timer/turn counts, selection colors, termination of one worker while the others continue, and return to the shell with B. Run the editor and verify a saved test file after power cycling. Keep important saves backed up: alpha ABI and filesystem changes remain unrestricted until 1.0. Do not treat emulator tests as physical hardware certification.

Next: the structural audit series. See ROADMAP.md and docs/STRUCTURAL-AUDIT.md.

### Testing

```sh
python3 test.py
python3 test_native.py
python3 test_c.py
python3 test_043.py
python3 test_libc043.py
python3 test_sdcc_runtime.py /path/to/sdcc
python3 test_processes.py /path/to/sdcc
python3 test_spawn.py /path/to/sdcc
python3 test_four.py /path/to/sdcc
python3 test_blocking.py /path/to/sdcc
python3 test_background.py /path/to/sdcc
python3 test_virtualfs.py /path/to/sdcc
python3 test_rombank.py /path/to/sdcc
python3 test_romfs.py
python3 test_storage_v9.py
python3 test_inline_publish.py /path/to/sdcc
python3 test_resources.py /path/to/sdcc
```

See [TEST-RESULTS.txt](TEST-RESULTS.txt) for the complete recorded results and limitations. The current tests execute emitted SM83 instructions in the project's own instruction-level harness. PyBoy 2.9.0 now passes a full-emulator smoke test: actual ROM boot, joypad entry, SDCC demos, menu navigation and file persistence after reboot. Install it with `python3 -m pip install pyboy==2.9.0` and run `python3 test_pyboy.py`. Physical cartridge and optical IR validation remain outstanding.

## Where this is going

I want this thing to feel less like a ROM that happens to have a shell and more like a little computer that happens to have a cartridge slot.

| Milestone | Direction |
| --- | --- |
| 0.4.x | Mature C toolchain, more Unix/FUZIX utility ports, curses-style terminal API |
| 0.5.x | Cooperative process groups, then dynamic task creation, blocking IPC and scheduler refinements |
| 0.6 | Local device interfaces, filesystem integration and hardware-independent I/O |
| 0.6.5.x | Structural audit and component separation (after 0.6.9) |
| 0.7 | Native graphics and optional desktop shell |
| 0.8 | Hardware control, serial, programmable IR and GB Dock |
| 0.9 | Native assembler, linker, C-subset compiler and programming environment |
| 1.0 | Stable offline OS and native development environment; compatibility review |
| Later | Custom cartridge and expanded hardware |

**Native development goal:** by 1.0, write a C-subset program on the Game Boy Color itself, compile and link real SM83 code, save it and run it without a PC, ESP32 or network. Self-hosting is a longer-term goal. See the [native toolchain plan](docs/NATIVE-TOOLCHAIN.md).

GB Dock support is a 1.0 release requirement; standalone operation must not depend on the dock. The plan is to let that little coprocessor do the TCP/IP, Wi-Fi and TLS work, while the Game Boy gets a small socket-like interface. A perfectly useful offline computer is the goal for 1.0; the network adapter is an expansion, not a prerequisite.

Until 1.0, the ABI, filesystem, memory layout and tools are deliberately free to change. I would rather get the architecture right than preserve an early mistake in amber. The historical Git tags keep each alpha's code, ROM and save together.

## Under the hood

- [GBUFS filesystem specification](docs/GBUFS.md) — raw image layout, allocation, ROM archive, overlays, journals, recovery and tooling.
- [ABI.md](ABI.md) — kernel calls, executable format, memory map and native application contract.
- [C SDK guide](c_sdk/README.md) — compiler, runtime, banked modules and application development.
- [Utility provenance](c_sdk/PORTS.md) — FUZIX adaptations and attribution.
- [ROADMAP.md](ROADMAP.md) — the long version of what is built and what's next.
- [Original 0.4.3 operating notes](https://github.com/RetroCodeRamen/gbunix/blob/v0.4.3/README.md) — detailed shell, filesystem, patch, recovery and IR instructions.

## Other questionable timelines

[PocketDesk 98](https://github.com/RetroCodeRamen/PocketDesk98) is the Windows 98-shaped handheld that started this particular adventure. GB/UNIX is its more terminal-minded sibling. They are separate projects with different goals.

[RamenDesk 95](https://github.com/RetroCodeRamen/ramen-desk-95) is another trip down the desktop road. [TTYPE Desk](https://github.com/RetroCodeRamen/ttypedesk) takes the window manager into the terminal instead. Apparently I have a type.

---

Built because the computer that could have been is sometimes more interesting than the one that actually was.

**[Retro Code Ramen](https://retrocodera.men/)** 🍜

### Physical hardware diagnostics

Run **`hwtest`** from the normal shell to test the exact currently running ROM and kernel. [Self-test documentation](docs/HARDWARE-TEST.md). Includes ROM/VFS, virtual devices, workspace ownership, cooperative processes, timer sleep, GBUFS and interactive LCD/joypad checks. No separate ROM or supplied save required. The storage checks are independent: inline GBUFS, raw SRAM bank mapping, and full-pool allocation. On a fresh empty block pool it writes/verifies all detected blocks; otherwise reports SKIP for the full-pool test. Failure codes identify the failing phase or bank. It creates test scratch files and never resets storage at boot.

![Self-test results on the actual 0.6.7 ROM](docs/screenshots/0.6.7/hwtest.png)

**Storage failure investigation:** run `storcheck` from the normal shell on a fresh disposable save. Photograph both report pages (A or Right switches pages). See [storage trace guide](docs/STORAGE-TRACE.md).

## Adaptive cartridge SRAM (0.6.9)

The kernel detects distinct SRAM banks once at boot, verifies and restores probe bytes, and bounds GBUFS to the supported geometry. On the reported Pro Max mapping, four banks yield 48 data blocks (24,192 payload bytes). The default ROM still declares 128 KiB; an optional **32 KiB header profile** uses the identical kernel and archive. Use a fresh disposable save; the geometry is recorded in the volume. Run df, hwtest or storcheck. See [SRAM geometry](docs/SRAM-GEOMETRY.md).
