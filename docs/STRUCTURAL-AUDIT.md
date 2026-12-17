# Structural audit — 0.6.5.1

Baseline: 0.6.9 (00e6f19). Four-part numbering denotes a structural series, not a rollback.

| Module | Responsibility |
|---|---|
| kernel_boot.py | Boot, display initialization, SRAM validation, recovery |
| shell_ui.py | ROM shell main loop, input and command entry |
| console_core.py | Keyboard layout, rendering, output buffer and scrollback |
| shell_dispatch.py | Command parsing and selected built-ins |
| sram_geometry.py | Probe/restore and capacity bounds |
| build.py | Assembly emitter, memory map, filesystem, remaining commands and composition |

Before renumbering, both ROMs, symbols and manifest matched 0.6.9 byte-for-byte. Emission order and shared labels are unchanged. Source separation is not runtime separation: the ROM shell still shares the kernel context; console still has a 32-line per-command buffer. No replaceable native shell or new graphics API yet. Modules share the existing emitter context.

Next audit: inventory cross-module calls and WRAM; separate console and shell interfaces, budget 128 lines and 32 commands; implement native foreground spawn/wait/exit and boot shell selection with immutable recovery; then graphics and generic input. No flashcart changes.

## 0.6.5.2 — shared state

Centralized the six cross-component ownership flags and console geometry in kernel/state.py. Build-time validation checks seven selected fixed-WRAM reservations; this is not an exhaustive map or runtime isolation. Before changing the version, both ROM profiles and generated metadata matched the preceding build byte-for-byte. The new test_state suite exercises initial ownership and the actual terminal clear permission matrix. The scheduler, ABI and filesystem remain unchanged.

Next: session scrollback. The existing 640-byte output buffer occupies C400–C67F. A 128-line buffer would consume 2560 bytes, more than can fit there. Do not claim free banked WRAM: banks 2–6 have application/task roles and bank 7 is reserved for hooks. Audit a dedicated backing allocation and explicitly preserve the foreground/background contract.

## 0.6.5.3 — terminal service boundary

Recovery shell presentation is in kernel/shell_view.py. Console output, LCD rendering and viewport operations remain in kernel/console_core.py. The shell and blocking input editor use common console_up/down/tail operations. Native drawing and palette APIs share terminal_owner. No extra WRAM, public ABI changes or filesystem changes. The output buffer remains 32 lines per command; session history is deferred. The initial source extraction was byte-identical before the interface changes.

## 0.6.5.4 — native execution boundary

Added explicit parent links, terminal PID, argument snapshots and pending foreground exit reservation to the existing loader and scheduler. Moved blocking and lifecycle routines into unused fixed ROM bank 0 space rather than expanding the permanently mapped bank. SDK argv applications rebuilt against the new startup. Existing ROM recovery shell remains the normal environment until native G-Shell is introduced.
