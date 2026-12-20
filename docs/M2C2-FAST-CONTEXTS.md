# M2c checkpoint 2: faster contexts, nine descriptors, qualification

Baseline: M2c checkpoint 1, commit c6cacd7. This is a development branch
checkpoint, not a release. Scheduling is still cooperative and there is no
application preemption (M2d).

## Implementation

- **Context fast paths** (`kernel/contexts.py`). Restore and same-size save
  scan only the record prefix in registers. Every traversed SP mirror,
  including the target's, is still validated, and no stored offsets can
  alias another task. Resize keeps the validated compaction path.
- **Nine descriptors.** Shell history moved from bank 6 to bank 7 at
  D100–D5E5, above the 251-byte hook payload at D000–D0FA. Bank 6 now holds
  only the stack pool and descriptor arrays: 3,141 of 4,096 bytes reserved,
  955 free. NDESC=9 is limited by verified fixed-WRAM table placement
  (215 bytes, up from 195), not by PIDs or banks. The worst-case saved pool
  is 9 × 248 = 2,232 bytes, within the 2,304-byte reservation.
- **/proc/ps.** The producer writes into the bounded 255-byte CACHE, so the
  NAME column is a 9-character basename. With every descriptor held and
  five-digit PIDs, a row is at most 26 bytes: 18 + 9 × 26 = 252 bytes.
  Full 11-character names stay available per PID through `proc_namechar`.
  `/proc/N/status` remains limited to the static nodes N=1..4.
- **GBX5 cover limit.** The six-bank maximum is 16 + 6 × 4,096 = 24,592
  bytes, not 24,584. This is fixed in the kernel cover validator, the host
  save tool and the test fixtures (test_043, test_covers).
- **Scheduler validation fixes** (`kernel/processes.py`). Qualification
  found two real defects:
  1. An out-of-range CURRENT_PID (for example 10 with 9 descriptors)
     indexed the neighbouring array instead of faulting. `proc_yield` and
     `check_mapping` now require CURRENT_PID to be in 1..NDESC before any
     indexed access.
  2. A NEW descriptor with a saved SP was reported as a stack fault. The
     packed save walked the corrupt SPL before the descriptor audit ran.
     The audit (`check_slots`) now runs in `yield_save` before the context
     save, and the shared scheduler tail starts after its audit
     (`schedule_audited`). The audit work per yield is unchanged; it just
     runs earlier. Table corruption is now reported as scheduler fault 4
     before any context bytes move.
  test_scheduler is unchanged and passes.

## Measurements

Instruction counts are SM83 instructions; frames are real PyBoy CGB frames.
These are measurements only, not projected speedups.

Allocator worst cases (test_packed_contexts, nine descriptors): grow first
record with eight tail records 16,306; shrink 14,320; unchanged-size save of
the first record 39; locate the last record 202.

Context benchmark (`tools/benchmark_m2c2.py`, identical GBX5 images on M2c1
and this tree; `docs/benchmarks/m2c2-fast-contexts.json`):

| Metric | M2b | M2c1 | M2c2 before scheduler fix | M2c2 final |
|---|---:|---:|---:|---:|
| Ring instructions | 213,145 | 271,240 | 231,021 | 231,431 |
| Ring mean yield round trip | 1,385.6 | 1,963.7 | 1,543.9 | 1,548.1 |
| Ring yield min / max | — | 1,886 / 2,071 | 1,465 / 2,021 | 1,469 / 2,031 |
| Ring bank 6 bytes | 8,926 | 9,552 | 9,379 | 9,379 |
| Timer ISR at 4th yield | — | 114 | 121 | 121 |
| Spawn/collect instructions | 151,429 | 158,237 | 156,494 | 156,528 |
| Sleeper instructions | 55,125 | 56,825 | 57,248 | 57,256 |
| Ring frames start to output | 26 | 33 | 28 | 28 |
| Cycle / nap frames | 20 / 11 | 21 / 11 | 20 / 11 | 20 / 11 |
| Boot to G-Shell prompt frames | 88 | 88 | 88 | 88 |
| Fixed / mapped ROM free bytes | 1,904 / 2,111 | 1,904 / 1,811 | 1,904 / 1,746 | 1,904 / 1,733 |

