# Regression tests

## Current way to run tests (TanuX 0.7.4.x)

Use the tiered runner described in [TESTING](../docs/TESTING.md):

```sh
python3 -m tools.test_profiles                       # quick: reference, ABI gate, state, compact (~3 s, no SDCC)
python3 -m tools.test_profiles gbui --sdcc PATH        # one focused area (see --list)
python3 -m tools.test_profiles full --sdcc PATH --prepare   # full suite, release gates
make -C x86 test                                       # the PC edition, headless in QEMU
```

`python3 -m tools.test_profiles --list` shows every profile and its modules. The sections below record how individual tests were added; the version in a heading is the release that introduced that test, not the current version.

## Test notes by release

Run python3 -m tests.test_compact against the tracked 0.6.5.8.2.6 ROM and the current build. It exercises all 64 stable directory IDs, actual old-kernel cover activation and current boot, malformed records and console output equivalence. tests.test_services also forces timer interrupts during message output and eviction.

Run from the repository root with Python 3:

```sh
python3 build.py
python3 -m tools.make_demo_save
python3 -m tests.test
python3 -m tests.test_terminal
python3 -m tests.test_pyboy
```

PyBoy tests need PyBoy; screenshot capture additionally needs Pillow.
SDCC-dependent suites require a compatible compiler (some take its path as an argument).
Tests are executable modules, not a pytest-discovery suite: several have top-level
assertions or share helpers. Keep new tests here and run them from the root.
Historical results are in [TEST-RESULTS.txt](../docs/TEST-RESULTS.txt).

Use `python -m tools.test_profiles [PROFILE] [--sdcc PATH]` to run an explicit, serial
tier (quick by default; full only at boundaries). See [tiered validation](../docs/TESTING.md).

## System-call ABI 6

`tests.test_abi_gate` (no SDCC), `tests.test_abi_gate_native <sdcc>` and
`tests.test_abi_gate_pyboy <sdcc>`: registry vs ROM, the numbered gate, ENOSYS,
`sys_abi`, blocking `sig_wait`, IRQs and preemption, both profiles. Shared programs
are in `tests/abi_sources.py`. See [ABI expansion](../docs/ABI-EXPANSION.md).

## Init and automatic shell startup (0.6.5.6)

Run `python -m tests.test_init /path/to/sdcc` for the instruction-level boot supervisor tests and `python -m tests.test_init_pyboy` with PyBoy installed for real joypad, battery-save and both cartridge profile boot tests. `tests.test_gsh_pyboy` exercises the automatic G-Shell path. Recovery-specific tests hold B at boot; the CPU harness boot() intentionally does the same. For normal startup, step the CPU directly to stdin_poll (or main for expected recovery).

## Console session (0.6.5.7)

Run python -m tests.test_console_session and python -m tests.test_console_session_pyboy (PyBoy). The former checks ring and history boundaries, context memory and child exclusion; the latter uses real joypad chords, draft recall and suffix editing, output wrap and clear. Physical testing remains a gate before graphics.

## Dynamic workspace (0.6.5.8)
Run python -m tests.test_resources /path/to/sdcc for compiled allocation/exhaustion, live-data preservation across failed spawn, ownership, multiple leases, and cleanup tests in the instruction harness and PyBoy. Run tests.test_hwtest for the integrated cartridge self-test.

## 0.6.5.8.1
Run tests.test_gbtop_pyboy, tests.test_pyboy and tests.test_lifecycle /path/to/sdcc. GBTop screenshot uses the existing raw-frame PNG encoder.

## 0.6.5.8.2
Run tests.test_supervision /path/to/sdcc and tests.test_gbtop_pyboy for generation, kernel permissions, retained sibling status, launch failure, cancellation, and successful native execution with arguments.

## Maintenance 0.6.5.8.2.1

Run python -m tests.test_maintenance for direct ABI query/state/permission matrix, exact mapped-bank clear and deep/shallow stack canaries. tests.test_gbtop_pyboy verifies background progress at idle prompt and typed draft preservation. Raw frame PNG captures work without Pillow.

## Maintenance 0.6.5.8.2.2

