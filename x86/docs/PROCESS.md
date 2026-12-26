# TanuX PC P3e process table, spawn, and wait

This note documents the process table and the public `getpid`,
`spawn`, `wait`, `yield`, and `sleep` calls. It sits on the P3b
`int 0x80` ABI, the P3c loader, the P3d SDK, and the PIT round-robin
scheduler. It is not ThinkPad validation.

QEMU success is not hardware validation. No physical disk is written.

## Goal

Replace the single P2e user identity with a small process table so a
loaded program can start a ramdisk child, wait for that child, and
observe the child's exit or fault status. G-Shell's `getpid`, `spawn`,
`spawn_fg`, and `waitpid` names are mapped in `x86/sdk/`. P3f launches
G-Shell on this table.

## Process table

The table is five BSS slots (`USER_PROC_SLOTS`; four before 2026-12-25).
G-Shell, Desk, Files, Notes and `notesmenu` run at the same time. PID 1 is the kernel session and is not a
slot. User PIDs start at 2 and are assigned round-robin from a session
counter, skipping any PID that is still held. The counter is capped at
`0x7FFF` and wraps back to 2. A PID implies nothing about the slot
index.

Each held identity carries:

- PID, parent PID, session generation
- ready / running / sleeping / waiting / exited / faulted state
- exit or fault status
- an 8-slot descriptor table owned by PID+generation
- owned page lists for a loaded image, or the two diagnostic pages
- a private 4 KiB BSS kernel trap stack

Zombies hold no executable memory and no descriptors. Collect requires
matching PID and generation. A stale generation, a missing identity, and
a still-live process are rejected. Generations come from one session
counter and never repeat.

The P2c–P2f diagnostics still create one identity as PID 2, parent 1.
While that identity is unreaped, a second diagnostic create is rejected.
Loaded programs take the next round-robin PID. Kernel-shell `run` launches a
child of PID 1 and collects it after exit or fault.

At most five user identities may be held at once, including zombies.
A spawn that finds no free slot returns `-EAGAIN`. The focused test
nests `spawn("nest")` until that limit rejects a further child.

## Kernel stacks and TSS ESP0

The boot TSS still starts with the original 4 KiB `tss_stack`. The
16 KiB C stack after kernel BSS is unchanged. Each process-table slot
owns a separate 4 KiB trap stack in BSS.

Before a loaded identity runs, the scheduler sets `tss.esp0` to that
slot's trap stack. A child that is later selected therefore traps on
its own stack. The parent's `int 0x80` iret frame and the saved
kernel ESP stay on the parent's stack. Nested `wait` repeats the
same switch.

Without that switch, a child syscall would reuse another identity's
trap stack and overwrite a waiting parent's frames. Diagnostic
two-page contexts still enter through `user_probe_enter`.

## spawn, wait, getpid

| EAX | Name | EBX | ECX | Result |
|---|---|---|---|---|
| 7 | `getpid` | — | — | current PID |
| 8 | `spawn` | path | argv | child PID |
| 9 | `wait` | pid | — | child status |

`spawn` copies a path of at most 37 characters, resolves `/usr/bin/NAME`,
a bare packed name, a CWD-relative name, or an overlay program path (a
path with a slash names exactly that file, so `/echo` is `-ENOENT`),
validates the effective i386 GBX image, and maps
it at the fixed user base `0x08000000` with a 16 KiB **user** stack at
`0x08010000`. `argv` is a user `char **` terminated by NULL, at most 8
strings of at most 37 characters. A NULL `argv` starts the child with
`argv[0]` equal to the basename. Overlong path or argument strings,
and an argv list longer than 8, are rejected (`-ENAMETOOLONG` or
`-EINVAL`); they are not truncated. The child is a child of the caller.
Descriptors 0–2 are installed as console stdin/stdout/stderr. Other
parent descriptors are not inherited. The child copies the parent CWD
at spawn. The parent CWD stays unchanged while the child runs, and
`wait` remaps the parent with that CWD restored. Each slot stores at
most 38 CWD bytes.

Kernel `spawn` errors:

| Condition | Kernel result |
|---|---|
| Missing ramdisk name or ramdisk unavailable | `-ENOENT` |
| Empty path, bad image, or extra argv entries | `-EINVAL` |
| Path or argument longer than 37 characters | `-ENAMETOOLONG` |
| Process table full, or identity bind failed | `-EAGAIN` |
| No free page for the image | `-ENOMEM` |
| Bad user pointer | `-EFAULT` |
| No live caller identity | `-EPERM` |

`spawn` makes the child runnable at once. The child keeps its pages
allocated and stays unmapped until the scheduler selects it.
`spawn_stage` leaves the child staged until `stream_bind`. `wait`
accepts only a direct unstaged child. The parent becomes waiting,
the scheduler runs other runnable identities, and after the child
exits or faults its pages are freed, live descendants are cancelled,
the parent is remapped, leftover zombies are collected, and `wait`
returns the status. A recovered ring-3 fault returns status 255.

The PIT preempts a running loaded program after 2 ticks when another
identity is runnable. `yield` returns 0. `sleep` accepts 1–255 PIT
ticks. If a sleeper wakes and no other identity is runnable, the
kernel resumes that sleeper on its live stack. That covers a lone
session process and a child whose parent is blocked in `wait`.
Only one loaded image is mapped at the fixed user VAs at a
time. Suspended identities keep their physical pages and their
kernel stacks.

