# Slice 1 — editor and filesystem correctness

Baseline: v0.6.5.8.2.1 (9dabbba). Candidate: v0.6.5.8.2.2.

The old editor rejects a writable file at record 48, incorrectly treating it as ROM. The new regression reproduces this on the baseline. The replacement uses gb_raw_canwrite and resolved device identities, not record thresholds. Directory, immutable ROM, virtual device, binary and oversize input are refused. Read/close and keyboard errors are checked. A missing file is created only on save. Cancel preserves existing data. If a small/new file needs a data block and the pool is exhausted, save is refused before truncate.

Tests cover records 47/48/111, full directory and block pool, create/cancel, invalid file types and persistence. Actual PyBoy G-Shell tests exercise high record editing/cancellation and SRAM persistence. The suite has 53 passing modules; two initial failures (compiler subprocess resource exhaustion and outdated error-message expectation) passed serial rerun after updating the fixture. HWTest passes 11 automated and two simulated interactive tests.

## Measurements

| Metric | Baseline | Candidate |
|---|---:|---:|
| ROM bytes | 262144 | 262144 |
| Resident ROM free (fixed/mapped) | 433/383 | 433/383 |
| Added fixed WRAM | 0 | 0 |
| Editor GBX bytes | 3446 | 3686 |
| Save instructions | 149903 | 170314 |
| Cancel instructions | 148272 | 168674 |
| Create instructions | 162313 | 165743 |
| Reject instructions | 94699 | 105902 |
| Save/cancel/create observed peak stack bytes | 65 | 66 |
| G-Shell launch instructions | 54307 | 54307 |
| GBTop steady refresh instructions | 52265 | 52265 |
| IPC benchmark instructions | 113685 | 113685 |
| IPC stack-copy bytes | 124 | 124 |
| PyBoy boot frames | 90 | 90 |
| PyBoy GBTop first/steady median frames | 22/19 | 22/19 |

The extra editor checks add 13.6% instructions on the sampled save, but do not affect the general maintenance benchmark or measured frame latency. Raw results are in benchmarks/maintenance-0.6.5.8.2.2-{editor,instructions,frames}.json. Observed stack usage is not a proof of worst-case safety.

## Audit scope and open risks

Reviewed filesystem geometry/record constants, permissions, descriptor and stream handling and factory utility I/O paths using source searches and existing regression modules. No additional obsolete 48-record cutoff was identified in those searches. This is not an exhaustive proof of correctness of every factory application or every error path. Known limitations include infinite /dev/zero reads in EOF-driven tools, partial-read error propagation, non-atomic saves and concurrent filesystem changes across editor input waits. See KNOWN-ISSUES.md; durability and scheduler work remain pending. The editor's preflight is not atomic publication or a power-loss guarantee.

All 82 documented jump addresses/targets were checked against compiled ROM and symbols; all 49 catalog entries were checked against GBX sizes, flags and bank counts. Historical ABI, SDK and roadmap notes are retained separately. Physical hardware validation is still required before graphics.

## Independent build

A separate temporary source tree was copied from the candidate and its compiled apps removed. Rebuilding examples, host-C apps, SDCC apps, both cartridge profiles and both saves reproduced every app and all ROM/save/symbol/manifest bytes. Standard ROM SHA-256: 10da26a29185dbe52b739819ed1cde273bd9c0695c24da3b9867f8b4c1c608d0.
