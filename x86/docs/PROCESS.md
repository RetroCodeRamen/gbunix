# TanuX PC P3e process table, spawn, and wait

This note documents the P3e process table and the public `getpid`,
`spawn`, and `wait` calls. It sits on the P3b `int 0x80` ABI, the P3c
loader, and the P3d SDK. It is not G-Shell, not a preemptive scheduler,
and not ThinkPad validation.

QEMU success is not hardware validation. No physical disk is written.

## Goal

Replace the single P2e user identity with a small process table so a
loaded program can start a ramdisk child, wait for that child, and
observe the child's exit or fault status. G-Shell's `getpid`, `spawn`,
`spawn_fg`, and `waitpid` names are mapped in `x86/sdk/`. P3f launches
G-Shell on this table.

## Process table

The table is four BSS slots. PID 1 is the kernel session and is not a
slot. User PIDs start at 2 and are assigned round-robin from a session
counter, skipping any PID that is still held. The counter is capped at
`0x7FFF` and wraps back to 2. A PID implies nothing about the slot
index.

Each held identity carries:

- PID, parent PID, session generation
- ready / running / exited / faulted state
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

At most four user identities may be held at once, including zombies.
A spawn that finds no free slot returns `-EAGAIN`. The focused test
nests `spawn("nest")` until that limit rejects a further child.

## Kernel stacks and TSS ESP0

The boot TSS still starts with the original 4 KiB `tss_stack`. The
16 KiB C stack after kernel BSS is unchanged. Each process-table slot
owns a separate 4 KiB trap stack in BSS.

Before `user_probe_enter`, the kernel sets `tss.esp0` to the running
slot's trap stack. A child entered from inside the parent's `wait`
therefore traps on that child's stack. The parent's `int 0x80` iret
frame and the `loader_wait` / `user_ctx_enter` / `user_probe_enter`
frames stay on the parent's stack. After the child returns, the kernel
restores the previous `tss.esp0`, `probe_kern_esp`/`probe_kern_eip`,
and `isr_frame_ptr`. Nested `wait` repeats the same switch.

Without that switch, a child syscall would reuse the single boot trap
stack and overwrite the waiting parent.

## spawn, wait, getpid

| EAX | Name | EBX | ECX | Result |
|---|---|---|---|---|
| 7 | `getpid` | — | — | current PID |
| 8 | `spawn` | path | argv | child PID |
| 9 | `wait` | pid | — | child status |

`spawn` copies a path of at most 37 characters, resolves `/usr/bin/NAME`,
an explicit packed `/NAME`, a packed basename, a CWD-relative name, or
an overlay program path, validates the effective i386 GBX image, and maps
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

`spawn` does not run the child. The child stays ready, with its pages
allocated and unmapped from the shared user window. `wait` accepts only
a direct child. If the child is ready, the kernel unmaps the parent,
maps the child, switches TSS ESP0 to the child trap stack, and runs
the child to completion while the parent is blocked in the syscall.
Nested `spawn`/`wait` from the child uses the same rule. After the
child exits or faults, its pages are freed, the parent trap stack and
mappings are restored, READY descendants of that child are reaped, the
zombie is collected, and `wait` returns the status. A recovered ring-3
fault returns status 255.

There is no preemptive scheduler. Only one loaded image is mapped at
the fixed user VAs at a time. Suspended parents keep their physical
pages and their trap stacks.

If a parent exits or faults with unreaped children, including a child
that faults while the parent is blocked in `wait`, the kernel frees
ready descendants and collects leftover zombies.

## SDK mapping

`x86/sdk/include/process.h` supplies the G-Shell names:

| SDK call | Kernel path | C result |
|---|---|---|
| `getpid` | `getpid` | PID or `-1` |
| `spawn(path)` | `spawn(path, argv)` with `argv[0]=path` | PID, `-2` missing, `-4` no memory, `-1` other |
| `spawn_fg(path, args)` | `spawn` after splitting `args` on spaces | PID, `-2` missing, `-4` no memory, `-1` other |
| `waitpid(pid)` | `wait(pid)` | status or `-1` |

Table full (`-EAGAIN`) maps to `-1`, not `SPAWN_NODESC`. `SPAWN_NODESC`
is the GBC no-descriptor code and is unused on this PC table. G-Shell
treats any spawn failure other than `SPAWN_NOTFOUND` as a launch error.

P3f adds `yield`, `proc_next`, `proc_info`, and `proc_kill_gen` so
unchanged G-Shell can enumerate and reap its children. `PROC_STATE`
returns 0 for a zombie and non-zero for a live identity. Write
operations stay read-only. See [GSH.md](GSH.md).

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
  spawn return code, and exactly two nested parent resumes
- faulting `fault` child wait status 255
- `orphan` spawns a grandchild and then faults; `wait` returns 255 and
  the parent can still hold three further READY children, proving the
  leaked grandchild slot and pages were recovered
- free pages restored after the run
- `version` reports `TanuX PC P3h`

## Limitations

- No preemption, no concurrent mapped address spaces, no `exec`
- Four held user identities; one mapped user window
- Ready children occupy pages until `wait` or parent exit or fault
- Files stay read-only; P3h adds synthesized directories and per-slot CWD
- P3i stores a 15-character launch basename per slot. `proc_namechar`
  and `proc_snap` read pid, parent, GBC-shaped state, generation, and
  that name. PID 1 is still the kernel session and is not a table slot
- Child descriptors are console 0–2 only
- No signals or pipes; P3f adds the `proc_info` / kill / G-Shell
  launch surface used by unchanged `gsh.c`. A killed child reports
  status 255. `proc_info` answers for any held PID so G-Shell can
  filter jobs by parent
- Boot trap stack and each process trap stack are 4 KiB; the C kernel
  stack after BSS remains 16 KiB. Nest depth is bounded by the four-slot
  table
- SM83 GBX binaries still do not run natively
- QEMU is not ThinkPad validation
