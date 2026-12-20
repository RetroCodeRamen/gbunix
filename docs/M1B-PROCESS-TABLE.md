# V11 M1b: logical PIDs, a generated descriptor table and unified bank ownership

Status: implemented on branch `v11-memory-implementation` on top of M1a (`dd3d0fb`). The changes are uncommitted for review. The scope is the process-identity slice of [ARCHITECTURE-V11.md](ARCHITECTURE-V11.md) §5 and the [process memory review](PROCESS-MEMORY-REVIEW.md). The slice excludes relocation, packed extents, swap, GBUFS format changes, firmware and release.

## 1. What changed

Three things that were one number are now independent:

| Concept | M1a (0.7.4) | M1b |
|---|---|---|
| PID | Executable bank number 1–4 (`SVBK = PID`) | Logical 15-bit identity. Root = 1, children 2–32767, increasing and wrapping to 2, skipping PIDs still held. |
| Process storage | 4 hand-placed slots (`SLOTS`, `NAMES`, 4-entry masks) | Descriptor `d` in generated arrays (`kernel/proctable.py`). Kernel links store `d+1`. |
| Physical bank | Implied by PID; bank 5 workspace-only; owner bytes CB7D/C9E4–C9E6 | `BANKOWN[bank−2]` for pool banks 2–5: owner descriptor, plus a LEASE bit for workspace. Executables take the lowest free bank, leases the highest. A bank holds an executable or a lease, never both. |

