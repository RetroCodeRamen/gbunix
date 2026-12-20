# Stack safety audit · v0.6.5.8.2.4

## Address and calling contract

**V11 M2d update.** The unified saved frame is [PC][AF][HL][BC][DE], 10 bytes, for both yield and preemption (REGS = 8 below the return address). yield_save requires SP ≥ CF12 on entry (GUARD 4 + IRQ 6 + REGS 8). A saved SP ranges CF0A–CFF6, and STACK_MAX_SP is 246. The ISR still pushes only PC, AF and HL (6 bytes) before its SP and guard check. A preempting tick needs 4 more bytes (BC, DE): it dispatches only when the interrupted SP is ≥ CF14 and otherwise declines without pushing. The ordinary interrupt reservation (keep SP ≥ CF0A while IME is on) is unchanged, and so is the 246-byte budget. A task whose stack goes below CF14 runs unpreempted until it returns above that point or yields. See [M2d](M2D-PREEMPTION.md).

The shared stack grows down from D000. Boot fills CF00–CFFF with A5 before the first call. CF00–CF03 are guard bytes. The timer needs six bytes for hardware PC, AF and HL. Keep SP at or above CF0A whenever interrupts can run. This leaves 246 bytes for the entire non-interrupt chain, including loader frames, arguments and register saves. Returning into the scheduler is a trusted native operation.

- LD (a16),SP captures the pointer without a push. Switching requires CF10–CFFE on entry to yield_save. DI covers BC/DE/HL saves, frame transfer and bank changes. Saved SP must be CF0A–CFF8. Even the deepest legal suspended stack can take an idle timer interrupt. A no-peer yield checks SP and the guard too.
- A suspended slot owns a 256-byte page at D000 + 256 × (PID−1) in WRAM bank 6. Offsets 0 and 1 hold the saved low SP and an 8-bit rotated XOR of [SP,D000). Only that live range is copied. Restore checks the high byte, limits and mirror first. It checks the fold before using the copied bytes, installing SP or returning. The group parent pointer has a separate low-byte mirror and expected native return PC. Background child entry requires exactly D000.
- Five new fixed bytes occupy CB80–CB84. They hold the two-byte probe, minimum sampled offset, fault code and parent SP mirror. Context pages and the 256-byte stack reservation retain their sizes.
- The fixed IRQ path checks SP and the guard after its six-byte frame. It adds no more pushes before checking; an eligible M2d dispatch then checks headroom before saving BC and DE. A cooperative fault (code 1) abandons the group on a fresh stack, clears live descriptors, leases and scheduler ownership, disables native execution and returns to the ROM prompt in /home. The persistent pending marker remains available for safe boot. An IRQ fault (code 2) could interrupt a filesystem operation. It restores kernel mappings, disables interrupts, displays a reset warning and halts without writing SRAM.

## Reading measurements

Use memory.h and mem_info at 30C6. Field 9 remains SP minus CF00. Field 13 is invalid. MEM_STACK_PEAK (14) estimates bytes used since boot across all tasks from paint plus samples at saves and interrupts. MEM_STACK_HEADROOM (15) returns max(0, SP−CF0A) in the stack page. This includes the query frame in current usage and makes no allowance for later calls. The bounds and guard are diagnostic. Native code can bypass them. Damage can precede a check, paint may miss untouched reservations or matching data, and the check byte can collide. There is no MMU.

## Audit and capacity decision

SDCC 4.6.2 uses SM83 call(0) and the local CRT and library archive. The [assembly inventory](benchmarks/stack-0.6.5.8.2.4-sdcc.json) records individual negative ADD SP adjustments for 40 translation units, including argv wrappers. Largest were diagdisk main (33), tracepool full_test (22), wc (19) and fread (18). PUSH, return addresses, callees, variadic arguments, far calls, interrupts and transient register saves add to these figures. Static analysis here cannot bound arbitrary SDCC recursion or indirect calls. The experimental host compiler uses static locals and rejects recursive call chains. The format library iterates over digits. Keep application recursion bounded or use explicit workspace. The SDCC wc/cmp/uniq buffers, sum's 512-byte block, editor state, shell buffers, GBTop tables and argv storage stay out of automatic stack frames.

The existing reservation is adequate for the measured factory paths. Keep it for this series. Reassess before accepting deeper compiler or shell stacks. The CD00 filesystem cache below the stack prevents simply growing downward. Separate larger stacks would require changing fixed scratch allocation and the four context pages. A deliberately deep program already left only 30 bytes above the guard at the deepest sampled PyBoy IRQ.

## Measurements against v0.6.5.8.2.3

| Workload | Instructions before | After | Observed peak bytes, both |
|---|---:|---:|---:|
| Standalone sdhello | 47,759 | 47,774 | 22 |
| IPC procdemo | 113,715 | 114,466 | 28 |
| G-Shell sdhello | 54,337 | 54,702 | 40 |
| GBTop first draw | 139,971 | 140,145 | 57 |
| GBTop steady sample 1 | 52,595 | 53,171 | 57 |
| Editor save | 170,419 | 170,434 | 66 |

The extra validation and frame fold cost 0.66% in IPC and 1.10% on the first steady monitor sample. IPC bank-6 stack traffic rises from 124 to 136 bytes including integrity headers. Median frame counts for all nine commands, recovery IPC (18), GBTop first draw (22) and refresh intervals (19/19/20/19/19) match. Boot takes 91 frames versus 90. The harness models interrupts on HALT. PyBoy runs the CGB timer. See [instructions](benchmarks/maintenance-0.6.5.8.2.4-instructions.json), [frames](benchmarks/maintenance-0.6.5.8.2.4-frames.json) and [editor](benchmarks/maintenance-0.6.5.8.2.4-editor.json).

Fixed ROM free falls from 361 to 191 bytes and resident bank 1 from 826 to 427. Largest free intervals are 135 and 427 bytes respectively. Bank 15 retains 15,886 bytes. Both ROMs remain 256 KiB. All factory binaries are unchanged. GBTop is 3,888 bytes, G-Shell 3,730 and edit 3,686. Physical GBC validation remains pending.

## Scheduler follow-up (0.6.5.8.2.5)

The stack layout and six-byte ISR reservation remain unchanged. Fault code 3 indicates a deliberate native emergency break, and 4 indicates rejected scheduler metadata. Both discard the session via a fresh stack. The fatal IRQ stack fault (2) still halts without modifying SRAM. See [scheduler recovery](SCHEDULER.md).
