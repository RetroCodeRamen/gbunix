# V11 M3c — automatic backing from the G-Shell session: progress

**Status:** implemented on `v11-m3c-development` (from 1121b68, M3b), software-qualified development checkpoint. Built and focused-tested on 2026-12-21. Independent qualification: 112 of 115 modules passed initially; three warm-boot fixture timing corrections passed targeted retests on byte-identical ROMs. All 115 modules qualified; 76 byte-identical artifacts.

## Goal and scope

Expose M3b's opt-in automatic SRAM backing from the real G-Shell session root:
- user control, confirmation and status;
- no new ABI slot; default off; root-only;
- no new UI in GBTop.

Measure stack headroom on the real shell spawn path. Exercise automatic
admission and exact-range restore from G-Shell on both real PyBoy ROM
profiles. Show that manual suspensions are unaffected.

Separately, evaluate whether a workspace-lease release should request a
restore pass. It was implemented because it is cheap and a test now covers it.

There is no broad kernel change and no GBX6 or segment backing. The
descriptor count is unchanged.

## G-Shell: `swap [on|off]`

| Command | Effect | Output |
|---|---|---|
| `swap` | reads this session's mode | `Auto swap off` / `Auto swap on` |
| `swap on` | `proc_swap(0,1,3)` | `Auto swap on` |
| `swap off` | `proc_swap(0,0,3)` | `Auto swap off` |
| `swap <other>` | nothing | `swap [on|off]`, status 2 |
| any form, not the session root | refused by the kernel, nothing changes | `Swap denied`, status 2 |

- **No ABI change.** It uses the existing `proc_swap` op 3 (slot 3138);
  `verify_reference` still reports 105 slots.
- **Reading the mode.** The kernel has no read-only query, and op 3 only
  sets. G-Shell keeps a one-byte mirror (`autoswap`) and re-asserts it to
  read the kernel's previous mode. The mirror is exact for three reasons:
  - the kernel clears the policy at every group start, and a new G-Shell
    starts with the mirror at 0;
  - only the session root can change the policy, and G-Shell is that root;
  - the mirror changes only after the kernel accepts the request.

  So `swap` never flips the mode, not even for an instant. Re-asserting `0`
  to read would have opened a window where a preempted child's spawn sees
  the policy off.
- **Root-only.** The check is the kernel's (`CURRENT_PID == 1`). A nested G-Shell
  (`gsh` typed inside G-Shell) is a child, gets `Swap denied`, and leaves
  the mode unchanged; this is tested.
- **Default off.** The kernel clears the policy at every group start, and
  therefore at every G-Shell start, `restart` and boot. Nothing is persisted.
- **`jobs`** now prints `PID swapped` for a suspended job, automatic or
  manual, alongside `running` and `done`. The two kinds are not
  distinguished in the shell; the kernel record's origin byte does.
- **`help`** lists `swap [on|off]`.
- **Unchanged:** every other built-in, parsing rule, PATH search, pipeline
  hand-off to `/usr/bin/sh`, background syntax and exit behaviour.
  `swap ... &` is not a built-in, the same as any other built-in followed by `&`.

**Size.** G-Shell's runtime image (`mem_len`) is the 4 KiB limit. It goes from
3,648 to 3,893 bytes, leaving 203 bytes free (was 448). The GBX file grows from
4,078 to 4,361 bytes. The ROM still packs and every factory image still
reproduces (memory inventory: 64 GBX, committed match True, manifest match
True).

## Where admission and restore happen in a real session

- G-Shell's foreground commands use `spawn_fg` (`SPAWN_MODE` 1) and
  background jobs use `spawn` (mode 0). Neither is staged, so M3b admission
  applies to both. Pipelines go through `/usr/bin/sh`: its own `spawn_writer`
  calls are admitted too. Its staged members are not (M3b rule).
- Victims come only from G-Shell's other jobs. G-Shell is the root, and the
  foreground command is the terminal owner. Its ancestors (G-Shell) and the
  caller are excluded.