M2b and M2c1 columns come from [M2c1](M2C-PACKED-CONTEXTS.md) and this run;
the M2c1 baseline was rebuilt from c6cacd7 and reproduced its earlier numbers
exactly. Compared with M2c1, the mean yield round trip falls 21.2% and ring
frames fall from 33 to 28. The scheduler validation fix costs 4.2
instructions per yield on average, plus 13 mapped ROM bytes. M2c2 is still
slower than M2b: the ring mean is 11.7% higher and ring frames rise from 26
to 28. The bounded/pinned M2c3 design targets this gap.

Maintenance workload (`tools/benchmark_maintenance.py`, v0.7.3 tag compared
with this tree; `docs/benchmarks/maintenance-m2c2-0.7.4.json`). The snapshot
window now comes from each version's own `dist/PROCESS-LAYOUT.json`, which
covers D000–D8FF with nine descriptors. Tags without that file keep the
historical D000–D7FF, so baselines remain comparable.

| Workload | 0.7.3 | M2c2 |
|---|---:|---:|
| sdhello | 27,175 | 29,119 |
| procdemo | 96,842 | 104,655 |
| gsh sdhello | 38,167 | 38,705 |
| gsh ls /usr/bin | 125,951 | 132,079 |
| gbtop first draw | 128,727 | 169,521 |
| gbtop steady sample 1 | 54,705 | 67,073 |

Most workloads are slower than v0.7.3. That is the measured cost of
relocatable GBX5 images, dynamic descriptors and packed contexts. GBTop now
enumerates every identity.

## Qualification

- New `tests/test_proc_ps_max.py`: all 9 descriptors held, PIDs
  32760–32767, independently compiled children with 11-character names. It
  checks /proc/ps at 212 bytes, every identity listed exactly once with its
  parent, bank and 9-column name, full names via `proc_namechar`, and
  complete cleanup.
- `tests/test_nine_resident_pyboy.py`: G-Shell, seven explicitly launched
  workers and GBTop as nine real native processes on 32 KiB and 128 KiB SRAM
  profiles. Kernel relocation matches the independently linked reference for
  every worker. No synthetic GBTop processes are created.
- PyBoy stack peak 222 bytes (48 timer checks, 95 restores).
- Memory inventory: 64 GBX + 1 hook, matching the committed binaries and
  the ROM manifest (`docs/benchmarks/memory-m2c2-0.7.4.json`).
- Independent clean build: a `git archive` copy with the changes overlaid
  rebuilt every factory app from source, both ROM profiles, the demo/full
  saves and the QA saves. All 76 artifacts match byte-for-byte.
- Full serial regression in the clean tree: 99 modules, one subprocess
  each, real return codes (`docs/benchmarks/m2c2-full-regressions.json`).
  96 passed on the first sweep. The three failures were fixture or harness
  issues, each verified:
  - test_stack waited for the `schedule_after` breakpoint, which yield now
    bypasses via `schedule_audited`. The label was updated; the assertion
    is unchanged. Rerun: rc=0, peak 218 bytes.
  - test_memory_inventory: the clean-tree overlay had omitted the new report
    file. Rerun after copying it: rc=0, 33 tests OK.
  - test_covers: the oversized-cover fixture was stale (24,585 bytes, the
    old limit + 1), and the edit that fixed it accidentally commented out
    the reboot that follows it. A diagnostic run shows the kernel stages
    the cover correctly with either fixture size. Final rerun:
    rc=0 (4,104-byte cover, oversized/hook/IR guards, 17 eviction
    power-cut snapshots).

  After the fixes, all 99 modules pass: 96 in the sweep and 3 in targeted
  reruns.

## Next gate

- M2c3 (design only, not implemented): bounded or pinned context storage
  sized by each task's declared stack budget, to remove compaction from the
  dispatch path.
- M2d: a fixed-bank timer IRQ captures full AF/BC/DE/HL/SP/PC and mapper
  state, with a non-reentrant kernel. It is pending review and has not
  started.
