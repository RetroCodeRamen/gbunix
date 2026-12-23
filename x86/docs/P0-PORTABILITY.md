# P0 portability audit — common SDK semantics vs machine ABI

This note records the current GBC SDK/ABI surface that a later PC SDK must
respect, and the boundary between portable semantic contracts and
machine-specific calling sequences. It does not create a new syscall
registry and it does not freeze GBC jump-table addresses.

Authoritative GBC sources remain `docs/ABI.md`, `c_sdk/sdcc/*.h`, and the
in-progress ABI work in the separate GBC worktree. This audit only
summarizes what `x86/` must not duplicate or contradict.

## Boundary

| Portable semantic surface | Machine-specific mechanism |
|---|---|
| Named operations: open, read, write, close, seek, spawn, wait, yield, console text, logical input events | How a call is entered: SM83 `CALL nnnn` jump slot vs a future i386 gate |
| Error as failure vs success, short I/O, EOF | Register/flag conventions, SDCC `--sdcccall 0`, future cdecl/sysv i386 |
| Logical path names, CWD, factory vs writable distinction | GBUFS record IDs, SRAM banks, 11-character component limit as a current GBC implementation cap |
| Process identity, parent/child, generation, exit status | WRAM banks, D000 arenas, 256-byte stack, mapper registers |
| Foreground ownership of display/input | 20×18 CGB tiles vs PC VGA/VBE |
| Architecture-tagged executables later | GBX5/GBX6 headers, SM83 relocation, D000 entry |

The TanuX P1 PC boot layer implements none of the GBC call mechanism. It
only establishes a native i386 kernel that can later host a PC calling
sequence for the same logical operations. P3b documents that sequence
in [ABI-X86.md](ABI-X86.md): `int 0x80`, not the SM83 jump table.
P3c adds an architecture-tagged i386 GBX container; SM83 GBX files
are rejected rather than executed. P3e adds spawn/wait on a four-slot
process table. P3d adds an i386 C SDK under
`x86/sdk/` that keeps `gb_*` names and translates failures to `-1`.
P3f maps the remaining G-Shell console and process names onto that
SDK.

## Types

The SDCC headers use `int` and `unsigned int`. On the current GBC toolchain
those are 16-bit. Native i386 C `int` is 32-bit. Portable application
source therefore cannot assume `sizeof(int) == 2` or that a file offset
fits in `unsigned int` without a documented width.

Consequences for a later shared SDK:

- Prefer explicit widths for on-disk and ABI values.
- Do not copy GBC `unsigned int` file offsets as the long-term PC contract
  without documenting the width change.
- `size_t` in `c_sdk/sdcc/string.h` is currently `unsigned int` (16-bit on
  SDCC). A PC libc subset would use the i386 ABI width.

The experimental host compiler headers in `c_sdk/include/` are a second,
narrower contract (`O_RDONLY=0`, `O_CREAT=1`) and are not the SDCC public
surface.

## Errors and integers

Public SDCC C calls generally return `-1` on failure and a non-negative
count or `0` on success. Some process calls use additional negative codes
(`-2` unresolved path, `-3` no descriptor, `-4` no memory). Raw assembly
uses carry and often `A=FF`, and `FF` can also be a valid data byte.

Portable source should keep the C `-1` convention. A PC kernel may use
different negative errno-style values later, but the documented GBC codes
that applications already test must stay meaningful or be translated at
the SDK boundary. Carry-flag assembly is SM83-only.

## Files, streams, and names

Observed public behaviour from `c_sdk/sdcc/unistd.h`, `fcntl.h`, and
`lib/io.c`:

- Standard descriptors `0/1/2` are stdin/stdout/stderr. Disk descriptors
  returned by `open` are `3..6`.
- `open` accepts a subset of POSIX flags: access mode in the low two bits,
  plus `O_CREAT`, `O_TRUNC`, `O_APPEND`. Flag combinations with both
  `O_WRONLY` and `O_RDWR` bits set, or unknown bits, fail.
