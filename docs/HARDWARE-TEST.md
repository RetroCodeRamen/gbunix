# Integrated GB/UNIX self-test (0.6.6)

Boot the regular GB/UNIX ROM and enter `hwtest` at the shell. No second ROM, supplied save or special boot path is needed. The app and its two native helpers reside in the standard immutable /usr/bin archive. The actual kernel, loader, filesystem, scheduler and device calls are under test.

The dashboard reports PASS/FAIL/SKIP for twelve checks. Ten are automatic: ROM bank boundaries/bounds and known header/archive bytes, factory VFS/read-only checks, proc access, null/zero devices, descriptor limits, workspace lease/bounds, task spawn/IPC/wait, timer sleep, GBUFS inline storage and full-pool data allocation/exhaustion/reclamation. At the palette screen, press A if correct, B if incorrect, START to skip. Then press all eight joypad buttons, START last; B exits the final dashboard.

For a full SRAM test, begin with a fresh save (the normal ROM initializes its own). The test writes and verifies 120,960 block payload bytes and leaves two allocated empty scratch chains after truncation. It uses /home/hwtest.i, /home/hwtest.a, /home/hwtest.b and /home/hwtest.x. These names are reserved for diagnostics and their contents may be overwritten. If storage is occupied or scratch chain files already exist, the inline smoke test still runs but the full-pool row is SKIP. To rerun full capacity, delete the disposable save or remove the scratch files (and other allocated data) from the shell. Normal boot does not wipe storage. Run bgstop first if persistent tasks are running.

The goal is to test GB/UNIX, not certify the Game Boy. The LCD and joypad checks exercise the OS display/input APIs with manual confirmation. No test for every path, raw SRAM byte, IR peer, link accessory, audio driver, power-cycle persistence, standalone five-bank allocation, publication recovery or general graphics API. Hangs are failures, not PASS; record the last completed row.

[Actual emulator screenshot](screenshots/0.6.6/hwtest.png).

Build diagnostics with `python3 tools/build_hwtest.py --sdcc /path/to/sdcc`, then `python3 build.py`. They are also included by c_sdk/build_sdcc_apps.py. test_hwtest.py runs the normal ROM with no supplied save, launches via joypad shell input, verifies full and occupied-pool outcomes and normal app execution afterward. The historical separate diagnostic ROM is superseded by this integrated app.