Run tests.test_editor and tests.test_editor_pyboy for writable record boundaries, save/cancel and capacity failures. Run tools.benchmark_editor alongside the maintenance benchmarks for editor-specific instruction and observed stack comparisons.

## Maintenance 0.6.5.8.2.3

Run `python -m tests.test_services` and `python -m tests.test_services_pyboy`: fixed thunk and both MBC5 registers, SDCC arguments and error paths, WRAM/SRAM restoration, symbolic bank-boundary validation, and timer interrupts during mapped services. Run the full executable-module regression suite serially with the SDCC path where required, plus both maintenance benchmarks against 0.6.5.8.2.2. Run `python -m tools.verify_reference` for the current ABI table and factory catalog. See [banked-service design](../docs/KERNEL-SERVICES.md).

## Stack safety

Run python -m tests.test_stack and python -m tests.test_stack_pyboy. The paired native workload alternates 96 and 3 pushed words across nested yield/sleep calls. Fault cases cover damaged pointer, return address, saved frame and guard bytes, recovery file reads and the IRQ threshold. Use python -m tools.stack_audit /path/to/sdcc to inventory explicit compiler stack adjustments. See [audit](../docs/STACK-SAFETY.md).

## Scheduler robustness and process identity (v0.6.5.8.2.5)

Run `python -m tests.test_scheduler /path/to/sdcc` for independently compiled native task trees, identity retention/reuse, rollover simulation, descriptor and mailbox cleanup, workspace release, blocked waits, recovery-shell attachments, forced timer interleavings, scheduler metadata faults and IRQ exclusion. Run `python -m tests.test_scheduler_pyboy` for real CGB timer and joypad emergency-break behavior in standalone and G-Shell-launched infinite loops. `tests.test_gbtop_pyboy` additionally tests stale generation confirmation. The scheduler release contained 59 executable modules.

## Slice 5

Slice 5 contained 62 executable modules. Run tests.test_replace for every save and replay boundary in nine transaction scenarios. Run tests.test_durability for journal corruption, probe boundaries and all supported SRAM geometries. Run tests.test_replace_pyboy for real CGB boots from interrupted writes under both headers. The editor tests include exact conflict checking, high record IDs, input synchronization, promotion, maximum text and capacity failures. tests.test_services injects IRQs through the new banked path. See [measurements and assumptions](../docs/DURABILITY.md).

## Supervised handoff in 0.6.5.8.3

Run python -m tests.test_handoff /path/to/sdcc to compile alternate native leaders and permission probes. It tests full-group cancellation, repeated reload, pre-ready reset, invalid images, session scope, path bounds and unattended loop recovery. tests.test_gbtop_pyboy exercises cancellation and a real restart from the monitor. Run python -m tools.benchmark_handoff for both cartridge headers and instruction counts. See the [engineering report](../docs/SHELL-HANDOFF.md).

## Scripts and streams in 0.6.5.9

Run python -m tests.test_streams /path/to/sdcc for byte fidelity, blocking, lifecycle and parser tests. Run python -m tests.test_streams_pyboy to type commands on the joypad keyboard under both SRAM headers and inspect the saved bytes. Run python -m tools.benchmark_streams to measure instructions, context traffic, pipe waits and PyBoy frames. See [results](../docs/STREAM-RESULTS.md).

## Hardware readiness in 0.6.5.9.1

Run the following from the source root after building the ROMs and saves.

```sh
python3 -m tools.qualify --build
python3 -m tools.package_qualification
python3 -m tests.test_relax
python3 -m tests.test_lookup
python3 -m tests.test_qualification 12
```

The optional integer selects complete QA and reboot cycles per profile. The default is two. Each cycle creates fresh PyBoy instances while retaining the battery image. The test checks child release, blocking, persisted content, stable allocated block counts and the standalone reader against intact and damaged saves. The directory test fills all 112 slots. The branch test checks signed JR boundaries and absolute relocations. See the [handheld procedure](../docs/HARDWARE-QUALIFICATION.md).

## Graphics in 0.7.0

