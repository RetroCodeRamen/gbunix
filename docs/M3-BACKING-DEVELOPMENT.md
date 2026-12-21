# V11 M3 — SRAM-backed process suspension: development log

**Status:** M3a, an **explicit** suspension software-qualified implementation on the
development branch. **M3 is not complete.** There is no automatic eviction,
no extra process admission and no claim of more descriptor capacity (still 9).
Baseline: d27eb7e (qualified M2e). Alpha policy: format additions are allowed
and no save migration is needed (backing never persists across a cold boot).
Physical GBC tests wait for the desktop GUI milestone.

## What it does

`int proc_swap(int pid, int generation, int op)` (ABI slot **3138**, the 105th
entry; SDK `proc_suspend(p,g)` and `proc_resume(p,g)` in `process.h`).

- **Suspend** copies the live process's whole primary executable extent
  (code, data, BSS and grown bump heap: granules `XBASE..XLAST` of its pool
  bank) into GBUFS blocks. It verifies the copy against the still-resident
  image, then releases the extent: `BANK`, `XBASE` and `XLAST` become 0,
  so the WRAM can be allocated again. The bytes return to
  `PROC_SYS_FREE_BYTES` immediately.
- **Resume** checks that the original bank and address range is free again,
  copies the image back to that same place, checks it, then makes the
  process schedulable. SM83 code has raw pointers and return addresses into
  its own image, so nothing is relocated.

Everything else stays where it is and is not copied:

- descriptor, PID and generation;
- parent, wait target and mailbox;
- pinned bank-6 stack page, which holds the saved registers, SP and PC;
- saved FDs, CWD, path and arguments;
- stream endpoints.

A suspended process is shown as state 7 (`T` in `jobs`, `/proc` and GBTop).

### Supported subset; everything else is refused unchanged

| Code | SDK name | Meaning |
|---:|---|---|
| 0 | | done |
| -1 | `SWAP_INVALID` | op not 1/2, or called outside a task group |
| -2 | `SWAP_NOPROC` | no such PID, or the generation is stale (slot reused) |
| -3 | `SWAP_DENIED` | the kill policy refuses it (`kill_check`): root, the caller itself, an unrelated process |
| -4 | `SWAP_UNSUPPORTED` | GBX6 segments, a workspace lease, the terminal owner or any of its ancestors, a staged spawn, non-dynamic, or not in pool banks 2–5 |
| -5 | `SWAP_BUSY` | already suspended (suspend) or resident (resume); or the volume is write-blocked (`JFAULT`) or has a pending redo marker |
| -6 | `SWAP_NOSPACE` | fewer than *image blocks + 4* free GBUFS blocks (4 are always kept for files) |
| -7 | `SWAP_ADDRINUSE` | resume: the original range is now leased or overlaps another extent; it stays suspended, so try again later |
| -8 | `SWAP_WRITEFAIL` | suspend: the copy did not verify; all blocks are returned and the process stays resident and runnable |
| -9 | `SWAP_LOST` | resume: map entry, tag, sequence, generation or checksum is wrong. The image never runs; the process is terminated with status **139** through the ordinary lifecycle, which wakes its parent and frees the backing |

States that can be suspended: NEW, READY, RECV, WAIT, SLEEP, pipe READ and
pipe WRITE. A suspended sleeper keeps its remaining ticks, because the ISR
skips it. Resume turns a blocked state (RECV, WAIT, READ, WRITE) into READY
with `WAIT=0`. Those syscalls re-test their condition, so mail, child exits
or pipe bytes that arrived while the process was suspended are picked up.
Wakeups match exact state values, so nothing wakes a suspended process.

## Design

**State.** `STATE` bit 7 (`S_SUSPENDED`) marks a suspended descriptor and keeps
the low wait reason. The scheduler, the ISR's preemption and sleep scans, and
`idle_sleep` already test exact or `STATE-1<2` values, so they skip it
without any new instruction on the hot paths. `check_slots` has a new branch
that requires the following for a suspended descriptor:

