# Integrated TanuX self-test (Game Boy)

This page covers the Game Boy `hwtest`. Section headings name the version that introduced each check. The PC edition's on-machine `hwtest` is planned (PC milestone P4c2d) and will be documented under [x86/docs](../x86/docs/).

See also the [v0.7.1 save-based qualification kit](HARDWARE-QUALIFICATION.md). Run the full-pool tests on a separate blank save.

## Background from 0.6.7

Boot the normal ROM, type hwtest. No separate ROM or supplied save required. 11 automatic and two interactive checks. 0.6.6 reported GBUFS data and SRAM banks as FAIL on a physical GBC using a Game Boy Pro Max flashcart. Both previously used the same full-pool worker result; cause is not established.

0.6.7 separates the storage diagnostics:

- GBUFS data: independent 47-byte inline create, truncate, write, seek, read, EOF, close and allocation count checks.
- SRAM banks: direct MBC5 mapper probe, bypassing GBUFS. Saves/restores two sample bytes per bank (BDFF and BFFF), writes distinguishable patterns to all sixteen banks before reading back, restores bank zero. No kernel calls or scheduler yields while a nonzero SRAM bank is selected. This detects bank aliasing but is not an exhaustive raw memory test.
- Full pool: only runs if both preceding checks pass and no blocks/scratch chains are allocated. Tests inline promotion, 240 block writes/reads, data patterns, EOF/seek, exhaustion and reclamation. Leaves two allocated empty scratch chains. On occupied storage, reports SKIP; use a fresh disposable save for a full run.

The app uses /home/hwtest.i, /home/hwtest.a, /home/hwtest.b and /home/hwtest.x; their contents may be overwritten. At the palette screen press A to confirm, B to mark failed, START to skip. Then press all eight buttons, START last. The final screen shows F:xx R:xx P:xx S:xx. Photograph or transcribe these hexadecimal values. B returns to the shell.

## Failure codes

| Field | Code | Meaning |
|---|---|---|
| F | 00 | Inline filesystem passed |
| F | E1/E2/E3/E4/E5/E6/E7/E8/E9 | Create/truncate/write/seek/read/data mismatch/EOF/close/allocation count |
| R | 00 | All 16 SRAM banks distinct at both probe addresses |
| R | 10–1F / 20–2F / 30–3F | Low-address pattern / high-address pattern / restoration mismatch, low nibble is bank |
| R | 41–4F | Bank zero read a different bank's tag; low nibble is observed bank. 48 suggests 8-bank mirroring, 4C 4-bank mirroring, 4F 1-bank mirroring; not proof of physical capacity |
| P | 00 | Full pool passed |
| P | 11–1F / 21–2F / 31–3F | Short write / short read / data mismatch, low nibble is expected logical SRAM bank |
| P | E1–EC | Create/close/count/open/EOF or seek/close/exhaustion file create/exhaustion/truncate open/truncate count/second truncate open/second truncate count |
| P | FD | Skipped because inline or mapper test failed |
| P | FE | Skipped because pool occupied or scratch chains exist |
| Any | FF | Helper launch/wait failed |
| S | 00–0D | Count of skipped checks |

The direct probe bypasses filesystem allocation to isolate hardware mapping. A failed raw probe can still be caused by flashcart firmware or incorrect emulation of mapper writes; do not infer physical chip size without further testing. Normal boot path unchanged. Physical persistence, IR, audio, publication recovery and all possible code paths are not covered. A hang is not a PASS.

Rebuild with python3 tools/build_hwtest.py --sdcc /path/to/sdcc, then python3 build.py. test_sram_probe.py injects 16/8/4/1-bank mapper masks in the instruction harness; test_hwtest.py drives the normal ROM through PyBoy with no save and repeats on occupied storage.

## Detailed storage trace in 0.6.8

Run `storcheck` if GBUFS or SRAM fails. This is a native app in the normal ROM; see [storage trace guide](STORAGE-TRACE.md).

## 0.6.9 adaptive capacity

Both diagnostics now test the negotiated geometry rather than treating unavailable banks as faults. storcheck shows the bank count in hex and -- for unavailable banks. The pool test fills every available block, leaving one empty chain for capacities up to 130 blocks or two for the full geometry. A zero-block geometry skips the full pool test. Run on fresh storage; see [SRAM geometry](SRAM-GEOMETRY.md).
