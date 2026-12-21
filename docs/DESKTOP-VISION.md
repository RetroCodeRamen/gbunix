# TanuX desktop: a comfortable workstation on modest hardware

Owner direction, 2026-12-21. TanuX on x86 is intended to be a practical daily-use
retro workstation, not merely a boot demo, a Game Boy emulator, or a novelty
shell. MenuetOS is a reference for the ambition of a small, responsive,
graphical native OS; TanuX should retain its own Unix-inspired system and
application model, its own identity, and its own user interface.

The guiding question is: why should routine computing need gigabytes of RAM
or sluggish interfaces when useful graphical workstations once fit in tens
of megabytes? Reclaim that responsiveness without confusing resource
efficiency with the removal of features people actually use.

## The larger mission: give computing power back to the user

TanuX is not solely a retro-hardware preservation project. The owner wants a
modern computer running TanuX to feel substantially more capable because the
operating system and everyday tools spend fewer resources on overhead. A late
1990s graphical workstation is a useful reference for how much could be done
with modest hardware; the aim is to combine that responsiveness with useful
modern capabilities, not to recreate the limitations of 1998.

Treat faster CPUs, additional RAM, and graphics acceleration as resources for
the user's work rather than an allowance for mandatory complexity. Keep the
base system modest, scale up when applications genuinely benefit, and make
heavier features optional where practical. Compare repeatable real productivity
workloads and responsiveness, not just idle memory or a tiny kernel. Protect
correctness, accessibility, security, and usability; efficiency does not
justify removing necessary safeguards. Modern hardware support is a later
goal, distinct from the first legacy BIOS i386 milestone.

## Design principles

- Native, independently launched programs, preemptive process scheduling,
  protected user processes on x86, a coherent filesystem, file descriptors,
  byte streams, pipes, shells and scripting.
- A comfortable, consistent pointer-driven desktop: keyboard shortcuts, menus,
  files, dialogs, readable typography, overlapping windows on PC when ready,
  and quick access to a terminal. Respect distinct GBC display constraints.
- Use practical applications as acceptance workloads: text and code editing,
  a lightweight spreadsheet with formulas and CSV, a file manager, terminal
  and serial console for IT field work, and local documentation.
- No mandatory compositor, web runtime, large framework, background service
  collection or cloud dependency to deliver the base desktop. Add optional
  capabilities only with a measured resource cost and user benefit.
- Favor source portability and common SDK semantics over mandatory identical
  implementations. Do not import the GBC's cartridge-sized resource limits
  into the PC edition, or claim x86 binaries run on the GBC.
- Use available hardware where it helps: VGA/VBE first, optimized 2D primitives,
  optional acceleration and later software/hardware 3D experiments as
  separate milestones. No requirement to implement proprietary graphics APIs.

## Proposed engineering acceptance targets

These are starting goals, not current measurements or guaranteed features.
Benchmark and refine against actual hardware and representative applications.

| Item | Initial goal |
| --- | --- |
| Reference system | Native 32-bit x86, legacy BIOS, IBM ThinkPad 380ED-class hardware |
| Core desktop and basic bundled apps | Useful at 32 MiB physical RAM, without swap as a prerequisite |
| Small-memory profile | Explore 16 MiB after the 32 MiB experience is measured |
| UI latency | Interactive cursor/text/menu response; aim for visible reactions in under 100 ms during normal workloads |
| Startup | Measure cold boot and app launch on fixed QEMU profiles and physical systems; prioritize short time to useful desktop |
| Efficiency | Report idle/peak RAM, kernel and app binaries, disk footprint, timer/IRQ work and input latency |
| Spreadsheet | Measure simple spreadsheet load, editing and recalculation on a repeatable CSV/formula workload; no Excel file-format compatibility promise |

Track resident and peak memory under realistic concurrent workloads, not just
the kernel size. Retain automated tests while choosing a focused tier during
iteration and qualifying full candidates at milestones. No invented performance
claims.

## Development order

P1: establish hardware foundation (interrupts, timer, keyboard, allocator).
P2: protected processes, scheduling, storage and filesystem.
P3: portable SDK and real applications.
P4: PC desktop/window manager, practical workstation apps and benchmarks.
Graphics acceleration, networking, and broader compatibility can follow measured
need; they must not block a fast, usable base system.

The Game Boy remains the original TanuX target. The desktop should demonstrate
what the same operating-system ideas can accomplish on a more capable machine,
not replace the handheld edition.

Long-term browser, productivity, developer and multimedia goals are tracked in
[LONG-TERM-APPLICATIONS.md](LONG-TERM-APPLICATIONS.md).