- `F_USED|F_DYN` and no segment bits;
- `BANK`, `XBASE` and `XLAST` all 0;
- a valid low state, with the existing sleep and awake invariants.

**Backing ownership.** The ordinary v10 allocation map is the only ownership
record. The value **2** means *ephemeral process backing*.

- Allocators take only 0 and ordinary file reads require 1. Chain mark/free
  stops on map 2 even if a corrupt file link points into backing.
- Each block carries the tag `53 'S', descriptor+1, generation lo,
  generation hi, sequence` at bytes 0–4. The payload is bytes 5–508 (504 bytes).
  Bytes 509–511 (link pair and the geometry probe byte) are never written.
- An ordinary block has owner byte 0 or a ROM ID ≥112 at byte 1, so a tag
  can never match a file block.
- A 16-byte record per descriptor in bank 6 (`SWAPS`, D C50–DCDF, 144 bytes)
  holds bank, XBASE, XLAST, block count, two checksum bytes and up to 9
  block IDs. Nine blocks cover a full 4 KiB bank.

**Suspend order.** All validation happens first, then:

1. Tag a free block, then claim it (map 0→2), for each block in turn.
2. Copy the payload.
3. Read the whole copy back and compare it byte for byte with the resident
   image, computing a running mod-256 Fletcher-style pair.
4. Only then, with IME off: write the bank-6 record, set `STATE` bit 7,
   release the extent and bump the table epoch.

Any failure before step 4 calls the sweep, which returns the blocks.

**Resume order.**

1. Load the record and check its bank, range and block count.
2. Check the target range: not leased, no overlap with any descriptor's
   extent (resident images, segment slots).
3. Copy each block into WRAM, checking map==2, magic, descriptor,
   generation and sequence.
4. Compare the checksum.
5. With IME off: restore `BANK`, `XBASE` and `XLAST`, clear bit 7 (and wake
   blocked reasons), bump the epoch.
6. Free its map-2 entries and clear the record count.

A failure after step 2 has written only free, unowned WRAM.

**Sweep** (`swap_sweep`, a bank-15 leaf service) frees map-2 blocks whose tag
is valid:

- **Mode 0** frees all of them. It runs at cold boot (after journal replay)
  and at group teardown (`group_clear`, which also covers emergency resets).
- **Mode 1** keeps blocks listed by a currently suspended descriptor. It runs
  when a suspended descriptor is released (kill, orphan, lost image) and
  before every reservation, so leaks are reclaimed.

The sweep never runs while the volume is write-blocked. It never frees an
*untagged* map-2 entry, because it cannot prove ownership; the offline
checker reports one. It never writes anything except map bytes.

**Power loss.** Processes do not survive a cold boot. A power cut at any SRAM
write of a suspend leaves at most tagged map-2 blocks, which the next boot
reclaims. No committed file byte, record or link is written by M3 at any
point.

**`patch reset`** (factory mode) rebuilds the map from records and would drop
map-2 entries. The next resume of an affected process fails closed with -9
(map, then tag, checked), and never frees anything that is not map 2.

**Concurrency.** The service runs inside one syscall. The kernel is
non-reentrant and never preempted, and only the record publish and state
transition run with IME off. Copying is synchronous at a kernel boundary,
never in an IRQ. The image bank is mapped at D000 only inside the service,
and SVBK and the SRAM bank are restored on every exit. The ROM mapper is
never switched while preemptible. Scratch lives in the transient 256-byte
IOBUF (C700), as for every other single-syscall user.

**Authorization** reuses `kill_check`, the same policy as `proc_kill_gen`, and
adds the terminal-owner chain exclusion. The terminal owner and its
ancestors must stay resident, so the console and foreground handoff never
reach an image that is not in memory.

### Offline checker

`tools/save_tool.py inspect` accepts map value 2 only when the block is
unreachable from every file and carries a valid tag. Otherwise it reports
`process backing reachable from a file` or `untagged process backing`. Other
values remain errors.

### Visibility