- Restore runs at the first boundary after a release. These include G-Shell's
  own `waitpid` loop for the foreground command, its `yield()` after each
  command, and any job's `sleep_ticks`, `recv_wait` or `yield`.
- In practice the victim is back before the next prompt.

## Measured stack headroom on the real shell spawn path

PyBoy hooks were installed after init verified the factory shell, since
hooks patch ROM bytes. They record the CPU SP on entry to `swap_evict` and to
the `swap_restore` thunk.

| Path | SP at entry (128K and 32K identical) |
|---|---|
| G-Shell `spawn_fg` / `spawn` → `swap_evict` (4 calls; 3 admissions, 1 with the policy off) | CFE4, CFE4, CFE6, CFE4 (caller always descriptor 0, G-Shell) |
| `swap_restore` from any task's boundary (10 passes) | min CFDE, max CFEA |

- The admission gate needs SP ≥ CF40 (`HEADROOM`).
- The shell path enters 0xA4 bytes above that floor.
- M3b's native test measured the lowest SP anywhere inside the M3b services
  at CFD6 (`tests.test_swap_auto`), still 0x96 above CF40.
- So the shell path is nowhere near the guard. `HEADROOM` does not need
  changing.

## Workspace-lease release request (implemented)

**Finding.** A process exit already requests a restore pass: lease and
extent release go through `release_resident`. A living process that frees a
lease with `bank_free` (`sys_bank_free` → `workspace_free`) did not.

An auto victim's bank is empty while it is suspended, so it can be leased by
`bank_alloc`, which takes the highest unowned pool bank. The restore pass then
refuses that bank (`sw_range`) and clears its request. After the lessee frees
the lease, the victim stayed suspended until some unrelated exit, possibly
forever in a quiet session, even though its exact range was free.

**Change** (`kernel/resources.py`, resident bank 1):
- `workspace_free` begins with the same 9-byte request as `release_resident`:
  `ld hl,SWAP_POLICY; bit 5,(hl); jr z,+2; set 6,(hl)`.
- It is a flag write only, with no SRAM work and no new call. BIT/SET leave
  carry alone, and the routine still ends in `xor a / ld (hl),a / ret`, so
  the result (A=0, Z, NC) is unchanged.
- With no automatic image (`POL_AUTO` clear) it costs 3 instructions per
  `bank_free`.
- Bank 1 uses 10 more bytes (148 → 138 free).

**Concurrency.**
- SWAP_POLICY is changed only by kernel syscall code. The ISR never writes it.
- `set 6,(hl)` is a single read-modify-write instruction.
- The only clearer of bit 5 is the restore service, which runs in a syscall
  of some task. It cannot run between the BIT and the SET of the current
  syscall.

**Test:** `tests.test_swap_lease_release`. It fails at "restore requested"
on the 1121b68 kernel and passes with the change.

## Limitations (documented, unchanged from M3b unless stated)

- **Experimental and opt-in per session.** Off after every boot, restart and
  G-Shell start. There is no persistent setting, no `init.conf` key and no
  GBTop control: GBTop stays at 4,091/4,096 bytes.
- **One victim per failed spawn, never relocated.** If no single job's removal
  makes the image fit, the spawn fails exactly as before (`Out of memory` /
  `Memory fragmented`).
- **Same-range occupancy.** A victim returns only to its exact original range.
  A long-lived program that takes that range keeps the victim suspended (`jobs`
  shows `swapped`) until that program exits, or until the user resumes or
  kills the victim from GBTop. Tested from G-Shell.
- **Manual suspensions** (GBTop START) are never resumed automatically, even
  when their range is free and a restore pass runs. Resume them from GBTop.
  Tested from G-Shell with GBTop admitted under pressure.
- **Exclusions.** GBX6/segmented jobs, lease holders, stream endpoints,
  waited-for jobs, foreground-flagged and prelinked images are never victims.
  Neither are G-Shell and the terminal owner's ancestors.
