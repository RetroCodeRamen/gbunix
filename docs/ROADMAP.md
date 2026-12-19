# GB/UNIX current roadmap

This structural series follows 0.6.9; historical tags are immutable. See [roadmap history](ROADMAP-HISTORY.md) for superseded milestones and rationale.

| Release | Scope | Status |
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
| 0.7.x | Handheld pointer validation, reusable controls and file selection | Next |
| 0.8 | GB Dock and external peripherals | Planned |
| 0.9 | Standalone assembler, linker, C development | Planned |
| 1.0 | Standalone validation, optional dock and compatibility review | Planned |

Preserve user data and historical releases. Pre-1.0 compatibility is not required. Trusted native code, no MMU. No unsafe preemption or flashcart firmware modification. Publish matching source and binaries, benchmark, and checksum downloaded assets. See [known issues](KNOWN-ISSUES.md).
