# TanuX roadmap

TanuX (formerly GB/UNIX) has two editions, Game Boy Color and PC, with one shared version number. Published milestones are retained below; historical tags are immutable. Releases before 0.7.4 were Game Boy only. See [roadmap history](ROADMAP-HISTORY.md) for superseded milestones and rationale.

| Released | Scope | Status |
|---|---|---|
| 0.6.5.8.2.1 | Measured scheduler/loader/console optimization | Published |
| 0.6.5.8.2.2 | Editor correctness and documentation | Published |
| 0.6.5.8.2.3 | Banked kernel service architecture and actual relocation | Published |
| 0.6.5.8.2.4 | Stack guards and restore validation | Published |
| 0.6.5.8.2.5 | [Scheduler robustness and process identity](SCHEDULER.md) | Published |
| 0.6.5.8.2.6 | [Durable file replacement and fault injection](DURABILITY.md) | Published |
| 0.6.5.8.2.7 | [Resident ROM optimization](ROM-OPTIMIZATION.md) | Published |
| 0.6.5.8.3 | [Supervised G-Shell replacement and recovery](SHELL-HANDOFF.md) | Published |
| 0.6.5.9 | [G-Shell scripting, byte-stream pipes, redirection](STREAMS.md) | Published |
| 0.6.5.9.1 | [Hardware readiness and measured optimization](QUALIFICATION-RESULTS.md) | Published |
| Before 0.7 | Pre-graphics handheld test | Owner reported success, exact coverage unspecified |
| 0.7.0 | [Tile graphics, shared UI library, Desk and Paint](GRAPHICS.md) | Released |
| 0.7.1 | [Panel menus, D-pad mouse, Places viewer and deliberate shell exit](DESK.md) | Released |
| 0.7.2 | [Consolidation phase 1: trusted recovery, immutable default boot, local PATH and dispatch evaluation](CONSOLIDATION.md) | Released |
| 0.7.2.1 | [Factory view, journaled first-shadow publication, native installer and deliberate reset](OVERLAY-FOUNDATION.md) | Released |
| 0.7.2.2 | [GBUFS ordinary overlay lifecycle and namespace redo](OVERLAY-LIFECYCLE.md) | Released |
| 0.7.2.3 | [Automatic native recovery, shared journal marker, inline write redo, resident reclaim](RECOVERY-CONSOLIDATION.md) | Released |
| 0.7.2.4 | [Durable chained writes, promotion, allocation/link and cover stage/discard](BLOCK-DURABILITY.md) | Released |
| 0.7.2.5 | [Kernel-space and unified input consolidation](CONSOLIDATION-RESULTS-0.7.2.5.md) | Released |
| 0.7.3 | [Native desktop, reusable controls, file picker and preview](DESKTOP-RESULTS-0.7.3.md) | Released |
| 0.7.4 | [GBUI toolkit, graphical file operations and content associations](GBUI-RESULTS-0.7.4.md) | Released |
| 0.7.4.1 | ["The PC catches up": graphical Notes editor, save feedback, File tools > New picture; first PC floppy image (P4c2c: G-Shell and the shared command-line programs)](RELEASE-NOTES-0.7.4.1.md) | Released 2026-12-23 |
| 0.7.4.2 | ["Same shell, both machines": G-Shell follows `cd`, clean PC root listing, whole-file `cat`, `ls` in columns, keyboard-first input, navy splash; Game Boy `pg`, `reboot`, `shutdown`; PC `/etc` settings, more text utilities and `hwtest` (P4c2n)](RELEASE-NOTES-0.7.4.2.md) | Released 2026-12-24 |

| 0.7.4.3 | ["Desk on the PC": 640 × 480 graphics, PS/2 mouse, GBUI, Desk, Files, Notes and Paint on the PC (P4f3); files saved to the floppy at shutdown; pipes](RELEASE-NOTES-0.7.4.3.md) | Released 2026-12-26 |

## Current target: 0.7.4.4

Both editions in step: PC job control and the parity sweep. See the parity plan below.

## Parity plan (owner, 2026-12-24)

The Game Boy pauses new features after its parity steps while the PC catches up; then both editions move in step, so one version number means the same thing on each. See the [parity table](PLATFORM-PARITY.md).