- **Cost of a pressured launch.** About 73k instructions and about 2.9k SRAM
  writes per ~3 KiB victim (M3b figures), paid inside G-Shell's spawn syscall.
  The keyboard is unresponsive for that time; there is no progress indicator.
- **Ephemeral backing.** Suspended jobs never survive reboot, restart or
  G-Shell exit. `exit` ends every job, suspended or not, and the backing is
  reclaimed (tested: no map-2 block left, volume clean).
- **No `kill` built-in** in G-Shell (unchanged). Use GBTop.

## Tests

| Module | What | Result (2026-12-21) |
|---|---|---|
| `tests.test_gsh_swap_pyboy <sdcc>` (new) | Real CGB PyBoy, `dist/gbunix-0.7.4.gbc` and `-32k.gbc`, joypad-typed commands. Coverage: `swap` default off; bad argument; nested G-Shell denied with no change; four ~3 KiB pattern-checking `swk &` jobs fill banks 2–5; policy off: `sfg` fails as before with nothing suspended; `swap on`; `sfg` runs while exactly one sleeping job is auto-suspended, then every job is back at its exact bank/extent/generation and `status` is 0; `shold &` holds a victim's range (`jobs` prints `N swapped`, the victim stays T, origin 1) until it exits, then the victim returns and `true` reaps `shold` with `exit 0`; `gbtop` is admitted under pressure; START manually suspends another job (origin 0); after GBTop exits the auto victim returns and the manual one stays suspended across 4 `jobs` and about 480 frames; `swap off`; `exit` reclaims everything, the volume is clean, no map-2 entry, no stack fault. Jobs exit 50 on any pattern damage. | PASS 128K, PASS 32K |
| `tests.test_swap_lease_release` (new, no SDCC) | Real kernel, hand-built table (M3b helpers), 128K and 32K. Coverage: leased bank refused by the pass; real `sys_bank_free` raises the request with an unchanged A/Z/C/SVBK result; the next boundary restores the exact image; no request without `POL_AUTO` or with the policy off; manual T untouched and explicit resume still works. | PASS 128K, PASS 32K; FAIL on the 1121b68 kernel (as intended) |
| `tests.test_gsh <sdcc>` | existing G-Shell harness: built-ins, argv, status, jobs, EOF, replaceable shell | PASS |
| `tests.test_gsh_pyboy` | existing PyBoy G-Shell boot, keyboard, child args, recovery | PASS |
| `tests.test_swap_pyboy` | existing GBTop manual swap under G-Shell, both profiles | PASS 128k, PASS -32k |
| `tests.test_swap_auto_direct` | M3b direct services, both profiles | PASS |
| `tests.test_swap_auto <sdcc>` | M3b native, both profiles, periods 397/1499, ENOSPC | PASS (6 runs) |
| `tests.test_swap <sdcc>` | M3a explicit swap incl. leases, both profiles | PASS (6 runs) |
| `tests.test_resources`, `tests.test_extents` | lease contention and extent conflicts | PASS |
| `tests.test_memory_inventory <sdcc>` | 33 tests incl. reproducible gsh at three bases | OK |
| `tools.verify_reference` | ABI and catalog | PASS: 105 slots, 64 executables |

## Resources (vs 1121b68)

| Item | 1121b68 | M3c | Delta |
|---|---|---|---|
| Fixed ROM free | 1,266 | 1,266 | 0 |
| Resident bank 1 free | 148 | 138 | −10 (`workspace_free` request) |
| Service bank 15 free | 5,685 | 5,685 | 0 |
| WRAM / bank 6 | – | – | 0 |
| ABI slots | 105 | 105 | 0 |
| G-Shell runtime `mem_len` (limit 4,096) | 3,648 | 3,893 | +245 (203 free) |
| G-Shell GBX file | 4,078 | 4,361 | +283 |
| Context switch / ISR | – | – | unchanged (no ISR or scheduler change) |

## Files changed

