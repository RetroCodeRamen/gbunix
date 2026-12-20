# Adaptive cartridge SRAM (0.6.9)

Physical 0.6.8 storcheck results from the Game Boy Pro Max showed bank 00 at A00F returned 5C instead of 50, with tags repeating every four banks at both sample addresses. This is consistent with four distinct SRAM banks exposed to the CPU. It does not establish the size of the physical SRAM chip or the reason for the mirroring.

The current kernel probes BDFF and BFFF. The former A00F address was inside block payloads in data banks. A reset before restoration could change user data. Both current locations are reserved in metadata and land at byte 511 of data blocks. Since 0.7.4, flag indices 127 onward spill into BDD6–BDFE so BFFF never becomes a live visibility flag. See [fault tests](DURABILITY.md).

0.6.9 checks two addresses in all 16 logical banks at boot, using distinct tags and restoring the originals. Both probes must agree on a supported mirror pattern (1, 4, 8 or 16 banks). It halts on unsupported mapping or restore failure. The header caps the capacity of the optional 32 KiB profile at four banks. Detected capacity is cached in fixed WRAM; no repeated probing in normal filesystem I/O. Allocation, load/free, chain traversal, overlay journal validation, publication recovery, live counts, GBTop and diagnostics use the capacity. GBUFS metadata remains in bank zero. Full 128 KiB geometry retains its existing zero marker; smaller geometries store the exclusive block-ID limit in metadata byte 6. Mismatch refuses mount. Use a fresh disposable save.

| SRAM | Banks | Data blocks | Payload |
|---|---:|---:|---:|
| 8 KiB | 1 | 0 | inline files only |
| 32 KiB | 4 | 48 | 24,192 B |
| 64 KiB | 8 | 112 | 56,448 B |
| 128 KiB | 16 | 240 | 120,960 B |

The ordinary file limit remains 65,520 bytes, additionally constrained by available blocks. No capacity-dependent layout rewrite, no per-I/O detection, and no measured throughput claim.

Default dist/gbunix-0.6.9.gbc declares 128 KiB and adapts down. dist/gbunix-0.6.9-32k.gbc declares 32 KiB, and otherwise differs only in header/checksums. Both boot the normal OS. The latter is an option for flashcart firmware that sizes its save export from the header. The optional demo/full saves are for the full geometry only. Run df and storcheck (fresh save), then power cycle and verify a file. For independent hwtest full-pool results use a separate fresh save, since the tests leave scratch allocations. Physical persistence and capacity still need retesting. Sample probe is not exhaustive; no arbitrary mapper geometry support.

Tests: actual kernel with injected 1/4/8/16-bank mirroring, all allocations then ENOSPC without out-of-range bank selections, inline persistence across reboot and geometry mismatch refusal. The explicit 32 KiB header ROM passed PyBoy storcheck raw and full 48-block checks with a 32 KiB save. Default 128 KiB profile passed integrated hwtest and storage trace. See TEST-RESULTS.txt.
