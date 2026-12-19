# GB/UNIX v0.7.2.2 — editable factory paths and overlay lifecycle

Baseline: v0.7.2.1 (444937ec926a4ed69c5aa711375104b41ac06e86). This is an alpha storage/consolidation release, not a compatibility promise. The 256 KiB cartridge still contains the immutable factory bytes, and one coherent GBUFS namespace is editable in the normal OS. /rom exposes the original backing data without duplication. A deliberate reset remains available in verified native recovery.

## Defects and corrections

| Previous behavior / root cause | Implemented change |
| --- | --- |
| Removing a writable shadow revealed the factory file; an untouched factory file could not be removed. Lookup had no persistent suppression state. | Tombstones stored by factory ID; unlink hides the effective path, restore returns the original bytes. No record/block allocation for a factory-only tombstone. |
| Ordinary writable opens and editor saves could fail on untouched factory files. Descriptors pinned immutable bytes, and the replacement path required an ordinary writable record. | Copy-up on writable-open; first-shadow short CAS compares the exact effective bytes. /rom is always read-only. |
| Truncation kept an allocated head block, and neither ordinary truncate nor namespace metadata changes had an atomic commit. | A8 redo uses the shared marker and validates chain ownership; truncation demotes to empty inline content and releases the whole chain. |
| Factory directories had fixed names. Simply recreating a directory would change the identity of every child and active CWD. | Stable factory-directory ID plus a small writable binding record. Same-parent rename preserves child IDs and CWD. Empty-directory removal and per-path restore; collision and live-CWD checks. |
| Previously removed factory targets could not be installed at their canonical path. | The A7 first-shadow publication path accepts tombstoned targets. It consumes only a valid staged file, and the installer verifies native GBX structure. |
| During integration, directory iteration could compare the flag-table address instead of the saved record pointer; directory removal used a historical slot-use mask as if it were a live-task mask. | Restore the record pointer before the shadow comparison; check actual live slots before rmdir. Revalidated dense final-slot shadow enumeration and G-Shell child exit followed by rmdir. |
| Diagnostic workers assumed factory apps were read-only or truncation retained blocks. | Test immutable /rom and editable ordinary paths independently; verify complete reclamation and the correct skip on existing diagnostic files. |
| Monitor background mutation refusal became ambiguous after guard sharing. | Preserve background-stop and invalid-journal diagnostics before shared namespace checks. |