If a parent exits or faults with unreaped children, including a
non-root parent that faults while a background child is still
runnable, the kernel frees live READY, RUNNING, SLEEPING and
WAITING descendants and collects leftover zombies immediately.
The scheduler does not wait for the grandparent to collect the
faulted parent. Session-root exit uses the same descendant reap
before the scheduler returns to the kernel. A failed dispatch
that cannot activate the next identity panics. After a loaded
session ends, `tss.esp0` returns to the boot trap stack.

## SDK mapping

`x86/sdk/include/process.h` supplies the G-Shell names:

| SDK call | Kernel path | C result |
|---|---|---|
| `getpid` | `getpid` | PID or `-1` |
| `spawn(path)` | `spawn(path, argv)` with `argv[0]=path` | PID, `-2` missing, `-3` table full, `-4` no memory, `-1` other |
| `spawn_fg(path, args)` | `spawn` with EDX 1 (foreground) after splitting `args` on spaces | PID, `-2` missing, `-3` table full, `-4` no memory, `-1` other |
| `waitpid(pid)` | `wait(pid)` | status or `-1` |
| `proc_kill_gen(pid, gen)` | `proc_kill_gen` | 0 or `-1`; forced kill reports 143 |
| `proc_signal(pid, gen, sig)` | `proc_signal` | 0 or M4a `-1`..`-4`; default action 128+n |

Table full (`-EAGAIN`) maps to `SPAWN_NODESC` (`-3`), as on the Game
Boy (C-004b, C-016c). Unchanged G-Shell then prints
`Process table full`, status 2.

P3f adds `yield`, `proc_next`, `proc_info`, and `proc_kill_gen` so
unchanged G-Shell can enumerate and reap its children. `PROC_STATE`
returns 0 for a zombie and the Game Boy live codes otherwise: 2
running, 3 ready, 4 blocked on a pipe or still staged, 5 waiting, 6
sleeping. Those public codes match
`docs/ABI.md`. The kernel stores sleeping as 5, waiting as 6 and blocked as 7,
then maps them on the `proc_info` and `proc_snap` paths. See
[GSH.md](GSH.md) and [ABI-X86.md](ABI-X86.md).

## Checks

`make -C x86 test` includes `x86/tests/spawn.sh`. That focused QEMU
test boots the floppy image, runs `run spawn`, and requires:

- `echo` child output `p3e` and wait status 0
- `cat motd.txt` child output and wait status 0
- the spawn parent prints `spawn: parent resume pid …` after each wait,
  proving it resumed with its own PID, ESP, and callee-saved registers.
  Each wait stores EBX/ESI/EDI/EBP/ESP to memory in the same assembly
  sequence as the `int 0x80` wait, then compares the two snapshots,
  the stack canary, and `getpid`
- nested `nest` wait prints `nest: parent resume pid …` with the nested
  parent's own PID/ESP/registers using the same memory snapshots
- nested `nest` spawn rejected when the table is full, printing the
  spawn return code, and exactly three nested parent resumes
- faulting `fault` child wait status 255
- `orphan` spawns a grandchild and then faults; `wait` returns 255 and
  the parent can still hold four further READY children, proving the
  leaked grandchild slot and pages were recovered
- free pages restored after the run
- `version` reports `TanuX PC P3h`

## Limitations

- One mapped user window; identities switch on the PIT, `yield`,
  `sleep`, `wait`, and blocking input
- Five held user identities; the scheduler walks that table and can
  use up to 16 slots when the bound is raised
- Live children occupy pages until they exit, fault, or are reaped
- Files stay read-only; P3h adds synthesized directories and per-slot CWD
- P3i stores a 15-character launch basename per slot. `proc_namechar`
  and `proc_snap` read pid, parent, GBC-shaped state, generation, and
  that name. PID 1 is still the kernel session and is not a table slot
- Child descriptors are console 0–2 only, unless `stream_bind` changes them
- One pipe at a time in the whole system (`x86/kernel/pipe.c`), as on the
  Game Boy. P3f adds the `proc_info` / kill / G-Shell
  launch surface used by unchanged `gsh.c`. Packed `gsh.c` now
  exposes `kill` through `proc_signal`. `proc_kill_gen` reports
  143. A SIGKILL default action reports 137. `proc_info` answers for
  any held PID so G-Shell can filter jobs by parent. Mailbox
  `send` / `recv` / `recv_wait` are declared for packed `procdemo`
  sources and currently return `-1`
- Boot trap stack and each process trap stack are 4 KiB; the C kernel
  stack after BSS remains 16 KiB. Nest depth is bounded by the five-slot
  table. The 4 KiB kernel-stack high-water mark is unmeasured
- x87 floating-point registers are not saved on a process switch.
  Packed programs in this slice do not use the FPU
- Kernel image size is checked at `make -C x86` by the existing
  160-sector `kernel.bin` assert. This step did not record a size
- A background reader can still share the keyboard with G-Shell;
  terminal ownership is not in this slice
- An exiting process still calls the global tile-console leave path
- SM83 GBX binaries still do not run natively
- QEMU is not ThinkPad validation
