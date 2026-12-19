# Native architecture

GB/UNIX is a native SM83 OS for CGB. Reset/interrupt handlers and fixed services occupy ROM bank 0; additional resident services and the [compact immutable directory](ROM-OPTIMIZATION.md) occupy bank 1. The immutable RFS1 archive starts in bank 2. The fixed ROM reader restores kernel mapping after banked reads. Bank 15 contains bounded kernel leaf services entered and left via fixed ROM thunks; the timer interrupt handler is also fixed. Resident bank 1 is restored before the caller resumes. See [banked kernel services](KERNEL-SERVICES.md).

[Init](INIT.md) selects a verified factory shell GBX by default, an explicit configured GBX, or immutable recovery and regains control on an authorized session change. GBX/4 images execute at D000 in switchable WRAM; 93 slots at 3000–3114 dispatch system calls. Four cooperative tasks use separate executable banks, descriptor snapshots, mailboxes, generation IDs and terminal ownership. Yield/block/sleep/input waits schedule peers; the 64 Hz timer accounts active ticks and supports a [manual session break](SCHEDULER.md) at sampled native PCs. Scheduling remains cooperative.

[Stream routing](STREAMS.md) links a producer and a consumer through a 64-byte ring in fixed WRAM. Backpressure and empty reads use scheduler waits. The separate sh executable parses and supervises each expression. Terminal ownership stays with the last stage.

[Graphics](GRAPHICS.md) uses the alternate CGB map and a second pattern bank. Desk and Paint are ordinary independently compiled applications. The terminal owner controls the visible map and can draw a hardware pointer with object 0. [Desk](DESK.md) implements the mouse, menu and window behavior in user space. Foreground transitions restore the text console without copying a framebuffer.

WRAM bank 0 contains resident state and a 256-byte [guarded shared stack](STACK-SAFETY.md); bank 6 contains group context snapshots; bank 7 is reserved for the legacy hook. Eligible remaining banks are loanable workspaces. No MMU or enforced native isolation. See MEMORY.md, ABI.md and PROCESS-SUPERVISION.md.

GBUFS v10 merges writable SRAM records, ROM resources and generated devices. Metadata is in SRAM bank 0; blocks are in detected remaining banks. The [bounded replacement service](DURABILITY.md) journals a complete payload in bank 0. Existing publication and overlay commits use separate protocols. Ordinary writes still update files in place. See GBUFS.md.

## Consolidation and planned evolution

[Phase 1](CONSOLIDATION.md) installs a verified immutable recovery GBX alongside the legacy monitor; G-Shell and sh prefer /usr/local/bin over /usr/bin. Numbered RST dispatch was evaluated against the current ABI and rejected for this release. The [agreed design direction](DESIGN-DIRECTION.md) continues with an editable merged ROM/SRAM namespace with streamlined overlays, deliberate factory reset and native in-cart system-component updates, unified crash-safe storage transactions, and a device-independent input event contract. Shared userspace UI libraries build on one foreground canvas. A future native Lua-subset or structured BASIC interpreter is an ordinary GBX, separate from G-Shell scripting and the native assembler/linker/C compiler. The current implementation above remains authoritative until the corresponding tested releases.
