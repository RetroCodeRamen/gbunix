# TanuX long-term application and developer ecosystem

Owner wishlist, 2026-12-21. These are intentionally later pipeline goals,
not acceptance criteria for the first x86 shell, the first desktop release,
or the Game Boy validation. Preserve the lightweight native workstation
philosophy in [DESKTOP-VISION.md](DESKTOP-VISION.md). Design shared foundations
with these uses in mind without prematurely implementing them.

## L1 — Independent desktop web browser

A native graphical x86 web browser based on a small, independent or niche
browser project rather than Chromium, Gecko or WebKit. Ladybird is an example
of the kind of independent engine the owner wants evaluated, not a commitment
that it will port to TanuX or fit the base memory budget.

- Investigate genuinely portable independent engines and simpler HTML/CSS
  engines before choosing; evaluate platform dependencies, license,
  maintainability, security updates, memory use and real page workloads.
- Begin with local documents and a basic graphical viewer, then DNS, sockets,
  HTTP(S), established maintained TLS and certificate validation, tabs,
  downloads, accessibility and other capabilities as the target supports them.
- Treat complex scripting, multimedia and contemporary web compatibility as
  later measured options; do not promise full modern-web compatibility.
- Isolate untrusted content and network activity; require memory protection
  and a defensible security model before general-purpose browsing.
- Keep the browser optional. A browser engine may require much more RAM than
  the 32 MiB base desktop target; measure its own profile honestly.

## L2 — Lightweight native productivity suite

A coordinated collection of traditional workstation applications, not a
pixel-identical copy of Microsoft Office. Design a shared visual language,
document handling, shortcuts, printing/export and small native components.

- Start with a word processor / formatted text editor, spreadsheet supporting
  formulas and CSV, and simple presentation or page-layout tool.
- Consider drawing, calendar and contact tools once core workloads are usable.
- Prefer compact native and open exchange formats, with import/export of
  commonly used formats only as demonstrated; no Office binary compatibility
  guarantee.
- Share controls, file dialogs, fonts, undo and document primitives where
  useful. Benchmark startup time, idle and peak memory, save/load and
  spreadsheet recalculation with realistic documents.

## L3 — Native C and BASIC development environments

A workstation where people can write, build, debug and run software directly
on TanuX rather than always cross-compiling on a modern host.

- Native C: editor, small compiler/toolchain, assembler/linker as appropriate,
  diagnostics, debugger or trace facilities, SDK reference, example projects
  and native executable packaging. Retain host cross-build support.
- BASIC: an accessible custom environment inspired by classic visual BASIC
  workflows, with an original form/control designer, event-driven code editor,
  asset browser and run/debug workflow. No proprietary interface or dialect
  compatibility is implied.
- Both environments should share project tooling and asset formats where
  practical: forms, sprites, tilemaps, fonts, palettes, bitmaps and audio.
- Keep source and logical UI semantics portable where feasible; provide
  target profiles for GBC and PC rather than pretend both hardware platforms
  have the same capacity. Native development on GBC is a separate stretch goal,
  not a desktop prerequisite.

## L4 — Native multimedia and game development library

Create a TanuX-specific library with the broad role of classic DirectX:
a consistent API for game and multimedia development, not a clone of the
proprietary API or a compatibility layer. Consider the existing PocketGX
concept and GBUI semantic controls as separate but cooperating foundations.

- Begin with graphics surfaces, blits, sprites, tilemaps, primitives, fonts,
  frame timing, input events and resource loading.
- Add audio/mixing and music support, animation and optional graphics
  acceleration; later explore software 3D and supported hardware backends.
- Use native backends for CGB tile/sprite hardware and PC VGA/VBE or later
  graphics hardware. Define capability queries and explicit fallbacks;
  not all features are expected on every target.
- Share a documented SDK, asset pipeline and sample games with the C/BASIC
  environments. Prioritize predictable latency, memory footprint, bounded
  resources and measurable frame rates, not an oversized all-in-one runtime.

## Dependencies and sequencing

The initial shell, physical allocator, process model, storage/file system,
portable SDK, and desktop fundamentals come first. Browser networking and
security are prerequisites for general Internet browsing, not shortcuts.
Small productivity and development tools are good early proof workloads for
the shared SDK; the full suites, visual environment, multimedia library and
independent browser develop incrementally after the platform is ready.
Sequence and split these wishlist items by measured feasibility, not the list
order. Preserve a usable minimal floppy edition independent of large optional
desktop applications.
