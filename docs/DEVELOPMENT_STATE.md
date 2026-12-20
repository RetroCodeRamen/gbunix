# GB/UNIX development state

**V11 development worktree:** [M2b executable extents](M2B-EXECUTABLE-EXTENTS.md) integrates GBX5 relocation, eight demonstrated real native residents, and passive GBTop. Not published; M2 context storage and full qualification remain open. Historical released-state measurements below are unchanged.

0.7.4 introduces [GBUI alpha 1](GBUI.md), standard full-screen window chrome, menus, small modals and unified text-entry; fileops, filecopy and guidemo are independent native GBX. Files supports create, rename, delete, staged copy and GBP1 Paint association. A bounded saved-CWD check permits safe nested empty-directory removal; the mutation guard checks the real redirected-output owner, and flag spill preserves both SRAM probe bytes. See [measured results](GBUI-RESULTS-0.7.4.md). 101 syscalls, 64 factory executables, 2,543 resident free (1,613 fixed + 930 mapped), 9,400 free service bytes, no new fixed WRAM. GBX 4/GBUFS 10. Next: richer widgets, app metadata/association registration, graphical editor and physical validation.

0.7.3 pivots to [native desktop applications and reusable controls](DESKTOP-0.7.3.md); see [measured results](DESKTOP-RESULTS-0.7.3.md). Files and fileview are separate native GBX executables; Desk Places launches the browser. Select paths through a common SDK picker, preview files, and explicitly edit or execute them. 101 syscalls, 61 factory executables, 2,648 free resident bytes (1,718 fixed + 930 mapped), 9,400 free service-bank bytes; no additional fixed WRAM. Desk 3,801 bytes; Files 3,395; fileview 1,972. Same GBX 4/GBUFS 10. Next: richer native controls and file-management/application workflows, with future kernel work open when justified. All 88 regressions and 24 qualification cycles passed; 73 independently clean-built artifacts matched byte-for-byte. Physical desktop acceptance is pending.

0.7.2.5 completes the kernel-space and [unified input](INPUT.md) consolidation. See [measured results](CONSOLIDATION-RESULTS-0.7.2.5.md). 101 calls, 59 factory executables, 2,646 free resident bytes (1,718 fixed + 928 mapped), 9,398 free service-bank bytes. No added fixed WRAM. Desk 4,021 bytes; shared logical key/pointer events and held-key handoff suppression. Keep the resident repair monitor; future optimization remains open. Next: reusable native GUI controls, file picker, original panel desktop and physical qualification.

0.7.2.4 adds [durable chained writes and allocation/link transactions](BLOCK-DURABILITY.md). AB journals changed bytes, AC stages complete newly allocated blocks, AD/AE protect legacy cover staging/discard, and IR receive shares ordinary redo. 99 calls, 59 byte-identical executables, 640 free resident ROM bytes (322 fixed + 318 mapped), 11,712 free service-bank bytes, no new fixed WRAM or reserved data blocks. Larger writes may expose a committed prefix, not an arbitrary-file atomic update. Next reclaim resident room and implement device-independent input events before further desktop UI and Dock development. Physical 0.7.x qualification remains open.

0.7.2.3 adds [native recovery consolidation](RECOVERY-CONSOLIDATION.md): automatic verified recovery on boot/handoff failure, repair commands and confirmed non-destructive reboot, unified marker for cover history and ordinary inline writes, shared directory removal and input edit primitives. 99 calls, 59 executables, 1,325 free resident ROM bytes and no added fixed WRAM. Next complete chained-block durability and input event abstraction. Physical qualification remains open.

0.7.2.2 implements [editable ordinary GBUFS paths](OVERLAY-LIFECYCLE.md): metadata redo for unlink, copy-up, truncate, same-parent rename, directory binding/removal and restore. 99 calls, 59 native executables, 1,149 resident bytes free and 11 fixed scratch bytes added within existing WRAM. Next reclaim resident space, complete native recovery parity and consolidate the remaining storage transaction protocols. Ordinary appends and byte writes are not yet power-loss atomic; physical validation remains open.

0.7.2.1 delivers the [overlay foundation](OVERLAY-FOUNDATION.md): read-only /rom factory view, staged native component publication at canonical paths (including first shadows), editable default G-Shell boot and confirmed logical factory reset in trusted native recovery. 94 calls, 59 executables, 2,801 resident bytes free; no added fixed WRAM or task slots. Next finish tombstones, ordinary copy-up on write/truncate, rename and directory overlays, per-path restore and monitor parity. Physical acceptance remains open.

0.7.2 delivers [consolidation phase 1](CONSOLIDATION.md): verified native factory recovery, direct immutable default boot, local-bin PATH and measured ABI evaluation. 93 calls, 58 native executables, ABI 4 and GBUFS 10; 3,652 resident ROM bytes remain. Next is a simpler editable merged ROM/SRAM filesystem, factory reset and a native system-component-update foundation, plus retirement of redundant resident monitor code after recovery-parity tests. Overlay functionality is intentional and must not be lost; ordinary system paths remain editable. The owner confirmed that pre-1.0 saves and ABIs are disposable; no legacy migration or compatibility testing is required. Fresh saves and matching rebuilt executables are the upgrade path. Physical validation of the new ROM remains open.

