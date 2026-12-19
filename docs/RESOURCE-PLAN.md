# GB/UNIX — hardware resource architecture

Treat CGB as a small computer, not a 32 KiB ROM challenge. Use resources through kernel-owned abstractions, with explicit ownership, bounded operations and reproducible measurements. Do not inflate ROM or introduce unsafe shared state merely to maximize utilization.

## Resource inventory

| Resource | Physical envelope | Direction |
|---|---|---|
| MBC5 ROM | Up to 8 MiB, 512 x 16 KiB banks | Fixed kernel/interrupt entry, 9-bit ROM bank selection, immutable file extents, factory programs and assets |
| Non-rumble MBC5 SRAM | Up to 128 KiB, 16 x 8 KiB banks | All banks addressed already; improve metadata and small-file efficiency |
| WRAM | 32 KiB, fixed 4 KiB + seven switchable 4 KiB banks | Bank ownership, stack guards, scratch lifetime audit, evaluate spare bank 5 and hook bank reservation |
| VRAM | Two 8 KiB banks | Tile/map allocators, palette ownership, safe graphics transfers; not a general heap |
| HRAM | 127 bytes | Small critical routines/state where measured benefit justifies them |
| OAM | 160 bytes, 40 sprites | Ownership, quotas, scanline constraints, safe transfers |
| CPU | Normal ~4.19 MHz; CGB double speed ~8.39 MHz | Profile normal speed and idle first; validate timing before optional double speed |
| Timers/interrupts | Timer, VBlank/LCD, serial, joypad | Kernel-owned dispatch and calibrated accounting |
| Audio | Four sound channels and wave RAM | Device API, channel ownership |
| Joypad, IR, serial | Local input and communication | Drivers, ownership, timeouts; networking stays external |

References: [Pan Docs](https://gbdev.io/pandocs/), [MBC5](https://gbdev.io/pandocs/MBC5.html), [memory map](https://gbdev.io/pandocs/Memory_Map.html). Physical chip capacities vary. MBC5 alone does not provide RTC or flash-writing capabilities.

## 0.6.1 — safe ROM banking

The existing kernel and timer service assume bank 1 remains mapped at 4000–7FFF. Never switch away from executing code in that window. Use fixed-bank copy/switch trampolines; keep the interrupt path accessible or narrowly mask interrupts and restore the bank before enabling them. Track both MBC5 ROM bank registers and independent SRAM selection. Preserve WRAM selection and process contexts.

Initial planning target was 256 KiB. The actual 0.6.1 packer fits the 32 KiB kernel, 92,756-byte GBX collection and 828-byte index into 128 KiB (8 banks), with 4,720 bytes of padding. Choose a supported image size based on final content; 8 MiB is a ceiling, not a required image size.

Acceptance: deterministic packing and header/checksums; exact boundary and cross-bank reads; both ROM bank registers (synthetic high-bank fixture above 255); bank restoration on errors, independence of ROM/SRAM/WRAM; interrupt and scheduler safety; instruction and PyBoy tests.

## 0.6.2 — factory ROM filesystem (historical design)

Store all current native executables and immutable resources in ROM with stable identities, explicit lengths and extent locations. Read them through normal VFS descriptors. Keep writable /usr/bin for installed programs. Specify factory/user lookup precedence and explicit versioned replacement overlays; preserve factory recovery. Continue loading executable code into WRAM initially, not arbitrary in-place execution from ROM.

Acceptance: every factory executable loads including multi-bank apps; fresh saves have tools without SRAM copies; shell and C reads agree; installer and overlay fingerprints understand banked files; cross-bank seeks, EOF, malformed extent rejection and recovery; foreground/background execution. Measure free SRAM and directory records before and after.

## 0.6.3 — writable storage redesign

V9 (0.6.3) uses the same 8 KiB metadata bank for 112 fixed writable records, 240 physical 512-byte blocks, 504 payload bytes/block, aggregate 120,960 bytes before tail waste/overlays, maximum file 65,520 bytes. The full allocator exhaustion test passed. Evaluate compact records, scalable directories, small-file packing, block allocation and wider offsets/IDs. Compare usable bytes, lookup cost and reset recovery. Keep journal and rollback integrity. Do not sacrifice recovery for small savings.

Alpha compatibility: format and ABI changes allowed until 1.0. Change signature/version when incompatible; detect and reject old saves without modifying them, document backup/export/import. Full allocation and interrupted-write stress tests required.

## 0.6.x — system ownership and accounting

Expose actual ROM capacity, SRAM blocks/records, WRAM reservations and available banks, process/stack limits and device ownership via /proc and GBTop as supported. Distinguish reservations from allocations and sampled active time from exact instruction utilization. Audit all fixed WRAM/HRAM allocations, ISR stack needs, task snapshots, buffers and hooks. Kernel APIs should fail cleanly on busy/unsupported devices. Establish graphics transfer contracts for 0.7. Evaluate DMA, double speed and power use with real measurements and hardware validation, not assumptions.

## Release gates

- Record actual ROM size/banks, packed payload, SRAM usage/records, WRAM/device reservations and conflicts.
- Test bank bounds, independent mapper state, scratch/stack non-overlap, user-data recovery and existing applications.
- Retain 0.5.5 for physical testing. Normal speed remains baseline; do not change scheduler fundamentals just to consume unused memory.
- Refresh real README screenshots each minor milestone, publish matching tagged source and verified assets.
- Keep networking outside standalone 1.0 dependencies.

0.6.0 supplies PROCFS/DEVFS and the baseline; 0.6.1 supplies the bank reader and packed archive. 0.6.2 mounts factory ROMFS and reclaims duplicate SRAM storage. 0.6.3 expands writable directory capacity and validates the entire allocation pool. 0.6.4 adds inline payload and journaled publication. 0.6.5 adds explicit bank roles and group bank-5 workspace leases; device ownership and graphics preparation are next. Dynamic metadata remains future work. This paragraph records the original 0.6.x direction, not the current feature inventory; v0.7.1 supports covers and shadows. The future design will retire implicit overlays after a safe migration.


## Native toolchain dependencies

The filesystem must accommodate source, output and temporary files, bounded streaming I/O, explicit out-of-space errors and safe publication of executables. Memory ownership must permit banked compiler passes and symbol/code workspaces with explicit lifetimes, without corrupting tasks or interrupt state. Measure peak storage and WRAM usage against actual compiler workloads. Do not assume immutable ROM is writable or directly executable by the current loader. See [native toolchain](NATIVE-TOOLCHAIN.md).

The writable volume and its ROM/VFS integration are collectively named **GBUFS**. The current implementation is documented in [the GBUFS filesystem specification](GBUFS.md).

See [WRAM ownership and workspace API](MEMORY.md) for the current bank policy and stack-sample limitations.

## Current planning priorities (after v0.7.1)

The [agreed design direction](DESIGN-DIRECTION.md) supersedes the earlier writable-shadow proposal. Measure net resident ROM saved by userspace recovery and any syscall dispatcher changes. Preserve the banked service/stack/mapper contract; budget immutable factory payload separately. Measure transaction reserve space and copy-on-write overhead across detected SRAM geometries rather than assuming unlimited space. Account for event queues and foreground graphics ownership before adding widgets or Dock producers. Compare compact Lua versus structured BASIC payload, peak workspace and VM throughput before selecting one; retain native assembler/linker and genuine C-subset development. See the [roadmap](ROADMAP.md) for order and gates.
