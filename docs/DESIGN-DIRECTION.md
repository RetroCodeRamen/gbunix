# GB/UNIX — agreed design direction (after v0.7.1)

Status: agreed direction; [consolidation phase 1](CONSOLIDATION.md) ships native recovery, immutable default boot, local PATH and a measured ABI evaluation in v0.7.2. Remaining migration, full monitor removal, input and storage work is planned. [Roadmap](ROADMAP.md) orders the work; the current specifications and v0.7.2 release describe the existing ABI, storage and recovery system.

## Principles

- A genuine, native, Unix-inspired (Unix-flavored) personal computer for stock Game Boy Color. Independently assembled or compiled SM83 GBX programs remain first-class. It is not a POSIX-certified operating system.
- Keep the cooperative scheduler, the native executable loader, init with a replaceable shell, process identity/ownership, foreground terminal ownership and stack recovery. Trusted native code has no MMU. Never introduce unsafe ISR preemption, reentrant kernel services or unverified mapper changes.
- Keep kernel code focused on hardware, storage, resource arbitration and primitives. Put command interpretation, UI policy, package/user workflows and development tools into native applications or linked libraries.
- Offline operation is mandatory; the dock is optional. Preserve user data and historical release tags. Alpha ABI and on-disk formats may change with a documented migration; do not change flashcart firmware.
- Treat ROM, WRAM, SRAM, stack and CPU/frame budgets as measured constraints. Consolidate before adding more kernel features. A proposed simplification is not a win until it passes regressions and resource/performance measurement.

## 1. Kernel consolidation (staged across maintenance releases)

### Native factory recovery

Move the full ROM-resident recovery command interpreter and command-specific text into an immutable independently built GBX, proposed path `/sbin/recovery`. Init must reach that image through a trusted factory-only resolution path, even if normal boot configuration or writable storage is invalid. Keep the necessary fixed boot, mount/replay, loader, mapper, interrupt, stack and recovery primitives. Leave a minimal resident emergency diagnostic if the archive or recovery executable itself cannot load; do not depend on a mutable package, normal PATH or an operational writable volume for this route.

Preserve the manual and automatic recovery entry points, read-only behavior on a damaged/journal-blocked volume, bounded restart limits, exit/cleanup semantics, and practical file inspection, backup/repair/configuration workflows. Audit which commands are essential versus ordinary G-Shell utilities. Do not remove useful recovery functionality until equivalent safe access exists. Test a blank save, every supported SRAM geometry, invalid or missing init config and shell, pre-ready reset, forced factory mode, damaged metadata, unavailable recovery image and escaped native tasks. Verify fixed/mapped ROM savings net of loader changes, recovery GBX payload, cold boot/launch time and stack.

### Numbered syscall entry feasibility

Investigate replacing the growing fixed jump table and duplicated register/SDCC entry points with a single numbered service dispatcher (a candidate is a fixed-bank SM83 RST entry). Keep syscall numbers stable within an ABI version; generate definitions, wrappers and reference metadata from one source of truth. Decide the calling convention including where the number lives, how register arguments and flags are preserved, and how SDCC stack arguments/results and blocking/continuation paths work. A one-byte RST instruction still needs number setup, dispatch and a return; compare actual linked caller and resident bytes, instructions, frames and stack usage with the existing CALL/JP design. Consider a compact table/thunks or selective consolidation if they are objectively better.

No migration merely for aesthetics. Prove vector availability, IRQ/stack bounds, mapper restoration, invalid-number rejection and correct error returns. Run assembly and SDCC call tests, blocking/scheduling and banked service tests. If adopted, version GBX/SDK ABI as needed, rebuild all factory executables and validate compiled service IDs, headers, compatibility rejection and independent apps. Keep the scheduler/interrupt-sensitive routines reachable and the banked-service contract intact.

### Explicit Unix-style install and search paths

