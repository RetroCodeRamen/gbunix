# Code review and maintenance release 0.6.5.8.2.1

Scope: resident kernel, scheduler/context switching, loaders, G-Shell/GBTop, input/terminal hot paths and SDK/storage regressions. Baseline immutable v0.6.5.8.2 at 1e2dc043b40738aa4fa3bd002ed1791651774cb5. No shell restart implementation in this release.

## Findings and resolved changes

| Area | Finding and resolution |
|---|---|
| Scheduler correctness | Idle keyboard polling did not yield; runnable background jobs could starve until command submission. Poll and key-release/key-wait paths yield at safe wait points. Actual PyBoy dispatch counts progress during idle and draft entry; draft unchanged. |
| Context switching | Every suspend/restore copied 256 bytes. Snapshot only live bytes from saved SP through CFFF; no calls/pushes during copy. Existing reservations retained. Deep/shallow native canaries (80/3, 3/80 and 80/80 pushes) pass. |
| Loader | Full-page zero loop used 16-bit countdown per byte. Shared 16-store unrolled routine clears 4096 bytes, preserving adjacent banks and mapping behavior. |
| Kernel size | Four copies of process inspection consolidated into table and shared functions. Corrected a carry-flag regression in the wait-state branch found by test_blocking; exhaustive slot state/field matrix now passes. |
| Terminal | Constant-time multiply-by-20/10 coordinate calculation. |
| GBTop | Cache basename by generation; reuse sampled state, skip vacant tick reads. Exact floor(100*n/total) in seven binary steps with bounded 16-bit intermediates; reject aggregate overflow. Expired kill confirmation is consumed instead of opening launcher accidentally. |
| G-Shell | Read at most min(32, remaining output budget) bytes in cat. |
| Maintainability | Exact emitted-ROM occupancy JSON; baseline rebuilt with instrumentation only and byte-identical. Reproducible benchmark script; version fixture derives expected length. |

## Measurements

Run from repository root:
```sh
python -m tools.benchmark_maintenance 0.6.5.8.2 0.6.5.8.2.1 --output docs/benchmarks/maintenance-0.6.5.8.2.1-instructions.json
```

Instruction harness counts instructions, not cycles or wall-clock time. Timer IRQ modeled on HALT, not asynchronously; stack observations are not exhaustive. Identical command fixtures; three steady GBTop samples use one background worker and include fixed sleep interval. Ordinary built-ins differ by at most ten instructions.

| Workload | Baseline | Candidate | Reduction |
|---|---:|---:|---:|
| Recovery sdhello | 67685 | 47729 | 29.5% |
| procdemo | 160640 | 113685 | 29.2% |
| G-Shell sdhello | 76504 | 54307 | 29.0% |
| G-Shell sdargs alpha beta | 86554 | 64357 | 25.6% |
| GBTop first draw | 163172 | 138995 | 14.8% |
| GBTop steady sample 1 | 77777 | 52265 | 32.8% |
| GBTop steady sample 3 | 85329 | 57537 | 32.6% |

Procdemo snapshot traffic 1536 -> 124 bytes (91.9% less). Native launch snapshot traffic 512 -> 64. ROM 262144 bytes unchanged. Fixed ROM free 140 -> 433 bytes; mapped free 64 -> 383 bytes; total 204 -> 816. Fixed excludes 0000–014F reserved region; gaps are fragmented, not 816 contiguous bytes. GBTop 3765 -> 3888 B; G-Shell 3714 -> 3730 B, including 8-byte GBX headers. No extra WRAM reservation, task slots, filesystem or executable format change.

## Remaining architectural risks

- Only 816 bytes free in resident banks, largest gap 383 bytes. Plan nonresident/banked kernel services and explicit safe ROM mapping before larger scripting/pipe/graphics changes; keep vectors, IRQ-critical code and mapper restoration resident. Shell transition must fit contiguous gaps.
- Cooperative scheduler cannot stop non-yielding native programs. Trusted native code lacks hardware isolation; hard hangs require reset/recovery.
- Stack reservation remains 256 bytes. Deep canaries are not a formal bound; asynchronous IRQ stack headroom and real hardware timing/power/mapper behavior require physical validation.
- GBTop still performs full-screen tile/attribute refreshes and per-character selected-path queries. Dirty-row/batched terminal ABI may help if measured.
- Generic historical screenshot script assumes earlier UI scenarios; current test-driven captures are authoritative. Physical GBC validation remains a gate before graphics.

## Validation

All 50 existing executable test modules passed (test.py initially had a hardcoded 17-byte version fixture; corrected to len(version) and reran). New test_maintenance passed: 51 total. SDCC, PyBoy joypad/idle progress and both save geometries, full allocation, interrupted SRAM write replay, digital IR loopback, native loaders, workspace, lifecycle, blocking IPC and hardware diagnostic. Diagnostic 11 automated + 2 simulated interactive passes; occupied-pool repeat 12 pass/1 skip. Physical LCD/joypad/IR timing not tested.

## Side-by-side PyBoy comparison (completion gate)

Both versions run with identical copied SRAM fixtures, CGB mode and normal clock speed. Baseline ROM verified byte-for-byte against its immutable tag. Command text is seeded to exclude typing time; actual Start press/release submits each command. Five runs per command; frame spans measured from submit to next ready prompt, inclusive. Recovery IPC is measured separately, with the real two-bank procdemo and verified output (not a rejected launch inside G-Shell). GBTop startup measured from submit to first completed refresh/sleep; five subsequent refresh intervals include the configured sleep. Boot and initial GBTop draw are single observations.

| Workload | v0.6.5.8.2 frames | v0.6.5.8.2.1 frames |
|---|---:|---:|
| Boot to G-Shell input | 91 | 90 |
| pwd | 4 | 4 |
| echo hello world | 4 | 4 |
| ls /home | 5 | 5 |
| cat sample.txt | 5 | 5 |
| sdhello | 13 | 11 |
| sdargs alpha beta | 14 | 12 |
| missing | 9 | 9 |
| clear | 4 | 4 |
| ls /usr/bin | 41 | 41 |
| Recovery procdemo | 23 | 18 |
| GBTop first draw | 26 | 22 |
| GBTop recurring refresh (median) | 22 | 19 |

Worker dispatches during 180 idle frames: 0 -> 7; during 180 frames with a typed draft: 0 -> 8. Draft unchanged in both. All tested command frame spans equal or improved. These are emulator LCD frame counts, not hardware measurements or exact wall-clock latency. Physical current draw is not measured.

Reproduce with:
```sh
python -m tools.benchmark_maintenance_frames 0.6.5.8.2 0.6.5.8.2.1 --output docs/benchmarks/maintenance-0.6.5.8.2.1-frames.json
```

Raw results: [instruction counts](benchmarks/maintenance-0.6.5.8.2.1-instructions.json), [emulator frames](benchmarks/maintenance-0.6.5.8.2.1-frames.json). Actual 160x144 emulator captures: [before](benchmarks/0.6.5.8.2-gbtop.png), [after](benchmarks/0.6.5.8.2.1-gbtop.png).

Review gate: PASS in emulation and instruction harness. No measured command-frame regression, correctness regressions resolved, all 51 modules passed. Full physical GBC validation still required before graphics. The small fragmented resident kernel budget warrants banked service planning before adding substantial functionality.