- **One generated layout.** `kernel/proctable.py` derives every address from `NDESC` and a list of verified-free WRAM regions. The kernel emitter, the tests (`tests/proctable_view.py`), `tools/memory_inventory.py` and `dist/PROCESS-LAYOUT.json` all import it. No code or test carries a slot address. `kernel/build.py` asserts that no build-global name shadows a table name. (That bug class occurred once: `PARENT` vs the table's parent array.)
- **NDESC is a storage limit, not a policy.** `NDESC = (4096 − 1,254 history) // 349 context bytes = 8`, the fixed-format contexts that fit in bank 6. Admission is variable: a launch fails with −3 (`SPAWN_NODESC`) when no descriptor is free and −4 (`SPAWN_NOMEM`) when no bank is free. Programs read the limit with `proc_info(0, PROC_SYS_CAPACITY)`. No code compares against a constant 4 or 5, and the SDK no longer exports `PROC_MAX`. Packed extents (M2) can raise NDESC with storage alone; the arrays and every loop are sized from it.
- **Lifetime.** A parent-owned child that exits becomes a zombie. It keeps its descriptor (PID, generation, exit status, name), but its bank, FDs, mailbox, sleep and leases are released at exit. `waitpid` returns the status once and frees the descriptor. An orphaned zombie is freed. A live dynamic orphan is terminated (143) and freed. A prelinked peer is unlinked only. A parentless recovery `bg` job keeps its finished status visible until its descriptor is reused.
- **Generations.** One session counter stamps each birth (`PROC_GENERATION`, 1–32511). It never repeats in a session. Births stop with −3 when fewer than 256 stamps remain. `proc_kill_gen` compares the PID and generation against the same descriptor.
- **Wait edges.** `WAIT[d]` names the awaited descriptor explicitly (`PROC_WAITPID` publishes the PID). Kill, waitpid, terminal handoff, mailbox `send`, pipe endpoints and init authorisation resolve PIDs through one `pid_lookup` leaf.
- **Scheduler.** It stays cooperative: a round-robin over USED descriptors from the current one. `proc_yield` probes for another runnable descriptor before touching the stack. BC/HL are parked in `YSAVE`, because the probe runs before the stack preflight and may not push. The timer ISR is still non-dispatching and bounded: one sleep scan of NDESC bytes and one tick increment. There is no preemption and no swap.
- **New ABI.** Jump slot 3132 `sd_proc_next(after)` returns the smallest held PID greater than `after`, giving a cursor that survives concurrent spawn and exit. proc_info gains PROC_BANK 10 and PROC_WAITPID 11, and system fields 10–13 (capacity, held, epoch, free banks). mem_info gains MEM_BANK_OWNER 16+b, and the owner fields 8 and 10–12 return PIDs. See [ABI.md](ABI.md#processes-and-scheduling). Raw `proc_send` (3081) keeps its register contract and so addresses PIDs 1–255 only.
- **Startup syscall.** `gb_startup_arg` resolves the caller's descriptor and reads its own bank-6 name and args records. Argument lifetime is per descriptor for root, prelinked, attached and dynamic children. The raw HL entry pointer is unchanged legacy scratch, and no bank number is exposed as a PID.

### Userspace

- **G-Shell** has no `jobs[5]`. `jobs`, `wait`, `kill` and exit cleanup walk `proc_next` over its own children (parent = self). PIDs parse up to 32767. Launch failures print "Out of memory" (−4) or "Process table full" (−3). On exit the shell kills and collects every child by generation.
- **GBTop** lists every held identity, including zombies, with a four-row window. UP/DOWN move one PID and LEFT/RIGHT a page. The page follows the selected PID through table changes, and a sample is discarded when the table epoch moves. SELECT arms a kill with the generation seen at that moment, and A confirms through `proc_kill_gen`, so a reissued PID shows "Target changed". The owner row marks banks 0–7 as `*` selected, `+` other, `-` free, `R` reserved. Details show PPID and the wait target, or the zombie's exit status.
- **/proc/ps** prints one line per held identity: PID, PPID, state (Z zombie, X finished parentless job), bank and name. `pages` and `/proc/meminfo` print the PID owning bank 5.
- Desk counts tasks with the enumerator, Diagpeer reads PROC_BANK, and Tracepool and Topworker drop their PID-range assumptions.

## 2. Measured cost

All figures compare the M1a commit `dd3d0fb`, rebuilt from `git archive` (its symbols reproduce the committed ones), with this tree. Raw data: [benchmarks/m1b-process-table.json](benchmarks/m1b-process-table.json) (`tools/benchmark_m1b.py`) and [benchmarks/memory-m1b-0.7.4.json](benchmarks/memory-m1b-0.7.4.json) (`tools/memory_inventory.py`; M1a's report is kept as a baseline).

### ROM

| Region | M1a used / free | M1b used / free | Change |
|---|---|---|---|
| Fixed bank 0 code/data | 14,447 / 1,601 | 13,792 / 2,256 | −655 |
| Mapped bank 1 | 15,454 / 930 | 13,375 / 3,009 | −2,079 |
| Service bank 15 | 7,146 / 9,238 | 7,812 / 8,572 | +666 |
| Resident total (banks 0+1) | 29,901 | 27,167 | −2,734 |

The four per-slot code copies (`NAMES`, `range(4)` loops) became table loops. That freed resident ROM while adding the enumerator, jobs listing, short-number formatting and the process-table audit. The ABI has 103 jump slots, one more than M1a (3132).

### WRAM and context

| Item | M1a | M1b |
|---|---|---|
| Fixed-WRAM process state | 63 bytes (4 slots × 10, plus 23 bytes of masks, parents, generations, owners) | 158 bytes: 8 descriptors × 18, plus 14 global bytes, in previously unused CC00–CC3F and CC9C–CCF9 |
| Freed fixed WRAM | – | 63 bytes (listed in §3), now unreferenced |
| Bank-6 context per process | 349 bytes (256 stack page, 16 FDs, 1 CWD, 38 name, 38 args) | Unchanged format, 349 bytes |
| Bank-6 contexts | 4 (1,396 bytes + 1,254 history) | 8 (2,792 + 1,254 = 4,046 of 4,096 bytes) |
| Descriptor storage limit | 4, fixed in code | 8, computed from bank-6 storage (`PROCESS-LAYOUT.json`) |
| Resident executables | 4 (banks 1–4); bank 5 was workspace-only | 5 (bank 1 + pool banks 2–5) |
| Zombie cost | Held a PID slot (and therefore a bank's identity) | One descriptor, no bank |

No WRAM bank was added. Bank 7 (hook) and bank 6 (context) keep their roles.

### Executables (GBX bytes / linked high water)

| Program | M1a | M1b | Why |
|---|---|---|---|
| gbtop | 4,016 / 4,016 | 4,090 / 4,085 (11 bytes of arena left) | Unbounded PID cursor and pages, zombie rows, generation-confirmed actions, owner row |
| files | 3,692 / 4,057 | unchanged | Not a process-table client |
| gsh | 3,555 / 3,548 | 3,659 / 3,652 | Enumerated jobs, 5-digit PIDs, −3/−4 messages, kill+collect on exit |
| desk | 3,801 / 3,863 | 3,841 / 3,895 | Enumerated task count |
| topworker | 1,269 | 1,275 | PID-agnostic sleep spread |
| diagpeer | 123 | 133 | PROC_BANK instead of PID-as-bank |
| tracepool | 1,724 | 1,731 | No PID-range assumption |

GBTop keeps its visible working set small: four `slotview` rows of 13 bytes each, not per-PID arrays. A sample is discarded when the table epoch changes, so it needs no history for off-screen processes.

### Instruction and frame traffic

Identical images compiled with this SDK run on both ROMs in the tests/test.py harness. Counts are SM83 instructions, not cycles.

| Workload | M1a | M1b | Change |
|---|---|---|---|
| Timer ISR at the idle prompt (root only) | 45 | 45 | 0 |
| Timer ISR with three resident processes | 65 | 114 | +49 (scans all 8 descriptors' sleep counters regardless of occupancy) |
| `proc_yield` round trip, mean of 96 (min–max) | 805.6 (767–1,066) | 1,053.3 (970–1,306) | +247.7 (+31%) |
| ring: leader + 2 workers, 96 yields, total instructions | 147,207 | 174,867 | +18.8% |
| cycle: 8 × spawn+waitpid of a trivial child | 151,739 | 162,568 | +7.1% (+1,354 per cycle) |
| nap: spawn, child sleeps 4 ticks, waitpid | 45,756 | 50,348 | +10.0% |
| SVBK writes (ring / cycle / nap) | 317 / 98 / 24 | 317 / 98 / 24 | 0 |
| Bank-6 bytes moved (ring / cycle / nap) | 8,862 / 2,217 / 501 | 8,926 / 2,281 / 565 | +64 in each workload (not attributed further) |
| Peak stack (ring / cycle / nap) | 34 / 28 / 28 | 34 / 28 / 28 | 0 |

A per-symbol profile of the yield round trip on both kernels (same images, instructions binned by nearest kernel symbol while inside `proc_yield`) attributes the +248 as follows:
- **~183 instructions:** `check_slots`, a full-table integrity audit on every switch. M1a only checked the current mapping (8 instructions). It verifies, for each of the 8 descriptors:
  - USED with a live state;
  - zero sleep counters unless sleeping;
  - wait edges to a live child whose parent is the waiter;
  - pipe endpoints;
  - no saved SP on a NEW frame.
- **~65 instructions:** the runnable probe before the stack preflight and descriptor indexing.

Stack and FD copying is unchanged (save 197, restore ~201 per switch).

Real CGB frames (PyBoy, ROM recovery shell, counted from the START press to the output appearing):

| Workload | M1a | M1b |
|---|---|---|
| Boot to G-Shell prompt | 84 | 84 |
| ring | 19 | 22 |
| cycle | 20 | 21 |
| nap | 10 | 10 |

Startup-argument correctness and lifetime are covered by `test_startup_args` and `test_startup_args_pyboy`, which pass on M1b for root, prelinked, attached and dynamic launches. The service now resolves the caller's descriptor (CURRENT_PID − 1) and reads that descriptor's bank-6 name and args records. No PID or bank number is involved, and a reused descriptor's records are rewritten at spawn. `tools/benchmark_startup_args.py` compares against the pre-M1a checkpoint and was not rerun for M1b.

## 3. Fixed-WRAM placement evidence

The table occupies CC00–CC3F (64 bytes: TURN, TICK, PID, GEN) and CC9C–CCF9 (94 bytes: ten byte arrays, BANKOWN, YSAVE, NEXT_PID, BIRTH, EPOCH): 158 bytes. Each region was accepted on three pieces of evidence:
1. **Static operand scan of the M1a ROM.** No `LD A,(nn)`, `LD (nn),A`, `LD rr,nn` or `LD (nn),SP` operand in fixed, mapped or service code falls in either region. The one hit, 0xCCC2 in `pub_args`, is the byte sequence `FE 01 C2 CC 78` (`CP 1; JP NZ,78CC`), not a WRAM reference.
2. **Dynamic trace.** The modules ran in a `git archive dd3d0fb` tree with every fixed-WRAM read and write recorded. That tree's test, test_four, test_processes, test_spawn, test_blocking, test_lifecycle, test_supervision, test_scheduler, test_maintenance, test_state, test_streams, test_handoff, test_services, test_overlay_lifecycle, test_background, test_native, test_bankhooks, test_resources, test_gsh, test_init, test_virtualfs, test_terminal, test_console_session, test_c and test_rombank (25 modules) executed. test_stack and test_startup_args were requested but are `__main__`-guarded and did not execute under the tracer. Of the 3,545 fixed-WRAM bytes the trace touched, none of the 158 table bytes was read or written.
3. **M1b-only operands outside the table.** All 17 were classified by disassembly: 16 are byte coincidences inside other instructions, and C6D8 is the second byte of the virtualfs VNUM scratch, which M1a already reserved.

The scan found 0xCAF2–CAF3 written by factory recovery, so the spare CAD0 region in `FREE_REGIONS` now ends at CAF2. No table field was placed there.

The M1a process state that is no longer referenced (63 bytes) returns to the free pool:
- the per-slot arrays at C685–C690, C692–C695, C6E2–C6E9, C6EC–C6F3 and C6F6–C6FD (C691 TEMP is kept);
- SLEEP C9A0–C9A3, the USED mask C9A6, PARENT_PID C9A8–C9AB and FG_PENDING C9AE;
- WORKSPACE_EXTRA C9E4–C9E6, PROC_GENERATION C9E7–C9EE, PROC_UNREAPED C9EF and WORKSPACE_OWNER CB7D.

## 4. Tests

**New acceptance tests.**
- `tests/test_five_resident.py` (SDCC): one independently compiled leader and four independently compiled workers, five resident processes in banks 1–5, with bank 5 holding an executable. Plus a blocked parent and its grandchild. Every `proc_yield` runs a table-invariant audit (66 audited yields). It proves:
  - distinct mutable state per process, compared across whole banks;
  - executable XOR lease on every bank at every audited yield;
  - workspace-lease contention: with all banks owned every worker's `bank_alloc` fails, a leased bank never runs code (spawn → −4), and a second lease is refused until the first is returned;
  - descriptor reuse under a fresh PID, with the old handle stale (`proc_info` −1 and `proc_kill_gen` refused, for both the old PID and the new PID with the old generation);
  - a blocked parent with an explicit wait edge;
  - orphan cleanup (a live dynamic orphan is terminated and freed, a zombie orphan freed);
  - terminal restore to the surviving parent;
  - full cleanup: no USED descriptor, BANKOWN zero, no saved FD.
- `tests/test_gbtop_pyboy.py`: real PyBoy CGB with G-Shell, three topworkers and GBTop resident (5 processes). It covers cursor movement and paging, zombie and exited rows, accurate owner rows, a stale confirmation after reissue ("Target changed"), a kill, init restart and the launcher. Screenshots: [gbtop](screenshots/v11-m1b/gbtop.png), [zombie](screenshots/v11-m1b/gbtop-zombie.png).

**Rewritten tests.** Every test that read slot addresses (54 lines in M1a's audit) now reads `tests/proctable_view.Table` (or `pyboy_table` for PyBoy) through the generated layout. The inventory's coupling audit, M1a → M1b:

| Pattern | M1a | M1b |
|---|---|---|
| Kernel SVBK writes of a PID | 5 | 0 |
| Kernel four-slot loops | 40 | 0 |
| Kernel fixed-4 generation/unreaped | 13 | 0 |
| SDK PROC_MAX / fixed-5 arrays | 21 | 2 (false positives: byte offsets in install.c and storcheck.c) |
| Test slot-state addresses | 54 | 0 |
| Test "four slot" / PID-range text | 1 | 2 (wording only: GBTop's four visible rows, and a stale 'four slots' in a test_gui_pyboy PASS message) |

Expectations changed only where the contract changed, each with a comment:
- unheld PIDs report −1;
- PIDs are not reused, so the second job is PID 3, and G-Shell jobs show whatever PID was assigned;
- `ps` uses the new format;
- `pages` shows a 5-digit owner;
- bank 5 may now hold an executable;
- spawn errors are −3 and −4;
- the inventory baseline moves to M1b.

**Reproducibility (clean tree).** The clean tree is a `git archive` of `dd3d0fb` with the M1b sources overlaid (78 files) and `apps/` emptied. Every factory program, both ROMs and the demo/full/QA saves were rebuilt there from scratch (`app_sdk.py examples apps`, `build_apps.py`, `build_sdcc_apps.py`, `kernel.build`, `make_demo_save.py [--full]`, `qualify --build`):
- 65/65 `apps/` files are byte-identical to the worktree. Exactly six differ from M1a: desk, diagpeer, gbtop, gsh, topworker and tracepool.
- `gbunix-0.7.4.gbc` `ef6800572fdc688ecc720e33794c8fbae1084fe3410b0bd37575bab9417e8f93` and `gbunix-0.7.4-32k.gbc` `495bf8002c95ec358088a20c40707cc7e1444cc35a68ed7a8f81c4b898053509` are identical, as are all four saves.
- `KERNEL-LAYOUT.json`, `SERVICE-LAYOUT.json`, `PROCESS-LAYOUT.json`, `ROM-MANIFEST.json` and `symbols.txt` are identical.
- After the run, `kernel/`, `tests/`, `c_sdk/` and `tools/` in the clean tree equal the worktree.

**Full suite, one serial pass.** The run used the clean tree, SDCC 4.6.2, PyBoy and `OPENBLAS_NUM_THREADS=1`, from 2026-12-20 13:00:53Z to 13:19:29Z (1,116 s of module time). It covered all 93 `tests/test_*.py` modules plus `tools.verify_reference`, one module at a time. Each module's return code was captured from its subprocess before any output filtering. **93/94 passed**, including test_five_resident, test_gbtop_pyboy, test_pyboy, test_memory_inventory and verify_reference (103 ABI slots, 64 cataloged executables).

| Module | Single pass | Cause | After fix |
|---|---|---|---|
| test_services | FAIL, rc 1 (11.8 s): `assert b'04242 00001 B 3 foo' in out` | The test expected the zero-padded `/proc/ps` columns from an earlier M1b draft. `ps` was later changed to unpadded numbers so a row fits the 20-column console, which test_virtualfs and test_pyboy already check. The kernel output (`4242 1 B 3 foo`, `1 0 R 1`) was correct. | Expectation updated to the shipped format. **PASS**, rc 0 (11.7 s), rerun alone in the same clean tree. |

The record is in [benchmarks/regressions-m1b-0.7.4.json](benchmarks/regressions-m1b-0.7.4.json).

**Real failures found during development (all fixed and covered).**
- *Desk hung at startup.* `panels()` walked `proc_next` with a `u8` cursor, so −1 became 255 and the loop never ended. The desktop PyBoy modules caught it. It is now an `int` cursor, and the other `proc_next` users were audited.
- *GBTop launch sentinel.* "No result yet" was −3, which collides with the new SPAWN_NODESC. It is now −99.
- *Name shadowing.* A build global `PARENT` (0xC00F) silently replaced the table's parent array, so root exit restored the terminal to descriptor 3. The array was renamed and `build.py` asserts there are no clashes.
- *Raw yield clobbered BC/HL.* It is fixed by YSAVE.
- *A persistent-shell bg job's status vanished on exit.* Born-parentless exits are now kept, and BC is preserved around `release_slot`.
- *`jobs` state column blank.* The state was indexed before it was loaded.
- *An M1a placement claim was wrong.* CAD0–CAFF was listed as free, but CAF2–CAF3 belong to factory recovery. No table field was there; the region was narrowed.

During one development batch, concurrent shell commands exhausted the per-user process limit, and three SDCC modules failed to fork. They passed when rerun alone, and the final run below used no concurrency.

## 5. Known limits and what M2 must do

- **Descriptor storage is 8 because contexts are fixed-size.** Each reserves a 256-byte stack page, although measured live snapshots are much smaller (33–85 bytes in the 0.7.4 desktop/procdemo benchmarks; 28–34 bytes peak in the workloads above). M2 stored-size contexts (packed extents) can raise `NDESC` without code changes. The arrays, loops, the audit, `/proc/ps` bound assertions and the inventory all derive from it. `PS_LINE` × NDESC must stay below the 255-byte producer cache (asserted at build).
- **Five resident executables is a physical limit of this slice**, not a policy: bank 1 plus pool banks 2–5, with bank 6 context and bank 7 hook preserved. A sixth live child gets −4 while descriptors remain for zombies. More resident programs need M2 packing or swap.
- **Yield cost +31%.** Most of it is the O(NDESC) audit. M2 options: audit only descriptors whose state changed since the last switch (dirty mask), or move the full audit to spawn, exit and idle and keep O(1) checks for the two descriptors being switched.
- **Timer ISR scans all NDESC sleep counters** (114 instructions measured). It stays bounded and non-dispatching. A sleeper list or a single next-wake counter would make it O(1) for M2.
- **Generation budget.** 32,511 births per session, then −3 until `bgstop` or a new session.
- **`/proc/N/status`** exists only for N = 1–4. These are static factory directory entries, and adding more needs a factory archive change, which is out of scope. `/proc/ps` covers every PID.
- **Raw `proc_send` (3081)** addresses PIDs 1–255 (B register). C `send()` covers all PIDs.
- **`spawn()` is root-only**, as before. Children launch with `spawn_fg`/`spawn_writer`.
- **GBTop has 11 bytes of arena left.** New features need trimming or an overlay.
- **`tools/capture_screenshots.py main()`** still drives the pre-0.6 GBTop text. It was already stale in M1a; it is not a test.
- Out of scope, untouched: relocation, packed extents, swap, the GBUFS format, firmware and release.

## 6. Commands

```sh
SDCC=…/gbdk/bin/sdcc; export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python c_sdk/build_sdcc_apps.py --sdcc $SDCC && python -m kernel.build && python -m tools.verify_reference
python -m tests.test_five_resident $SDCC && python -m tests.test_gbtop_pyboy $SDCC
python -m tools.memory_inventory --sdcc $SDCC                 # docs/benchmarks/memory-m1b-0.7.4.json
python -m tools.benchmark_m1b $SDCC BASELINE_DIR              # BASELINE_DIR: git archive dd3d0fb + python -m kernel.build
```
