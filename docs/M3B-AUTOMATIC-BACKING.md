# V11 M3b — automatic SRAM backing policy: progress

**Status:** implemented on `v11-m3b-development` (from software-qualified
07f242c), software-qualified development checkpoint. Built and focused-tested on 2026-12-21 (second
session): the build succeeds, the M3b direct and native tests pass on 128K and
32K, the M3a focused regressions pass, and `tools.verify_reference` passes
(105 ABI slots, 64 executables). Independent qualification passed all 113 regression modules and 76 clean-built artifacts
([commands](#commands-for-independent-execution), [measured](#measured-results-2026-12-21)).

## Goal and scope

M3b adds an opt-in, bounded policy on top of M3a's explicit `proc_swap`:

* **Automatic admission.** When an ordinary native spawn fails because no
  extent fits, the kernel suspends at most **one** eligible victim, and only
  one whose removal provably makes the new image fit. Spawn then retries the
  fit once.
* **Automatic restore.** An auto-suspended process is copied back to its
  **exact original** bank/range once that range is free, at a safe non-IRQ
  syscall boundary.
* **Unchanged:** explicit `proc_suspend`/`proc_resume`, manual `T`
  semantics, kill, group teardown, cold boot, faults, ABI count (105) and
  descriptor count (9).

## Control: opt-in, root-level, off by default

`proc_swap(0, mode, 3)` (`PROC_SWAP_POLICY`, SDK `proc_swap_policy(on)`)
uses the **existing** slot 3138. No new ABI entry was added.

- `mode` must be 0 or 1. Returns the previous mode (0/1).
- Only the session root may call it (`CURRENT_PID == 1`); anyone else gets
  `SWAP_DENIED` (-3).
- pid ≠ 0, mode ∉ {0,1}, or no active group → `SWAP_INVALID` (-1).
  Op 3 with a PID therefore stays invalid, as `tests.test_swap` expects.
- State lives in `SWAP_POLICY` (C9AE). This is the former M1b `FG_PENDING`
  byte, unused since M1b, inside the audited process-lifecycle region. It is
  now part of the `zero_spans` run cleared at every group start and teardown
  (including `stack_abort` → `group_clear`). Every existing caller and
  regression therefore keeps M3a semantics unless the root opts in.
- Disabling the policy does **not** strand images: processes already
  auto-suspended are still restored.

| SWAP_POLICY bit | Meaning |
|---|---|
| 7 `POL_ON` | policy enabled |
| 6 `POL_PENDING` | a restore pass was requested by a release |
| 5 `POL_AUTO` | automatic images may exist (cleared by a pass that finds none) |
| 4 `POL_WOKE` | the one idle wake for the current request was spent |
| 0–3 | last victim descriptor (rotation cursor) |

## Auto versus user suspension

The 16-byte bank-6 record had one spare byte. **Byte 15 is now the origin:**
1 for automatic, 0 for explicit.

- Every suspend writes byte 15.
- It is only read while `STATE` bit 7 is set, so a reused descriptor can
  never inherit it.
- A successful resume (explicit or automatic) clears it, together with the
  block count.
- The restore pass resumes **only** origin-1 records. An explicit (manual
  `T`) suspension is never resumed automatically.
- An auto-suspended process can still be resumed explicitly
  (`proc_resume`) or killed (143, backing freed at once).

## Admission (spawn → `swap_evict` → `swap_auto` service)

Hook: `kernel/spawn.py`, only on the existing "no span" branch and only when
`SEGCOUNT == 0`. Nothing is added to the successful spawn path.

`swap_evict` (bank 1) returns carry (spawn keeps -4/-5) unless:

- the policy is on;
- SP is in the CF page with at least `HEADROOM` = 0x40 bytes left.

The `swap_auto` service (bank 15) then also refuses unless all of these hold:

- a group is active;
- `SEG_N == 0` and `SEG_DIRECT == 0` (no GBX6 transaction);
- `SPAWN_MODE` bit 1 is clear (not a staged spawn: no staged/segmented
  rollback paths are used);
- the volume is not write-blocked.

**Victim choice (`sw_pick`).** Two passes over descriptors 1..8 in rotating
order, starting after the last victim:

- pass 0 takes blocked processes (RECV, WAIT, SLEEP);
- pass 1 takes NEW and READY.

A candidate must be eligible (`sw_eligible`) **and** pass `sw_fit`. That is
the `ext_fit` algorithm (same candidate starts and overlap test) with the
candidate's extent ignored. It proves that suspending this one victim makes
`span+1` granules fit. The work is bounded: at most 16 candidates, each one
fit test.

**Never a victim:**

- the root (descriptor 0) or the caller;
- the terminal owner or any of its ancestors;
- any state other than NEW, READY, RECV, WAIT and SLEEP: so not free,
  staged (5), pipe READ/WRITE, or already suspended;
- non-dynamic (prelinked) or `F_FG` processes, or any with segment bits;
- a workspace lease holder;
- any stream endpoint owner (WR, RD, IN, OUT);
- a process some live process is in `S_WAIT` on;
- anything outside pool banks 2–5.

The victim is then suspended through the **unchanged M3a path** (all M3a
checks, sweep, FLOOR=4, tag/claim, copy, verify, publish), with origin 1.

- **Bounded:** one suspension attempt per failed spawn, with no retry on
  another victim.
- **On any failure** (ENOSPC, verify, busy) the M3a rollback has already
  freed every block. Spawn returns its existing -4/-5. Nothing leaks, and
  `SWAP_POLICY` (cursor, bits) is unchanged.
- **On success** the publish step sets `POL_AUTO|POL_PENDING` and the cursor.
  `POL_PENDING` is set so that if the spawn later fails (bad image), the
  victim comes back at the next boundary. If the spawn succeeded, the
  victim's range overlaps the new image: before eviction nothing fit, so
  the fit must use the freed range. That next pass is then a cheap no-op.
  No evict/restore ping-pong is possible without a new spawn.

## Restore (release → request → boundary → `swap_restore` service)

**Request.** `release_slot` (every exit, kill, orphan and lost-image
termination, with IME off) sets `POL_PENDING` only if `POL_AUTO` is set:
`bit 5,(hl); jr z; set 6,(hl)`. No SRAM work happens there. An explicit
suspend also frees an extent and sets the request under the same condition.

**Boundaries.** `swap_boundary` (bank 1) is called at:

- SDCC `yield()` (`sd_yield`; raw `proc_yield` is unchanged);
- `sleep_ticks` entry;
- each iteration of the `recv_wait` retry loop;
- each iteration of the `waitpid` check loop.

These are kernel entries with IME on and no transaction open. Unless a
request is pending the cost is one flag test: `ld a,(nn); and; ret z`. Any
other syscall that ends up rescheduling still passes through the existing
scheduler unchanged.

**Pass.** With enough headroom, the boundary calls `swap_restore`:

1. It clears `POL_PENDING` and `POL_WOKE`.
2. It scans descriptors 1..8 for suspended, origin-1 records.
3. It checks each record's range (same lease and overlap test as M3a
   resume).
4. It resumes **at most one** through the M3a resume path. After a restore
   the request stays set, so the next boundary continues.
5. When no automatic image is left, `POL_AUTO` is cleared, and releases stop
   requesting passes.

If the image is bad, resume fails closed (-9) and the resident boundary
terminates the process with 139 through `stop_child` (the same code as
`sd_swap`). The pass is skipped while the volume is write-blocked.

**Idle wake (starvation fix found while checking the design).** Suppose
every live task is blocked: for example, the root waits in `recv_wait` for
mail from an auto-suspended victim, and the admitted process has exited. No
boundary ever runs, and the old idle path would declare a group deadlock
(125).

So `schedule_idle` now calls `swap_idle_wake` before `group_deadlock`. If
`POL_PENDING|POL_AUTO` are set and `POL_WOKE` is clear:

- it sets `POL_WOKE`;
- it makes the first RECV or WAIT task READY (`WAIT=0`);
- it switches to that task.

Both syscall loops re-test their condition and pass `swap_boundary`, which
runs the restore. This is only a STATE/WAIT write, so it is safe even when
reached from the timer path. Sleepers and pipe waiters are never woken
spuriously. At most one wake per request, so no livelock: if the pass
restores nothing (or is skipped for headroom), the next idle declares 125
exactly as before.

## Safety analysis

- **IRQ / preemption.** Every SRAM copy runs in a bank-15 service called
  from a syscall: either spawn (inside `sd_spawn*`) or a blocking/yield
  syscall entry. The ISR never preempts kernel code: the interrupted PC is
  in ROM and `BANK1_SIGNATURE` fails while bank 15 is mapped. Only the
  publish and commit run with IME off, as in M3a. No new hot-dispatch work:
  the scheduler and ISR are unchanged, apart from the idle-stuck branch,
  which is reached only when nothing is runnable.
- **Mapper / SVBK.** Both services save the caller's SVBK in `SW_SVBK` and
  restore it, together with SRAM bank 0, on every exit (`sw_exit` /
  `sw_restore`, or `sa_fail`). The service thunks restore ROM bank 1.
- **IOBUF.** The scratch is C700–C721 (34 bytes; M3a used 29).
  - Spawn's own scratch is C697–C6CE plus the proctable globals, so there is
    no overlap.
  - The only IOBUF user inside spawn is `rel_get` (GBX5 relocation
    buffering). It runs after the fit and starts with `XS=0`, so nothing is
    live across `swap_auto`.
  - `sw_fit` uses XI/XS/XE, which are not live at the fit failure.
  - The spawn file descriptor stays open, and its FD-table position is
    untouched.
  - The boundaries are syscall entries, where no IOBUF data is live.
- **Stack.** The deepest automatic path is the boundary → lost-image
  `stop_child` → `release_slot` → `swap_sweep` thunk. It is ≈30 bytes below
  the hook's SP with IME off; the admission path is ≈18 bytes plus a
  6-byte IRQ frame. `HEADROOM`=0x40 keeps ≥34 bytes of margin above
  GUARD. With too little headroom the automatic work is skipped: spawn
  keeps -4/-5 and the request stays pending. `tests.test_swap_auto` prints
  the lowest SP seen inside the services.
- **Lost image, kill, teardown, cold boot.** These are the M3a mechanisms
  (139 termination, sweep mode 1 on release, mode 0 on teardown and boot).
  `SWAP_POLICY` is cleared with the group.
- **Durability.** M3b adds no SRAM write besides M3a's backing writes. Power
  loss leaves only tagged map-2 blocks, which boot reclaims.

## Evaluated and deferred

- **Multi-bank / GBX6.** A segmented process owns extra slot descriptors
  (`FLAGS == 0x20`), each with its own extent, and far calls switch the
  mapped slot. Backing it would mean suspending and restoring every slot
  atomically, with a record per slot, and the current record has room for one
  extent. **Deferred.** GBX6 processes, and any spawn with `SEG_N`/`SEG_DIRECT`
  set, are excluded.
- **Leases.** A lease is a whole 4 KiB bank of untyped workspace with no
  image layout. Backing it needs a page policy and a way to re-lease the
  same bank. **Deferred.** Lease holders are never victims.
- **Relocation.** No relocation. Restore needs the exact original range.
  **Same-address conflicts:**
  - a newer image placed in that range, heap growth of a neighbour, or a new
    lease of the bank all delay the restore until the range is free again;
  - two automatic images whose ranges overlap are restored one at a time, in
    descriptor order, whichever range is free first;
  - a long-lived occupant keeps the victim suspended indefinitely. The
    victim can always be killed or resumed explicitly once the range is free.
- **Lease release** (`bank_free`) does not request a restore pass. The next
  release, or an auto/explicit suspension, does. This is documented, not
  fixed, to keep the hook count minimal.

## Files changed

| File | Change |
|---|---|
| `kernel/state.py` | `SWAP_POLICY = 0xc9ae` |
| `kernel/processes.py` | `zero_spans` covers SWAP_POLICY; `sd_yield` boundary; `idle_stuck` → `swap_idle_wake` before `group_deadlock` |
| `kernel/blocking.py` | boundary in the `recv_wait` retry loop, the `waitpid` check loop and `sleep_ticks` entry |
| `kernel/lifecycle.py` | `release_slot` requests a pass if `POL_AUTO` |
| `kernel/spawn.py` | `swap_evict` + one fit retry on the no-span branch (unsegmented only) |
| `kernel/services.py` | thunks `swap_auto`, `swap_restore` |
| `kernel/swap.py` | resident `swap_lost_check`, `swap_evict`, `swap_boundary`, `swap_room`, `swap_idle_wake`; service: op 3, origin byte, `sw_suspend`/`sw_resume_d` entry points, `sw_load`, `sw_range`, `sw_origin`, `service_swap_auto`, `sw_pick`, `sw_eligible`, `sw_fit`, `service_swap_restore` |
| `c_sdk/sdcc/process.h` | `PROC_SWAP_POLICY`, `proc_swap_policy(on)` |
| `docs/ABI.md`, `ROADMAP.md`, `ARCHITECTURE-V11.md`, `M3-BACKING-DEVELOPMENT.md` | M3b pointers |
| `tests/test_swap_auto_direct.py` | new, no SDCC |
| `tests/test_swap_auto.py` | new, SDCC native |

No existing test was deleted or weakened.

## Tests

| Module | Coverage |
|---|---|
| `tests.test_swap_auto_direct` (no SDCC; 128K and mirrored 32K) | Real emitted entry points with a hand-built table. **Policy op** through `sd_swap`: previous value, root only (-3), invalid args, other bits kept, outside a group. **Refusals** with no change: off by default, headroom (SP CF30), SP outside CF, `SEG_N`, `SEG_DIRECT`, staged `SPAWN_MODE` 2/3, `JFAULT`, no group. **Exclusions** applied to all four candidates: stream endpoints, `F_FG`, prelinked, segment bits, states STAGED/READ/WRITE/suspended/free, terminal owner and ancestors, waited-for, lease holder plus caller plus terminal owner, and the no-single-removal-fits layout. **Choice:** default, blocked-first (SLEEP, RECV, WAIT), rotation and wrap, never the caller, NEW, ancestors excluded, streams, lease, fit proof (a victim freeing only 64 granules is skipped). Each choice checks the record (bank/base/last/origin 1), blocks equal to the map-2 set, the tags, payload equal to the image, `SWAP_POLICY` and that the span fits afterwards. **Restore:** same-range conflict (pass done, image kept); boundary no-op with nothing pending; `release_slot` sets the request; headroom-deferred; exact restore with the image byte-identical, RECV→READY with mail kept, origin and count cleared; request continues, then clears `POL_AUTO`. **Idle wake:** none when nothing is pending; one wake of a RECV root, then 125 (carry); the pass clears `POL_WOKE`; sleepers never woken. **Manual T never auto-resumed,** even beside an automatic image that is; explicit resume of both kinds; kill while auto-suspended frees the backing and the request clears. **Lost image:** -9 from the service; through `swap_boundary` the process is terminated with 139 and the backing freed. **Rollback:** ENOSPC with 9 free blocks; an SRAM write flipped in the payload copy leaves no map-2 entry, the victim resident and its image intact. Volume clean, free blocks equal at the end. |
| `tests.test_swap_auto <sdcc>` (128K, mirrored 32K, timer periods 397 and 1499, plus a 6-free-block ENOSPC run) | Four independently compiled ~3 KiB pattern-checking workers fill banks 2–5. Covered: off by default (-4/-5, nothing moves); non-root child denied; with the policy on, the blocked receiver is evicted and the new image takes its bank; mail sent while it is suspended is kept; it stays `T` while the range is taken; `waitpid` of the killed admitted process restores it to the same bank/base/generation, then it answers with its image intact; manual `T` stays across releases and boundaries, then resumes explicitly; repeated admission; kill while auto-suspended; policy off again; one left auto-suspended for teardown. Volume clean, no map 2, no live descriptor. Prints admission, restore and boundary instruction counts, SRAM writes, the lowest service SP and the preemptive switch median. |
| PyBoy | Not added. With no UI change (GBTop stays at 4,091/4,096), the native instruction-harness test exercises the same kernel paths. A PyBoy G-Shell scenario would need a root-side opt-in, which G-Shell does not expose. |

## Commands for independent execution

Run serially (one SDCC/PyBoy job at a time, `OPENBLAS_NUM_THREADS=1`):

```
cd /home/aj/Documents/Development/gbunix-release-import/v11-m3b
OPENBLAS_NUM_THREADS=1 ../venv/bin/python build.py
OPENBLAS_NUM_THREADS=1 ../venv/bin/python -m tests.test_swap_auto_direct
OPENBLAS_NUM_THREADS=1 ../venv/bin/python -m tests.test_swap_storage
OPENBLAS_NUM_THREADS=1 ../venv/bin/python -m tests.test_swap /home/aj/Documents/Development/GameBoyWin/tools/gbdk/bin/sdcc
OPENBLAS_NUM_THREADS=1 ../venv/bin/python -m tests.test_swap_faults /home/aj/Documents/Development/GameBoyWin/tools/gbdk/bin/sdcc
OPENBLAS_NUM_THREADS=1 ../venv/bin/python -m tests.test_swap_auto /home/aj/Documents/Development/GameBoyWin/tools/gbdk/bin/sdcc --measure
```

Then check `dist/KERNEL-LAYOUT.json` and `dist/SERVICE-LAYOUT.json` against
07f242c (fixed 1,293, mapped 290, service 6,511 free) and run the usual
qualification (111 + 2 modules, 76 artifacts).

## Measured results (2026-12-21)

All runs were serial with `OPENBLAS_NUM_THREADS=1`. The baseline is 07f242c, built in a
`git archive` copy, with the same SDCC and the same harness.

**ROM free bytes** (from `dist/KERNEL-LAYOUT.json` and `dist/SERVICE-LAYOUT.json`):

| Region | 07f242c | M3b | Delta |
|---|---|---|---|
| Fixed ROM | 1,293 | 1,266 | −27 |
| Mapped resident bank 1 | 290 | 148 | −142 |
| Service bank 15 | 6,511 | 5,685 | −826 |

**WRAM:** 0 new bytes. `SWAP_POLICY` reuses C9AE, which is in the symbol-free gap
between `SPAWN_MODE` (C9AD) and `LAUNCH_ARGS` (C9B0). No baseline emitter
references it, and a write watch on C9AE over the full baseline
`test_swap` 128K workload saw 0 writes. IOBUF scratch grows by 5 transient bytes. Bank 6
is unchanged (record byte 15).

**ABI:** 105 slots, unchanged (`tools.verify_reference` PASS).

**Cost of M3a explicit operations** (`tests.test_swap --measure`, instructions):

| Operation | 07f242c | M3b |
|---|---|---|
| Worker suspend 128K / 32K | 46,330–46,372 / 39,909–40,097 | 46,340–46,382 / 39,919–40,107 (+10: origin byte, policy bookkeeping) |
| Worker resume | 24,892–25,122 | 24,901–25,131 (+3..+9) |
| Refusals | 57–360 | 62–366 (+5/6: op-3 dispatch) |
| SRAM writes/reads per suspend and resume | 1,688 / 2,191, 4 / 1,692 | identical |
| Preemptive switch median (ISR..RETI) | 1,794.5–1,810 | 1,778–1,810 |

The switch medians move by ±16 only because of which samples land where; the ISR and the
preemption scan have no M3b changes.

**M3b costs** (`tests.test_swap_auto --measure`, period 1499):

| Item | 128K | 32K |
|---|---|---|
| Automatic admission (`swap_auto`: pick + suspend of a ~3 KiB victim) | 72,992–73,762 instr, 2,836–2,884 SRAM writes | 66,676–67,446 instr, same writes |
| Refused admission (policy on, ENOSPC at 6 free blocks) | 8,307 instr | 2,370 instr |
| Automatic restore (`swap_restore` incl. resume) | 41,120 instr | 41,120 instr |
| Restore pass with nothing to restore | 137–541 instr | 137–354 instr |
| `swap_boundary` with nothing pending (yield/sleep/recv_wait/waitpid) | 3 instr | 3 instr |
| Lowest SP inside M3b services | CFD6 (ENOSPC run CFE2) | CFD6 (ENOSPC run CFE4) |
| Native workload switch median | 2,005 (with 3 KiB workers) | 2,005 |

**Focused runs, actual output:**

```
tests.test_swap_auto_direct
PASS 128K capacity 240 : opt-in root control, refusals, every exclusion, blocked-first, rotation, fit proof, same-range conflict, exact restore, manual T never auto-resumed, kill, lost image 139, ENOSPC and verify rollback
PASS 32K capacity 48 : (same)
PASS: V11 M3b automatic backing services on both profiles.

tests.test_swap_auto <sdcc>   (periods 397 and 1499, plus ENOSPC)
PASS 128K period 397: 3 automatic admissions, 1 automatic restores, 8 explicit proc_swap calls; lowest SP in M3b services CFD6
PASS 128K period 1499: 3 automatic admissions, 1 automatic restores, 8 explicit proc_swap calls; lowest SP in M3b services CFD6
PASS 128K with 6 free blocks (ENOSPC) period 1499: 0 automatic admissions, 0 automatic restores, 4 explicit proc_swap calls; lowest SP in M3b services CFE2
PASS 32K period 397: 3 automatic admissions, 1 automatic restores, 8 explicit proc_swap calls; lowest SP in M3b services CFD6
PASS 32K period 1499: 3 automatic admissions, 1 automatic restores, 8 explicit proc_swap calls; lowest SP in M3b services CFD6
PASS 32K with 6 free blocks (ENOSPC) period 1499: 0 automatic admissions, 0 automatic restores, 4 explicit proc_swap calls; lowest SP in M3b services CFE4
PASS: V11 M3b automatic admission, exact restore, manual isolation, kill, policy off, ENOSPC rollback, teardown reclaim on both profiles.

tests.test_swap_storage   PASS 128K, PASS 32K
tests.test_swap_faults    PASS (32K faults, power cut at 6 write points)
tests.test_swap --measure PASS 128K, 128K ENOSPC, 32K, 32K ENOSPC
tools.verify_reference    PASS: 105 compiled ABI jump slots and 64 compiled/cataloged factory executables
```

Not run here: the full suite, `test_swap_pyboy`, and non-measure `test_swap` at period 397.

## Known risks for qualification to look at first

1. Bank 1 now has 148 bytes free (from 290). Future resident additions are tighter.
2. G-Shell's stack depth at spawn is still unmeasured. G-Shell has no opt-in, so
   this matters only once a root UI enables the policy. If its SP is below
   CF40 at `swap_evict`, admission is silently skipped (-4/-5).
3. `sd_yield` pushes 2 more bytes before `proc_yield`, and `waitpid` passes
   `swap_boundary` on every loop iteration. Both cost 3 instructions when
   nothing is pending, as measured.
4. Automatic admission is expensive: about 73k instructions per ~3 KiB victim,
   paid inside the spawning task's syscall. It is not on any IRQ path.

## Work log

1. The host hit its process limit at session start, so reading used file
   tools. I read the M3a log, ARCHITECTURE-V11, ROADMAP, `swap`, `spawn`,
   `extents`, `proctable`, `lifecycle`, `blocking`, `processes` (scheduler,
   `kill_check`, `check_slots`), `clock` (preemption predicate), `stack`,
   `streams`, `segments`, `services`, `monitor`, the SDK header and the M3a
   tests.
2. Design: one-victim fit proof, origin byte, C9AE policy byte, pending
   request on release, syscall-boundary restore.
3. Wrote the emitter code and the SDK/ABI docs.
4. Desk check found a starvation case (all tasks blocked while a restore is
   pending ⇒ 125). Fixed with a one-shot idle wake, and moved the
   recv/waitpid hooks into their retry loops so a woken task reaches one.
5. Wrote `tests.test_swap_auto_direct` and `tests.test_swap_auto`, then
   desk-checked them: fixed int keys passed as `**kwargs`, a wrong `fits`
   assertion and missing backing cleanup between scenarios.
6. **Blocker:** `python build.py` and every other shell command needed an
   approval the session could not give. Per instructions, I stopped there
   rather than retrying. Nothing has been built, run or measured.
7. **Second session (2026-12-21):** the build succeeded on the first attempt.
   - `test_swap_auto_direct` had one test bug: the "already suspended" exclusion
     case asserted that nothing was suspended afterwards. It now compares
     against the state before the call. After that it passed on both profiles.
   - `test_swap_auto` passed 128K at period 397, then timed out at 1499.
     Diagnosis: a test race, not a kernel defect. The leader's one-message
     mailbox was full, so two `abig` workers' `send` failed and they exited
     with 61, leaving the leader in `recv_wait` forever. The worker sends now
     retry with `yield` until delivered. After that every profile and
     period passed.
   - The M3a focused regressions and `verify_reference` passed. I measured the
     baseline in a `git archive` copy and dynamically confirmed C9AE is unused.
   - No kernel code changed in this session.

Independent software qualification: all 113 modules passed; 76 byte-identical clean-built artifacts. Physical GBC validation remains deferred.
