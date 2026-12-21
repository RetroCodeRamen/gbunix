# Scheduler robustness and process identity · 0.6.5.8.2.5

Historical review; for the current V11 design see [M2e scheduling](M2E-SCHEDULING.md).

## Findings and corrections

Baseline v0.6.5.8.2.4 (48f80e2) passed all 57 existing modules. The review used native GBX programs and instruction-harness fault injection.

| Finding | Root cause and correction |
|---|---|
| Non-yielding program | Cooperative code that never enters a scheduling call can prevent all peer progress. Added a manual timer-assisted emergency recovery path. |
| Deadlocked recovery attachment | An all-blocked group followed the normal group return path with SP=D000 in persistent recovery mode. Baseline reached invalid opcode execution with SP=D002. The attached leader now receives status 125 from its cancelled child tree, preserving unrelated parentless jobs. Ordinary all-blocked groups still return 125. |
| Uncollected status loss | Same-parent reuse let an exited PID be replaced before collection, overwriting exit 13 in the baseline probe. The prelinked-pair probe also reused PID 2 before collecting its exit. Parent-owned slots are reserved through collection, including prelinked peers and those killed by GBTop. |
| Generation rollover | 32767 previously wrapped to 1. Retire the exhausted slot for the remainder of the session. |
| Parent and terminal ownership | Dynamic orphans could survive the parent and lose ownership flags while a grandchild still held the terminal. Bounded descendant cancellation clears reservations and restores the terminal to the surviving parent. Preserve the prelinked peer's independent lifetime and parentless ROM-shell jobs. |
| Descriptors, mail and workspace | Normal exit and kill had different saved-FD cleanup, and a killed sleeper retained a countdown. A shared resident release operation invalidates saved descriptors, clears the mailbox and countdown, releases workspace leases and wakes waiters. Group teardown invalidates every saved descriptor slot. |
| Stale termination | GBTop compared identities in its own code and ultimately invoked PID-only kill. The new syscall at 30F6 validates identity, permission and live state together. G-Shell retains a generation alongside each job PID. |
| Corrupt scheduler state | PID 5 silently selected slot 4. An in-range corrupted PID could select another task while its own WRAM bank was mapped. An exit path could dispatch a suspended task marked NEW. Reject these cases and invalid state values, wait-to-self/root and inconsistent sleep counters. |

## Process contract

Every parent-owned child reserves its identity until the parent calls waitpid. The parent can read its exit repeatedly until reuse, and other queries do not collect it. Exit 143 indicates termination. Terminating a parent cancels its dynamic descendants, including foreground children, in at most three removals. Descendant exit records without a surviving owner are discarded. A prelinked pair may let its peer finish after root return, as before.

Each physical PID is its executable WRAM bank. A vacant but unreaped slot may be loaned as workspace without losing the exit identity. Allocation still refuses live or leased banks. A generation identifies one launch inside the current group. No generation repeats in the group. Slot 1 in persistent recovery advances twice per attachment and reserves room for the return increment. Use bgstop to end an exhausted persistent session. Rebuild G-Shell and GBTop together with the new kernel because they use 30F6. GBX and save formats are unchanged.

## Emergency recovery and scheduling limitations

Hold A+B+Select+Start for 64 eligible timer samples (about one second in a continuous native loop). The IRQ checks the interrupted PC is inside D000–DFFF, native execution is active, and bank 7 (terminal hook) is excluded. It reads the buttons without another CALL or PUSH. A released button at an eligible sample clears the count, and dispatch resets it. Kernel samples are excluded, so the chord may take longer. After threshold, a fixed reset entry abandons the session, restores ROM/SRAM/WRAM/VRAM mapping and a known stack, releases ownership, disables native launch in safe mode and displays User break. Unsaved app data is discarded. Recovery operates on the whole session and there is no automatic CPU quota. A kernel hang, disabled timer or non-returning bank-7 hook can still require reset.

The normal interrupt path preserves mapper state and never dispatches tasks. The six-byte IRQ frame, four guard bytes, 246-byte ordinary budget and four 256-byte snapshots remain unchanged. Critical save/restore and lifecycle work remains resident and masks interrupts. The restore copy is inline because a CALL between restoring bytes and restoring SP can overwrite the incoming frame. The banked service contract is unchanged. Scheduler fault recovery is best effort at cooperative boundaries. Trusted native code can corrupt memory or hardware directly and there is no complete scheduler state integrity proof.

Sleep installs its state and countdown with interrupts masked. Release masks interrupts until state, resources, waiters and mapping are consistent. Timer interleaving probes race the last sleep tick against each instruction of checked termination before DI. All-blocked detection is global. A livelock or a deadlock with an unrelated runnable/sleeping peer may remain undetected. Programs should bound their work and yield, sleep or block between work units.

## Measured resource comparison

