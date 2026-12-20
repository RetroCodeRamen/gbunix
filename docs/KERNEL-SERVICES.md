# Banked kernel services — v0.6.5.8.2.3

The original 0.6.5.8.2.3 slice introduced banked services. Current 0.7.2.5 has GBUFS 10, GBX ABI 4, 101 public jump slots, 59 factory executables and the 256 KiB cartridge profile.

## Final dedicated relocation (0.7.2.5)

Whole virtual diagnostic producers, resource roles/owners and allocation counts now run in bank 15 together with the existing formatter; within the bank they call bodies directly, not nested thunks. Keyboard data/view/grid and selected-character lookup, bounded tile/row/page operations and boot-only SRAM geometry probing are relocated. The common fixed entry helper saves AF, writes both MBC5 ROM registers and returns to the fixed thunk; the thunk invokes one body and returns through the shared restore routine. SDCC graphics wrappers use SP+4 after the service call. Fixed audited copyz, viewrender, bank_bit, workspace_owner_ptr and syserr supplement the leaf whitelist. The pointer frame wait/OBJ update, input sample, logical key dispatch, scheduler, recovery entry and IRQ remain resident. Timer IRQ never changes mapper registers. No nested mapping, new WRAM reservation or preemption. See [INPUT.md](INPUT.md).

## Ordinary write and cover validation leaves (0.7.2.4)

Four additional fixed thunks enter bank 15: blockredo_commit, blockredo_apply, blockredo_sum and cover_validate. AB stages a bounded delta, writes its commit marker, applies only changed bytes and restores SRAM bank zero before clearing the marker. Replay validation and AC pointer publication stay resident. Cover fingerprint lookup stays in resident ROM 1; the bounded validation loop uses fixed blockaddr, capcheck, mapaddr, loadblock, load_staged_block, emptyblock, checkcache and fixed chain_next. These audited leaves only select SRAM, never another ROM or WRAM bank, and do not yield. The shared return restores both ROM registers. A timer IRQ may run throughout, including while a data SRAM bank is selected.

## Numeric monitor output (0.7.2.3)

The thirteenth service is printnum8, at most three digits using the existing fixed putc path (already reachable through puts). Its fixed thunk restores bank 1; it neither yields nor changes SRAM/WRAM banks. Scheduler, IRQ, redo marker and stack guards remain resident.

## Virtual diagnostic extension in 0.7.2.2

Four additional entries (vpid_state, vpid_ticks, vpid_turns and vnumber) are bounded formatting/read-only leaves, using the audited fixed vchar helper. They restore ROM bank 1 through the same fixed thunk. No scheduler, mapper nesting, VFS traversal or WRAM switching is added; this reclaims 498 resident bytes with 620 additional bank-15 bytes. The timer ISR remains fixed.

## Console extension in 0.6.5.8.2.7

An eighth fixed thunk, message, selects one of 70 NUL-terminated strings in bank 15. A is range checked before the index doubles. The only new permitted fixed target is puts. Its putc, rowaddr and console_evict paths remain entirely in fixed ROM. Input, hooks, scheduling, ROMFS and display refresh are outside this path. The service tail-jumps to puts so RET reaches the fixed restoration path. Invalid indices return without printing. Each call costs four ROM mapper writes and one additional return address. Boot, error recovery for stack and scheduling faults, and IR timing remain resident. See [results](ROM-OPTIMIZATION.md).

## Slice 5 extension

Version 0.6.5.8.2.6 adds a seventh fixed thunk, txn_apply. Its bounded bank-15 routine validates arguments and the redo record, prepares or reapplies at most 224 payload bytes and updates the writable record. Resolution, chain validation and reclamation stay resident. The only additional allowed fixed leaves are checkcache and txn_saveblock. The latter uses fixed blockaddr and saveblock to update a checked SRAM block and returns with SRAM bank zero selected. This filesystem path requires bank zero on entry. It never calls a scheduler, maps another ROM bank or switches WRAM. Timer injection covers the temporary data-bank selection. The original six services and their mapping contract below describe the earlier release. See [durability](DURABILITY.md).

