# TanuX documentation

TanuX is one operating system with two editions: the **Game Boy Color** edition (alpha, the reference) and the **PC** edition (experimental, 32-bit x86 from a 1.44 MB floppy). The latest public release is **TanuX 0.7.4.3** ([release notes](RELEASE-NOTES-0.7.4.3.md), [qualification](QUALIFICATION-0.7.4.3.md)); `main` is building toward 0.7.4.4 (see the [roadmap](ROADMAP.md)). Both editions share one version number.

Formerly GB/UNIX. Historic documentation and releases keep their original identifiers, so many engineering records below are named after the 0.6.x or 0.7.x version they describe; that is their history, not the current version. See the [branding transition](BRANDING.md), the [TanuX boot splash](TANUX-SPLASH.md), the [desktop workstation vision](DESKTOP-VISION.md) and the [long-term application ecosystem](LONG-TERM-APPLICATIONS.md).

Start here: [User manual (Game Boy)](USER-MANUAL.md), [PC manual](../x86/docs/USER-MANUAL.md), [roadmap](ROADMAP.md), [development state](DEVELOPMENT_STATE.md), [known issues](KNOWN-ISSUES.md), [developer SDK](../c_sdk/README.md), [tests](../tests/README.md) and [testing tiers](TESTING.md).

Both editions: the [contract](contract/CONTRACT.md) (shared names, messages, formats and behaviour), the [GUI guide](contract/GUI-GUIDE.md), the [shared limits](contract/SHARED-LIMITS.md) (path, line and buffer sizes and their constants), the [platform parity table](PLATFORM-PARITY.md) and the [portable PC and Dock plan](PORTABILITY-PC-DOCK.md).

PC edition ([x86/](../x86/README.md)): [architecture](../x86/docs/ARCHITECTURE.md), [boot](../x86/docs/BOOT.md), [system calls](../x86/docs/ABI-X86.md), [SDK shim](../x86/docs/SDK-X86.md), [G-Shell on the PC](../x86/docs/GSH.md), [platform differences](../x86/docs/PLATFORM-DIFFERENCES.md) and [results](../x86/docs/RESULTS.md).

Game Boy edition: [GBUI toolkit and graphical file management](GBUI.md), [native desktop foundation](DESKTOP-0.7.3.md), [kernel consolidation and unified input](INPUT.md), [block write and cover durability](BLOCK-DURABILITY.md), [recovery consolidation and inline durability](RECOVERY-CONSOLIDATION.md), [overlay lifecycle](OVERLAY-LIFECYCLE.md), [consolidation phase 1](CONSOLIDATION.md), [Desk and the mouse](DESK.md), [graphics](GRAPHICS.md), [scripts and pipes](STREAMS.md), [architecture](ARCHITECTURE.md), [ABI and executable specification](ABI.md), [developer SDK](../c_sdk/README.md), [memory map](MEMORY.md), [filesystem](GBUFS.md), [SRAM geometry](SRAM-GEOMETRY.md), [program catalog](PROGRAM-CATALOG.md), [known issues](KNOWN-ISSUES.md), [roadmap](ROADMAP.md), [development state](DEVELOPMENT_STATE.md).

Validation: [GBUI results](GBUI-RESULTS-0.7.4.md), [consolidation measurements](CONSOLIDATION.md), [graphics results](GRAPHICS-RESULTS.md), [hardware kit](HARDWARE-QUALIFICATION.md), [optimization and qualification results](QUALIFICATION-RESULTS.md), [stream measurements](STREAM-RESULTS.md), [supervised shell transitions](SHELL-HANDOFF.md), [resident ROM optimization](ROM-OPTIMIZATION.md), [durability and power cuts](DURABILITY.md), [scheduler and identity review](SCHEDULER.md), [tests](../tests/README.md), [stack audit and slice 3 results](STACK-SAFETY.md), [hardware diagnostics](HARDWARE-TEST.md), [banked services and slice 2 report](KERNEL-SERVICES.md), [slice 1 stabilization report](STABILIZATION-0.6.5.8.2.2.md), [resource inventory](RESOURCE-REPORT.json).

Plans: [desktop round-trip slice](DESKTOP-ROUNDTRIP.md), [agreed design direction](DESIGN-DIRECTION.md), [resource plan](RESOURCE-PLAN.md), [native toolchain and interpreter](NATIVE-TOOLCHAIN.md).

Subsystems: [init](INIT.md), [console](CONSOLE-SESSION.md), [process supervision](PROCESS-SUPERVISION.md), [storage trace](STORAGE-TRACE.md).

History: [ABI](ABI-HISTORY.md), [SDK](../c_sdk/SDK-HISTORY.md), [roadmap](ROADMAP-HISTORY.md), [optimization report](CODE-REVIEW-0.6.5.8.2.1.md).
