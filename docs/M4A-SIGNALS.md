# V11 M4a — generation-checked signals and explicit default actions

**Status:** implemented on `v11-m4-development` (from M3c `d41e429`, which
includes the validated warm-boot test-only fixes). Development checkpoint,
not a release. All 117 regression modules pass (see [Tests](#tests)); the
independent clean-build comparison passed (76 byte-identical artifacts); physical GBC validation remains pending. GPT reviews,
qualifies and publishes.

## Goal and scope

M4 is "supervision, Unix-style signal semantics and resource objects". M4a
is the first, deliberately small slice. It gives the existing termination
paths one documented signal model. Before M4a the kernel already had:

| Existing mechanism | Status | Catchable |
|---|---|---|
| `proc_kill` / `proc_kill_gen` (GBTop, ROM shell `kill`) | 143 | no |
| Start+Select on the terminal owner (M2e) | 130 | no |
| Write to a pipe with no reader | 141 | no |
| Orphaned live dynamic descendant | 143 | no |
| Lost SRAM backing image (M3a) | 139 | no |
| Whole group deadlocked | 125 | no |

M4a adds:
- one ABI slot, `proc_signal(pid, generation, sig)` at 313B, which checks
  identity and authority together;
- three signals, each with a default action and status 128+n;
- an opt-in **catch** that only records a pending bit, which the process
  polls when it chooses;
- Start+Select treated as SIGINT, under the same rule.

**Kept unchanged:**
- PID 1 and self protection, and the whole `kill_check` authority matrix.
- Zombie and wait-status retention, orphan cleanup and resource reclamation:
  every default action goes through the same `stop_child` → `lifecycle_exit`
  path as `proc_kill_gen`.
- The fixed ISR, the M2d preemption predicate, the context-switch path and
  the M3 swap paths.

**Not done (deliberately):**
- No handler or callback is ever run by the kernel: no IRQ-time or
  scheduler-time entry into application code and no signal frames.
- No wakeup or EINTR for blocked calls.
- No stop/continue signals, process groups or broad resource-object changes.
- No G-Shell `kill` built-in, and no GBTop change (it has 5 bytes free).
  *Later:* [M4b](M4B-SUPERVISION.md) adds the G-Shell `kill` built-in and a
  GBTop signal column, in userspace only.

## Semantics

### `int proc_signal(int pid, int generation, int sig)` — slot 313B

`pid > 0` sends `sig` to the process whose PID **and** 15-bit generation
both match the same descriptor. The lookup and the action happen in one
system call: the kernel is non-preemptible, so no other task runs in
between. Checks run in this order, and a refused call changes nothing:

| Result | Meaning |
|---|---|
| -1 `SIG_INVALID` | no task group; unknown signal; high byte set |
| -2 `SIG_NOPROC` | no held PID with that generation (never existed, reaped, or descriptor reused) |
| -4 `SIG_EXITED` | identity still held (zombie or finished job) but the process has ended: nothing delivered |
| -3 `SIG_DENIED` | the `proc_kill_gen` policy (`kill_check`): never PID 1, never the caller; root may signal any process; parents may signal their children; a terminal-owning direct child of root may signal sibling jobs that no one is waiting for in the foreground |
| 0 | delivered (default action taken, or recorded as pending), or probe passed |

| Signal | Number | Catchable | Default action (status for waitpid and `PROC_EXIT`) |
|---|---:|---|---|
| probe | 0 | – | none; only checks identity and authority |
| `SIGINT` | 2 | yes | terminate, 130 |
| `SIGKILL` | 9 | no | terminate, 137 |
| `SIGTERM` | 15 | yes | terminate, 143 |

A default action is the ordinary termination path. The target becomes a
zombie that keeps its PID, generation and status for its owning parent. Its
executable extent, workspace leases, stream endpoints, mailbox, sleep state
and SRAM backing (if suspended) are released, and a waiting parent is
woken. Its live dynamic descendants are orphan-terminated (143) and their
identities end. If the target owned the terminal, the terminal returns to
the nearest surviving owner.

### Catching (polled, never called back)

`pid == 0` operates on the caller:

| Call | Effect | Returns |
|---|---|---|
| `sig_catch(mask)` = `proc_signal(0, mask, 0x40)` | set the catch mask: `SIGF_INT` 1, `SIGF_TERM` 2; other bits are -1 | the previous mask |
| `sig_pending()` = `proc_signal(0, 0, 0x41)` | read the pending mask and clear it | the pending mask |

When a caught signal arrives and the same signal is **not** already pending,
the kernel sets the pending bit and does nothing else. The target keeps its
state (new, ready, blocked on mail/child/pipe, sleeping, staged or
SRAM-suspended), wait target, sleep count, image and backing.

**Escalation.** A caught signal that arrives while the same signal is still
pending takes its default action. So a program that catches signals but
stopped polling can always be ended by a second SIGINT or SIGTERM, and
always by SIGKILL.

Other rules:
- Pending bits are cleared only by `sig_pending()` or by the end of the
  process.
- Clearing a catch bit leaves an existing pending bit reported. The next
  such signal takes the default action.
- Every new process starts with an empty mask and no pending signals. Spawn
  clears its descriptor's byte, so a reused descriptor never inherits a
  mask. Group start clears every byte. The root can set a mask, but nothing
  can signal it.
- **No wakeup.** A pending signal does not interrupt `recv_wait`, `waitpid`,
  `sleep_ticks`, pipe I/O or input waits. The program sees it at its next
  `sig_pending()`. Use a second signal, SIGKILL, GBTop or the emergency
  chord to end a program that never polls.

### Start+Select

The M2e latch and its scheduler-boundary execution are unchanged.
`interrupt_service` (scheduler only, IME off, after the outgoing context is
saved, terminal owner revalidated) now jumps to `sig_chord`:
- if the owner catches SIGINT and it is not pending, the pending bit is set
  and the scheduler continues;
- otherwise the owner ends with 130, exactly as before.

The held-chord bit still needs a release before the chord can trigger
again, so ending a catching program that does not poll takes two
deliberate presses. The four-button emergency chord is unchanged.

### Unchanged forced paths

These are kernel decisions, not signals, and cannot be caught:
- `proc_kill` and `proc_kill_gen` stay forced termination with status 143.
  GBTop, the ROM shell `kill` and any existing callers behave exactly as
  before, and the supervisor always has an uncatchable stop.
- Orphan termination (143), write to a closed pipe (141), lost backing (139)
  and group deadlock (125).

### Observation

`proc_info(pid, PROC_SIGNALS)` (field 16) returns the live target's byte:
- bits 0–1: pending SIGINT, SIGTERM;
- bits 4–5: caught SIGINT, SIGTERM;
- 0 once the process has exited.

The field is readable by anyone, like the other `proc_info` fields.

## Implementation

| Where | What |
|---|---|
| `kernel/proctable.py` | `SIGS`: one byte per descriptor in WRAM bank 6 at DCE0–DCE8, directly after the M3 swap records. Fixed WRAM has no free bytes (every free region is full), so no fixed WRAM is used. Bank-6 free space drops from 800 to 791 bytes. |
| `kernel/signals.py` (new) | Fixed ROM: `sd_signal` (ABI entry; calls the service; for a default action it disables interrupts and calls `stop_child`, as `sd_kill` does) and `sig_chord`. Bank 15: `service_signal_op` (argument, identity, authority and pending logic) and `info_signals`. |
| `kernel/monitor.py` | `interrupt_service` jumps to `sig_chord` instead of loading 130; `proc_info` field 16 |
| `kernel/spawn.py` | clears `SIGS[d]` at publication (bank 6 is already mapped there) |
| `kernel/processes.py` | clears all `SIGS` at group start (bank 6 is already mapped) |
| `kernel/build.py`, `kernel/services.py` | slot 313B, `signal_op` thunk, `/lib/abi` text (106 entry points) |
| `c_sdk/sdcc/process.h` | `proc_signal`, `SIGINT`/`SIGKILL`/`SIGTERM`, `SIGF_*`, `sig_catch`, `sig_pending`, `SIG_*` errors, `PROC_SIGNALS` |

**Concurrency.**
- `SIGS` is written only by kernel code: the syscall service with IME off
  around the bank-6 read-modify-write, the scheduler-only `sig_chord` with
  IME off, and spawn and group start inside the kernel. The ISR never
  touches it.
- The service saves and restores SVBK, and so does `sig_chord`. The test
  checks the caller's SVBK after every call.
- The termination path is exactly `sd_kill`'s: DI, `stop_child`, DE = 0,
  EI.

**Slot space.** 313B is the last slot that fits below 3140. The table now
ends at 313E, with 2 spare bytes. Further signal or supervision operations
must reuse slots (as `pid == 0` does here) or move the table.
*Superseded by [system-call ABI 6](ABI-EXPANSION.md):* the direct tier
stays at 106 slots, and new services (from M4b on) take numbered extended
IDs through the gate at 313E.

## Resources (vs M3c `d41e429`)

| Item | M3c | M4a | Delta |
|---|---:|---:|---:|
| Fixed ROM free | 1,266 | 1,205 | −61 |
| Resident bank 1 free | 138 | 121 | −17 |
| Service bank 15 free | 5,685 | 5,357 | −328 |
| Fixed WRAM | – | – | 0 |
| Bank 6 free | 800 | 791 | −9 (`SIGS`) |
| ABI slots | 105 | 106 | +1 (313B) |
| Factory executables | 64 | 64 | unchanged (header-only SDK change) |
| ISR, context save/restore | – | – | unchanged |

**Instruction counts.** Measured on the real ROM in the instruction
harness (128K), from the ABI call to the return, including the bank-15
thunk:

| Path | SM83 instructions |
|---|---:|
| `proc_signal` probe (sig 0), allowed | 139 |
| refused: stale generation | 110 |
| caught SIGTERM recorded (pending bit set) | 176 |
| `sig_pending()` read-and-clear | 70 |
| SIGKILL default action, including the whole lifecycle | 721 |
| reference: `proc_kill_gen` on the same target | 666 |
| Start+Select recorded (`interrupt_service`, scheduler) | 41 |

A default action costs 55 more instructions than `proc_kill_gen` (the
thunk and argument parse); both run the same lifecycle. When a chord is not
pending, the scheduler costs nothing extra: the `interrupt_service` test
that comes before it is unchanged. Spawn adds one 10-byte store sequence
and group start clears 9 bytes.

## Tests

All runs are serial, use SDCC `/home/aj/Documents/Development/GameBoyWin/tools/gbdk/bin/sdcc`,
and run on 2026-12-21.

| Module | What | Result |
|---|---|---|
| `tests.test_signals` (new, no SDCC) | Real ROM, instruction harness, hand-built tables, 128K and mirrored 32K. Coverage: EINVAL / ESRCH / EXITED / EPERM order with no state change (unknown signals, high byte, stale low and high generation byte, unknown PID, root, self, child → parent, unrelated job, outside a group, a reused descriptor, zombie); probe with no effect; SIGINT/SIGTERM/SIGKILL defaults 130/143/137 with zombie identity kept, extent and lease reclaimed, waiting parent woken, dynamic child orphan-ended (143), unrelated job's memory untouched; catch-mask set and previous value, invalid masks and ops; pending read-and-clear; escalation; SIGKILL uncatchable; uncatching; caught signal in every live state (new, ready, recv, wait, sleep, pipe read and write, staged) leaves state, wait target, sleep count and memory unchanged; an SRAM-suspended catcher is recorded with its backing untouched, resumes with the bit kept, and a suspended target ended by default frees its backing; Start+Select recorded, second chord 130, uncaught 130, root never interrupted, SVBK restored on the record path; `PROC_SIGNALS` | PASS 128K, PASS 32K |
| `tests.test_signals_native <sdcc>` (new) | Real ROM with real timer IRQs (`IrqCPU`, period 1499) and independently compiled SDCC GBX imported to GBUFS, 128K and 32K. Coverage: root, self and argument denials; stale generation; reaped identity; polled SIGTERM exits 77; caught SIGTERM to a `recv_wait`-blocked worker keeps it blocked, then the mail arrives and it reports the pending bit (59); a preempted non-polling catcher ends with 130 after SIGINT twice, and with 137 after SIGTERM then SIGKILL; a reused descriptor starts with mask 0 and SIGTERM ends it (143); Start+Select on a catching foreground program is recorded (it exits 66); a non-polling catcher is recorded on the first press and ended (130) by a second press after release | PASS 128K, PASS 32K |
| Mutation: no spawn-time clear | native test | FAIL (leader aborts), as intended |
| Mutation: no generation low-byte compare | direct test | FAIL at "stale low byte", as intended |
| Full serial suite | all 117 `tests/test_*.py` modules (115 from M3c plus the two new ones), one subprocess each, SDCC path passed where needed, in a separate copy of the working tree with demo and QA saves rebuilt | **117/117 PASS** (36.5 min). Includes `test_m2e_scheduler`, `test_m2e_interrupt_pyboy`, `test_preemption(_pyboy)`, `test_scheduler(_pyboy)`, `test_supervision`, `test_lifecycle`, `test_gbtop_pyboy`, `test_swap*`, `test_gsh_swap_pyboy`, `test_compact`, `test_services`, `test_memory_inventory` |
| `tools.verify_reference` | ABI table and catalog | PASS: 106 slots, 64 executables |

The independent clean toolchain rebuild and artifact comparison (M3c's
76-artifact check) was **not** run for M4a. Physical GBC validation is
deferred, as for M2d–M3c.

Commands:
```
../venv/bin/python build.py
../venv/bin/python -m tools.make_demo_save && ../venv/bin/python -m tools.make_demo_save --full
../venv/bin/python -m tools.qualify --build
../venv/bin/python -m tools.resource_report > docs/RESOURCE-REPORT.json
../venv/bin/python -m tests.test_signals
../venv/bin/python -m tests.test_signals_native /home/aj/Documents/Development/GameBoyWin/tools/gbdk/bin/sdcc
../venv/bin/python -m tools.verify_reference
```

## Work log

1. Read the V11 architecture, roadmap, process supervision, ABI and memory
   documents, and the M2e and M3a–M3c work logs. Then read the lifecycle,
   kill, interrupt, spawn, scheduler, swap and service-thunk code and the
   direct and native harnesses.
   - Kill authority, generation checks, zombies and orphan cleanup already
     existed.
   - What was missing was a documented signal model, distinct statuses,
     and a way for a program to ask not to be ended.
2. Chose a polled-catch design. Kernel-invoked handlers would need an
   application entry from the scheduler or the ISR; the task excludes that,
   and it would weaken the M2d predicate. Escalation keeps every process
   killable.
3. Found no free fixed WRAM (all four free regions are full). Bank 6 has
   800 free bytes, so one byte per descriptor goes there.
4. Found that only one ABI slot fits (313B), so caller operations use
   `pid == 0`.
5. Implemented the kernel changes. Review found two register bugs before
   the first run: A was clobbered by the SIGKILL status load, and the op
   byte in L was clobbered by the address computation. Both were fixed.
6. `tests.test_signals`. The first run's two failures were test assumptions,
   not kernel defects:
   - M3 resume wakes a RECV process to READY (documented M3 behaviour);
   - the chord's termination path leaves SVBK to the scheduler, as before
     M4a. Only the record-only path must keep it.
7. `tests.test_signals_native` passed on its first run on both profiles.
8. Mutation checks, each on a rebuilt ROM; the correct ROM was rebuilt
   afterwards:
   - without the spawn-time clear, the native leader aborts before
     `sigleadok`;
   - without the generation low-byte compare, the direct test fails at
     "stale low byte".
9. Updated the slot counts (`tools/verify_reference`, `tests.test_compact`),
   ABI.md, SDK header, resource report and documentation. Ran the full
   serial suite in a separate copy of the working tree: 117/117 passed.
10. Measured instruction counts (table above).

Independent qualification: all 117 regression modules passed, and a clean checkout of 4b718f7 rebuilt 76 byte-identical artifacts (106 verified ABI slots, 64 cataloged executables). See [suite results](benchmarks/m4a-full-regressions.json) and [reproducibility](benchmarks/m4a-reproducibility.json). Physical GBC validation remains deferred.
