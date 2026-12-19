# 0.7.2.1 — GBUFS overlay foundation

This release implements the first part of consolidation phase 2. GBUFS remains the editable filesystem; /rom is the read-only view of original factory data, not a separate installation filesystem. Factory programs can be updated from the native shell without reflashing. Automatic copy-up, tombstones and arbitrary factory-directory rename are not complete.

## Defects and corrections

- **Default boot:** init previously bypassed writable G-Shell updates. Default boot now resolves /usr/bin/gsh; an unchanged factory entry receives the factory extent check. Explicit shell=factory and trusted recovery still bypass writable shadows. Invalid images return to the monitor.
- **Factory view:** nine synthesized directory IDs retain their own parent relationships and CWD without copying file data. Lookup bypasses SRAM and omits live virtual resources. Legacy descriptors pin original bytes; archive reads use the existing mapper trampoline. Normal listings suppress writable shadows at all ordinary mounts, not in /rom. Creation, descriptor writes and patch targets through /rom are refused.
- **Publication:** A5 could only replace an existing writable file. A7 publishes a first shadow by renaming/reparenting a completed source record. The journal records name, parent, ID and checksum before its single-byte marker. Replay is idempotent and clears the marker last. No new block, record or payload copy is required. The installer validates GBX structure; explicit -r publishes raw data. Group callers must own the foreground terminal; routes, background attachment and open current or saved peer descriptors are excluded. Running code is not overwritten.
- **Writable mounts:** /bin, /boot and /lib previously refused creation. They now allow new ordinary entries and staged shadows. The bounded A6 service replay allowlist also needed expansion.
- **Reset:** the old patch reset removed only patch history. Verified native recovery now offers reset erase. Metadata signature is invalidated before reboot and committed last during initialization. Interruption after invalidation completes reset on the next boot. User data, installed overlays, config and journals are logically cleared; this is not secure erasure. Ordinary callers and wrong confirmation words are refused. No automatic erasure on faults.

- **Lost LCD tile:** the storage diagnostic observed a missing character with correct SRAM restoration. The timer could interrupt between the PPU access check and VRAM write. Text and color renderers now mask interrupt sources for a bounded 20-cell row, restore the original IE between rows, leave IME and pending IF unchanged, and still check PPU mode for each write. The prior diagnostic assertions now pass. Added a direct IE/IF and mapper preservation regression.

## Workflow

    ls /rom
    cat /rom/boot/version
    sdcp /rom/usr/bin/gsh stage
    install stage /usr/bin/gsh

Successful install consumes the stage and publishes the compatible executable. Restart or reboot to activate it. The explicit install -r stage /boot/version can publish ordinary data. Close descriptors and stop background jobs; do not pipe or redirect installation. Hold B at boot for the ROM monitor; run recovery, then restore yes to select shell=factory or reset erase to deliberately clear the volume. Type reset without erase for the warning.

## Resource usage

| Metric | 0.7.2 | 0.7.2.1 |
|---|---:|---:|
| Cartridge ROM | 262,144 B | 262,144 B |
| Fixed ROM free | 1,739 B | 1,840 B |
| Mapped resident free | 1,913 B | 961 B |
| Total resident free | 3,652 B | 2,801 B |
| Service bank 15 free | 12,862 B | 12,786 B |
| Archive payload | 119,538 B | 120,812 B |
| Archive index | 1,168 B | 1,188 B |
| Archive padding | 91,262 B | 89,968 B |
| Recovery GBX | 1,640 B | 1,736 B |
| Installer GBX | — | 1,178 B |
| G-Shell GBX | 3,091 B | 3,091 B |
| Desk GBX | 3,987 B | 3,987 B |
| WRAM / stack reservation | 32 KiB / 256 B | 32 KiB / 256 B |
| Factory GBX / ABI slots | 58 / 93 | 59 / 94 |
| GBUFS / GBX version | 10 / 4 | 10 / 4 |

The 851-byte total resident cost includes directory aliases, traversal, journal, group guard and reset. Publication moves to always-mapped bank 1, not a nested banked service; fixed-bank headroom improves but total resident headroom falls. Three init diagnostics move to existing bank-15 message services. The cart image remains at the minimum power-of-two mapper size for the current uncompressed archive and service bank. No new fixed WRAM, task slots or mapper banks. A view alias consumes zero SRAM records; first shadow consumes only the staged record and payload. The byte-sized VFS ID space now leaves 11 non-root IDs available, so larger directory/catalog changes should reconsider that allocation in a later format revision.

## Before/after measured performance

SM83 harness counts instructions; PyBoy CGB frame spans are inclusive medians of five identical command trials, not physical hardware timings.

