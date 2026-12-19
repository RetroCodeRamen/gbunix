# Kernel consolidation, phase 1 — v0.7.2

The agreed design direction calls for less kernel policy, explicit installation paths and a measured simpler ABI. This release establishes replacement and migration entry points without removing the proven repair path or changing the save format.

## Changes and failure modes

- A writable /usr/bin/gsh could replace init's default merely by sharing its name. Missing configuration and shell=factory now select the compiled G-Shell factory ID and verify the exact 20-byte archive entry before the ordinary GBX loader runs. An explicit absolute path remains an opt-in to VFS shadowing. GBX validation is not cryptographic authentication.
- The 1,640-byte compact recovery GBX is independently compiled from c_sdk/sdcc/recovery.c. Its reserved bare command at the ROM monitor and shell=recovery configuration bypass writable lookup. It checks the factory entry and a two-byte running checksum of the loaded image. It runs in SAFE, disables covered hooks, excludes background attachments, does not alter the pending marker and clears its private CB6E byte on return/stack abort. It is not a general native SAFE bypass.
- Recovery supplies ls, cd, pwd, bounded cat (560 bytes even on infinite devices), status, help and restore yes. The last atomically changes /etc/init.conf to shell=factory with the existing replacement API. A faulted journal still blocks writes. Exit returns to the legacy monitor. Failed recovery loads preserve that fallback.
- G-Shell and sh share a bounded path builder. External names go to /usr/local/bin first, then /usr/bin. Explicit paths and built-ins are unchanged; implicit pipeline syntax still launches /usr/bin/sh. Host import --local-bin creates missing local/bin directories on a copy only, validates geometry and names, rejects collisions and never overwrites the source. Legacy --bin remains supported.
- Lookup avoids the 64-record ROM scan when the parent is an ordinary writable directory or /usr/bin, and walks the dense 16-byte legacy index directly elsewhere. This reduces the cost of the added PATH probe and retains VFS IDs and parent/name checks.

## Why phase 2 was separate in v0.7.2

All 64 legacy record IDs are occupied. Existing v10 saves use these IDs in parent references and legacy overlay/rollback metadata. Moving /sbin or renumbering/removing ROM entries without migration could make user files unreachable. The legacy monitor still handles advanced repair and existing ROM command records. No automatic conversion or deletion occurs. At the time of this release, the proposed next slice was a readonly /usr/bin, /sbin/recovery and removal of redundant monitor commands, gated by non-destructive migration and recovery parity. This phase established a foundation rather than reclaiming net resident ROM. The owner subsequently removed the alpha save-preservation constraint on 2026-12-19: phase 2 may change filesystem format and IDs, remove legacy overlay mechanisms, and require a fresh save without migration. The owner then clarified that ordinary system paths must stay editable through overlays, with factory reset and on-device component upgrades. Overlay functionality must be retained; simplify its implementation rather than removing it or making /usr/bin read-only. See the current [roadmap](ROADMAP.md).

## Measured resources

| Metric | 0.7.1 | 0.7.2 |
|---|---:|---:|
| Cartridge ROM | 262,144 B | 262,144 B |
| WRAM | 32 KiB | 32 KiB |
| Free fixed resident ROM | 1,796 B | 1,739 B |
| Free mapped resident ROM | 2,137 B | 1,913 B |
| Total resident free | 3,933 B | 3,652 B |
| Free service bank 15 | 12,862 B | 12,862 B |
| Archive payload | 117,546 B | 119,538 B |
| G-Shell GBX | 2,931 B | 3,091 B |
| sh GBX | 2,535 B | 2,727 B |
| Recovery GBX | — | 1,640 B |
| Factory programs | 57 | 58 |
| ABI slots / GBX / GBUFS | 93 / 4 / 10 | 93 / 4 / 10 |

Recovery adds one fixed WRAM byte at CB6E; no extra bank, task slot or stack reservation. The 256-byte stack keeps its four-byte guard, six-byte IRQ allowance and 246-byte ordinary budget. Nested yield/sleep tests observe 218 bytes with 11,926 bytes each direction of context copies; the real PyBoy adversarial test samples 216 bytes. The timer vector, scheduler and mapper-restoration contract remain unchanged; no interrupt preemption.

## Dispatch evaluation

An isolated prototype executes 2,048 actual SDCC stack-ABI calls on the instruction harness and PyBoy. Numbered RST needs LD A,number plus RST, so its callsite is three bytes, like CALL nn. Passing a number in A conflicts with the existing raw register ABI.

