# 0.7.2.4 — durable ordinary block writes and cover publication

Baseline: v0.7.2.3, commit 0d91832db7b1b21d8009cb93001935fb47d642a7. This is a filesystem and kernel-service maintenance release, not a desktop feature. The canonical GBUFS tree remains fully editable, including system components; /rom remains a read-only view of the immutable factory backing. Staged native updates and deliberate factory reset remain supported. No new syscalls, ABI slots, tasks, fixed WRAM reservations or cartridge capacity reductions.

## Reproduced defects

The earlier tagged ROM was executed with SRAM-byte store tracing; each successive completed store was applied to an otherwise identical save and the actual boot replay code followed by offline structural validation was run.

| Old operation | Completed SRAM-store boundaries | Boundaries yielding invalid saves |
| --- | ---: | ---: |
| Promote a 47-byte inline file with one appended byte | 109 | 105 |
| Overwrite 40 bytes in 300-byte file | 305 | 122 |
| Append 80 bytes to a 504-byte tail | 95 | 91 |
| Replace a legacy staged cover with a 505-byte cover | 526 | 525 |
| Discard a two-block staged cover | 3 | 2 |

The old paths wrote live data/checksums in place, marked newly allocated blocks before publishing their reachability, or removed the staged pointer before reclaiming its allocation. Interrupted writes could leave a checksum mismatch, orphaned allocation, or torn link/complement. The legacy IR receiver similarly bypassed ordinary journaled data writes.

## Implementation

- **AB, bounded delta redo:** stage record ID, block ID, offset, length, resulting data checksum and at most 224 changed bytes into the existing BE05/BE06 shared journal. Commit marker AB is written last during preparation. Update only changed payload bytes and the block header, restore SRAM bank zero and clear marker last. On recovery, verify journal checksum and bounds, reachability and ownership of the allocated block, continuation shape and result checksum computed from the raw unaffected payload plus redo bytes. An interrupted header is not treated as authoritative during replay. No new block is needed for overwrite, even with a full pool.
- **AC, allocation/link redo:** scan free blocks without setting allocation bits. Prepare the complete first payload, header and empty link in the selected free block. Set AC and publish the allocation plus the record head (promotion) or old full tail's link/complement (append). Both old and new link byte values are accepted during idempotent replay; malformed values and invalid ownership/size/checksum fail closed. A complete promotion and the remaining raw-request bytes fit one block. Do not publish a zero-length tail first. On ENOSPC, preserve old bytes and return only the committed prefix.
- **AD/AE, staged cover/discard:** prepare an independently copied cover in monotonically increasing unallocated blocks. AD uses the A9 history body, validates the prepared chain before marking allocations, publishes the staged pointer and frees the superseded unreferenced chain. AE removes a stage using the same pointer/reclaim mechanism. Neither action changes the active visibility mask or closes active cover descriptors. A9 activation/history semantics are unchanged. Legacy explicit reset can retry a cover-only fault but must never discard an ordinary-file marker.
- **IR receive:** after a valid CRC, check capacity before creating an empty record; use AA/AC to publish its payload. No leaked allocation; a cut between record creation and marker can leave an empty file, not a complete atomic receive.
- **Kernel space:** remove the unused eager allocator/free-block entry points, share the non-mutating scan and fixed block-link initialization with replacement, and relocate bounded AB staging/reapplication/checksum and cover validation to service bank 15. ROM-1 cover fingerprint lookup, scheduler, IRQ, mapper restoration and critical AC publishing remain resident. The banked leaves use only reviewed fixed SRAM/block helpers, no yielding, callbacks, nested service entries or WRAM remapping.

The selected solution uses redo for existing blocks and copy-before-publish for allocation. A whole-block COW design would require a spare block to overwrite at full capacity or reserve permanent scratch storage. The bounded delta fits the existing metadata journal without that capacity loss. The limit is deliberate: a 255-byte raw write can require two commits, and a cross-block call may require more. Interruption can expose a committed prefix. Use bounded replacement or staged publication for whole-file replacement; do not treat a whole pipeline, multi-call creation, or truncate-plus-write as single atomic operation.

## Measured resources

| Resource | 0.7.2.3 | 0.7.2.4 |
| --- | ---: | ---: |
| Cartridge ROM | 262,144 B | 262,144 B |
| Fixed resident free | 1,009 B | 322 B |
| Mapped resident free | 316 B | 318 B |
| Total resident free | 1,325 B | 640 B |
| Service bank 15 free | 12,083 B | 11,712 B |
| Factory archive payload | 122,544 B | 122,544 B |
| Archive padding | 88,236 B | 88,236 B |
| Factory GBX count | 59 | 59 (all byte-identical) |
| Recovery GBX | 3,043 B | 3,043 B |
| G-Shell GBX | 3,555 B | 3,555 B |
| GBTop GBX | 4,016 B | 4,016 B |
| Desk GBX | 3,987 B | 3,987 B |
| Editor GBX | 3,838 B | 3,838 B |
| WRAM | 32,768 B | 32,768 B |
| Added fixed WRAM | — | 0 B |
| Max group workspace | 16 KiB | 16 KiB |
| Syscall slots | 99 | 99 |
| Physical data blocks (128 KiB SRAM) | 240 | 240 |
| Physical data blocks (32 KiB SRAM) | 48 | 48 |
| Max block-pool payload at 128 KiB | 120,960 B | 120,960 B |
| Writable records | 112 | 112 |
| Largest ordinary file | 65,520 B | 65,520 B |