| Workload | Instructions before | After | Frames before → after |
|---|---:|---:|---|
| ROM sdhello | 26,985 | 27,131 | — |
| ROM procdemo | 96,607 | 96,743 | 14 → 14 |
| G-Shell pwd | 8,571 | 8,679 | 4 → 4 |
| echo hello world | 10,692 | 10,800 | 4 → 4 |
| ls /home | 14,639 | 15,491 | 5 → 5 |
| cat sample.txt | 19,193 | 19,307 | 5 → 5 |
| sdhello | 37,490 | 37,766 | 8 → 8 |
| sdargs alpha beta | 47,898 | 48,164 | 9 → 9 |
| missing | 18,053 | 18,215 | 5 → 5 |
| clear | 12,206 | 12,314 | 4 → 4 |
| ls /usr/bin | 116,159 | 120,383 | 18 → 18 |
| GBTop first draw | 127,671 | 127,937 | 19 → 19 |
| GBTop steady sample 1 | 54,084 | 54,300 | — |
| Editor save | 145,382 | 146,012 | — |
| Editor cancel | 144,126 | 144,750 | — |
| Editor create | 138,075 | 138,655 | — |
| Editor reject | 82,798 | 82,972 | — |

Boot to input 83 → 84 frames. Context transfer volume is unchanged: procdemo 68 B each direction, external sdhello and sdargs 41 B each direction, GBTop steady samples 30/30, 30/30 and 59/59. Native SDCC command peak is still 51 bytes and editor peak 67 bytes.

New operations measured with a blank volume: original-factory listing 69,230 instructions vs effective listing 120,465; copying 3,091-byte factory G-Shell to a stage takes 242,428 instructions, 69-byte stack peak, one record and seven blocks. Validating and publishing takes 626,711 instructions, 53-byte stack peak, 41 bytes of context transfer each direction, seven blocks before and after, same record consumption. Explicit reset into manual monitor takes 126,740 instructions and leaves one directory record and zero allocated blocks; harness peak 32 bytes. The 256-byte shared stack, four-byte guard and six-byte timer allowance remain unchanged. IRQs are masked during the peer-FD scan, then the caller mapping is restored; publication does not yield or invoke callbacks. Text/palette rendering masks IE for one bounded row and restores it immediately after each row without changing IME or clearing IF. No interrupt preemption or firmware modification.

Raw data: [instructions](benchmarks/maintenance-0.7.2.1-instructions.json), [frames](benchmarks/maintenance-0.7.2.1-frames.json), [editor](benchmarks/editor-0.7.2.1.json), [overlay](benchmarks/overlay-0.7.2.1.json), [SDCC audit](benchmarks/stack-0.7.2.1-sdcc.json).

## Test and release gates

All 75 regression modules passed on the final ROM. The initial bounded parallel run completed 69; six failed to create host processes or OpenBLAS threads. Serial retries with one BLAS thread passed those six. Added direct LCD row IE/IF and mapping assertions also passed. The earlier storage diagnostic's visibly lost tile was reproduced, fixed in the kernel and revalidated against the original assertions.

- 76 independent publication write-cut snapshots and 11 factory-reset boundaries passed.
- Native installer/overlay/recovery/reset CGB integration passed for both 32 KiB and 128 KiB saves.
- Integrated hwtest passed 11 automatic and two simulated interactive diagnostics; full-pool trace and mirrored-mapper fault tests passed.
- Stack adversarial peak: 218 B instruction harness, 216 B in real PyBoy sampling, unchanged from v0.7.2. Nested sleep/yield copies 11,926 B per direction.
- Extended qualification: 12 cycles on each geometry, 192 rounds, 2,520 launches, 7,104 stream-block events; all 24 saved-volume checks passed with stable 11 allocated blocks.

[Regression inventory](benchmarks/regressions-0.7.2.1.json) · [qualification results](benchmarks/qualification-0.7.2.1.json).

## Reproduction and remaining work

An independent scratch build regenerated the raw SM83 examples and hook, host-C and SDCC programs, both ROMs, four saves, hardware kit and metadata. All 71 generated files matched byte for byte. Compiled reference verification passed all 94 syscall jump entries and 59 native catalog entries. Fresh saves and matching binaries remain the intended alpha upgrade path.

Full factory-path tombstones, transparent copy-up on write/truncate, factory-directory overlays/rename, per-path restore in G-Shell and retirement of redundant ROM commands remain pending. Legacy cover history and A5/A6/A7 remain separate; ordinary multi-call write/rename/unlink is not crash-safe yet. Native code is trusted; validation is structural rather than a signature or sandbox. Physical GBC verification remains open. Finish these semantics before expanding graphics or the Dock.