Target a truly immutable factory namespace (especially `/usr/bin` and recovery resources). Writable user installations belong in `/usr/local/bin`; normal G-Shell command lookup searches `/usr/local/bin:/usr/bin` by default. Explicit absolute paths resolve exactly. Init's default G-Shell and recovery should use explicit factory paths, not a mutable PATH. A configured alternative shell may still be an explicitly installed trusted GBX. Removing a user override reveals the factory command by search order. A writable file must never silently cover an immutable path.

Audit covers, shadows, stage/commit/history/rollback, boot overrides, installers, diagnostics, VFS enumeration and public APIs. Retire overlay-specific mechanisms only after their replacement and migration are validated. Export or back up existing saves with matching tools; preserve user files, installed programs and recoverable revision data (including collisions and old same-name copies). Provide explicit relocation/import instructions or a tested conversion with no silent data loss. Reject incompatible saves without formatting; test rollback through preserved old ROM/save pairs, immutable path denial, PATH order, explicit factory launch, capacity/exhaustion and a clean fresh boot. Do not reinterpret old on-disk structures blindly.

## 2. Input before Dock and UI expansion

Define a bounded, device-independent input event contract before the 0.8 dock and before expanding widgets. Include key/button press and release, deliberate repeat policy, text input and pointer movement/button events as needed. Start with the real joypad and existing on-screen keyboard; move keyboard interpretation, line editing and policy into shared userspace code as practical rather than growing the kernel. Preserve text/console behavior and raw buttons for existing applications.

Event delivery follows foreground ownership; blocking input yields, polling stays bounded, overflow/resync and repeat behavior are explicit, and stale events (including held A) cannot click through a focus change. A dock keyboard/mouse will be another producer, with layout/capability changes and disconnect fallback, rather than a separate application API. Measure queue memory, input latency, repeat and pointer smoothness, CPU/idle scheduling and stack. Test press/hold/release, diagonal motion, edge clamps, overflow, device/focus transitions, blocked tasks, child return, and text entry with and without the on-screen keyboard. Validate on physical GBC; dock-specific timing/hotplug requires real hardware later.

## 3. Unified durable file transactions

Replace fragmented write/replace/publish/overlay protocols with a coherent crash-safe storage mutation design. Favor copy-on-write data and metadata with a recoverable commit record or atomic pointer publication, not in-place overwrites of committed data. SRAM endurance is not a flash erase-cycle problem, but free space, record/block overhead, write count and small geometries matter. Prototype a bounded transaction scheme that works without a second full copy of the whole volume; reuse unchanged blocks where feasible.

Specify the transaction boundary: each successful ordinary write (including partial/short writes), truncate, append, create, rename, unlink, directory change and executable publication should have a documented committed result, and a reset should expose the old or complete committed state of that transaction. Multi-call document edits are not automatically atomic as a group; provide an explicit replace/publication primitive where required. Specify descriptor visibility/offsets, generation/conflict checks, close/flush behavior and concurrent access. Reserve the required space before mutation, reject safely on exhaustion, retain the old state until commit, and make orphan reclamation/replay idempotent. Use an explicit format/version transition where needed.

First test on isolated copies. Inject resets at every SRAM byte-write boundary in representative inline, chained, cross-bank, near-full and metadata cases, including repeated interruptions during replay and reclamation. Verify full allocation, directory/descriptor integrity, old/new contents and unrelated data for all detected save geometries. Benchmark SRAM overhead, amplification, instructions, frames, stack and WRAM against v10. Ordered, completed SRAM byte writes are the fault model; corruption, lost batteries and flashcart caching are distinct hardware failures. Preserve existing journal recovery until the new path is shown safe. New storage-writing UI and on-device compiler output depend on this gate.

## 4. Desk and graphics