| File | Change |
|---|---|
| `c_sdk/sdcc/gsh.c` | `swap [on|off]` built-in with mirror; `jobs` shows `swapped`; help line |
| `apps/gsh` | rebuilt (reproducible; memory inventory confirms) |
| `kernel/resources.py` | `workspace_free` requests a restore pass |
| `docs/PROGRAM-CATALOG.md` | gsh 4,361 bytes |
| `tools/memory_inventory.py`, `docs/benchmarks/memory-m3c-0.7.4.json` | current report rolled to M3c |
| `tests/test_gsh_swap_pyboy.py`, `tests/test_swap_lease_release.py` | new |
| `dist/*` | rebuilt layouts, manifest, symbols (ROMs untracked) |
| `docs/M3C-BACKING-INTEGRATION.md`, ROADMAP, ARCHITECTURE-V11, `process.h` comment | docs |

## Notes for qualification

1. **Missing M3b inventory report.** At 1121b68,
   `tools/memory_inventory.py` names `memory-m3b-0.7.4.json` as the current
   report, but that file is not committed, so `test_committed_report` fails at
   1121b68.
   - M3c makes `memory-m3c-0.7.4.json` current.
   - M3b qualification succeeded; the report is now committed and both M3a/M3b are preserved as baseline reports.
2. **Process limit.** In this environment the cgroup allows 32 tasks,
   including the agent's threads. SDCC builds work only without shell pipes
   (`exec python ... > log`).
3. **PyBoy warm-boot gotcha.** PyBoy tests that save RAM and reboot must wait
   for `INIT_READY` (readline started) before saving. Otherwise the live-app
   marker at A004 is still set and the next boot enters safe mode
   ("Factory recovery").
4. **Count change.** The new test modules bring the count to 113 + 2.

Commands (serial):
```
../venv/bin/python build.py
../venv/bin/python -m tests.test_swap_lease_release
../venv/bin/python -m tests.test_gsh_swap_pyboy /home/aj/Documents/Development/GameBoyWin/tools/gbdk/bin/sdcc
../venv/bin/python -m tests.test_gsh /home/aj/Documents/Development/GameBoyWin/tools/gbdk/bin/sdcc
../venv/bin/python -m tests.test_memory_inventory /home/aj/Documents/Development/GameBoyWin/tools/gbdk/bin/sdcc
../venv/bin/python -m tools.verify_reference
```

## Work log

1. Read G-Shell, the spawn modes, the restore boundaries, lease routines,
   GBTop's swap control and the existing PyBoy/G-Shell tests.
   - `spawn_fg` and `spawn` are unstaged, so admission applies.
   - G-Shell `mem_len` was 3,648 of 4,096, so there is room for the built-in.
2. Wrote the `swap` built-in (mirror re-assert, no transient flip) and the
   `jobs` "swapped" state. Rebuilt `gsh`: 3,893 bytes.
   - The first build attempts failed with `posix_spawn: EAGAIN`: 27 of 32
     cgroup tasks are the agent's own threads.
   - Building without pipes fixed it.
3. Wrote `tests.test_gsh_swap_pyboy`. Defects found and fixed, all in the test:
   - Warm boot went to "Factory recovery": RAM was saved before readline
     cleared the live-app marker. Now waits for `INIT_READY`.
   - The status check assumed newlines on screen.
   - The `shold` lifetime (400 ticks) was shorter than typing `jobs`; now
     12×250 ticks.
   - GBTop selection starts at the highest PID: press up.
   - The "all workers asleep" instant was fragile; now "resident, one per
     pool bank".

   After the fixes, both profiles pass. No kernel or shell defect was found.
4. Lease release: found the `bank_free` gap, added the 9-byte request, and
   wrote `tests.test_swap_lease_release`. It fails on the 1121b68 kernel and
   passes with the change. The M3a/M3b focused tests and lease/extent tests
   still pass.
5. Rolled the memory inventory to M3c (found the missing m3b report), updated
   the catalog, ran `verify_reference`, and updated the docs.

Independent software qualification: all 115 modules passed, 76 byte-identical clean-built artifacts. Physical GBC validation remains deferred.
