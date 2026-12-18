# Storage trace (0.6.8)

Boot the standard ROM with a fresh disposable save, then enter storcheck. No second ROM, PC, serial accessory or supplied save is required. Run bgstop first if background processes are active. This is targeted application-level tracing, not a global kernel log.

Wait for GB/UNIX SRAM TRACE. Photograph the complete screen; press A or Right to switch to GB/UNIX FS TRACE, photograph that too. B exits. All report data lives in volatile WRAM and is lost when exiting/resetting, independent of whether cartridge SRAM works.

## Page 1: SRAM mapping

The two sample addresses BDFF and BFFF are tested in each of sixteen MBC5 RAM banks. All distinct tags are written before any readback: expected 50–5F at BDFF, A0–AF at BFFF. Each pair of rows shows banks 0–7 then 8–F, two hex digits per bank. The original sampled bytes are saved and restored. The first mismatch reports selected BANK, mapped ADDR, EXP and GOT; RESTORE separately reports restoration verification. If no mismatch, the failure detail fields are zero. A pass at two addresses is not an exhaustive raw SRAM test.

Example: BANK 00 ADDR BDFF EXP 50 GOT 58 indicates bank zero returned bank eight's tag, consistent with aliasing. It does not identify physical chip capacity with certainty.

## Page 2: GBUFS trace

Inline reports 47-byte create/truncate/write/seek/read/compare/EOF/close/allocation-count check. Pool checks the complete 240-block allocation, readback, exhaustion and reclamation on empty storage, only if inline and raw probes pass. Pool skips if the existing block pool is occupied or scratch chain names exist, or a prerequisite fails. No automatic save wipe. Use a fresh save for a full run.

OP reports the first failed operation; FILE is 00 for trace.a (or trace.i for inline), 01 for trace.b. BLK is the intended one-based allocation block on a fresh volume, BANK is the corresponding logical SRAM bank. OFFSET is the byte position within that file, at the start of a failing I/O call or exact byte for a comparison failure. EXPECTED and ACTUAL are four-digit hexadecimal bytes or return values (FFFF = -1). For create/open failure EXPECTED 0000 is a success sentinel, not a required FD number. USED BLOCKS is the live allocation count, hex. Zero detail fields mean no failing operation. For exhaustion/reclamation phases the block and offset are last tested context, not a precise physical location. Files trace.i, trace.a, trace.b, trace.x are scratch files; full pool writes 120,960 bytes and leaves two empty allocated chains. Reports do not depend on SRAM. A hang is not a PASS; report the last visible screen.

The native helper tracepool is launched by storcheck, communicating via a nine-byte IPC record, not intended to be run directly. No general syscall ring buffer, crash capture, persistent log or remote export yet. Physical failure root cause remains unresolved.

Build with python3 tools/build_hwtest.py --sdcc /path/to/sdcc then python3 build.py. test_storcheck.py validates both report pages on the final normal ROM in PyBoy and checks exact mismatch detail with mirrored SRAM in the instruction harness.

## 0.6.9 adaptive capacity

Both diagnostics now test the negotiated geometry rather than treating unavailable banks as faults. storcheck shows the bank count in hex and -- for unavailable banks. The pool test fills every available block, leaving one empty chain for capacities up to 130 blocks or two for the full geometry. A zero-block geometry skips the full pool test. Run on fresh storage; see [SRAM geometry](SRAM-GEOMETRY.md).
