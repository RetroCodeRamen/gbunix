# M2d: safe timer preemption of applications

Baseline: M2c3, commit 84ac9a6. This is a development-branch checkpoint, not
a release. Physical GBC behaviour is still unverified; every result here
comes from the instruction harness or PyBoy.

## Stage A: the "six spawns" leader (root-caused)

M2c3 recorded that a leader with stack-local `int p[8], i` stopped after six
spawns on M2b, M2c2 and M2c3 alike, while static storage worked. That leader
had this form:

```c
for (i = 0; i < 8; ++i) { p[i] = spawn((i & 1) ? "/usr/bin/bd" : "/usr/bin/bw"); ... }
```

**Cause: an SDCC 4.6.2 (#16705) SM83 code-generation defect, not the
kernel, the ABI or the fixture.** The unoptimised listing (`--no-peep`)
shows the compiler computing `&p[i]` into HL (`ld hl,#0; add hl,sp; add
hl,bc`). It then reloads HL with `ldhl sp,#18` to read `i` for the `i & 1`
test, and stores `spawn`'s result through that HL, into `i`. The peephole
pass then deletes the dead address computation, so the final assembly is
consistent and shows only the wrong store. `p[]` is never written. With PIDs
2..7, `i` becomes PID+1 after each spawn and the loop ends after six. The
kernel writes nothing into the frame.

The defect reproduces with an ordinary extern `int f(const char *)` instead
of the syscall, with `--sdcccall 0` and `1`, with and without the peephole
pass. It needs an address held in HL across a conditional expression whose
condition reads a stack-resident operand. Static storage, a temporary for
the argument, and `--max-allocs-per-node 100000` each avoid it in this
case, but none of these is a general fix.

**Fix.** `c_sdk/sdcc_hlcheck.py` scans the unoptimised listing for an HL
value overwritten (`ld hl`, `ldhl sp`, `pop hl` writing all of HL) before
any instruction reads H, L or (HL), within one basic block. `sdcc_build`
now compiles every unit a second time with `--no-peep -S`, and raises
`MiscompileError` naming the function and the two instructions. It refuses
to package such an image instead of shipping wrong code. Library units are
checked once per process. Across all 66 factory and library units the
scanner reports nothing (no false positives, and no factory image changes).
It flags exactly the miscompiled variants.

Regression `tests/test_sdcc_hlcheck.py`: the scanner on hand-written blocks;
real SDCC rejects the defective leader; and the nine-descriptor workload
runs from a static-table leader and a stack-local leader (argument hoisted).
Both spawn eight children (nine spawn calls, the ninth refused with
`SPAWN_NODESC`), have all 9 descriptors live, see eight distinct PIDs and
collect every status.

## Stage B: the kernel boundary contract

The kernel is not reentrant and is never preempted. The fixed-ROM timer ISR
(`kernel/clock.py`, vector 0050) still does all accounting, sleep wake and
emergency-break work, plus one new step. After QUANTUM (2) ticks of the
running task, if another descriptor is NEW or READY, it may dispatch. It
does so only if every one of these holds, read from state the kernel owns:

| Check | Why it is sufficient |
|---|---|
| GROUP_ACTIVE set, CURRENT_PID = d+1 with d < NDESC, STATE[d] ∈ {NEW, READY} | A running group task has exactly these states. Standalone programs, the ROM shell and init are never preempted. |
| Interrupted PC in D000–DFFF and its 16-byte granule in XBASE[d]..XLAST[d] | Kernel code is fixed ROM (0000–3FFF), mapped ROM (4000–7FFF), HRAM (FF80) or bank-7 hook code. None of it runs in a task's extent. |
| SVBK & 7 = BANK[d] ∈ 1..5 | Hooks run with SVBK 7. The kernel restores the task's bank as the last step before returning to it. |
| VBK = 0 | The kernel's drawing paths restore VBK 0 before returning. |
| ROM 4000/4001 equal bank 1's 2-byte signature | Proves resident bank 1 (the scheduler) is mapped, without a readable MBC register. The build asserts that no other ROM bank starts with those bytes. |
| Interrupted SP ≥ CF14 | Leaves GUARD 4 + IRQ 6 bytes after BC and DE are pushed. Checked before any push. |

Only then does the ISR push BC and DE onto its PC/AF/HL frame and jump to
`context_save`, the same code the cooperative path uses after `yield_save`.
The saved frame is [PC][AF][HL][BC][DE] for both. `proc_resume` pops DE, BC,
HL and AF and executes RETI. Raw `yield` pushes AF with A=0 and carry clear,
so it returns exactly as before (A=0, NC, BC/DE/HL preserved). A preempted
task gets back every register, all flags, SP and PC. No CALL is made
between the frame being complete and SP being replaced: `context_save`'s
first call (`check_slots`) runs on the frame with IME off, as for yield. The
ISR leaves IME off throughout (no EI), so scheduling never nests.

**Kernel entry and exit.** Every ABI entry is a `call` into the fixed-ROM
jump table, and every return to application code restores SVBK, VBK and ROM
bank 1. That return is the single point where the predicate above starts to
hold again. The only kernel-to-application callout, `sys_farcall`, is refused
while a group is active, and a group cannot start inside it. Hooks
run in bank 7 and are excluded by SVBK. So a tick that lands anywhere
between entry and exit fails at least the PC or SVBK test. The predicate is
not "the PC looks like application code": it requires the descriptor's own
extent and mapping, which only the kernel sets. **Review note:** the
handoff asked for software entry/exit tracking with the PC test only as a
supplement. M2d deliberately has no depth counter. A counter would need a
wrapper on all 103 jump-table slots, and that wrapper would shift SDCC's stack
arguments (an ABI change for every caller) or cost about 300 fixed-ROM bytes
of trampolines. The structural argument above gives the same guarantee. The
software state that is tracked: GROUP_ACTIVE, CURRENT_PID, STATE, the
pending request PREEMPT, QLEFT, and the mapper state the kernel itself
restores. If the reviewer wants an explicit counter anyway, it belongs in
M2e.

**Deferred requests.** A due tick that fails the predicate sets PREEMPT and
returns. Many SDCC syscall bridges leave through `sd_result`/`sd_fail` →
`sd_exit`. If PREEMPT is set
there, `sd_exit` sets IF bit 2 and returns through `sd_kick_pc`. IME cannot be
read, so the hardware decides: if IME is on, the interrupt is taken at
`sd_kick_pc` itself (no other PC can carry a kick). If a program called the
kernel with IME off, the bit stays pending and is taken at the program's
next EI as an extra 64 Hz tick (documented edge case). The ISR recognises that PC, does no
accounting for the kick, emulates the remaining `pop af; ret`, and
evaluates the predicate at the caller's return address, now application code.
Raw syscalls and direct-return SDCC bridges (for example successful
`sd_pid` and `sd_capacity`) do not kick; their pending request is retried at
the next tick. An internal bridge call may also kick before its outermost
caller has returned: the same PC predicate declines this and preserves the
pending request. Therefore this is not a universal outermost-exit mechanism;
extending deferred delivery to every ABI return and eliminating synthetic
tick/accounting ambiguity belong to M2e, before declaring bounded scheduling
latency for all syscall-heavy programs.

**Audit of other paths.**

| Path | Result |
|---|---|
| DI/EI regions in the kernel (save/restore, lifecycle, sleep, release, SRAM) | IME off: no interrupt is taken, so no preemption. Test: no IRQ is taken inside yield_save..proc_resume except the idle HALT resume. |
| Idle HALT (`idle_halt`) | Kernel PC: declines. Resumes the scheduler as before. |
| Banked services (bank 15), mapped kernel (bank 1) | PC 4000–7FFF: declines. |
| Hooks (bank 7) | SVBK 7: declines. |
| Mapper writes by applications | ABI rule: raw ROM/SRAM/SVBK/VBK writes and PPU-timed code need IME off. diagsram and storcheck violated this and now DI around their raw SRAM bank loops. Factory host-compiled apps use no raw hardware. |
| Emergency break (A+B+Select+Start) | Unchanged sampling. Dispatch no longer clears the hold count, so the chord completes while CPU-bound tasks are being preempted. Test: two spinning tasks preempted during the hold, User break reached. |
| Sleep/wake, 64 Hz accounting | Unchanged and done before the dispatch decision on every tick. Kick interrupts skip accounting; see known issues for the coincident-tick case. |
| Stack fault in ISR | Unchanged check after the 6-byte frame; nothing more is pushed before the headroom test. |
| Time slice | QUANTUM = 2 ticks (about 31 ms), reset at every dispatch. A tick pending at resume (a nine-context switch can exceed one tick) is credited to the dispatch, otherwise the task loses its slice to its own switch cost. Fairness accounting is M2e. |

## Stage C: measured qualification (initial candidate)

Compared with a separately rebuilt M2c3 baseline, the same GBX workload
images were exercised on both kernels. See
[initial raw measurements](benchmarks/m2d-initial-preemption.json) for hashes, distributions,
mapper traffic and instrumented instruction costs.

| Metric | M2c3 | M2d |
|---|---:|---:|
| Fixed ROM free (bytes) | 1,904 | 1,667 |
| Mapped ROM free (bytes) | 2,031 | 2,015 |
| Resident ROM free (bytes) | 3,935 | 3,682 |
| Fixed WRAM process table (bytes) | 215 | 218 |
| Idle timer IRQ instructions | 45 | 55 |
| Ring instructions | 220,634 | 224,936 |
| Cycle instructions | 153,368 | 153,760 |
| Nap instructions | 56,020 | 56,187 |
| Nine-resident instructions | 1,434,011 | 1,446,809 |
| Ring frames | 27 | 27 |
| Cycle frames | 20 | 20 |
| Nap frames | 11 | 11 |
| Nine-resident frames | 159 | 161 |
| Nine-resident stack peak (bytes) | 180 | 182 |
| Nine-resident context bank traffic (bytes) | 64,638 | 65,794 |

The cooperative costs rise by 0.26–1.95%, rather than claiming a speedup.
The nested sleep/yield integrity test reported a peak of 220 bytes (218
in M2c3), and verified preflight, checksums, bounds, recovery and mapped
fail-stop. Ordinary IRQ reservation remains six bytes; a preempting IRQ
may extend it to ten only after the headroom check.
The preemptive mixed workload at a synthetic 1,499-instruction timer period
measured 322 IRQ dispatches, including one deferred kick (mean 2,938.4
instructions; max 5,015); ordinary nondispatch ticks averaged 150.6
instructions. Context traffic averaged 148.4 bytes per measured preemptive
dispatch; no ROM/SRAM mapper writes were required during them. These
instruction-period experiments are not physical timing guarantees. The
quantum span counts elapsed instructions after resume, including intervals
without a runnable peer; it is not a contention-latency bound. A
long-running syscall or deep stack can defer preemption.

The native instruction-harness qualification passed: 132,981 IME-on
shadow probes over 369,317 instructions (4,945 eligible); malformed
identity, state, group, PC, SVBK, VBK, ROM mapping and stack-headroom
mutations declined; 252 distinct interrupted register-test PCs and 273
deep-stack cases restored; mixed workload at three timer periods,
SRAM diagnostic beside a spinner, and the emergency break chord passed.
A separate real PyBoy test verified both cartridge SRAM profiles: M2c3
never returned the background-launch job line within 600 frames (PID 2
was current, PIDs 1 and 2 were live, and PID 2 accrued 64 timer ticks in
the subsequent 60 frames on both profiles); M2d
returned it, the spinner accumulated CPU ticks, another real worker gained
nine dispatches in 240 frames, GBTop listed and generation-confirmed killed
the spinner (zombie status 143, no bank held), the shell reaped it and a
supervised restart left only G-Shell. The echo assertions now require an
actual output row, not a match in the typed command, before and after
recovery. Both profiles passed the stricter test.

Static syscall/catalog verification: 103 actual JP entries and 64
factory executable metadata rows verified. Corrected stale catalog sizes
for diagsram, storcheck and fileview. An independent build from a fresh archive of 84ac9a6 plus the candidate
source rebuilt host/SDCC applications, both ROMs, demo/full saves and both
QA saves. All 76 compared artifacts matched SHA-256 byte-for-byte (initial candidate).
The initial SDCC stack audit examined 67
translation units; the largest explicit local reservation is 33 bytes in
diagdisk main. This is not a total stack-depth analysis; the runtime
measurements and guard checks remain decisive. Full
regression qualification remains pending. The initial memory inventory independently confirms 64 GBX and one hook match the worktree, and all 64 GBX match the ROM manifest.

## Stage D: preemption-safe pipeline publication

The initial full run passed 99 of 102 modules. `test_qualification`,
`test_overlay_lifecycle_pyboy`, and `test_streams_pyboy` failed. An
independently rebuilt M2c3 baseline passed the first two; disabling deferred
IRQ delivery in an isolated copy still failed qualification in round 4.
The shell was depending on cooperative scheduling: a NEW child could run
before `stream_bind()` validated and installed its routes. This is a
launch-publication race, not a bad save or an emulator-only assertion.

Add `spawn_stage(path,args,foreground)` (ABI slot 3135), with a distinct
S_STAGED run state (5). It reserves an extent and identity but neither
cooperative nor preemptive scheduling selects it. Normal spawn calls remain
immediately runnable. The kernel checks staging ownership at bind, validates
input and output descriptors, publishes all routes, then transitions both
children to NEW while still executing non-preemptible mapped ROM. It refuses
waitpid on uncommitted staged children; kill, reaping and orphan cleanup
remain available. G-Shell uses ordinary foreground spawn for nonredirected
single commands and staged launch for its redirected/pipeline children.
The scheduler audits a staged child's empty saved-stack pointer exactly
as it does for NEW. Staged children count toward capacity. Monitor state
is blocked, and unstarted saved descriptor counts are zero.

All three original failures then passed unmodified on both cartridge
profiles. The independent native stream regression additionally checks
that staged children do not dispatch across an explicit yield, that waitpid
refuses a staged child, and that binding, cancellation, descriptor reuse,
EOF and broken pipe still work. The full corrected build and regression
qualification passed: 102/102 modules. This is an intentional pre-1.0 ABI extension.

## Final corrected measurements and qualification

Same independently built baseline and workload images; [raw final benchmark](benchmarks/m2d-preemption.json).

| Metric | M2c3 | M2d corrected |
|---|---:|---:|
| Fixed ROM free (bytes) | 1,904 | 1,651 |
| Mapped ROM free (bytes) | 2,031 | 1,950 |
| Fixed process table (bytes) | 215 | 218 |
| ring instructions | 220,634 | 225,534 |
| cycle instructions | 153,368 | 153,858 |
| nap instructions | 56,020 | 56,227 |
| nine instructions | 1,434,011 | 1,452,117 |
| ring frames | 27 | 27 |
| cycle frames | 20 | 20 |
| nap frames | 11 | 11 |
| nine frames | 159 | 161 |

All 102 modules passed on the corrected candidate ([full results](benchmarks/m2d-full-regressions.json)). All 76 independent build artifacts match ([hashes](benchmarks/m2d-reproducibility.json)); 104 syscall slots and 64 factory programs verified. Updated [stack audit](benchmarks/m2d-stack-audit.json) and [memory inventory](benchmarks/memory-m2d-0.7.4.json) refer to this corrected build. Physical GBC testing is still required; no universal syscall-return latency or exact clock accounting is claimed.