Run `python -m tests.test_graphics`, `python -m tests.test_graphics_pyboy /path/to/sdcc` and `python -m tools.benchmark_graphics`. The ABI probe injects busy STAT reads and checks writes and ownership. PyBoy draws through actual joypad presses on both header profiles, checks the four encoded tiles, captures LCD frames, launches the text apps, reboots the saved cartridge, exercises discard and rejects a malformed file. A compiled child deliberately returns without restoring the text map. See [graphics results](../docs/GRAPHICS-RESULTS.md).

Run `python -m tests.test_paint_storage` to exercise an intervening create, a full block pool and conditional replacement of an existing picture. The PyBoy graphics module also tests recovery from a spinning native canvas owner using the emergency chord.

## Desk in 0.7.1

The graphics ABI probe checks held input, invalid coordinates, OAM write timing, owner rejection and pointer teardown. The PyBoy module drives Desk with real directional presses and inspects the object hotspot. It verifies that B stays on Desk, holding A across a menu cannot exit, and a fresh click on System → Exit to shell returns to G-Shell. Use `python -m tools.benchmark_graphics` for the [pointer timings](../docs/DESK.md).

## Consolidation 0.7.2.1

Run `python -m tests.test_factory_recovery` and `python -m tests.test_init_pyboy` for verified factory boot, writable shadow rejection, private SAFE recovery entry, damaged archive rejection, journal write refusal, restore and exit, bounded cat, local install and PATH in both shells. `python -m tools.benchmark_syscall_dispatch` measures a separate dispatch fixture; it does not change the ABI. See [consolidation](../docs/CONSOLIDATION.md).

## GBUFS overlay foundation (0.7.2.1)

Run python -m tests.test_overlay_foundation and python -m tests.test_overlay_pyboy for original factory traversal, canonical first-shadow publication, 76 publication interruption snapshots, 11 logical reset boundaries, installer validation and explicit recovery on both save geometries. Run python -m tools.benchmark_overlay --output results.json to reproduce first-shadow copy and reset instruction/context measurements. The terminal test also verifies IE, IF and mapper preservation during LCD row rendering.

## Ordinary GBUFS overlay lifecycle (0.7.2.2)

Run python -m tests.test_overlay_lifecycle for all A8 write/redo cut snapshots including multi-block copy-up, masks, directory binding/removal, stable CWD, full-pool truncate, collision and descriptor rejection. Run python -m tests.test_overlay_lifecycle_pyboy for native G-Shell mutation, installer, factory view and reset on each SRAM profile. test_services forces interrupts inside the four new banked diagnostic leaves. Measure with python -m tools.benchmark_overlay_lifecycle 0.7.2.1 0.7.2.2 --output results.json as well as the normal maintenance/frame/editor/stack tools.

## Recovery consolidation (0.7.2.3)

Run tests.test_inline_atomic for ordinary inline writes, 243 byte cuts, 119 repeat replay cuts, malformed marker and record rejection, full-pool write, and resident directory redo. tests.test_history and tests.test_covers test A9 cover redo, corrupt history rejection and interrupted reset. tests.test_recovery_native and tests.test_recovery_native_pyboy cover automatic failure recovery, bounded mutation, /rom protection, confirmation and non-destructive reboot; the latter uses actual CGB on both SRAM headers. tools.benchmark_recovery_consolidation compares raw writes, diagnostic commands, automatic recovery and redirected command frames.

## Unified input (0.7.2.5)

Run tests.test_input_events for raw ABI validation, shared sampling, normalization, invalid buffer/owner handling and handoff; tests.test_input_events_pyboy with the SDCC path builds an independent client and drives real joypad events on both profiles. Existing graphics, terminal and readline tests exercise compatibility paths.

## Chained durability (0.7.2.4)

Run tests.test_blockredo for every byte cut of promotion, existing-block updates, in-block extension and cross-block append/overwrite; includes malformed checksummed redo, unrelated payload corruption, repeat replay, full pool and large chains. tests.test_blockredo_pyboy boots the real ROM from interrupted AB/AC across both SRAM headers. tests.test_coverredo and tests.test_coverredo_pyboy test AD/AE stage/discard, allocation, reclaim, active visibility, descriptor lifetime and reboot. tests.test_ir_redo interrupts the actual digital loopback receive writes. tests.test_services forces timer IRQs during the new bank-15 leaves. Run python -m tools.benchmark_blockredo 0.7.2.3 0.7.2.4 --output results.json for instruction, SRAM-store, stack, context and real CGB frame comparisons.


