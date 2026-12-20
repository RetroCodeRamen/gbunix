# M2c checkpoint 3: pinned context pages

Baseline: M2c2, commit 39039e6. This is a development branch checkpoint, not
a release. Scheduling is still cooperative and there is no application
preemption (M2d has not started).

## Goal

Make saving or restoring one task cost a bounded amount that depends only on
that task's own stack, and remove all tail compaction from every scheduler
path. M2c2 still compacted the packed pool when a saved stack changed size:
one save could move up to eight other tasks' records.

## Design chosen: one pinned 256-byte page per descriptor

Descriptor `d` owns the bank-6 page `D000 + 256*d` (D000–D8FF for nine
descriptors). The layout is the M2b page format, kept with M2c2's checks:

| Page offset | Contents |
|---|---|
| 0 | saved SP low byte (mirror of `SPL[d]`) |
| 1 | rolling XOR/rotate checksum of the live bytes |
| SP..255 | live stack bytes `[CF00+SP, D000)`, at their own offsets |

Every legal saved SP is in `[GUARD+IRQ, 255-REGS)` = 10..248, so the two
header bytes never overlap live bytes. The page address is computed from the
descriptor alone (`ADD A,0xD0`). It needs no table, no prefix walk and no
persistent offsets.

- **Save** (`stack_save`, IME off, no CALLs, no mapper change after bank 6 is
  selected). It re-checks `d < NDESC` and the SP bound before the first
  write, then writes `SPL[d]` and the mirror, copies `256-SP` live bytes and
  writes the checksum. It writes only that page. The descriptor audit
  (`check_slots`) still runs before the save, as in M2c2.
- **Restore** (`stack_restore`). Checked before any byte is copied to CF00:
  `d < NDESC` (scheduler fault), SPL in range, and SPL equal to the page
  mirror. The checksum is necessarily checked after the copy, but before any
  resumed instruction runs. A mismatch takes the stack fault and abandons
  the group, so the scratch copy in CF00 is never executed. Then come the
  FDs, CWD, SP and the recorded bank, as before.
- **Release** (`stack_release`, every lifecycle exit/kill/orphan path).
  Clears `SPL[d]` and both header bytes. Neighbour pages are untouched. A
  stale page can't be restored even if SPL is later corrupted to its old
  value, because the mirror no longer matches.
- **Group clear** zeroes `SPL` (as before) and every page header.
- `stack_resize`, `stack_locate` and the packed prefix walk are deleted. The
  scheduler no longer borrows the GBX5 loader scratch (`LHDR`/`LBASE`/`XS`/
  `XI`/`XE`), so loader and scheduler state are independent again.

The bank-6 reservation is unchanged. M2c2 already reserved 9 × 256 = 2,304
bytes at admission, so pinning adds no admission cost. Bank 6 uses 3,141 of
4,096 bytes (955 free). Fixed WRAM is unchanged at 215 bytes. NDESC stays 9,
limited by the verified fixed-WRAM table placement. Logical PIDs, generations
and dynamic executable extents are independent of the page index, as before.

### Declared per-task stack budget: evaluated, not adopted

A declared stack budget would let a task's page be smaller than 256 bytes.
Measured against the pinned layout:

- **No time benefit.** A pinned save or restore already copies only the
  task's live bytes (`256-SP`, 8 instructions per byte). A budget can't
  make that faster.
- **The memory it frees has no consumer.** Bank 6 already has room for 11
  worst-case 349-byte contexts, but NDESC is 9 because the fixed-WRAM
  descriptor arrays fill their verified free regions. Shrinking pages
  wouldn't admit one more process without separate fixed-WRAM work.
- **No reliable declaration exists.** GBX5 has no stack field. SDCC can't
  bound recursion or function-pointer depth. Every existing binary would get
  the default full budget, so the saving for all shipped images is 0 bytes.
  A trusted native app can always exceed a declaration. Enforcement would
  need an admission check plus a save-time `SP >= 256-budget` test that
  fails safe. That means a new ABI field, SDK/linker estimation and a new
  fault path.
- **Observed live bytes per save**, same workloads: ring 22–30 bytes; the
  nine-context mixed workload 20–176 bytes; emulator peak 222 bytes; legal
  maximum 246.

Decision: keep full pinned pages. Revisit only if bank 6 becomes the binding
constraint, for example after the descriptor arrays move and more
descriptors are qualified. The larger IRQ frame for M2d is a separate proof;
the 6-byte IRQ and 6-byte register allowances are unchanged here.

## Measurements

All counts are SM83 instructions in the `tests/test.py` harness; frames are
real PyBoy CGB frames. The same GBX5 images (compiled once, SHA-256 recorded
in the report) ran on three hash-verified ROMs: M2b (3ba6c8c), M2c2 (39039e6,
ROM `24e1d995…`) and this tree. Tool: `tools/benchmark_m2c3.py`; data:
`docs/benchmarks/m2c3-pinned-contexts.json`.

`nine` holds every descriptor: the session root plus eight children
alternating shallow (`bw`) and deep (`bd`, a ~150-byte frame at each yield).
M2b has only 8 descriptors, so `nine` fails admission there (exit 1). This is
expected and not a regression.