- `proc_info(pid, 0)` returns 7 for a suspended process.
- `proc_info(pid, PROC_BACKING=14)` gives the blocks held, and
  `proc_info(pid, PROC_IMAGE=15)` gives the image bytes.
- `PROC_BANK`, `PROC_BASE` and `PROC_BYTES` are 0 while suspended.
- `proc_info(0, PROC_SYS_BACKING=17)` gives the blocks in use;
  `proc_info(0, PROC_SYS_SUSPENDED=18)` gives the count of suspended processes.
- `jobs` and `/proc/<pid>/status` show `T`.

GBTop changes (compiled and tested):
- A suspended process displays state T and has no resident image extent.
- SELECT arms the existing generation-checked confirmation. Press START
  separately to suspend/resume, or A to kill; SELECT again cancels.
  Unarmed START still cycles monitoring metrics.
- A successful action updates the state; a refused action displays Refused. A suspended process can be
  killed directly (status 143; backing freed immediately).
- GBTop fits in 4,091 of 4,096 runtime bytes (4,599 packed bytes). Detailed
  per-process and system backing counters remain available through the ABI,
  not the constrained GBTop display.

## Tests

All tests run the real emitted kernel. Native tests use independently
compiled SDCC GBX5 workloads with real timer preemption (`IrqCPU`).

| Module | Coverage |
|---|---|
| `tests.test_swap_storage` (no SDCC) | Stage 1 storage. A write-blocked volume is untouched. Mode 1 keeps the listed blocks of a suspended descriptor, frees leaks and frees blocks of released records; untagged map-2 entries are never freed. Mode 0 frees all. Cold boot reclaims up to 9 tagged blocks with the file data intact. The offline checker refuses backing reachable from a file. 128K (240 blocks) and mirrored 32K (48 blocks). |
| `tests.test_swap <sdcc>` | Live roundtrip, 3 cycles at different preemption points. The worker checks, every iteration: 640 B of globals, a 300 B heap block reached through a pointer, a 32 B stack array and the full register probe interrupted at arbitrary instructions. It exits nonzero on any difference, so status 143 at the end proves every check passed. Also covered: refusals change nothing (bad op, stale generation, self/root, resume of a resident process, double suspend); workspace lease → -4; suspended process gets no dispatches; same-address restore blocked by a new process in the hole → -7 and then succeeds; blocked receiver keeps mail sent while suspended; sleeper completes after resume; kill while suspended → 143 with backing freed at once; stale generation after reuse; a process left suspended is reclaimed by group teardown. The pool returns exactly the image bytes. ENOSPC variant with exactly 6 free blocks → -6, then unlink and succeed. Timer periods 397 and 1499. Volume clean after each run. Both profiles. |
| `tests.test_swap_faults <sdcc>` | Write-blocked → -5; redo marker pending → -5; segment bits → -4; ancestor of the terminal owner → -4; terminal owner → -4. One corrupted SRAM write during the copy → -8: rolled back, no map 2 left, worker keeps running and self-checking. Decayed payload byte → -9, status 139, backing freed. Lost map entry (as after `patch reset`) → -9 and 139. Power cut at SRAM writes 1, 6, 24, 25, 700 and 1687 of a live suspend: cold boot reclaims everything, allocation map byte-identical to before, volume clean. Both profiles. |
| `tests.test_swap_pyboy` | PASS on both ROM profiles: G-Shell job suspend/resume/kill through actual GBTop joypad input, stable identity, no dispatch while suspended, extent and backing accounting. |

## Measurements (instruction harness, exact candidate ROM)

The worker image is **1,664 bytes** (code + data + BSS + 300 B heap) and
uses **4 backing blocks**. The harness counts every executed instruction
from the ABI entry to the return to the caller. Instructions run during
IRQs are included; the service itself is never preempted.