Durability costs 685 net resident bytes and 371 service-bank bytes without increasing ROM size or reducing storage. Four additional banked entries bring the private service count to 17. GBUFS remains v10 and GBX remains ABI 4, but live redo interpretation has changed. Use matching alpha ROM, binaries and new development saves; no backwards-compatibility or cross-build migration promise until 1.0.

## Measurements

Instruction counts execute compiled SM83 instructions in the test harness. SRAM-store counts include marker, journal, metadata and payload stores; they are not flashcart wear ratings. Real CGB frame spans are inclusive PyBoy measurements, with three independent runs for each storage-shell workload and five for standard shell workloads. The legacy cover fixture uses unchanged /lib/abi rather than version-dependent /boot/version, so both releases have the same original fingerprint.

### Raw writes and legacy covers

| Workload | Before instructions | After instructions | Before SRAM stores | After SRAM stores |
| --- | ---: | ---: | ---: | ---: |
| inline append | 2,009 | 2,012 | 101 | 101 |
| promotion | 2,573 | 1,802 | 109 | 63 |
| new 255-byte file | 5,630 | 5,565 | 269 | 270 |
| single byte overwrite | 15,643 | 12,223 | 509 | 16 |
| 224-byte overwrite | 16,758 | 16,460 | 509 | 462 |
| 255-byte overwrite | 16,915 | 21,362 | 509 | 538 |
| in-block extension | 8,229 | 6,657 | 265 | 36 |
| new tail | 13,458 | 13,374 | 270 | 271 |
| cross-block extension | 20,907 | 17,582 | 765 | 299 |
| cross-block overwrite | 26,471 | 27,280 | 820 | 552 |
| replace stage | 32,603 | 46,160 | 620 | 634 |
| discard stage | 10,074 | 10,404 | 3 | 17 |
| stage again | 32,513 | 46,054 | 619 | 633 |
| activate | 26,846 | 26,888 | 15 | 15 |
| open and read cover | 28,586 | 28,617 | 0 | 0 |

### Real native shell workloads

| Workload | Before instructions | After instructions | Before frames | After frames | Before/after SRAM stores |
| --- | ---: | ---: | ---: | ---: | ---: |
| `echo x >>promote` | 107,644 | 106,638 | 16 | 16 | 163 / 79 |
| `echo abcdef >>tail` | 182,950 | 169,409 | 24 | 22 | 2,061 / 113 |
| `echo more >>full` | 121,643 | 121,893 | 18 | 18 | 50 / 81 |
| `cat src >dest` | 258,030 | 249,316 | 32 | 31 | 2,567 / 1,306 |

### General maintenance workloads

| Workload | Before instructions | After instructions | Before frames | After frames |
| --- | ---: | ---: | ---: | ---: |
| G-Shell pwd | 8,679 | 8,679 | 4 | 4 |
| G-Shell echo hello world | 10,800 | 10,800 | 4 | 4 |
| G-Shell ls /home | 16,002 | 16,002 | 5 | 5 |
| G-Shell cat sample.txt | 19,466 | 19,466 | 5 | 5 |
| G-Shell sdhello | 38,032 | 38,032 | 8 | 8 |
| G-Shell sdargs alpha beta | 48,430 | 48,430 | 9 | 9 |
| G-Shell missing | 18,465 | 18,465 | 5 | 5 |
| G-Shell clear | 12,314 | 12,314 | 4 | 4 |
| G-Shell ls /usr/bin | 122,160 | 122,160 | 18 | 18 |
| Recovery IPC | 96,792 | 96,792 | 14 | 14 |
| GBTop first draw | 128,203 | 128,203 | 19 | 19 |
| GBTop steady | 54,300 | 54,300 | 19 | 19 |
| Editor save | 146,198 | 146,198 | — | — |
| Editor cancel | 144,913 | 144,913 | — | — |
| Editor create | 138,683 | 138,683 | — | — |
| Editor reject | 80,032 | 80,032 | — | — |

Promotion is 30.0% faster by instruction count; one-byte updates in a 504-byte block use 21.9% fewer instructions and 96.9% fewer SRAM stores. 255-byte overwrites cost 26.3% more instructions and 29 more SRAM stores because they split into two redo units. Replacing a staged 600-byte cover adds 41.6% instruction cost because replay validates the entire prepared cover and commits allocation/retirement. These are deliberate, measured tradeoffs, not theoretical speedups. Ordinary shell/monitor workloads are unchanged outside storage; cold boot remains 85 frames. The 600-byte native redirected copy is 32 → 31 frames, and appending seven bytes across a full-block boundary is 24 → 22 frames. Context snapshot traffic is unchanged: procdemo 136 bytes, G-Shell sdhello 82, GBTop first draw 41, steady sample 60, later sample 118, each tested redirect 172 bytes. The background process dispatches 7 times per 180 idle frames and 8 during a draft in both builds.