### Per-operation spans

| Span (instructions) | M2b ring | M2c2 ring | M2c3 ring | M2c2 nine | M2c3 nine |
|---|---:|---:|---:|---:|---:|
| save min / mean / max | 206 / 222.5 / 270 | 269 / 301.2 / **1,031** | 219 / 235.5 / 283 | 232 / 907.7 / **7,119** | 203 / 762.9 / 1,451 |
| restore min / mean / max | 218 / 234.5 / 282 | 255 / 271.1 / 298 | 220 / 236.5 / 284 | 218 / 861.0 / 1,636 | 204 / 763.9 / 1,452 |
| dispatch (yield_save→resume) min / mean / max | 1,249 / 1,305.0 / 1,364 | 1,414 / 1,463.6 / 2,184 | 1,308 / 1,368.5 / 1,442 | 2,934 / 4,212.3 / **9,848** | 2,870 / 3,975.3 / 4,120 |
| dispatch excluding save/restore, min / max | — | 869 / 955 | 869 / 955 | 2,447 / 2,474 | 2,447 / 2,474 |
| stack-pool bytes written per save, max | 32 | 80 | 32 | **832** | 178 |
| bank-6 bytes per save, max | 32 | 131 | 32 | 1,649 | 178 |
| FF70 writes per dispatch | 3 | 3 | 3 | 3 | 3 |

Save = `save_state_kept` → first `context_copy`. Restore = `stack_restore` →
`restore_fds`. M2b's "select" span is not comparable (its audit ran in
`schedule_after`), so this table compares whole dispatches. In M2c3 the
stack-pool bytes written per save equal the live bytes plus the 2 header
bytes, exactly (`nine`: 20–176 live, 22–178 written). M2c2's 832-byte save
is tail compaction of other tasks' records.

### Whole workloads

| Metric | M2b | M2c2 | M2c3 |
|---|---:|---:|---:|
| Ring instructions | 213,161 | 231,447 | 220,634 |
| Ring yield round trip mean (min / max) | 1,385.6 (1,302 / 1,653) | 1,548.1 (1,469 / 2,031) | 1,455.4 (1,363 / 1,718) |
| Ring bank-6 bytes | 8,926 | 9,379 | 8,966 |
| Ring frames, start to output | 26 | 28 | 27 |
| Nine instructions | not admitted | 1,529,115 | 1,434,011 |
| Nine yield round trip mean (min / max) | — | 4,243.3 (2,989 / 4,898) | 4,026.3 (2,925 / 4,516) |
| Nine bank-6 bytes | — | 75,099 | 64,638 |
| Nine frames, start to output | — | 170 | 159 |
| Spawn/collect (cycle) instructions / frames | 151,493 / 20 | 156,592 / 20 | 153,368 / 20 |
| Sleeper (nap) instructions / frames | 55,141 / 11 | 57,272 / 11 | 56,020 / 11 |
| Timer ISR at 4th ring yield / idle prompt | 114 / 45 | 121 / 45 | 121 / 45 |
| Fixed / mapped ROM free bytes | 1,904 / 2,111 | 1,904 / 1,733 | 1,904 / 2,031 |

The M2b and M2c2 values are 16–64 instructions per workload above the
earlier reports. This save also contains the two extra `nine`/`bd` images;
per-switch kernel spans are unaffected. Compared with M2c2, the ring mean yield falls 6.0% and ring
frames go from 28 to 27. M2c3 is still 5.0% above M2b on the ring mean. The
difference is the M2c2 safety work kept here: the pre-save descriptor audit,
CURRENT_PID range checks and the save-side bound re-checks. Dispatch
excluding save/restore is identical in M2c2 and M2c3. It is dominated by
`check_slots`, which is O(NDESC), not by context storage.

### Worst-case save + restore bound (nine descriptors)

From the emitted code (`tests/test_pinned_contexts.py`): the `stack_save`
leaf costs 31 + 8 × live bytes (1,999 at SP=10, 95 at SP=248). Restore to
resume costs 2,115 at SP=10 and 211 at SP=248, including FDs, CWD and the
bank write. In the scheduler spans: save = 43 + 8 × live, restore =
44 + 8 × live. A dispatch from a maximally deep task (246 live bytes) to
another maximally deep task is therefore at most:

| Part | Instructions |
|---|---:|
| everything except save/restore (maximum measured, all 9 descriptors live) | 2,474 |
| save span, 246 live bytes | 2,011 |
| restore span, 246 live bytes | 2,012 |
| **bound** | **6,497** |

This bound doesn't depend on any other task's stack depth. The first term is
the measured maximum of the audit, selection and FD/CWD path with every
descriptor live. That path's own loops are bounded by NDESC. For comparison,
the M2c2 save path alone measured 16,306 instructions for one grow with
eight maximal tail records (`test_packed_contexts`), before any copy.

## Qualification

`tests/test_pinned_contexts.py` replaces `tests/test_packed_contexts.py`. Its
assertions are not weakened; the packed-allocator test's intent is carried
over to pinned pages and widened:

