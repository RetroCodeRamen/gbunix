# V11 M2b — relocatable executable extents (development checkpoint)

This is a checkpoint on v11-memory-implementation, not a published version.
It continues M1b (4a7bca3) and Claude's M2a authoritative relocation work.
M2 as a whole remains open: context packing, larger descriptor storage,
segmented/cooperative far execution and memory pressure/backing are follow-up
work. No compatibility guarantee is made before 1.0.

## Native execution model

GBX5 records the stored payload, required image memory (including BSS), and
sorted word/half-address fixups. SDCC fixups come from ASxxxx R records, not
absolute-address heuristics. Independent ASlink links at multiple offsets
verify the host loader; the hand assembler and host C compiler use symbolic
emitter fixups. All 64 factory executables were recompiled. The cartridge
remains 256 KiB with both supported SRAM profiles.

The root remains fixed at D000 in bank 1. Children are pinned in 16-byte
granules of the executable/workspace pool (banks 2–5). Fixed and prelinked
images still need whole banks; a temporary GBX4 fixed-image bridge is used
for controlled tests, not promised compatibility. A free descriptor and
contiguous extent are both required. The allocator uses first fit, rejects
workspace leases and reports fragmentation separately from aggregate byte
exhaustion. It zeroes only the new extent, validates all records before
publishing the process, and derives occupancy directly from live descriptors.
Exit/kill cleanup removes the extent; unreaped identity holds no bank.
Pointer checks on explicit arena-buffer APIs use the caller extent.
Trusted native code still has unrestricted SM83 memory access; no MMU.

The scheduler audits live extents for invalid bounds, overlap and lease
conflicts without extra stack pushes. A malformed descriptor ID is rejected
by the owned-range helper. No mapper changes or scheduling in the timer ISR.
The relocation reader uses the existing C700 I/O scratch (255 bytes) for
read-ahead rather than repeatedly rereading and checksumming SRAM chains.
Any trailing buffered bytes are rejected, as are short or invalid records.
This preserves the ordinary EOF check.

GBTop is passive: it enumerates actual process identities, never populates
the table with hidden workers. Explicit launch remains available. The BYTES
view and process information fields report allocated extent size, total free
bytes and largest available span. A bank owner query is representative when
several executables share the bank; each process row reports its own bank and
extent. G-Shell distinguishes fragmentation from insufficient aggregate RAM.

## Verified behavior

- PyBoy 128 KiB and 32 KiB profiles: root, six explicitly launched topworker
  instances (three per bank at offsets 0, 1248, 2496 in banks 2 and 3), and
  GBTop in bank 4. Eight live descriptors; all six workers advance while the
  monitor is open, all their actual relocation sites agree with the reference
  loader, monitor opens/closes without adding workers, bank 5 stays free.
- Five distinct independently compiled fixed-image processes retain
  their separate state across 66 audited yields; bank lease exhaustion,
  stale generation, blocked parent and orphan cleanup are covered.
- Extent tests execute real SM83 routines: two separated 64-granule gaps
  cannot fit a 65-granule request despite 128 free granules; releasing an
  intervening extent makes a contiguous 192-granule span. Ownership check
  rejects crossing either end, arithmetic overflow and invalid descriptor.
  Scheduler rejects an overlap, inverted extent and lease conflict.
- Stack regression: 218-byte observed peak in adversarial nested yields,
  11,926 bytes saved and restored, guard/checksum/corruption and interrupt
  allowance tests pass. Startup-argument service maximum measured stack
  use is 14 bytes beneath caller frame, up from the old bound of 8.
- Overlay regression: 76 write-cut and 11 reset boundaries, grouped installer
  and canonical boot, factory recovery, descriptor protection. The old test
  helper read 255 bytes into C900 during a suspended shell; snapshot read
  isolates these test-only scratch mutations.
- Real native formatter now completes within the original instruction-harness
  limit after relocation buffering; banked C, ROMFS, compact/startup fixtures
  account for the new independently linked format.
- Compiled ABI reference: 103 jump slots and 64 catalog entries.

## Measurements and release gate

See [benchmark data](benchmarks/m2b-process-memory.json), independent
[relocation tests](benchmarks/relocation-m2a.json), and generated
dist/PROCESS-LAYOUT.json / dist/KERNEL-LAYOUT.json. The comparison uses
byte-identical fixed D000 images against independently rebuilt M1b and M2b,
plus the same M2b build's native relocatable variant. Frame measurements
are actual PyBoy CGB frames. Instruction counts are harness instructions,
not CPU cycles or physical-device timings. Timer ISR unchanged.
The older M0 inventory tool is tied to its historical GBX4 compiler
interfaces and needs a GBX5 adapter; the new resource report reads current
GBX5 headers and generated process layout.

The context bank still has only 50 free bytes: eight 349-byte fixed-size
contexts plus 1,254-byte command history. The fixed process table uses 195
bytes (158 before M2). Do not raise NDESC by decree; measured context storage
must change first. GBTop itself consumes almost a whole bank. Other mixes
may exhaust contiguous memory before reaching eight. There is no arbitrary
moving compaction, virtual-memory paging, or hardware memory protection.
The per-switch overlap audit increases CPU cost; further profiling and
possibly dirty-extent validation are warranted. M2c should tackle variable
context bytes, history policy, fixed-WRAM table capacity and /proc/ps
producer limits, then multibank execution. M3 backing/swap remains separate.

Published releases and main are unchanged. Full regression, independent
rebuild, native hardware diagnostics and real cartridge qualification
remain release gates; do not call this checkpoint a complete M2 or a release.

### Final checkpoint qualification

Independent rebuild from archived staged tree b6834f5e623996f4a919314a72765e4995d03947, with apps removed first: **76/76 byte-identical artifacts** (65 SDK outputs, two ROMs, four saves and five generated metadata files). See [hashes](benchmarks/m2b-reproducibility.json). The subsequent addition to test_extents checks malformed actual loader records and changes no build input. Both qualification profiles pass two complete save/reload cycles; all 13 integrated PyBoy hardware diagnostics pass, and the real timer stack test reaches 222 bytes peak with 37 IRQ checks and 75 restores. Full serial regression launched on the clean archived tree; results will be written to benchmarks/m2b-full-regressions.json and must be reviewed before further release work.

Final resident headroom 4,015 bytes (1,904 fixed, 2,111 mapped), service-bank free 8,290 bytes. Factory payload archive 149,289 bytes vs M1b 136,200. RAM remains 32 KiB. Final packed benchmarks: 213,145 / 151,429 / 55,125 instructions (ring / cycle / nap), 88 / 26 / 20 / 11 frames (boot / ring / cycle / nap). M1b baseline 170,807 / 148,780 / 47,898 instructions; 84 / 21 / 20 / 10 frames. The optimized buffered loader costs 54 mapped ROM bytes but cuts boot from 107 to 88 frames, and avoids the previous relocation-heavy SRAM timeout.
