# Hardware diagnostics (0.6.5)

The standalone `gbunix-hwtest.gbc` auto-runs twelve PASS/FAIL/SKIP checks on the actual kernel. Copy only the ROM to the flashcart. No save file is required. **Destructive diagnostic:** every boot resets GBUFS metadata in the diagnostic ROM's save, then writes and verifies every one of the 240 data blocks (120,960 bytes). Do not give it the same battery-save basename as another ROM. No user files are needed. The storage test can take noticeably longer than boot.

The first ten checks are automatic: ROM bank boundary reads and bounds, factory VFS and read-only checks, proc access, null/zero drivers, descriptor limits, workspace lease and bounds, task spawn/IPC/wait, timer sleep, inline/promoted/chained storage, all data blocks including exhaustion/reclamation. At the palette screen, A confirms the display looks correct, B marks it failed, START skips. Then press all eight joypad buttons, START last. The final dashboard reports PASS/FAIL/SKIP totals. B returns to shell. Reboot for a clean rerun.

These checks do not cover every driver or code path. No IR peer, link accessory, audio driver, persistent save across power loss, physical battery integrity, standalone five-bank allocation or general graphics API verification. The automatic storage test checks logical blocks through the real GBUFS implementation, not every raw SRAM byte. A crash/hang is not a PASS; note the last completed row. Emulator validation: PyBoy 2.9.0, blank save, 10 automatic and 2 simulated interactive passes. Physical test pending.

[Emulator screenshot](screenshots/hwtest/results.png).

Rebuild from the 0.6.5 source tree with `python3 tools/build_hwtest.py --sdcc /path/to/sdcc`. This builds in a temporary copy and leaves the regular release ROM and source assets untouched.