| Target | Scope | Status |
|---|---|---|
| 0.7.4.3 | PC graphics (640 × 480, Game Boy desktop at 3×), PS/2 mouse, GBUI and **Desk on the PC**; files saved to the floppy at shutdown; Paint, Notes, Files and pipes. Owner goal: a desktop on the PC by 2026-12-31 | Released 2026-12-26 |
| 0.7.4.4 (provisional) | PC mailbox calls and Ctrl+C, the parity sweep; Game Boy room for new built-in programs | Planned |
| 0.7.5 | Milestone below; Game Boy file and script utilities once the hold lifts; then the PC serial console and `hwinfo` as sub-releases | Planned |

## Planned direction (agreed after v0.7.1)

See [design direction](DESIGN-DIRECTION.md) for the rationale, constraints and measurable acceptance gates. The 0.7.2.5 consolidation established sufficient headroom and a working input contract. The development priority now pivots decisively to the desktop and native graphical applications. Kernel improvements remain available when justified by new requirements, measurements or defects. GBUI standardizes one full-screen native application window, title/menu bars and small modal dialogs; expanded controls and developer examples grow with the desktop. No general overlapping-window compositor is planned. Alpha builds have no backward-compatibility or save-preservation requirement; see the policy below. Exact later 0.7.x maintenance numbers are provisional.

| Milestone | Scope | Status |
|---|---|---|
| 0.7.5 (provisional) | GBUI widget/layout expansion, editable association configuration, graphical text editor, application registration and desktop polish; physical validation. PC: Desk running with the parity table | Planned |
| Following 0.7.x | Feature-driven whole-file/compound GBUFS transaction evaluation, native in-cart publication refinements and reset fault injection as needed; preserve editable overlays | Planned |
| Following 0.7.x | G-Shell quoting, bounded environment/variables, exit status and incremental scripting improvements | Planned |
| 0.8 | GB Dock and external peripherals using the shared input contract; optional hardware. PC: native-resolution Compact mode, and live floppy writes as an option on top of the save-at-shutdown mode that arrives with 0.7.4.x | Planned |
| 0.9 | Assemble on the device: offline native SM83 assembler and GBX writer; edit, assemble and run a single-file program without a PC. PC: FAT32 hard-disk install (`C:\TanuX`) | Planned |
| 0.10 | Link on the device: object files, linker, a small library and multi-file programs | Planned |
| 0.11 | Scripting language: measure a lightweight Lua subset against structured BASIC on real hardware limits, then ship one small interpreter | Planned |
| 0.12 | C on the device: incremental native C-subset compiler on the assembler and linker | Planned |
| 1.0 | Standalone validation, native development workflow, optional dock and compatibility review | Planned |

The former single 0.9 milestone was split into 0.9 to 0.12 on 2026-12-24 (owner). Each one must be coherent and useful on its own and ship before the next starts; more minor versions may be added before 1.0 if a milestone proves too big. Version numbers count up, so 0.10 follows 0.9.

### Portability and GB Dock expansion (owner direction, 2026-12-21)

Plan a native independently bootable 32-bit x86 TanuX PC target (IBM ThinkPad
380ED), sharing SDK semantics, source-portable applications, documents and
architecture-tagged packages with GBC, followed by PC-side SM83 GBX
compatibility. Expand optional 0.8 GB Dock with an active RS-232 DE-9 interface
for old-PC file transfer and authorized field console work.
See [portable platform and Dock milestones](PORTABILITY-PC-DOCK.md).
Update (2026-12-24): the PC edition is under way and shipped its first floppy
image in 0.7.4.1; see the current target and parity plan above.

Preserve the 1.0 standalone native C development goal and document the interpreted language subset and measured limits; Forth is not the planned language. C-subset implementation follows the assembler/linker foundation, independently of the interpreted language choice. No host compiler or dock is required for the standalone acceptance workflow.

**Alpha compatibility policy (confirmed 2026-12-19):** No backward compatibility or cross-build save preservation is required before 1.0. Development saves are disposable: incompatible saves may be discarded and regenerated, and no migration or legacy reader is required. Freely change ABI, syscall numbering, GBX, GBUFS, VFS IDs, directory layout and tools when justified. Document incompatible changes, rebuild all current components together, test on fresh matching saves and clearly identify incompatible images so they are not misinterpreted. Historical release tags and published artifacts remain intact; the compatibility review starts at 1.0. Trusted native code, no MMU. No unsafe preemption or flashcart firmware modification. Publish matching source and binaries, benchmark, and checksum downloaded assets. See [known issues](KNOWN-ISSUES.md).