0.7.1 adds [panel menus and a D-pad pointer](DESK.md) to Desk. Type `desk` in G-Shell and choose System → Exit to shell to leave it. The release has 93 calls, 57 programs and 3,933 free resident ROM bytes. Desk uses 3,987 bytes including the GBX header. The [agreed design direction](DESIGN-DIRECTION.md) set kernel consolidation as the following milestone. Shared input events, GBUFS transaction redesign and reusable UI controls follow before Dock and the standalone development environment. Physical pointer/exit/persistence validation remains open. Larger UI features should be separate native programs.

## Release history

0.7.0 introduces [native tile graphics](GRAPHICS.md), Desk and Paint. Type `desk` at the ordinary G-Shell prompt. There are 92 ABI slots and 57 factory executables. GBX 4, GBUFS 10 and the four process slots are unchanged. Resident headroom is 1,845 fixed and 2,230 mapped bytes. Bank 15 has 12,862 bytes free. See [measurements and tests](GRAPHICS-RESULTS.md).

The owner reported a successful pre-graphics handheld test. The exact checks were unspecified. Test the new graphics on a physical GBC, including canvas restoration and a saved picture after a cold boot, before broadening the UI.

0.6.5.9.1 adds the [hardware qualification kit](HARDWARE-QUALIFICATION.md), faster directory lookup and shorter native branches. Free resident ROM is 1,859 fixed plus 2,542 mapped bytes. The build retains all 89 public slots, 55 programs, GBX 4 and GBUFS 10. Read the [measured results](QUALIFICATION-RESULTS.md).

0.6.5.9 adds [scripts, byte streams and redirection](STREAMS.md). See the [engineering report](STREAM-RESULTS.md). The build exposes 89 jump slots and 55 factory executables with GBX 4 and GBUFS 10. Free resident ROM is 1,321 fixed plus 2,060 mapped bytes. Next comes physical GBC validation and remediation before graphics.

0.6.5.8.3 adds [supervised shell handoff](SHELL-HANDOFF.md). Init can reload configuration, run a one-shot replacement or enter recovery. 85 ABI slots, 49 factory applications, GBUFS 10 and GBX 4. Free resident ROM is 1,503 fixed plus 2,998 mapped bytes. Next is 0.6.5.9 for scripts, byte streams and redirection.

0.6.5.8.2.7 [compacts the immutable directory and relocates 70 messages](ROM-OPTIMIZATION.md). Resident free space is 1,993 fixed and 3,008 mapped bytes, with 12,856 free in bank 15. Next is supervised G-Shell recovery.

0.6.5.8.2.6 added [atomic replacement and reset tests](DURABILITY.md), syscall 30F9 and safe SRAM probe locations. GBUFS 10 uses the reserved journal extension. GBX remains at 4. Resident headroom is 99 fixed and 58 mapped bytes. Bank 15 has 15,264 free bytes. Next is 0.6.5.8.3 for supervised G-Shell replacement and recovery.

0.6.5.8.2.5 added [scheduler recovery and process identity](SCHEDULER.md), a checked termination call at 30F6, and manual recovery from native loops. GBX 4 and GBUFS 10 remain in use. Resident ROM has 123 fixed and 180 mapped bytes free.

0.6.5.8.2.4 added [stack integrity checks and reporting](STACK-SAFETY.md).

0.6.5.8.2.3: bounded banked kernel services, fixed timer ISR, six actual service entries, deterministic bank 15 allocation; see [banked service architecture](KERNEL-SERVICES.md).

0.6.5.8.2.2: editor correctness maintenance; see [stabilization report](STABILIZATION-0.6.5.8.2.2.md).

0.6.5.8.2.1: optimization and review maintenance release. Active stack-only copies, shared unrolled bank clearing, table-driven process queries, constant-time terminal coordinates, generation-cached GBTop names and exact bounded percentage arithmetic. Input waits yield to runnable background tasks. Stale confirmation safely dismissed, G-Shell cat read bounded. Resident ROM free 816 bytes versus 204, no additional fixed WRAM. All 51 test modules passed (one version-length fixture corrected and rerun). Shell recovery deferred until stabilization. See [CODE-REVIEW-0.6.5.8.2.1.md](CODE-REVIEW-0.6.5.8.2.1.md).

0.6.5.8.2: GBTop launches validated foreground executables with arguments, displays their exit status and saved paths, and can kill permitted direct sibling background jobs. Generation-aware samples and kill confirmation; unreaped exits protected from another parent reusing the slot. Nine added fixed WRAM bytes. Next: 0.6.5.8.3 supervised shell replacement/recovery; then 0.6.5.9 scripting and byte streams. See PROCESS-SUPERVISION.md.

Previous 0.6.5.8.1: native GBTop joins G-Shell as a foreground child; live process/parent/state, sampled CPU and WRAM ownership, exit status and authorized peer termination. No synthetic workers or added fixed WRAM. See [PROCESS-SUPERVISION.md](PROCESS-SUPERVISION.md).

Previous 0.6.5.8: dynamic group workspace allocation across banks 2–5, multiple simultaneous leases, owner queries, safe spawn exhaustion and automatic cleanup. Three additional fixed-WRAM bytes; executable PID remains its physical bank. Context and terminal history unchanged. Physical GBC validation/remediation required before 0.7 graphics. Init configurable, readiness/recovery; dock transport/input/hotplug deferred to 0.8. Historical tags immutable; pre-1.0 compatibility not required. On-device compiler and optional dock are 1.0 gates.

Previous 0.6.5.7: circular 32-row session scrollback and 32-command history in existing context bank 6, draft recall and suffix editing, ROM-banked boot font.
