# V11 M4b — userspace supervision: G-Shell kill/probe, job status, GBTop signal state

**Status:** TanuX Game Boy development checkpoint on `v11-m4b-development`. The base is
system-call ABI 6 (`8942117`) plus the TanuX identity commit
(`de0fa45`). This is not a release. Focused and targeted tests pass on both
cartridge profiles (see [Tests](#tests)). Full-suite qualification and the
independent clean-rebuild comparison are **pending**: run them at the next
M4 gate. Physical GBC validation is deferred, as for M2d–ABI 6; the owner
will run it later.

## Goal and scope

M4a gave the kernel one signal model: `proc_signal(pid, generation, sig)`,
probe 0, and SIGINT 130, SIGKILL 137 and SIGTERM 143 with polled catching
and escalation. ABI 6 added the blocking `sig_wait`. Nothing in userspace
used either yet:
- G-Shell had no `kill`;
- `jobs` said only `running`, `swapped` or `done`;
- GBTop could show neither a pending signal nor a catcher.

M4b is the smallest userspace layer that makes those kernel semantics usable
for supervision. It has **no kernel, ABI, ISR, scheduler, fixed-ROM or WRAM
change**. Only two factory programs change, G-Shell and GBTop; the other 62
are byte-identical.

| Change | Where |
|---|---|
| `kill [-INT\|-TERM\|-KILL\|-N] PID` built-in: generation-checked, kernel-authorised, explicit refusal reasons | `c_sdk/sdcc/gsh.c` |
| `jobs` shows the exit status of finished jobs (`done 143`) and `pending` for a live job with a caught signal pending | `c_sdk/sdcc/gsh.c` |
| Built-in dispatch through one name table instead of one `strcmp` per name (pays for the above) | `c_sdk/sdcc/gsh.c` |
| GBTop column 8: `!` caught signal pending, `c` process catches signals | `c_sdk/sdcc/gbtop.c` |
| GBTop `text()` continues at the next row on `\n`; consecutive rows share one call (pays for the above) | `c_sdk/sdcc/gbtop.c` |

**Kept unchanged:**
- GBTop termination: SELECT then A is `proc_kill_gen`, the forced and
  uncatchable stop with status 143, confirmed with the generation seen when
  armed.
- G-Shell `exit` force-stops every remaining job with `proc_kill_gen`
  (143) and collects it, whether or not the job catches signals.
- The ROM shell `kill`, Start+Select (SIGINT to the terminal owner), the
  emergency chord, PID 1 and self protection, and the whole `kill_check`
  authority matrix.

## Semantics

### `kill [-SIG] PID`

| Form | Signal | Catchable | Default status |
|---|---|---|---|
| `kill PID` | SIGKILL | no | 137 |
| `kill -KILL PID` / `kill -9 PID` | SIGKILL | no | 137 |
| `kill -TERM PID` / `kill -15 PID` | SIGTERM | yes | 143 |
| `kill -INT PID` / `kill -2 PID` | SIGINT | yes | 130 |
| `kill -0 PID` | probe | – | none; checks identity and authority only |

Plain `kill` is the force-stop: SIGKILL, which no process can catch. Use
`kill -TERM` to ask a process to stop, and `kill` when it will not.

The shell reads the target's generation with `proc_info(PID,
PROC_GENERATION)` and passes it to `proc_signal`. The kernel then checks PID,
generation and authority against one descriptor, and acts, in a single
system call. The shell has no authority logic of its own:

| Output (status 2) | Kernel result | Meaning |
|---|---|---|
| (nothing, status 0) | 0 | delivered: default action taken, or recorded as pending for a catcher; probe passed |
| `No such job` | −2 `SIG_NOPROC` | no held PID with that generation: never existed or already reaped |
| `Already done` | −4 `SIG_EXITED` | identity still held (zombie) but the process has ended |
| `Not permitted` | −3 `SIG_DENIED` | `kill_check` refuses: PID 1, the shell itself, or no authority |
| `kill failed` | −1 `SIG_INVALID` | not a signal (for example `-5`) |
| `kill [-SIG] PID` | – | usage: missing PID, PID 0, unknown name, or extra text |

A caught signal changes nothing visible except the pending bit. `jobs` then
shows `pending`. The next identical signal takes the default action (M4a
escalation).

### `jobs`

```
5 running
6 running pending      (caught signal pending; the next one escalates)
7 swapped              (SRAM-suspended; "swapped pending" if a signal is pending)
8 done 143             (zombie: the status `wait 8` will return)
```

`done N` is the stored exit status that `wait` or the next external launch
reports and collects. Listing jobs never collects anything.

### GBTop

The process rows keep their layout. Column 8, between the state letter and
the CPU share, is now signal state:

| Column 8 | Meaning |
|---|---|
| `!` | a caught SIGINT or SIGTERM is pending (the next identical signal ends it) |
| `c` | the process catches SIGINT and/or SIGTERM; nothing pending |
| blank | catches nothing (or has exited) |

The value is `proc_info(pid, PROC_SIGNALS)` for each visible row on every
refresh: four reads per 12-tick refresh.

## Supervisor audit

Audited against the ABI 6 kernel. Each case is exercised by
`tests.test_gsh_signals_pyboy`.

| Case | Finding | Action |
|---|---|---|
| Stale PID reuse | Within a session, PIDs are never reissued. `NEXT_PID` advances once per birth from 2 or 3. Births stop when `BIRTH` reaches `0x7F00` (`birth_check`, `kernel/spawn.py`), below `PID_MAX` 32767, so the counter can never wrap. A typed PID therefore names the original job, its zombie, or nothing. Across sessions (restart or handoff) every handle ends with the group, and G-Shell keeps no PID state. | The generation is read and checked inside the same `proc_signal`. A reaped job gives `No such job` (tested after `wait`). The proof is written in the source next to the code. |
| Read-then-signal under preemption | Since M2d the shell can be preempted between `proc_info` and `proc_signal`. For the shell's own jobs this is harmless: only the shell reaps them, so the descriptor cannot be reused. For any other target, reaping plus no reissue gives `SIG_NOPROC`, never a different process. The old comment in `main` ("no scheduling point in between") had been wrong since M2d, but the code was safe. | Comment corrected; no code change. |
| PID 0 | `proc_signal(0, …)` is the caller-operation form (`sig_catch` / `sig_pending`), so `kill -64 0` would have changed the shell's own catch mask. | The parser rejects PID 0 (usage line). Tested. |
| Catching and escalation | A caught `-TERM` only records a pending bit. `jobs` shows it, a second `-TERM` ends the process (143), and plain `kill` is always uncatchable (137). GBTop's forced kill ends a catcher with 143 (tested). | Default force-stop kept: GBTop, G-Shell `exit`, plain `kill`. |
| Root authority | G-Shell, as session root, may signal any process except PID 1 (itself). A nested, non-root G-Shell is the terminal-owning direct child of root. Under the existing rule (the one that lets GBTop stop sibling jobs) it may signal root's background jobs that no one is waiting for in the foreground, and it is refused PID 1 and itself. | No new rule. This existing behaviour is now reachable from a shell. It is tested and documented. |
| Swapped tasks | A caught signal to an SRAM-suspended job is recorded and the job stays suspended (`jobs`: `swapped pending`). The repeat takes the default action and frees the backing (130). The volume is clean afterwards. | Tested on both profiles. |
| Blocked tasks | A caught `-TERM` to a `recv_wait`-blocked job leaves it blocked, as M4a specifies (no wakeup for blocked calls). Plain `kill` ends it (137). | Tested. Operators escalate. |
| Signal wait | `kill -TERM` wakes a `sig_wait` sleeper at once, and it handles the signal and exits (42 in the test). | Tested. |
| Uncaught signal to a preempted spinner | `kill -INT` ends a task that never makes a system call (130). | Tested. |
| Refusals | `kill 1`, an unknown signal number, an unknown name, PID 0, a missing PID and an unknown PID leave the target's state and signal byte untouched. | Tested. |

## Explicit exclusions

Not done, deliberately:
- **Kernel and ABI:** no new extended ID, no new signal, and no change to
  authority, statuses, the ISR, the scheduler or swap.
- **No speculative resource objects** and no other kernel resource expansion.
- **No supervision policy:** no respawn, restart-on-exit or watchdog.
- **Shell syntax:** no process groups, negative PIDs, several PIDs per
  `kill`, `%job` specs, `kill -l`, stop/continue, or background-job
  arguments.
- **No new signal behaviour:** no handler callbacks, and no wakeup of
  blocked calls for caught signals other than `sig_wait`. Both are M4a
  rules.
- **GBTop:** no signal-choice menu; it keeps one forced kill. After M4b it
  has 23 B free. A menu (names, cursor, confirmation per signal) does not
  fit, and the forced kill is the property it must keep.
- **ROM shell:** `kill` unchanged (forced, 143).

### Segmented (GBX6) migration: deferred

Neither program was migrated. The features fit in one bank each after
measured compaction, so migration buys nothing today and would cost:
- each program would occupy a second 4 KiB pool bank while running. GBTop
  runs as a pool-bank foreground child, so it would take half the pool's
  executable capacity while open;
- far-call overhead;
- the M3 swap path excludes segmented apps, so the monitor could no longer
  be suspended under memory pressure.

G-Shell now has **11 bytes** free in its bank. Its next feature needs either
further measured compaction or a GBX6 migration, decided on that feature's
measured need. GBTop has 23 bytes free.

## Implementation

### G-Shell (`c_sdk/sdcc/gsh.c`)

SDCC's SM83 code for frame-local variables is expensive: every access is an
`LDHL SP,n` sequence. The first direct implementation of `kill` plus `jobs`
added 617 B to a bank with 203 B free. Measured steps, using unit sizes from
the SDCC listings:

| Step | Bytes |
|---|---:|
| Built-in dispatch: one packed name table, one `strcmp` call site, `switch` (`execute` 2,707 → 2,193; `builtin()` 37 + table 101) | −376 |
| `parse_pid` with an unsigned accumulator and byte compare (same results for every input: non-digits, high-bit bytes, overflow) | −27 |
| `kill_cmd` with static working variables (locals measured larger here), refusal table indexed by `~rc & 3` | +393 |
| `jobs()` with exit status and the `pending` marker, out of line | +202 |
| **Total** | **+192** |

Kept as they are, after measuring: `launch_error` (a table version was 34 B
larger); static locals in `execute` (+419 B); `#pragma opt_code_size`
(−5 B only).

### GBTop (`c_sdk/sdcc/gbtop.c`)

| Step | Bytes |
|---|---:|
| `text()` continues on `\n`: rows 0–1, 3–4 and 15–17 drawn with one call each | −46 |
| Header row: shared `"   PID S"` prefix, mode-specific suffix (identical screen) | −14 |
| Signal column (`!` / `c`) in `row()` | +42 |
| **Total** | **−18** |

The screen is unchanged apart from column 8. The new test checks the
merged rows (0, 1, 3, 4 and 15–17) and the share header byte for byte;
`test_pyboy` checks all four header modes.

## Resources (vs ABI 6 + TanuX `de0fa45`)

| Item | Before | M4b | Delta |
|---|---:|---:|---:|
| G-Shell GBX file | 4,361 | 4,643 | +282 |
| G-Shell loaded bytes (bank 4,096) | 3,893 | 4,085 | +192 (11 free) |
| G-Shell runtime reservation | 3,904 | 4,096 | +192 |
| G-Shell code / uninitialized data | 3,777 / 115 | 3,961 / 123 | +184 / +8 |
| G-Shell relocations | 223 | 266 | +43 |
| GBTop GBX file | 4,599 | 4,571 | −28 |
| GBTop loaded bytes | 4,091 | 4,073 | −18 (23 free) |
| GBTop runtime reservation | 4,096 | 4,080 | −16 |
| GBTop relocations | 238 | 233 | −5 |
| Factory GBX payload (64 programs) | 131,379 | 131,633 | +254 |
| ROM image | 262,144 | 262,144 | 0 (padding 79,301 → 79,047) |
| Fixed ROM free / bank 1 free / bank 15 free | 992 / 113 / 5,287 | 992 / 113 / 5,287 | 0 |
| Fixed WRAM, bank 6 | – | – | 0 |
| ABI | 6: 106 direct, IDs 107–108 | unchanged | 0 |

As session root, G-Shell runs in bank 1, outside the executable pool, so the
larger reservation costs the pool nothing. A nested G-Shell takes a whole
pool bank, as before; only the 192 spare bytes in that bank are gone. Source
of the figures:
[memory-m4b-0.7.4.json](benchmarks/memory-m4b-0.7.4.json) (current) against
[memory-abi6-0.7.4.json](benchmarks/memory-abi6-0.7.4.json) (now a frozen
baseline), and [RESOURCE-REPORT.json](RESOURCE-REPORT.json).

### Key path: built-in dispatch (instructions)

`tools/benchmark_m4b.py` links the ABI 6 chain (verbatim, bodies replaced by
`return k`) and the M4b `builtin()` (verbatim) into one real SDCC image with
the SDK `strcmp`. It runs them on the SM83 instruction harness from call to
return. Raw results: [m4b-supervision.json](benchmarks/m4b-supervision.json).

| Command | ABI 6 chain | M4b table | Delta |
|---|---:|---:|---:|
| `help` (first) | 82 | 90 | +8 |
| `status` | 276 | 450 | +174 |
| `jobs` | 592 | 1,070 | +478 |
| `wait` (last) | 659 | 1,262 | +603 |
| `kill` | – (not a built-in) | 1,198 | – |
| external name (`external`) | 651 | 1,277 | +626 |

The table costs at most about 630 instructions per typed command line, paid
once before the command runs. For scale, M1b measured a trivial
spawn+waitpid at about 19,000 instructions, so an external launch costs
about 3% more. The gain is 376 B of code in a full bank.

Signal delivery itself is kernel code and is unchanged; for its
instruction counts see M4a (probe 139, recorded SIGTERM 176, SIGKILL
including lifecycle 721). GBTop adds one `proc_info` per visible row per
refresh, about 34 instructions each (ABI 6 measurement), so about 140
instructions per 12-tick refresh.

## Tests

All runs were serial on 2026-12-21, with SDCC
`/home/aj/Documents/Development/GameBoyWin/tools/gbdk/bin/sdcc`.

| Module / tier | Coverage | Result |
|---|---|---|
| `tests.test_gsh_signals_pyboy` (new) | Real G-Shell and GBTop on PyBoy, real timer and joypad, both ROM profiles, independently compiled workers (catcher, `sig_wait` waiter, `recv_wait` catcher, non-polling spinner). The whole supervisor audit table above, plus `jobs` output, the GBTop column (`!`, `c`, blank) and header row, GBTop forced kill of a catcher (143), `exit` cleanup of a catcher, and a clean volume | PASS 128K, PASS 32K (119 s) |
| Mutation: plain `kill` made SIGTERM (catchable) | the new test | FAIL at "blocked catcher ends 137", as intended; correct image restored and the ROM rebuilt to the recorded hash |
| Quick tier (`verify_reference`, `test_abi_gate`, `test_state`, `test_compact`) | catalog sizes, ABI | 4/4 PASS |
| `supervision` profile (new): `test_gsh`, `test_gsh_pyboy`, `test_gsh_signals_pyboy`, `test_gbtop_pyboy`, `test_gsh_swap_pyboy`, `test_supervision`, `test_swap_pyboy`, `test_signals`, `test_signals_native` | existing shell, GBTop, swap and signal suites against the new programs | 9/9 PASS (4.7 min) |
| `signals` profile: adds `test_abi_gate_native`, `test_m2e_scheduler`, `test_m2e_interrupt_pyboy` | | 7/7 PASS. One run of `test_m2e_scheduler` stopped on a sandbox "Cannot fork" while compiling, before any test ran; the rerun passed |
| `test_memory_inventory` | recompiles all 64 factory programs; hashes match the new current report | PASS (33 tests) |

**Not run, and why.** The change touches only two userspace programs:
- no kernel, ABI, image format, save format or scheduler contract change;
- 62 executables and the kernel layout are byte-identical.

The integration tier and the full suite are therefore not required for this
slice by [TESTING](TESTING.md). **Full qualification is pending**: run the
full suite and the independent clean rebuild at the next M4 gate or
publication candidate. Physical GBC testing is deferred to the owner.

Commands:
```
../venv/bin/python build.py
../venv/bin/python -m tools.make_demo_save && ../venv/bin/python -m tools.make_demo_save --full
../venv/bin/python -m tools.resource_report > docs/RESOURCE-REPORT.json
../venv/bin/python -m tools.memory_inventory --sdcc SDCC
../venv/bin/python -m tools.test_profiles
../venv/bin/python -m tools.test_profiles supervision --sdcc SDCC
../venv/bin/python -m tools.test_profiles signals --sdcc SDCC
../venv/bin/python -m tests.test_gsh_signals_pyboy SDCC
../venv/bin/python -m tools.benchmark_m4b --sdcc SDCC
```

## Work log

1. Read the V11 architecture, roadmap, M4a, ABI 6, testing and development
   state documents. Then read G-Shell, GBTop, the SDK signal header, and
   the kernel's PID allocation and generation cap.
   - Found that PIDs are never reissued in a session.
   - Measured the free space in each bank: G-Shell 203 B, GBTop 5 B.
2. Implemented `kill` directly. SDCC rejected it: the code exceeded the
   bank by up to 661 B. Bisected with compile-only listing builds (a script
   summing the `_CODE` and data areas, with per-function sizes). The cost
   was SDCC frame-local code, not the system calls.
3. Measured alternatives, keeping only the winners (see
   [Implementation](#implementation)). Chose plain `kill` = SIGKILL: one
   generation-checked call that is uncatchable and returns every refusal
   reason, instead of a probe followed by `proc_kill_gen` (−83 B). The
   table dispatch paid for the rest.
4. Found and closed the PID 0 caller-operation hazard. Corrected the stale
   comment about preemption in `main`.
5. GBTop: the signal column costs 34–42 B against 5 B free. The
   newline-aware `text()` and the shared header prefix freed 60 B with an
   unchanged screen.
6. Rebuilt both programs, the ROM, the demo/full saves, the resource report
   and the memory inventory (`memory-m4b` current, `memory-abi6` frozen).
   The catalog sizes in `PROGRAM-CATALOG.md` were updated after
   `verify_reference` flagged them.
7. Wrote `tests.test_gsh_signals_pyboy`. Its first two runs failed on test
   bugs:
   - the status helper typed `clear`, which resets the status;
   - `TERMINAL_PID` holds a descriptor number, not a PID.
   Then both profiles passed. Mutation check as above.
8. Ran the focused tiers. `test_gbtop_pyboy` rewrites two tracked v11-m2
   screenshots; these historical captures were restored with git.
9. Measured the dispatch path (`tools/benchmark_m4b.py`).
