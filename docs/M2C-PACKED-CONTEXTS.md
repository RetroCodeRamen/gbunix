# M2c checkpoint 1 — packed stack contexts

Baseline: M2b, commit 3ba6c8cf. This is an intermediate development branch,
not a qualified release. Native dispatch remains cooperative.

## Implementation

- Bank 6 stack records are packed in descriptor order. Empty descriptors
  allocate no record. Each nonempty record contains an SP mirror, rolling
  checksum and exactly 256-SP live stack bytes.
- Resize validates every existing SP and mirror before movement; growth
  shifts the tail backwards, shrink and release shift it forwards. No move
  is needed for unchanged lengths. Restore checks the saved checksum after
  copying with interrupts disabled, before resuming user execution.
- The resize/locate leaves use the existing extent/loader scratch only with
  IME off, mapped resident code and bank 6 selected. They do not push or call
  other routines. Release clears the record on every lifecycle path; group
  reset invalidates all records via the SP table.
- The eight-descriptor admission envelope is retained. Worst-case storage
  is 8 × 248 = 1,984 bytes inside the 2,048-byte reserved pool. Eight
  smallest legal records occupy 80 bytes. This does not yet increase
  admitted tasks or make the remaining reservation available as executable
  RAM. The fixed table and launch metadata still impose capacity limits.
- File Preview now recognizes GBX5 (with its 16-byte minimum header) as well
  as transitional GBX4. The factory binary is rebuilt.

## Measurements

Same GBX5 applications compiled once, tested on an archived M2b build and
this tree. Counts are SM83 instructions; frames are real PyBoy CGB frames.
Context traffic includes all reads/writes in bank 6 (not just live stacks).

| Metric | M2b | M2c checkpoint 1 |
|---|---:|---:|
| Ring instructions | 213,145 | 271,240 |
| Ring mean yield instructions | 1,385.6 | 1,963.7 |
| Ring bank 6 traffic | 8,926 | 9,552 |
| Spawn/collect instructions | 151,429 | 158,237 |
| Sleeper instructions | 55,125 | 56,825 |
| boot to gsh prompt | 88 | 88 |
| ring frames start to output | 26 | 33 |
| cycle frames start to output | 20 | 21 |
| nap frames start to output | 11 | 11 |
| fixed ROM free bytes | 1904 | 1904 |
| mapped ROM free bytes | 2111 | 1811 |


Packed records trade copy/scan overhead for storage flexibility. The benchmark
is a cost measurement, not a performance improvement claim. Before timed
preemption, use the next M2c checkpoint to evaluate a bounded indexed or
segregated pool, migrate cold descriptor metadata/history where appropriate,
and expand admission only where worst-case saves remain guaranteed. Establish
maximum dispatch latency with adversarial stack depths and churn.

## Qualification

The instruction-level stack roundtrip and corruption recovery test passes
(218-byte peak); the dedicated allocator test passes 200 seeded resizes,
all eight maximum records, all eight minimum records, release, locate and
mirror corruption before mutation. PyBoy stack peak 222 bytes, 48 timer checks and 95 restores; eight real
resident tasks on each SRAM profile; passive GBTop, desktop File Preview
(32/128 KiB), resource leases, five-resident lifecycle and native GBX
regressions all passed (seven targeted modules).
The inherited M2b full regression gate
is not green. Legacy assumptions and actual defects must be triaged, not
waived. No release tags or main changes are made here.

## Next gate

M2c-2: cold process metadata, capacity/admission and measured bounded context
cost; require all regressions and independent clean build before merging.
M2d: full AF/BC/DE/HL/SP/PC capture, fixed-bank IRQ scheduling and software
kernel boundaries, deferred dispatch in kernel-critical sections. M2e:
fairness, accounting and GBTop termination of a real non-yielding task.

Independent archived-source reproduction with the changed source overlaid:
both 256 KiB ROM profiles, symbols, kernel/process layouts, ROM manifest,
and separately recompiled fileview match byte-for-byte (7 artifacts).
SHA256 for the 128 KiB SRAM profile ROM:
`71a41f2017e21b1cdaac6efec44a8e7b94ff85bbe908601b219fe02f06addd95`.
32 KiB SRAM profile:
`29e3bc3276e47e2786efd777fd477cdb6604c5585f413fa11bbdf3fe1b2220a0`.
Full factory SDK rebuild and full M2c regression sweep remain qualification
requirements; this is not a release reproduction.
