# GB/UNIX current roadmap

Published milestones are retained below; historical tags are immutable. See [roadmap history](ROADMAP-HISTORY.md) for superseded milestones and rationale.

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

## Planned direction (agreed after v0.7.1)

See [design direction](DESIGN-DIRECTION.md) for the rationale, constraints and measurable acceptance gates. Finish consolidation and safe migration before additional desktop features. Exact later 0.7.x maintenance numbers are provisional.

| Milestone | Scope | Status |
|---|---|---|
| 0.7.2.1 (next) | Consolidation phase 2: safe namespace migration, immutable factory paths and removal of redundant resident monitor commands after parity tests | Planned |
| Following 0.7.x | Unified input events with joypad/keyboard/pointer producers before dock and expanded controls; physical validation of v0.7.x graphics | Planned |
| Following 0.7.x | Unified crash-safe GBUFS transactions and non-destructive migration; reset fault injection and capacity benchmarking | Planned |
| Following 0.7.x | Original GNOME 2-inspired Desk refinement, reusable controls and file picker, full-screen apps and bounded dialogs; no general window compositor | Planned |
| Following 0.7.x | G-Shell quoting, bounded environment/variables, exit status and incremental scripting improvements | Planned |
| 0.8 | GB Dock and external peripherals using the shared input contract; optional hardware | Planned |
| 0.9 | Offline native SM83 assembler, linker and GBX writer; feasibility study for a lightweight Lua subset vs structured BASIC; incremental native C-subset compiler | Planned |
| 1.0 | Standalone validation, native development workflow, optional dock and compatibility review | Planned |

Preserve the 1.0 standalone native C development goal and document the interpreted language subset and measured limits; Forth is not the planned language. C-subset implementation follows the assembler/linker foundation, independently of the interpreted language choice. No host compiler or dock is required for the standalone acceptance workflow.

Preserve user data and historical releases. Pre-1.0 compatibility is not required. Trusted native code, no MMU. No unsafe preemption or flashcart firmware modification. Publish matching source and binaries, benchmark, and checksum downloaded assets. See [known issues](KNOWN-ISSUES.md).