## Mapping and ownership

At every public ABI entry, resident ROM bank 1 owns 4000–7FFF. MBC5 ROM registers are write-only; the kernel maintains an ownership invariant rather than attempting to read back an unknown mapping. Bank 0 always remains fixed. Bank 15 (physical 3C000–3FFFF) is reserved for executable leaf services, after the RFS1 archive and boot font. The packer refuses an archive/font overlap and the emitter refuses overlapping or overflowing code ranges. Remaining unused banks are not implicitly executable services.

M1a adds a 32nd thunk, sd_startup (public slot 312F, gb_startup_arg). It is a bounded copy of at most 37 bytes plus NUL into a validated D000–DFDA caller buffer. For a dynamically spawned group child it reads the PID's saved bank-6 path/args, toggling SVBK between context bank 6 and the caller bank per byte and restoring the caller bank. Every other context reads fixed CMD/ARGS. Only the sd_result and sd_fail leaves are referenced. It does not yield, nest a mapping or change ROM/SRAM banks. Fixed cost is 9 thunk bytes plus 3 jump-slot bytes. See [M1a](M1A-STARTUP-ARGS.md).

The 32 fixed thunks dispatch to private bank-15 bodies. Each calls the shared fixed entry helper, which saves AF, explicitly writes both low and high MBC5 ROM bank registers, restores AF and returns to the thunk. The thunk calls the service and tail-jumps to the shared fixed return thunk. The latter preserves AF while restoring ROM bank 1 (including clearing the high register), then returns to the original caller. DE, BC and HL results survive the return. Colored row/cell functions and namechar adjust private stack offsets by two bytes for the extra service return. Public ABI addresses, arguments and results are unchanged. Error paths use fixed sd_fail or sd_result and return through the same restoration path.

The timer vector jumps to clock_irq in fixed ROM. It touches only fixed WRAM and the fixed stack, updates tick/sleep state, preserves AF/HL, and does not change ROM, SRAM, WRAM mapping or schedule another task. Service entry/return do not alter IME or interrupt enables. Namechar and live virtual process diagnostics temporarily map WRAM 6 and restore the exact previous SVBK value. Audited storage leaves may select SRAM temporarily according to their documented entry/return contract; other leaves leave WRAM/SRAM mapping unchanged. Terminal rendering retains its existing VRAM bank semantics.

## Service coding contract

- Enter only from bank-1 resident or fixed code with bank 1 mapped. Never enter from an already mapped service, ROM reader, native interrupt or mapper critical section.
- Service code may call or jump within its own bank, or reference the explicitly audited fixed leaf helpers terminal_owner, sd_result, sd_fail, checkcache, txn_saveblock, puts, putc, blockaddr, capcheck, mapaddr, loadblock, load_staged_block, emptyblock, chain_next, copyz, viewrender, bank_bit, workspace_owner_ptr and syserr (the authoritative list is FIXED_LEAVES in kernel/services.py). Their transitive error path remains fixed. No nested mapper call, yield, blocking/input wait that dispatches tasks, native callbacks, ROMFS, scheduler or switchable resident data/code.
- The service remains synchronous with a bounded workload; color_render waits for permitted VRAM access as before. Raw numeric control transfers and direct mapper writes are forbidden in service code; the label-fixup validation is not a general machine-code verifier.
- The assembler validates symbolic references in both directions: private banked targets may be referenced by their own bank or the generated fixed thunks only. Banked code may not reference arbitrary resident targets, including another thunk. The system remains trusted native code, not an MMU or runtime reentrancy sandbox.
- Distinguish physical ROM offsets from CPU addresses. dist/symbols.txt lists the resident addresses used by the ABI and harness. dist/SERVICE-LAYOUT.json lists bank number, physical offset, exact emission/free bytes and CPU addresses of private symbols. The full ROM checksum covers both resident and service contents.