Full data: [block/cover benchmark](benchmarks/blockredo-0.7.2.4.json), [maintenance instructions](benchmarks/maintenance-0.7.2.4.json), [frames](benchmarks/maintenance-frames-0.7.2.4.json), [editor](benchmarks/editor-0.7.2.4.json).

## Stack, mapper and interrupt safety

The shared stack remains 256 bytes with four-byte guard and six-byte timer allowance, leaving 246 ordinary bytes. The adversarial nested sleep/yield test remains 218 bytes in the instruction harness and 216 sampled bytes in PyBoy; 11,926 context bytes saved and 11,926 restored. Direct raw write peaks remain at most 12 bytes (promotion 8 → 10), measured native redirected commands at 72 bytes, and the checked native recovery workload remains 51 harness/53 PyBoy with 18,964 IRQ checks and no stack fault. The SDCC explicit local-frame audit is byte-identical to 0.7.2.3.

Forced IRQ injection verifies registers, flags, SP and all three mapper selections after each instruction in the new service paths, including fixed SRAM leaf instructions reached with ROM bank 15 active: 7,299 IRQs during AB and 11,888 during prepared-cover validation. The three-repeat real PyBoy shell benchmark observes 16 actual timer IRQs while the delta service is active, with no stack fault. The timer vector stays fixed and never changes mapper state or dispatches another task. See [SDCC audit](benchmarks/stack-audit-0.7.2.4.json) and [recovery stack](benchmarks/recovery-stack-0.7.2.4.json).

## Fault-injection results

| New test family | Write-cut snapshots | Repeat replay-cut snapshots | Complete instruction-harness boots |
| --- | ---: | ---: | ---: |
| AB/AC ordinary writes | 2,370 | 680 | 15 |
| AD/AE cover stage/discard | 557 | 18 | 2 |
| AA/AC digital IR receive | 311 | 11 | — |
| Total | 3,238 | 709 | 17 |

These checks include binary data, first promotion, overwrite and length extension in an existing block, cross-block/bank writes, a 255-byte request split across redo units, exhausted allocation, invalid checksummed IDs/ranges and corrupted unaffected data, malformed/staged cover failures, and independent unrelated files. They require valid old data or the committed prefix with no unallocated live data, orphaned blocks, bad checksum or torn link. The actual PyBoy CGB boot tests add 32 cold boots from interrupted ordinary-write and cover-stage images across both ROM profiles. Cover stage/discard preserves active descriptors and the effective force-original flag. The legacy digital IR loopback test checks the full frame and both CRC/refusal paths; analogue IR is not certified.

Real 11 automatic plus two simulated interactive HWTest diagnostics passed. The actual PyBoy qualification kit ran 12 cycles per 32/128 KiB profile with eight rounds each, resuming saved results after cold reload. Geometry tests cover 8, 32, 64 and 128 KiB and the full 240-block chain regression allocates 120,960 bytes. All 99 compiled jump-table entries and 59 independently compiled application headers/catalog entries match.

## Limits and next slice

Ordered, completed SRAM byte writes are the fault model. Arbitrary bit corruption, battery loss, power cuts during flashcart buffering and physical persistence are not certified. Byte checksums are not cryptographic. Whole-command/multi-call atomicity remains open, including a separate create or truncate before data writes. The legacy cover-reset transaction remains explicitly retryable rather than automatic; the resident emergency monitor remains for advanced repair. The cooperative scheduler and native trust model are unchanged. No firmware changes or old-save migration are required.

Next: v0.7.2.5, reclaim resident ROM first, then define a common logical input event contract for D-pad/pointer, built-in joypad keyboard and later Dock keyboard/mouse producers. Keep deliberate System → Exit to shell and one shared foreground canvas. Follow with reusable controls, a file picker, and physical graphics validation. Retain whole-file/compound transaction evaluation in the roadmap, and ensure ordinary canonical paths remain editable.

## Release acceptance

All 85 regression modules passed against the final ROM, including both SRAM profiles, actual native execution, all prior filesystem/editor/graphics/IPC/overlay/loader/scheduler tests, and the new byte-cut tests. An independently compiled source-only copy reproduced 71 files (59 GBX, one hook, seven release ROM/save/kit assets and four generated metadata files) byte for byte. Standard ROM SHA-256: fffa2798e0c2b492273ae7826a74efa1892f1e251a737a8c475b619f2e354756. 32 KiB-header ROM SHA-256: 9b63dae6ae425fccbbd5eda7d180fba677d397c242784897323fea9550ac4a9d.

See [regression results](benchmarks/regressions-0.7.2.4.json), [qualification cycles](benchmarks/qualification-0.7.2.4.json), and [independently reproduced hashes](benchmarks/reproducibility-0.7.2.4.json). Physical GBC acceptance remains pending.
