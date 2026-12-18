# Resident ROM optimization in v0.6.5.8.2.7

The preceding kernel had 157 free resident bytes and a largest fixed gap of 77 bytes. This release recovers 4,844 resident bytes. The largest fixed gap is now 1,521 bytes at 2A0F–2FFF, with a further 468 bytes at 3E2C–3FFF and four bytes after the jump table. The mapped gap is contiguous at 7440–7FFF.

| Bytes | 2.6 | 2.7 | Change |
|---|---:|---:|---:|
| Bank 0 free after header | 99 | 1,993 | +1,894 |
| Bank 1 free | 58 | 3,008 | +2,950 |
| Resident free | 157 | 5,001 | +4,844 |
| Immutable directory | 4,096 | 1,730 | −2,366 |
| Service bank 15 free | 15,264 | 12,856 | −2,408 |
| Net free across the three banks | 15,421 | 17,857 | +2,436 |
| Cartridge / WRAM | 262,144 / 32,768 | 262,144 / 32,768 | 0 |
| Factory archive payload | 108,656 | 108,656 | 0 |

## Layout and compatibility

The old 64-byte stride reserved 48 bytes of inline text even for directories. Bank 1 now starts with 64 consecutive 16-byte entries. Each has a 12-byte NUL-padded name, little-endian pointer, parent and kind. A body holds the two-byte handler and terminated text. Directories and generated views share a zero body. The private record routine returns HL at the name and DE at the parent offset, preserving BC. SRAM and synthesized factory entries still use offset 62. The offline checker validates and expands the packed view. No file IDs, GBUFS 10 records, journal or GBX 4 contracts changed. Existing covers depend on unchanged base text. The version file changes on every release.

Removed unused built-in name duplicates and packed fixed routines up to the existing ABI boundary. The build still rejects overlaps. The 84 public jumps and all factory payloads are unchanged in function and order. See the [service contract](KERNEL-SERVICES.md) for the 70 relocated messages. The 256-byte shared stack includes four guard and six interrupt bytes. The 246-byte ordinary budget, 218-byte harness peak and 222-byte adversarial PyBoy sample are unchanged. These samples cannot bound arbitrary native programs.

## Matched measurements

| Workload | SM83 instructions 2.6 → 2.7 | PyBoy frames 2.6 → 2.7 |
|---|---:|---:|
| Boot to input | — | 91 → 91 |
| G-Shell pwd | 8,428 → 8,427 | 4 → 4 |
| ls /home | 14,720 → 14,588 | 5 → 5 |
| ls /usr/bin | 253,548 → 253,439 | 41 → 40–41 |
| sdhello in G-Shell | 55,241 → 55,087 | 11 → 11 |
| GBTop first draw | 140,301 → 140,180 | 22 → 22 |
| procdemo in recovery | 115,705 → 115,485 | 18 → 18 |
| Editor 199-byte save | 248,805 → 248,335 | 7 → 7 |
| Recovery help4 | 16,662 → 16,622 | — |

A full help4 adds four ROM mapper writes and raises peak depth from 14 to 16 bytes. Patch status emits two banked fragments and adds eight writes. All six recovery outputs match. Snapshot writes/reads stay at 68/68 for procdemo and 37/37 for G-Shell sdhello. GBTop refresh intervals were 19–20 then 19 frames. Worker dispatch counts remained seven idle and eight while editing per 180 frames. Quantized frames show little change. No physical speed claim.

The [benchmarks](benchmarks/) include instruction, editor, replacement, recovery and frame data under maintenance-0.6.5.8.2.7, and the SDCC stack audit. See [validation](TEST-RESULTS.txt). Physical GBC testing is pending.