- Writable opens can copy up a factory file. Read-only opens of factory
  files stay immutable.
- `read`/`write` accept counts up to 32767 and chunk at 255 bytes
  internally. Partial transfers are meaningful. EOF is a zero-length
  successful read.
- stdin `read` is line-oriented and stops at newline; this is not raw
  descriptor semantics.
- `seek` is an absolute unsigned offset and cannot extend a file.
- There is no sparse-file model. A full volume can still overwrite
  existing bytes; allocation failure may return a committed prefix.
- Path components are currently at most 11 printable ASCII characters.
  Launch names and argument text are at most 37 bytes.

These are current GBC implementation limits, not automatically the PC
limits. A PC filesystem should preserve the logical namespace and the
short-I/O/EOF rules first. Cartridge record IDs, 512-byte GBUFS block
geometry, and SRAM bank counts are not portable.

`fopen` modes `r/w/a` with optional `b` and `+` are the portable stdio
surface. `FILE` layout differs between the experimental compiler and SDCC
and is not an ABI.

## Processes and scheduling

From `c_sdk/sdcc/process.h` and `docs/ABI.md`:

- PID 1 is the session root. PIDs are logical 15-bit identities, not small
  dense indexes and not memory-bank numbers.
- Identity includes a generation stamp. Delayed kill must use the
  generation-checked form.
- `spawn` / `spawn_fg` / `waitpid` / `yield` / `sleep_ticks` / byte
  mailboxes are the portable process verbs.
- Admission failures are distinguishable: no descriptor, no memory,
  fragmentation.
- Cooperative yield is part of the current GBC contract; V11 also has
  timer preemption at application boundaries. A PC kernel can schedule
  differently internally if the documented wait/yield/waitpid results stay
  intact.
- `proc_info` fields mix portable facts (state, parent, exit, generation)
  with GBC facts (`PROC_BANK`, `PROC_BASE` as WRAM addresses). A PC
  `proc_info` must not pretend WRAM banks exist.

Signals in M4a (`SIGINT`/`SIGKILL`/`SIGTERM`, statuses 130/137/143, polled
catching, no kernel-invoked handlers) are semantic and can be shared.
The Start+Select gesture that currently raises `SIGINT` is handheld-specific.

## Console, input, and GUI

- Console text is a foreground-owned stream. Background output is
  suppressed except documented legacy cases.
- GBC text geometry is 20×18. PC VGA text in this slice is 80×25. Shared
  applications cannot hard-code either size if they are meant to be
  source-portable; GBUI already treats the canvas as a full-screen window
  and will need a platform query later.
- Unified input events are 10-byte logical samples: source, held/pressed/
  released masks, one key, pointer coordinates, buttons. That logical
  event is portable. Joypad bit assignments, CGB tile coordinates, and
  the virtual keyboard grid are not.
- GBUI controls are userspace, full-screen, and allocation-free. They are
  a candidate shared library once a PC renderer exists. They are not
  kernel syscalls.

Raw hardware calls on GBC (`gb_rom_read`, bank lease copy, IR LED, mapper
assumptions, D000–DFFF arena pointer rules) have no PC equivalent and must
stay behind a handheld-only header.

## Executable metadata

GBX is SM83 native code with a 16-byte header, relocation records, and
D000-based entry. It is not an emulator ROM, and it is not an i386
executable. A later PC package needs its own architecture tag and loader
checks. Compatibility, if implemented, is an SM83 process environment on
the PC, not native execution of GBX.

## What this checkpoint does not do

- No PC syscall table, no numbered logical IDs, no copy of `3000–313B`.
- No change to GBC headers, kernel, or `docs/ABI.md`.
- No claim that current GBC binaries or saves run on i386.
- No freeze of jump-table addresses while the GBC ABI expansion continues
  in the other worktree.

Shared headers, when they are eventually proposed, need manager
coordination because they live outside `x86/`.