| Operation | 128K | 32K | SRAM bytes written | SRAM bytes read |
|---|---:|---:|---:|---:|
| Suspend (sweep, count, reserve, copy, verify, commit) | 46,330–46,372 instr | 39,909–40,097 instr | 1,688 (1,664 payload + 20 tag + 4 map) | 2,191 (128K) / 1,807 (32K) |
| Resume (validate, copy-in + sum, commit, free) | 24,892–25,122 instr | 24,892–25,122 instr | 4 (map frees) | 1,692 |
| Refusal | 57–399 instr; ENOSPC with full map scan up to 7,936 | same | 0 | — |
| Preemptive context switch, for comparison (ISR entry → RETI with a change of current process) | median 1,794–1,810 instr | 1,810 | 0 | 0 |

The suspend/resume roundtrip is about **71,000 instructions**, roughly 40×
one preemptive context switch. The difference between the two profiles comes
from the map scans (240 versus 48 entries); copy cost is proportional to
image size. Pool free bytes went from 14,720 to 16,384 after suspend and back
after resume, exactly the image size.

### Kernel resources (versus d27eb7e)

| Region | Before free | After free | Delta |
|---|---:|---:|---:|
| Fixed ROM (0000–3FFF) | 1,419 | 1,293 | −126 (ABI slot, 2 service thunks, `check_slots` branch, release hook) |
| Mapped resident bank 1 | 352 | 290 | −62 (`sd_swap` entry and lost-image termination) |
| Service bank 15 | 8,203 | 6,511 | −1,692 (suspend/resume/sweep/info) |
| Fixed WRAM | — | — | 0 (scratch reuses IOBUF) |
| Bank 6 | — | — | +144 B swap records (D C50–DCDF) |
| GBUFS | — | — | no permanent reservation; backing is taken only from proven-free blocks, while suspended |

## Work log

1. Read the process-memory review, ARCHITECTURE-V11 M3 and acceptance,
   GBUFS, DURABILITY, M2E, GBX6 and ABI, plus the scheduler, lifecycle,
   extents, spawn, streams, blocking and monitor emitters. Chose the STATE
   high bit (no hot-path cost) and map value 2 (the same ownership record
   that allocators and the checker already read), rather than a new
   reservation area.
2. Stage 1 (storage): the sweep service, its boot, teardown and release hooks,
   and the checker rules; `tests.test_swap_storage` passes on both profiles.
3. Stage 2: the suspend/resume service, the ABI slot, `check_slots`, and the
   proc_info, jobs and /proc state fields.
   - Bug found by the native test: `sd_swap` calls the thunk, so the
     arguments are at SP+6, not SP+4. Fixed.
   - Test-side finding: SDCC builds default to compact kind 1, which has no
     heap, so the heap worker is built as kind 0.
4. Fault injection and power-cut tests pass on both profiles.
5. Reworked GBTop to fit a single bank without dropping monitoring or kill
   features. Both cartridge profiles pass the new joypad test and the
   existing GBTop regression. Added map-type checks to file reads and chain
   cleanup; direct emitted helper tests pass on both profiles.
6. All 111 regression modules and 76 independently rebuilt artifacts passed.

## Not done / next stage (M3b+)

- **No automatic policy in M3a.** M3b adds an opt-in, bounded policy on
  top of this mechanism: see [M3B-AUTOMATIC-BACKING.md](M3B-AUTOMATIC-BACKING.md).
  With the policy off (the default), everything above is unchanged.
- **No relocation.** Resume needs the original bank and address; -7 means
  retry later. A relocating resume would need a relocation table kept with
  the image and no raw cross-image pointers.
- Segmented (GBX6) processes, workspace leases, the terminal owner and its
  ancestors, and staged spawns are refused. Supporting segments would mean
  backing every segment slot as well. Supporting leases would need a
  policy for 4 KiB pages.
- Descriptor capacity is unchanged (9). Suspension frees WRAM, not
  descriptors, so it does not raise the live-process limit by itself.
- A group in which every remaining process is suspended or blocked follows
  the existing deadlock rule (status 125) and teardown reclaims the backing.
  Nothing resumes processes automatically.
- Physical GBC qualification is deferred until the desktop GUI milestone.
