# 0.7.2.3 — native recovery, consolidated redo and resident savings

Baseline v0.7.2.2, commit 19baafaf9aa4fa864a1d432eac3e3d853ffdee9c. A consolidation release, not a new desktop feature. All ordinary GBUFS system paths remain editable and replaceable; /rom exposes read-only original factory files. The verified factory recovery entry intentionally bypasses SRAM replacements so a broken system update can be repaired. No firmware change, new syscall, task slot, bank reservation or format-version bump.

## Defects and design decisions

- Invalid init configuration, missing/invalid executable, interrupted startup, requested recovery and unattended restart exhaustion previously stopped at the resident monitor, requiring another command to start native recovery. Init now attempts the verified recovery GBX once. Hold B to bypass it, including in SAFE; a normal G-Shell exit still intentionally returns to the monitor. Recovery failure or exit falls back to the ROM monitor with ordinary native execution blocked until explicitly re-enabled when safe.
- Recovery lacked practical directory/file repair and could not reboot directly. The standalone compact GBX now offers df, mkdir, rmdir, rename, touch, write, append and reboot yes in addition to prior read/restore/reset commands. Write uses journaled compare-and-replace; append reads at most 225 bytes, rejects results beyond 224, and compares complete old contents before replacement. An absent path is created only through the absence guard. Explicit reboot is authorized only during verified recovery and does not invalidate GBUFS; reset erase remains destructive.
- Cover history used a second commit marker (BD08). A9 now uses BE05 and body BE06..BE0D. Old pending markers fail closed rather than being migrated. Legacy cover-reset recovery cannot discard ordinary-file transactions. An interrupted cover reset leaves marker 5A and must be deliberately retried. The malformed-history-pointer case could report "Patch active." after replay set the fault flag; the command now reports the fault.
- Ordinary inline overwrite/append wrote payload, length and checksum in place; a power cut could leave a mixed record. AA stages complete resulting data (1–47 bytes), target ID, length and additive checksum before committing. Replay validates the live ordinary inline record and checksum, writes new data and metadata, clears BE05 last. No new allocation, fixed WRAM or scheduling point. Per-write redo, not whole-command or arbitrary-file COW.
- The monitor's rmdir directly removed ordinary records. It now uses the same A8 empty-directory transaction and ownership checks as the native ABI, including the effective namespace. /rom and protected roots remain immutable; errors remain differentiated.
- Consolidated duplicate keyboard edit primitives, record/pool counts and table-driven patch dispatch. Moved bounded three-digit monitor output to a thirteenth bank-15 service. The fixed thunk restores ROM mapping; putc is already reachable through puts. Scheduler, IRQ, stack checks, mapper restore and commit-marker writes remain resident.

## Measured resources

| Resource | 0.7.2.2 | 0.7.2.3 |
| --- | ---: | ---: |
| Cartridge ROM | 262,144 B | 262,144 B |
| WRAM | 32,768 B | 32,768 B |
| Free fixed kernel ROM | 848 | 1,009 |
| Free mapped resident ROM | 301 | 316 |
| Total free resident ROM | 1,149 | 1,325 (+176) |
| Free service bank 15 | 12,166 | 12,083 |
| Archive payload | 121,428 | 122,544 |
| Archive padding | 89,352 | 88,236 |
| Native recovery GBX | 1,927 | 3,043 |
| G-Shell GBX | 3,555 | 3,555 |
| GBTop GBX | 4,016 | 4,016 |
| Desk GBX | 3,987 | 3,987 |
| Editor GBX | 3,838 | 3,838 |
| Syscall jump slots | 99 | 99 |
| Factory executables | 59 | 59 |
| Max group workspace | 16 KiB | 16 KiB |
| New fixed WRAM | — | 0 B |

Resident savings are net of added code. Recovery expands by 1,116 bytes in the immutable archive, not resident ROM, and fits the compact single-bank ABI. Cart capacity and SRAM profile geometry are unchanged. See [compiled inventory](RESOURCE-REPORT.json).

## Benchmarks

Actual instructions in the SM83 harness, inclusive frames in PyBoy on identical baseline/candidate workloads. Frame quantization does not prove equal physical latency.