- Nine pages alternating deepest (SP 10) and shallowest (SP 248) contexts, in
  both phases. Every save of a given SP costs exactly the same instructions
  whatever the neighbours hold, and restore likewise. The first and last
  descriptors are checked explicitly.
- Unchanged, grow and shrink re-saves of the first and last descriptor:
  neighbour pages are byte-identical, and the cost equals the linear formula
  for the new SP.
- 200 seeded random saves interleaved with real restores. Each restore
  round-trips the bytes and SP and maps the recorded bank. The arrays after
  the pages (FDs/CWD/paths/args) never change.
- Saves with SP 9, 249, 0, 255 or descriptor 9/255 fault with bank 6 and
  SPL unchanged.
- Restores with SPL 0/9/249/255, a mismatched mirror (either side) or
  CURRENT_PID = NDESC+1 fault before any CF00 byte is written. A corrupted
  checksum or first/last live byte faults before `proc_resume`, with no page
  changed.
- Release (first, middle and last) clears SPL and the header and leaves
  neighbours unchanged. A later restore faults even if SPL is forced back to
  a legal value. Out-of-range release faults with no change. Group clear
  zeroes every header and restores bank 1.
- Every traced save/restore instruction runs with no EI and no CALL. The
  restore writes FF70 exactly twice (bank 6, then the task's recorded bank).

`tests/test_stack.py`: the seven snapshot-image corruption offsets now
address the root's pinned page (header 0/1, first live byte, +6, +7, 254,
255) instead of packed offsets. The positions covered and the
recovery assertions are unchanged.

Results on the final candidate:

- **Independent clean build.** A `git archive 39039e6` copy with this
  change overlaid (17 tracked changes including the removal of
  `test_packed_contexts.py`, plus the 4 new files) rebuilt every factory app
  from source (`build_apps.py`, `build_sdcc_apps.py`: 64 GBX + 1 hook), both
  ROM profiles, the demo/full saves and both QA saves. All 76 artifacts match
  this tree byte-for-byte, including layouts, ROM manifest and symbols.
  SHA-256: 128 KiB SRAM profile ROM
  `57349b7682c879b6f2343c4a8de47c4af244c89150513ccbb472ef49d06d03d2`; 32 KiB
  profile `29192172d4d937bcda6b575f5bee3cf5b51e2671e196fef8d610207318ffedf3`.
  The saves and all apps are unchanged from M2c2.
- **Full serial regression** in that clean tree: 99 modules, one
  subprocess each, real return codes written to disk after every module
  (`docs/benchmarks/m2c3-full-regressions.json`). **99/99 passed on the
  first sweep** with no reruns and no fork-limit retries. Total 22.2 minutes,
  run in four resumable foreground chunks to stay within the sandbox's
  32-task limit. Highlights:
  - test_pinned_contexts: all checks above.
  - test_stack: peak 218 bytes; every corruption case recovers.
  - test_stack_pyboy: real CGB timer, deep/shallow tasks, sampled depth
    222 bytes (39 timer checks, 75 restores in this run; M2c2 recorded 48/95,
    and the assertion floor is 20/48).
  - test_scheduler: scheduler fault recovery and IRQ exclusion, 91 timer
    interleavings.
  - test_nine_resident_pyboy: nine real native identities on 128 KiB and
    32 KiB SRAM, kernel relocation equal to independent links.
  - test_proc_ps_max: all 9 descriptors, PIDs 32760–32767.
  - test_gbtop_pyboy: passive enumeration, generation-confirmed kill.
  - test_lifecycle, test_supervision, test_background, test_blocking:
    reap/kill/orphan/background/foreground paths, which now release through
    `stack_release`.
  - test_memory_inventory: 64 GBX + hook still match
    `memory-m2c2-0.7.4.json`. No app changed, so no new inventory was
    generated.
- **Regenerated metadata:** `dist/KERNEL-LAYOUT.json`,
  `dist/PROCESS-LAYOUT.json` (stack storage description and saved-SP range),
  `dist/symbols.txt` and `docs/RESOURCE-REPORT.json`. The resource report had
  not been regenerated since M2b; its bank-6/7 reservation text now matches
  the layout. `dist/SERVICE-LAYOUT.json` and `dist/ROM-MANIFEST.json` are
  unchanged.
- **Screenshots:** Pillow is not installed in this environment. Tests that
  capture images used the built-in raw-frame PNG encoder (for example
  `gbtop.png` in the clean tree). No screenshots are committed for this
  checkpoint, and none were compared visually.

## Open observation (pre-existing, not M2c3)

While writing the `nine` workload, a leader whose child table and loop index
were stack locals (`int p[8], i`) called `spawn` only six times and then
left the loop. It behaves identically on M2b, M2c2 and M2c3. A trace showed
no kernel write into the leader's frame during any spawn. With static
storage (as `test_proc_ps_max` already uses) all eight spawns and collections
succeed. Not root-caused; tracked for review before M2d.

## Next gate

M2d (safe fixed-IRQ application preemption) is not started and awaits
review of this checkpoint. Its separate proof must size the larger IRQ frame
against the pinned page. Saved SP bounds and the 6-byte IRQ allowance are
unchanged here.