| Metric | v0.6.5.8.2.4 | v0.6.5.8.2.5 |
|---|---:|---:|
| ROM bytes | 262,144 | 262,144 |
| Fixed ROM free | 191 | 123 |
| Mapped resident ROM free | 427 | 180 |
| Total resident ROM free | 618 | 303 |
| Service bank 15 free | 15,886 | 15,886 |
| Additional fixed WRAM for emergency chord | 0 | 1 (CB85) |
| Total WRAM | 32,768 | 32,768 |
| Group workspace maximum | 16,384 | 16,384 |
| Shared stack reservation | 256 | 256 |
| ABI jump slots | 82 | 83 |
| Factory GBX count | 49 | 49 |
| Factory GBX bytes | 108,385 | 108,502 |
| G-Shell executable bytes | 3,730 | 3,863 |
| GBTop executable bytes | 3,888 | 3,872 |
| Editor executable bytes | 3,686 | 3,686 |

The 315-byte net resident ROM cost covers lifecycle validation and recovery. Shared bounded loops replace duplicated wait dispatch, counters, FD cleanup and context copy where the stack contract permits. The service bank has capacity for future bounded leaves, while the fixed-bank thunk budget remains scarce.

## Timing and context traffic

The instruction harness compares identical workloads on both ROMs. It does not continuously emulate real timer interrupts. Frame measurements use PyBoy CGB timing, with five command/IPC samples and steady monitor intervals. Frames shown are identical before and after. Stack copy traffic counts bytes written plus read in the stack-snapshot area (including integrity bytes), not every bank-6 access. Mapper writes count writes to SVBK. Peak stack estimates are workload observations, not worst-case bounds.

| Workload | Instructions before | Instructions after | Change | Frames both | Peak stack B | Snapshot bytes | SVBK writes |
|---|---:|---:|---:|---:|---:|---:|---:|
| sdhello | 47,774 | 47,798 | +0.05% | — | 22 → 22 | 0 → 0 | 3 → 3 |
| procdemo | 114,466 | 115,705 | +1.08% | 18 | 28 → 28 | 136 → 136 | 18 → 23 |
| gsh pwd | 8,348 | 8,428 | +0.96% | 4 | 36 → 39 | 0 → 0 | 2 → 2 |
| gsh echo hello world | 10,143 | 10,223 | +0.79% | 4 | 38 → 41 | 0 → 0 | 2 → 2 |
| gsh ls /home | 14,640 | 14,720 | +0.55% | 5 | 36 → 39 | 0 → 0 | 2 → 2 |
| gsh cat sample.txt | 18,093 | 18,173 | +0.44% | 5 | 52 → 55 | 0 → 0 | 2 → 2 |
| gsh sdhello | 54,702 | 55,241 | +0.99% | 11 | 40 → 43 | 68 → 74 | 11 → 13 |
| gsh sdargs alpha beta | 64,752 | 65,302 | +0.85% | 12 | 47 → 47 | 68 → 74 | 11 → 13 |
| gsh missing | 44,114 | 44,305 | +0.43% | 9 | 42 → 45 | 0 → 0 | 2 → 2 |
| gsh clear | 11,988 | 12,065 | +0.64% | 4 | 30 → 33 | 0 → 0 | 2 → 2 |
| gsh ls /usr/bin | 253,471 | 253,548 | +0.03% | 41 | 38 → 41 | 0 → 0 | 2 → 2 |
| gbtop first draw | 140,145 | 140,301 | +0.11% | 22 | 57 → 57 | 34 → 37 | 115 → 115 |
| gbtop steady sample 1 | 53,171 | 54,071 | +1.69% | — | 57 → 57 | 60 → 60 | 33 → 33 |
| gbtop steady sample 2 | 53,171 | 54,071 | +1.69% | — | 57 → 57 | 60 → 60 | 33 → 33 |
| gbtop steady sample 3 | 58,633 | 59,699 | +1.82% | — | 57 → 57 | 118 → 118 | 36 → 36 |

Boot remains 91 frames. Idle worker dispatches per 180 frames remain 7 at the prompt and 8 while typing. GBTop intervals remain 19/19/20/19/19 frames. Recovery IPC remains 18 frames in every trial.

| Editor workload | Instructions before | Instructions after | Peak stack before/after |
|---|---:|---:|---:|
| Save | 170,434 | 170,458 | 66/66 |
| Cancel | 168,794 | 168,818 | 66/66 |
| Create | 165,863 | 165,887 | 66/66 |
| Reject read-only | 105,947 | 105,971 | 44/44 |

Raw measurements and compiler stack inventory are under [benchmarks](benchmarks/). The added checks trade a small increase in instruction count and ROM use for more predictable recovery.

## Validation

See [test results](TEST-RESULTS.txt) and [regression definitions](../tests/README.md). The complete build and verification use SDCC 4.6.2 and the Python ROM builder. Physical GBC validation remains an explicit roadmap gate before graphics.

Next slice is 0.6.5.8.2.6 for durable filesystem replacement and SRAM write-boundary fault injection.