## GBUI native desktop toolkit (0.7.4)

Run tests.test_gbui_pyboy /path/to/sdcc for two actual cartridge profiles:
native nested CWD protection, modal isolation and cancellation, creation,
rename, delete, staged copy and collisions, GBP1 Paint association,
read-only originals, standalone GBUI menus and unified text prompts.
Run tests.test_gbui_copy_fail_pyboy for both profiles with exactly one
free block: partial stage write must be reclaimed, original source
unchanged, no destination, and clean allocation check. Run
tests.test_desk_edit_pyboy for the desktop round trip on both profiles:
G-Shell, Desk, Places > Home, Files, preview, Edit, save, back to Files,
Desk and System > Exit to shell with the edit persisted; with no free
blocks (128 KiB) Files must say Not saved and the file stays unchanged.
Run tests.test_desk_notes_pyboy for Desk > Apps > Notes (the graphical
editor /usr/bin/notes since 0.7.5) on both profiles: create
/home/notes.txt by typing with the picker, File > Save, B+Start close,
back in Desk with the pointer unmoved and Notes saved in the status bar,
reopen showing the saved text, close unchanged (no notice), System > Exit
to shell with the file persisted; with a 47-byte notes.txt and no free
blocks, Notes shows Not saved, Close asks Discard changes?, Discard
returns to Desk with Notes not saved and the file stays unchanged.
Run tests.test_notes_pyboy for the Notes editor itself on both profiles:
open, type a word, move the cursor, delete, save, reopen and verify the
bytes; the unsaved-changes dialog on Close; and text-mode edit from
G-Shell still working. tests.test_graphics_pyboy opens Notes from its
Desk icon and closes it unchanged back to the same Desk.
Run tests.test_files_notes_pyboy for Notes opened from Files and the File
menu's other entries on both profiles, with /home/note.txt "abc" and
/home/keep.txt "keep": the preview's row-14 Notes button opens
/usr/bin/notes on note.txt; one typed letter, File > Save and B+Start
bring Files back with Saved on row 16. Reopened with a new change, File >
Save as /home/keep.txt is refused (Not saved, keep.txt untouched, still
the note.txt window with the * marker) and Save as /home/new.txt creates
the file with the buffer bytes, renames the window and leaves note.txt
unchanged (no Saved in Files). Reopened again with a change, File >
Revert asks Discard changes?; B cancels with the change kept, Discard
restores the saved text with no marker. SRAM afterwards: note.txt
"aabc", new.txt "aaabc", keep.txt "keep".
Run tests.test_files_save_pyboy for Files edit feedback on both
profiles: after Edit saves a change, Files is back at /home with Saved on
the status row (no modal); Refresh clears it; an identical save and a
B+Start cancel show nothing; Close > Desk > System > Exit to shell with
the file persisted. With a 47-byte file and no free blocks, Files still
shows the Not saved modal, no Saved line, and the file stays unchanged.
Run tests.test_desk_controls_pyboy for the desktop controls contract on
both profiles: B stays on the bare desktop and closes About Desk; Files
B goes up (and stops at /); preview and File tools return to Files on B
and Close; the Unable to open notice (edit refuses a 201-byte file) is
dismissed by its Close and by B; Files Cancel returns to Desk; Paint
Start then B quits without saving; System > Exit to shell.
Run tests.test_gbui_area_pyboy /path/to/sdcc for GBUI geometry: the
unchanged library files draw into a 20 x 18 and a 30 x 24 area with a
gfx_area that is not constant (instruction harness); then guidemo on both
profiles keeps its exact title row, Close edge and dialog OK edges.
Run tests.test_desk_panels_pyboy /path/to/sdcc for Desk's layout: the
unchanged desk.c draws into a 20 x 18 and a 26 x 20 area (instruction
harness: panels, wallpaper, Tasks and About hit boxes, notice), curses.h
runs at two screen sizes, and on both profiles the lower panel shows page
1/1 while two background jobs run.
Run tests.test_desk_paint_pyboy for Desk > Apps > Paint on both
profiles: with paint.gfx absent, one ink pixel and Start then A make Desk
say Picture saved (pointer unmoved) and write a 68-byte GBP1 file with
that pixel; a changed picture quit with Start then B and an unchanged
save each show nothing; with every block allocated the Save failed
footer appears, Start then B quits, no notice and no file; a malformed
68-byte paint.gfx makes Paint exit 2 and Desk say Picture not saved.
Run tests.test_files_paint_pyboy for Paint launched from Files on both
profiles: a seeded 68-byte GBP1 /home/pic.gfx previews as GBP1 icon with
a Paint button; one ink pixel and Start then A bring Files back at /home
with Saved on row 16 (Refresh clears it); a changed picture quit with
Start then B and an unchanged save show nothing; Edit of note.txt in the
same session still shows Saved. With every block allocated the overwrite
still saves (bounded replacement reuses the old block), so there is no
Save failed case for an existing file; the test asserts that it saves.
Run existing
tests.test_gui_pyboy for the original native browser workflows and
independent picker. The expanded tests.test_overlay_lifecycle exercises
saved CWDs, unstarted peers, redirected-output guard, new spill flag and
byte-cut replay; tests.test_durability checks both SRAM probe locations
with the entire pool allocated and the last factory overlay flag set.
Use tools.benchmark_desktop 0.7.3 0.7.4 --baseline-modern --gbui --output
PATH for matched native pointer interactions (three actual PyBoy repeats).
See [measured results](../docs/GBUI-RESULTS-0.7.4.md).