## Historical introduction measurements

For current measurements see [0.7.2.5 results](CONSOLIDATION-RESULTS-0.7.2.5.md). Baseline v0.6.5.8.2.2 (9dd55a2), candidate v0.6.5.8.2.3.

| Metric | Baseline | Candidate |
|---|---:|---:|
| Cartridge ROM | 262,144 B | 262,144 B |
| Fixed ROM free | 433 B | 361 B |
| Resident mapped bank free | 383 B | 826 B |
| Total resident free | 816 B | 1,187 B |
| Largest contiguous resident gap | 383 B | 826 B |
| Bank 15 executable service reservation | none | 16,384 B |
| Service bytes emitted | 0 | 498 B |
| Free within service bank | n/a | 15,886 B |
| Fixed WRAM added | 0 B | 0 B |
| Active stack reservation | 256 B | 256 B |
| Factory apps | 49 | 49 |
| GBTop GBX | 3,888 B | 3,888 B |
| G-Shell GBX | 3,730 B | 3,730 B |
| Editor GBX | 3,686 B | 3,686 B |
| G-Shell sdhello instructions | 54,307 | 54,337 |
| Recovery IPC instructions | 113,685 | 113,715 |
| IPC stack-copy bytes | 124 | 124 |
| GBTop first draw instructions | 138,995 | 139,971 |
| GBTop steady refresh instructions (samples 1 and 2) | 52,265 | 52,595 |
| GBTop observed peak stack in all sampled draws | 57 B | 57 B |
| PyBoy boot frames | 90 | 90 |
| PyBoy first GBTop draw | 22 frames | 22 frames |
| PyBoy median steady interval | 19 frames | 19 frames |
| PyBoy median recovery IPC | 18 frames | 18 frames |
| PyBoy median G-Shell sdhello | 11 frames | 11 frames |

Fixed ROM free space decreased by 72 bytes because IRQ and safe entry/return must remain resident; bank 1 gained 443 bytes. Workspace query/role routines moved from fixed ROM into resident bank 1 to balance headroom; no scheduling-critical code moved out of resident memory. The raw service budget is 15,886 bytes; additional thunks also consume scarce fixed ROM (18 bytes per original entry plus the shared return). Further relocation should be measured and may require compact dispatch or additional service banks. No arbitrary nested, blocking, or bank-switching services are supported.

Instruction costs rise by about 0.70% on GBTop first draw and 0.63% on repeated refresh, as a direct cost of bank transitions. All sampled command median frame latencies, boot and monitor timings remain unchanged. All observed peak stacks in the maintenance instruction harness remain unchanged; this is not a worst-case proof, particularly of asynchronous interrupt headroom. Raw measurements are in docs/benchmarks/maintenance-0.6.5.8.2.3-{instructions,frames}.json.

## Verification

test_services exercises all six entry points with 8,528 forced timer interrupts at instruction boundaries, including both MBC5 register writes, error returns, stack restoration and independent SRAM/WRAM selection. test_services_pyboy observed 21 real banked color renders and 28 timer interrupts while they executed, then safely returned to G-Shell and launched another ROMFS binary. The separate clean-source build reproduced all 49 GBX files plus the hook, ROM profiles, saves, manifests, symbols and layouts. ROM SHA-256: 1258433d21c2e350de4ef4fa74262f68f3b874981b723cc05575096b0d7d6bb2.

All 55 regression modules passed and the integrated diagnostic passed 11 automated and 2 simulated interactive checks. See TEST-RESULTS.txt for the initial test-batch timeout and successful continuation. The ABI/catalog verifier checked all 82 compiled jump slots and 49 factory entries.

Physical GBC validation remains pending. Stack safeguards, scheduler robustness and durable file replacement are separate remaining stabilization slices.