| Workload | Before instructions | After instructions | Before frames | After frames |
| --- | ---: | ---: | ---: | ---: |
| G-Shell pwd | 8,679 | 8,679 | 4 | 4 |
| G-Shell echo hello world | 10,800 | 10,800 | 4 | 4 |
| G-Shell ls /home | 16,002 | 16,002 | 5 | 5 |
| G-Shell cat sample.txt | 19,466 | 19,466 | 5 | 5 |
| G-Shell sdhello | 38,032 | 38,032 | 8 | 8 |
| G-Shell ls /usr/bin | 122,160 | 122,160 | 18 | 18 |
| Recovery procdemo | 96,792 | 96,792 | 14 | 14 |
| GBTop first draw | 128,203 | 128,203 | 19 | 19 |
| GBTop steady sample | 54,300 | 54,300 | 19 median | 19 median |
| Editor save | 146,198 | 146,198 | — | — |
| Inline one-byte overwrite | 609 | 725 | — | — |
| Inline 47-byte overwrite | 1,801 | 2,250 | — | — |
| Inline short append | 478 | 558 | — | — |
| Echo x > note | — | — | 16 | 16 |
| Echo y >> note | — | — | 16 | 16 |
| Monitor stat | 11,449 | 9,450 | — | — |
| Monitor df | 9,955 | 9,990 | — | — |
| Patch status /boot/version | 10,283 | 10,351 | — | — |
| Manual native recovery entry | 73,415 | 99,103 | — | — |
| Failed boot to native recovery | 150,487 (manual continuation) | 166,800 (automatic) | — | — |

Boot-to-G-Shell prompt remains 85 frames. Baseline failed boot's first prompt was the ROM monitor (77,072 instructions); the new first prompt is the more capable recovery GBX (166,800). Comparable baseline includes manually invoked native recovery entry, excluding user typing time. Recovery's larger loader cost is accepted for actual capabilities. AA raises raw write cost by 16.7–24.9% in measured workloads but redirection frame medians are unchanged; stat improves 17.5%. Patch table saves code at a small lookup cost. Context snapshot traffic remains 136 bytes for procdemo, 82 for G-Shell sdhello, 41 for GBTop initial draw, 60 for steady sample and 118 for later sample. No scheduling changes. Full data: [instructions](benchmarks/maintenance-0.7.2.3-instructions.json), [frames](benchmarks/maintenance-0.7.2.3-frames.json), [editor](benchmarks/editor-0.7.2.3.json), [recovery](benchmarks/recovery-consolidation-0.7.2.3.json), [monitor](benchmarks/recovery-monitor-0.7.2.3.json), [handoff](benchmarks/maintenance-0.7.2.3-handoff.json).

## Stack and hardware contract

The 256-byte reservation, four-byte guard, six-byte interrupt allowance and 246-byte ordinary stack budget are unchanged. Actual recovery with a 200 to 224 byte checked append, refused over-limit append, directory repair, rename and restore reaches 51 bytes in the harness and 53 sampled bytes in PyBoy; 18,964 IRQ checks, no stack fault. The new service is a bounded non-yielding leaf under the existing fixed return thunk. No unsafe preemption or mapper changes from applications. See [recovery stack](benchmarks/recovery-stack-0.7.2.3.json) and [SDCC local frame audit](benchmarks/stack-0.7.2.3-sdcc.json).

## Remaining limitations and next slice

AA protects each write which stays inline only. A write that promotes to a block, extends/overwrites a chain or spans multiple calls is not crash-atomic; directory creation, legacy stage/discard/GC, and reset still have their own preparation/recovery semantics. The checksum is not cryptographic. The legacy monitor remains for advanced patch history, diagnostic and emergency repair. Root and /home remain protected. Native applications are trusted; the SM83 has no MMU. A non-yielding app can require manual break/reset. Use fresh matching alpha saves and binaries; incompatible saves need not be migrated. Physical GBC qualification remains open.

Next: 0.7.2.4, first make inline promotion and chain allocation/link changes power-cut safe; then complete block update durability and remaining monitor/cover consolidation. Follow with shared input events for D-pad pointer, handheld keyboard and future dock, then Desk controls and a file picker.

## Release validation

All 80 regression modules passed on the final ROM, including real PyBoy CGB integration and both SRAM profiles. The corrected test_covers fixture uses the A9 marker instead of the retired cover marker; it passed on the second complete run. 243 ordinary inline-write interruption snapshots, 119 repeated replay interruptions, 16 cover-history commit interruptions, 17 multi-block cover eviction cuts, and resident rmdir cuts passed. The final native recovery test verified non-destructive reboot and saved-file persistence in both profiles. HWTest passed 11 automatic and two simulated interactive diagnostics; physical controls/display are not thereby certified. The qualification kit completed 12 cycles per SRAM profile, each with eight rounds and cold save reload. Nested adversarial stack stress stayed at 218 bytes in the instruction harness and 216 sampled bytes in PyBoy, unchanged from the baseline; 11,926 bytes were saved and 11,926 restored in the stress run. The independent clean build regenerated all 59 GBX files, one hook, seven cartridge/QA assets and four compiled metadata files (71 total), byte-for-byte identical. All 99 compiled slots and 59 factory executables verified. Logs and hashes: [regressions](benchmarks/regressions-0.7.2.3.json), [qualification](benchmarks/qualification-0.7.2.3.json), [reproducibility](benchmarks/reproducibility-0.7.2.3.json).