V11 M1a startup contract: `python -m tests.test_startup_args /path/to/sdcc` covers the gb_startup_arg service directly: selectors, D000–DFDA buffer bounds, PID/slot/mask states and the equivalence table against the old header predicate. It then compares programs built with the old and new SDK startup headers in recovery standalone, recovery bg job, attached foreground, leader child, prelinked peer and sh script contexts, plus the yield-then-sibling-spawn hazard. Without SDCC only the direct part runs. `python -m tests.test_startup_args_pyboy` repeats every shipped launch context on the real CGB emulator. `tools.benchmark_startup_args SDCC BASELINE_DIR` records before/after instruction counts. See [M1a](../docs/M1A-STARTUP-ARGS.md). The inventory test (`tests.test_memory_inventory`) checks `tools.memory_inventory.CURRENT_REPORT` against apps/. Run PyBoy modules with `OPENBLAS_NUM_THREADS=1` where the per-user thread limit is tight.

V11 M1b process table: tests read process state through `tests/proctable_view.Table`, which takes every address from the generated `kernel/proctable.py` layout. No test hardcodes a descriptor or slot address. `python -m tests.test_five_resident /path/to/sdcc` runs five independently compiled resident processes (leader, four workers, a blocked parent and a grandchild). It audits table invariants at every proc_yield and checks distinct mutable state, workspace-lease contention, nonconsecutive and reissued PIDs, stale generation kill and wait, orphan cleanup, terminal restore and full cleanup. `python -m tests.test_gbtop_pyboy /path/to/sdcc` drives GBTop with G-Shell and three topworkers resident on the CGB emulator. It covers cursor, paging, zombie rows, stale confirmation and kill, and saves screenshots to docs/screenshots/v11-m1b/. See [M1b](../docs/M1B-PROCESS-TABLE.md).

## V11 M2c3 pinned contexts

Run `python -m tests.test_pinned_contexts` (no compiler needed) for the emitted pinned-page save/restore/release code: nine alternating shallow/deep pages, first/last descriptors, unchanged/grow/shrink, SPL/header/checksum/descriptor corruption before copy or resume, stale-context clearing and neighbour isolation. It replaces `test_packed_contexts`. Measurements: `python -m tools.benchmark_m2c3 SDCC M2B_TREE M2C2_TREE`.