## V11 scheduling pivot

Safe application preemption (non-preemptible kernel) is required for 1.0. Complete M2c dynamic contexts, M2d safe preemption, M2e scheduling fairness/accounting and process interruption, then M3 optional backing and M4 supervision/signals (M4a: signal semantics; M4b: userspace supervision commands and status; later M4 slices: supervision policy and resource objects, each grounded in measured need). Finish qualification before major new desktop features. See [V11 architecture](ARCHITECTURE-V11.md).

| V11 checkpoint | Scope | Status |
|---|---|---|
| M2b | [Relocatable GBX5 executable extents](M2B-EXECUTABLE-EXTENTS.md) | Development branch |
| M2c1 | [Packed stack contexts](M2C-PACKED-CONTEXTS.md) | Development branch |
| M2c2 | [Context fast paths, nine descriptors, scheduler validation, full qualification](M2C2-FAST-CONTEXTS.md) | Development branch |
| M2c3 | [Pinned 256-byte context page per descriptor; no compaction on any scheduler path; declared stack budgets evaluated and not adopted](M2C3-PINNED-CONTEXTS.md) | Development branch |
| M2d | [Fixed-IRQ application preemption at validated application boundaries, non-reentrant kernel; SDCC six-spawn defect root-caused and guarded](M2D-PREEMPTION.md) | Development branch; software-qualified, physical validation pending |
| M2d.1 | Application memory migration: pinned native bump heap, relocated IPC demo, app size reduction | Software-qualified (103 modules), 76 independently rebuilt artifacts matched |
| M2d.2 | GBX6 segmented loader, scheduler-safe far calls and last two factory migrations | Software-qualified (105 modules), 76 reproducible artifacts; physical GBC after desktop GUI |
| M2e | Scheduling fairness/accounting, process interruption | Software-qualified (107 modules), 76 reproducible artifacts; physical GBC after desktop GUI; syscall-boundary timing limitation documented |
| M3a | [Explicit SRAM-backed suspension](M3-BACKING-DEVELOPMENT.md) | Software-qualified (111 modules), 76 reproducible artifacts; physical GBC after desktop GUI |
| M3b | [Opt-in automatic backing policy](M3B-AUTOMATIC-BACKING.md): one provable victim per failed spawn, exact-range restore at syscall boundaries; multi-bank/GBX6 and leases deferred | Software-qualified (113 modules), 76 reproducible artifacts; physical GBC after desktop GUI |
| M3c | [G-Shell integration](M3C-BACKING-INTEGRATION.md): `swap [on\|off]` session-root control (no new ABI), `jobs` shows swapped, lease release requests a restore pass | Software-qualified (115 modules including three corrected fixture retests), 76 reproducible artifacts; physical GBC after desktop GUI |
| M4a | [Generation-checked signals](M4A-SIGNALS.md): `proc_signal` (slot 313B) with SIGINT 130 / SIGKILL 137 / SIGTERM 143 default actions and probe 0, polled catch with escalation (no kernel-invoked handlers), Start+Select as SIGINT; authority, zombies, orphans and reclamation unchanged | Software-qualified (117 modules), 76 reproducible artifacts; physical GBC after desktop GUI |
| ABI 6 | [System-call ABI expansion](ABI-EXPANSION.md): the 106 direct slots stay; numbered gate at `$313E` with 128 extended IDs (2 B fixed ROM each, no bank-15 thunk), ENOSYS −38, stable logical IDs in `c_sdk/syscalls.py` (portable SDK contract), GBX5 header byte 14 = 6; `sys_abi` (107), blocking `sig_wait` (108); all 64 factory programs rebuilt; tiered validation runner ([TESTING](TESTING.md)) | Software-qualified (see work log); physical GBC after desktop GUI |
| M4b | [TanuX userspace supervision](M4B-SUPERVISION.md): G-Shell `kill [-INT\|-TERM\|-KILL\|-N] PID` (plain kill = uncatchable SIGKILL 137; generation-checked in one `proc_signal`; kernel-decided authority with explicit refusals), `jobs` exit status and pending marker, GBTop signal column (`!` pending, `c` catching) with forced kill unchanged; no kernel/ABI change; GBX6 migration measured unnecessary and deferred | Focused/targeted tests pass on both profiles; full suite and clean rebuild pending at next M4 gate; physical GBC by owner |