Keep the spirit of early GNOME 2: a welcoming original desktop, top-level Apps/Places/System menus, clear icons, status panel and point-and-click controls designed for the 160×144 GBC screen. Do not reproduce GNOME artwork or its exact appearance. D-pad controls the pointer, A clicks, B dismisses a menu or dialog. An ordinary return to G-Shell is always intentional: open System, then select Exit to shell with a distinct click. No one-button exit; forced recovery remains a separate emergency mechanism.

Favor a single foreground canvas, full-screen native applications with their own controls, lightweight modal dialogs/panels/menus and a reusable controls/toolkit library. Small overlapping UI elements are fine; do not build general multiwindow compositing, draggable desktop window management or per-process framebuffers for a 20×18 tile screen. Repaint appropriately on ownership changes and preserve graphics/terminal safety. Desk is already near its single-bank limit, so larger functionality goes into a separately executable file picker/browser, file manager or other applications, not the kernel or a bloated launcher.

After shared input events, prioritize reusable controls (labels, buttons, lists, selection/focus, dialogs and file selection), then practical text/graphics utilities. Verify cold launch, pointer, click dismissal and explicit exit, ownership/palette/OAM restoration and persistent data on physical hardware. Report linked application size, UI instruction/frame timings, stack, launch/return traffic and regression results. Any file-writing picker/manager uses the durable storage contract.

## 5. G-Shell and Unix character

Keep the separate native G-Shell and script runner. Improve familiar daily workflows: PATH, usable quoting, variables/environment with bounded storage and expansion, `$?` exit status, and incremental conditionals/loops within the process and stream limits. Maintain genuine streamed pipes and redirection, document supported syntax and validate error propagation, cancellation, ownership and job cleanup. Avoid promises of POSIX conformance or spending scarce resources on fork, multiuser identity/permissions and full signal semantics merely to imitate Unix. Add those only for justified needs and with hardware-respecting semantics.

## 6. Standalone development environment

Retain on-device native SM83 assembler, linker and GBX output as the core 0.9 deliverables, with a genuine restricted C compiler as a subsequent native development goal. Existing SDCC cross-development remains useful. Edits, assembly/compilation, linking, publication and execution must be possible offline on the GBC without another computer or a dock; do not pass off interpretation or host compilation as native compilation.

Provide one accessible general-purpose interpreted language as a separately compiled GBX, using ordinary source files and native syscall-backed console, file, input and graphics libraries. Lua is the preferred candidate; structured BASIC is the fallback candidate if measured constraints favor it. Python syntax is appealing, but full Python/MicroPython and full desktop Lua compatibility are not assumed feasible. Forth is not the selected direction: friendliness to ordinary programmers and joypad users matters. Do not build three interpreters; define an honest, documented subset of the chosen familiar language and test its conformance. See [native toolchain](NATIVE-TOOLCHAIN.md) for the feasibility and acceptance gates.

G-Shell scripts handle automation; the interpreter handles approachable applications and games; native C/assembly handle compiled applications, libraries and performance-sensitive work. The interpreter yields at bounded VM/statement intervals, limits memory and nesting, cleans up resources on cancel/error, and uses the OS rather than embedding another kernel. Native apps remain trusted; the interpreter is not a hardware isolation boundary.

## Review and release gates

The next release should focus on kernel consolidation (recovery, numbered ABI evaluation, explicit namespace). If migration risk or measured size requires it, split this into small verified releases before advancing. Input event contracts precede the dock and further UI expansion. Durability can be prototyped alongside input/controls, but must be validated before storage-heavy features and native tools. Exact maintenance version boundaries are planning choices, not promises.

Every executable-changing slice must reproduce defects or establish a baseline, implement and test on real compiled SM83, run regressions/PyBoy diagnostics, measure before/after ROM/WRAM/SRAM/stack and instruction/frame traffic, verify generated ABI and factory metadata, independently reproduce a clean build and publish matching verified assets. Keep physical test results distinct from emulator results. This design update itself changes no runtime behavior and needs no new binary release.