| Dispatch fixture | CALL/JP | Numbered RST |
|---|---:|---:|
| Instructions | 59,418 | 83,994 |
| Emulator frames (3 identical trials) | 10 | 12 |
| Peak stack | 10 B | 10 B |
| Callsite | 3 B | 3 B |
| Table + prototype dispatcher/vector | 279 B | 209 B |

Projected saving: 70 bytes if all old entries retire. 41.36% more instructions, 20% more frames. Prototype not installed; all 93 slots remain. [Raw results](benchmarks/syscall-dispatch-0.7.2.json).

## Performance

Against tracked v0.7.1 ROMs. Frames are medians of five PyBoy runs, not wall time. Instructions measured under the SM83 harness.

| Workload | Instructions before | After | Frames before → after |
|---|---:|---:|---|
| ROM sdhello | 29,545 | 26,985 | — |
| ROM procdemo | 99,163 | 96,607 | — |
| G-Shell pwd | 8,588 | 8,571 | 4 → 4 |
| echo hello world | 10,693 | 10,692 | 4 → 4 |
| ls /home | 14,649 | 14,639 | 5 → 5 |
| cat sample.txt | 18,249 | 19,193 | 5 → 5 |
| sdhello | 36,290 | 37,490 | 8 → 8 |
| sdargs alpha beta | 46,704 | 47,898 | 9 → 9 |
| missing command | 16,897 | 18,053 | 5 → 5 |
| clear | 12,211 | 12,206 | 4 → 4 |
| ls /usr/bin | 114,437 | 116,159 | 17 → 18 |
| GBTop first draw | 126,482 | 127,671 | 19 → 19 |
| GBTop steady sample 1 | 54,084 | 54,084 | — |
| Editor save | 149,726 | 145,382 | — |
| Editor cancel | 148,470 | 144,126 | — |
| Editor create | 143,705 | 138,075 | — |
| Editor reject | 86,344 | 82,798 | — |

Boot to input 84 → 83 frames; recovery IPC 15 → 14. External sdhello/sdargs transfer 74 → 82 stack bytes total; procdemo still transfers 136. GBTop initial copy 37 → 41; steady totals 60, 60 and 118 unchanged. G-Shell sdhello peak 45 → 51 B; editor save/cancel/create stay at 67 B. Added PATH work and archive entry explain increased lookup/listing cost; normal interactive frame counts otherwise stable.

Raw data: [instructions](benchmarks/maintenance-0.7.2-instructions.json), [frames](benchmarks/maintenance-0.7.2-frames.json), [editor](benchmarks/editor-0.7.2.json), [SDCC stack audit](benchmarks/stack-0.7.2-sdcc.json).

## Validation and reproduction

All 73 executable regression modules pass on Kitsune. Two initial runs failed due to host process exhaustion and an absent copied QA fixture, respectively; each passed a serial retry on the same candidate. Native recovery tests exercise conflicting shadows, malformed archive header/record/payload, faulted journal, cat on an unlimited device, restore/exit, PATH and non-destructive installation. PyBoy exercises persistent config, native recovery and handoff on both profiles. Integrated hwtest passes 11 automated and two simulated interactive checks; graphics and scheduler regressions pass. The extended qualification test also passed 12 cycles per profile: 192 rounds, 2,520 launches, 7,104 stream-block events, stable 11 allocated blocks and successful save reopen checks. [Raw qualification results](benchmarks/qualification-0.7.2.json). Physical GBC acceptance remains outstanding.

An independent scratch build deleted generated programs and candidate assets, regenerated all six raw SM83 examples and the GBH hook, host-C and SDCC apps, both ROMs, four saves, hardware kit and metadata. All 70 generated files compared byte-for-byte. Compiled reference verification confirms 93 jump targets and 58 archive executables.

Reproduce using Python with PyBoy and the matching GBDK SDCC:
```sh
python -m c_sdk.app_sdk examples apps
python c_sdk/build_apps.py
python c_sdk/build_sdcc_apps.py --sdcc /path/to/sdcc
python build.py
python -m tools.make_demo_save
python -m tools.make_demo_save --full
python -m tools.qualify --build
python -m tools.package_qualification
python -m tools.verify_reference
```

Next (updated policy): editable merged namespace, simplified overlays, full factory reset and native component-update foundation; reduce redundant monitor code using a fresh-save format if needed, retaining a tiny failure monitor after native repair parity. Measure total cart and resident kernel usage. Then unified input events, transactional storage and reusable controls. No changes to Desk controls, flashcart firmware or historical releases.