The shared BE05 commit marker is written only after preparation of an invisible new record and unallocated data blocks. Replay publishes name byte and allocator ownership or reclaims the old chain, applies masks/bindings, and clears the marker last. See [raw layout and action table](GBUFS.md#0722-ordinary-overlay-lifecycle). Two profiles use the same kernel and archive; only the SRAM header and derived checksums differ.

## Native interface

G-Shell now exposes rm, rmdir, rename PATH NAME and restore PATH. Read-only factory descriptors cannot be written by design; use gb_raw_create or gb_raw_openwrite. A factory file rename copies its contents at the new name and hides the old name. Restoring the old name does not remove the renamed file. Directory bindings do not move payload or child records. Close descriptors and stop conflicting background/stream activity before changing namespace.

Four diagnostic leaves were moved to bank 15 to reclaim 498 resident bytes, while retaining fixed mapper thunks, vchar and the interrupt handler. Only bounded non-scheduling calls are permitted in this service. No new task slots, VRAM usage or physical memory banks; a new 11-byte fixed WRAM scratch area uses previously free space.

## Resources

| Metric | v0.7.2.1 | v0.7.2.2 |
| --- | ---: | ---: |
| Cartridge ROM | 262,144 B | 262,144 B |
| Fixed ROM free | 1,840 B | 848 B |
| Mapped resident free | 961 B | 301 B |
| Total resident free | 2,801 B | 1,149 B |
| Service bank free | 12,786 B | 12,166 B |
| Factory GBX payload bytes | 120,812 | 121,428 |
| Factory GBX count | 59 | 59 |
| ABI 4 jump slots | 94 | 99 |
| WRAM | 32 KiB | 32 KiB |
| Overlay scratch | 0 B | 11 B |
| Writable records | 112 | 112 |
| 128 KiB / 32 KiB pool blocks | 240 / 48 | 240 / 48 |
| G-Shell GBX | 3,091 B | 3,555 B |
| Recovery GBX | 1,736 B | 1,927 B |
| Editor GBX | 3,838 B | 3,838 B |
| Desk GBX | 3,987 B | 3,987 B |
| GBTop GBX | 4,016 B | 4,016 B |
| Ordinary stack budget (after guard and IRQ allowance) | 246 B | 246 B |

The resident cost is 1,652 bytes even after relocation; the remaining fixed and mapped gaps are tight. New flags/bindings consume already reserved metadata space (128+6 bytes), not user records or block capacity. Each active directory binding uses one existing record; an updated/renamed factory file uses one existing record and any required blocks. No factory payload is duplicated on ROM.

## Measurements

Identical workloads on the tagged and candidate ROMs, instruction harness and five repeated PyBoy runs (median frames); not physical wall-clock timing.

| Workload | Instructions before | After | Frames before | After |
| --- | ---: | ---: | ---: | ---: |
| G-Shell pwd | 8,679 | 8,679 | 4 | 4 |
| echo hello world | 10,800 | 10,800 | 4 | 4 |
| ls /home | 15,491 | 16,002 | 5 | 5 |
| cat sample.txt | 19,307 | 19,466 | 5 | 5 |
| sdhello | 37,766 | 38,032 | 8 | 8 |
| sdargs alpha beta | 48,164 | 48,430 | 9 | 9 |
| missing command | 18,215 | 18,465 | 5 | 5 |
| clear | 12,314 | 12,314 | 4 | 4 |
| ls /usr/bin | 120,383 | 122,160 | 18 | 18 |
| GBTop first draw | 127,937 | 128,203 | 19 | 19 |
| GBTop steady sample | 54,300 | 54,300 | 19 | 19 |
| Recovery procdemo | 96,743 | 96,792 | 14 | 14 |
| Boot to input | — | — | 84 | 85 |

Editor save 146,012 → 146,198 instructions, cancel 144,750 → 144,913, create 138,655 → 138,683, immutable /rom reject 79,976 → 80,032. All stack samples unchanged at 67 B (reject 45 B). GBTop draws retain 57 B peak, first draw copies 41 total stack bytes, steady samples 60/60/118 bytes, and procdemo 136, foreground sdhello 82. G-Shell external execution increased from 51 to 55 B sampled peak; no change to context-copy traffic or measured WRAM mapping writes.

Correctness costs are measurable. An ordinary 2,000-byte truncate plus small write costs 15,626 → 38,636 instructions but releases the old head too (1 → 0 allocated blocks); unlink costs 6,982 → 38,106 including chain validation and redo. Virtual meminfo is 24,061 → 24,270. Factory read is 10,089 → 10,199; factory unlink 9,252 instructions for the former rejection versus 12,387 for actual deletion.

| Previously unsupported operation | Instructions | Allocated data blocks |
| --- | ---: | ---: |
| Inline factory copy-up | 4,540 | 0 |
| Native G-Shell copy-up | 179,864 | 8 |
| Factory G-Shell truncate | 6,336 | 0 |
| Factory G-Shell rename | 184,329 | 8 |
| Directory rename | 3,503 | 0 |
| Restore tombstoned file | 3,237 | 0 |

Copy-up and rename consume storage only for new writable contents; truncating without copy-up is especially valuable when the data pool is full.

[Instruction results](benchmarks/maintenance-0.7.2.2-instructions.json) · [Frame results](benchmarks/maintenance-0.7.2.2-frames.json) · [Editor](benchmarks/editor-0.7.2.2.json) · [Overlay lifecycle](benchmarks/overlay-lifecycle-0.7.2.2.json) · [SDCC static stack audit](benchmarks/stack-0.7.2.2-sdcc.json).

## Durability and safety evidence

The native machine-code A8 test captured 4,141 SRAM byte-write interruptions and 71 recovery-replay interruptions, checking pre/post-commit state and ownership on every cut. Covers inline and block copy-up, multi-block G-Shell, factory-only unlink and shadow unlink, factory-file and ordinary rename, directory bindings/removal/restore, atomic truncate, full-pool refusal and truncation, immutable view and conflicting descriptor guards. These are simulated ordered byte writes, not flashcart power-cut experiments. PyBoy runs actual independently compiled native programs, including G-Shell scripting/redirects, installer and verified recovery, on both SRAM profiles.

Banked service tests inject 1,315 IRQs while executing the four new leaves; verify register/flag, stack, SRAM, WRAM and both ROM mapper registers restored on return. The fixed timer ISR remains mapper-neutral and never preempts the kernel. No asynchronous scheduling was introduced.

## Regression and qualification results

All 77 executable regression modules passed on the final ROM; the extended overlay test (including native reinstall of a tombstoned binary) and service IRQ test also passed on that same ROM. The integrated hwtest passed 11 automated and two simulated interactive checks; repeat safely skips the existing full-pool test files. Both complete SRAM pool diagnostics pass, including reclaimed allocation and cold reboot. The 12-cycle per profile qualification performed 192 rounds, 2,520 native launches and 7,104 stream-block events; all 24 returned saves passed inspection with 11 allocated blocks each. Read [regression inventory](benchmarks/regressions-0.7.2.2.json) and [qualification results](benchmarks/qualification-0.7.2.2.json).

Adversarial nested stack/yield peak is 218 B in the instruction harness and 216 B sampled by actual PyBoy, both unchanged; 11,926 bytes saved and restored in each direction in the nested stress workload. Four-byte guard, six-byte timer allowance and 246-byte ordinary budget remain. These are measured peaks, not a universal stack-bound proof.

## Reproduction

A separate scratch directory removed all 60 app/hook outputs, current ROMs, four saves, hardware kit and four build metadata files. The raw SM83 examples and hook, host C examples, SDCC programs, complete ROM and saves were independently regenerated. All 71 outputs matched byte for byte; the compiled reference checked all 99 entry addresses and 59 executable metadata records. [Reproduction hashes](benchmarks/reproducibility-0.7.2.2.json).

Standard ROM SHA-256: 787bc0fdb6e2cca310053e2f820bd580c75c33cc0dda47fd419cec701d707fbc.
32 KiB header ROM SHA-256: fbc49666199d621d9d541cb1f95d987809df100065defbea02ac8ed18baf2173.

## Remaining work

Ordinary in-place byte writes, append and whole command/script sequences are not power-loss atomic. Multiple journal protocols and historical cover pointers still exist; this is not yet the unified copy-on-write design. Same-parent rename only, restore is nonrecursive, and root, /home anchor, /rom and virtual mount roots are protected. The monitor retains narrower recovery-only operations, including its old rmdir and legacy patch commands; native monitor parity/retirement is next. No compatibility or save migration is promised. Physical flashcart verification is outstanding; no firmware was changed. Recommended next slice: reclaim resident ROM by completing native recovery parity and reducing redundant monitor code; design and fault-inject unified ordinary writes before further UI/input work.
