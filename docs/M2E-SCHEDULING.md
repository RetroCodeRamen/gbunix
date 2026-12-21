# V11 M2e: scheduler accounting and foreground interruption

Baseline: M2d.2 `f62c8b1`. Software-qualified development checkpoint, not a release. Native kernel is non-reentrant and the M2d mapping, PC and stack predicate remains mandatory.

- Real timer IRQs only. Remove the SDCC result-exit synthetic IF kick and its PC-dependent accounting exception. Every observed overflow advances sleepers. Due preemption is retried at a real timer tick. This avoids lost ticks from kick collisions, but does not provide an outermost-syscall-return scheduling guarantee. Trusted code with IME masked, long kernel calls, or unlucky repeated syscall timing can still defer scheduling.
- Every dispatch grants two ordinary ticks. If IF is already pending at the final resume/enter check, the next IRQ advances sleep and the separate 15-bit switch counter, without charging the incoming process or consuming its quantum. Field `proc_info(0,16)` / `PROC_SYS_SWITCH_TICKS` exposes this counter; GBTop includes it in its utilization denominator. It is observed switch-pending IRQs, not exact cycle-level overhead. Multiple masked overflows may coalesce; a tick between the IF test and resume may be charged to the application. Ordinary synchronous kernel work is charged to the current process.
- An expired quantum stays due while alone, so a peer waking on a real tick is immediately eligible if the boundary is safe. Round-robin still grants equal turns to continuously runnable peers. There are no priorities yet.
- Start+Select, with A/B released, latches the non-root terminal descriptor. The ISR only samples at native application instructions or idle HALT, never during a P1 kernel transaction. At the next audited scheduler boundary, after saving the outgoing context, it revalidates the terminal owner and terminates it through the normal lifecycle with status 130. A release invalidates a pending descriptor before reuse. The held-chord bit prevents repeat until sampled released; no new fixed descriptor array is required. Blocked sleepers can be interrupted from idle. Root and unrelated background jobs are protected; descendant cancellation follows the existing lifecycle. The all-four-button emergency safe-mode chord is unchanged. This is targeted cancellation, not a signal-handler ABI (M4).
- Fixed WRAM: `C9A8–C9A9` are newly reserved by `kernel/state.py`; no generated process-table growth. The previously unused seventh-offset byte in `SEGLOAD` is now the interruption latch. Source scan confirmed that loader reads/writes only offsets 0–6. Existing ABI jump slots and executable/save formats are unchanged.

## Native instruction-harness measurements

Three independently compiled spinning workers, after admission, over 30 dispatches per worker. Same workload on baseline and candidate. Periods are synthetic instruction intervals, not real GBC milliseconds.

| Timer period | Baseline per-worker ticks | M2e per-worker ticks | M2e switch IRQs | Total observed IRQs, both |
|---:|---|---|---:|---:|
| 397 | 90 / 90 / 90 | 60 / 60 / 60 | 90 | 270 |
| 1499 | 90 / 90 / 90 | 60 / 60 / 60 | 90 | 270 |
| 4001 | 60 / 60 / 60 | 60 / 60 / 60 | 0 | 180 |

This is attribution correction, not a speedup. All workers retain identical dispatch counts. The candidate's active + idle + switch counters equal the observed IRQ count in every steady interval. The test also rejects any software write raising timer IF, interrupts a foreground spinner, checks two unrelated spinners remain alive, holds the chord across the next foreground launch to verify no repeat, and interrupts a sleeping foreground while the scheduler is idle. PyBoy runs on both 128 KiB and 32 KiB SRAM profiles also launch two actual spinning GBX jobs through G-Shell, interrupt only the foreground, confirm status 130, and execute a subsequent shell command with the unrelated background job still alive. All 107 regression modules and 76 independently rebuilt artifacts passed. Physical GBC acceptance follows desktop GUI completion.
