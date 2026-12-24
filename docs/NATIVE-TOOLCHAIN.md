# Native GB/UNIX development toolchain

## Target and current reality

Stock Game Boy Color (GBC), SM83 CPU at normal speed (~4.19 MHz), 32 KiB WRAM, 16 KiB VRAM, supported MBC5 cartridge with banked ROM and up to 128 KiB battery SRAM. Not GBA, ARM or enhanced external hardware. The target is offline development on the handheld: edit, interpret or compile, assemble, link, save and run. No remote compiler, PC, ESP32 or network dependency. Desktop SDCC and the existing host Python compiler remain useful for bootstrapping and cross-development; neither is presently a native handheld compiler.

The [agreed design direction](DESIGN-DIRECTION.md) keeps familiar languages and genuine native output distinct. No general-purpose Lua/BASIC interpreter, native assembler, linker or on-device C compiler has been shipped in v0.7.1.

## Roadmap

| Milestone | Deliverable |
|---|---|
| 0.6.x | More directory capacity, streaming files, robust recovery, bank ownership and bounded working memory |
| 0.7.x | Kernel consolidation, durable storage, input events, native editor and reusable graphics/input APIs |
| 0.8 | Hardware control and optional GB Dock, not a prerequisite for programming |
| 0.9 | Native SM83 assembler and GBX writer: standalone edit/assemble/save/run of a single-file program |
| 0.10 | Native linker, object files, a small library and multi-file programs |
| 0.11 | Measure compact Lua-compatible subset versus structured BASIC on actual SM83; select one native userspace interpreter |
| 0.12 | Incremental native C-subset compiler using the assembler/linker foundation; retain genuine native C development as a target |
| 1.0 | Verified offline edit/assemble/compile (C subset)/link/save/run workflow, documented stable toolchain ABI and validation of the selected interpreter against its measured contract |
| Post-1.0 | More complete C, optimization, multi-module/banked code and compiler self-hosting research |

## Three levels of programming

| Environment | Role |
|---|---|
| G-Shell / sh | Automation and OS scripting (extend quoting, variables/environment, exit status and control flow incrementally) |
| Lightweight Lua-compatible subset (preferred), structured BASIC (fallback) | Approachable interactive programs, games and graphical applications |
| Native SM83 assembly and restricted C | Compiled GBX applications, libraries and performance-sensitive programs |

Forth is deliberately not the planned language. Familiarity and usability are important. Full desktop Lua or Python compatibility is not a promise. A measured feasibility study should precede the interpreter choice, and only one general-purpose interpreter is planned.

## Interpreted language feasibility

Prototype equivalent small programs using a bounded Lua-like VM/parser and structured BASIC design. Lua's familiar expressions, explicit blocks, functions and simple extension interface fit the goal of accessible general-purpose scripting; BASIC offers simpler parsing/line entry and a valuable low-memory alternative. Python-style syntax is attractive but full Python runtime semantics and library compatibility are beyond the assumed budget. Avoid declaring full language support if only a subset is implemented.

- Define a deliberately small syntax/semantics set: variables, expressions, branching, loops, functions or subroutines, bounded strings and collections, and OS services. Choose numeric types and limits from the measurements and document unsupported features precisely; do not silently change semantics.
- Implement the chosen interpreter as its own native GBX with ordinary source files (interactive mode where feasible). Expose console, file/descriptor I/O, input and graphics through native OS ABI and shared libraries. Keep OS logic outside the interpreter. Text entry must work with the joypad keyboard and optionally a dock keyboard.
- Bound source/parser nesting, VM stack, allocations and instruction/statement budget between cooperative yields. Check cancellation at safe points, avoid kernel recursion or reentrancy and close/reclaim owned resources after syntax/runtime errors, normal return or cancellation. Native code remains trusted; this is not MMU isolation.
- Account for the current 4 KiB compact executable arena and measured standalone workspace (currently up to 20 KiB for eligible applications). Investigate safe native banked code or streaming passes if required; reject unsupported group execution rather than corrupting memory. Compare cartridge capacity, linked payload, free resident ROM, peak WRAM/stack, scratch SRAM, execution instructions/frames, input latency and context-switch traffic.
- Benchmark equivalent console programs, a file-processing script, loops/functions, error/exhaustion cases and an interactive graphics program. Test saved source reload, yield/cancel behavior and responsiveness alongside runnable peers where group mode is supported. Test on actual PyBoy and physical GBC with normal speed and supported SRAM. Select Lua if practical; choose BASIC if it provides substantially better fit or usability. Do not add a second interpreter just to cover a missing feature.

Illustrative future Lua-subset workflow (not implemented or an API contract):

```lua
local count = 0
while count < 5 do
    print(count)
    count = count + 1
end
```

    edit hello.lua
    lua hello.lua

## Native compilation architecture

Stream source through VFS descriptors. Use bounded lexer and parser state; prefer simple recursive descent with explicit depth bounds or iterative parsing where needed. Store symbols, fixups and intermediate data in owned WRAM banks or scratch files. Keep immutable compiler modules and runtime library code in ROM where appropriate. The current loader copies executables into WRAM; investigate fixed-bank trampolines and safe banked code before committing to a larger execution model. Generate SM83 machine code directly or emit assembler/object records for a separate native assembler/linker. Support forward references, checked relocations, bounded section sizes and a documented CRT and calling convention. The linker emits valid GBX images using the same native loader contract as other programs. No interpreted C or prewritten binary-template substitution qualifies as compilation.

Start with a restricted, documented C subset: 8-bit char, 16-bit int, scalars, arrays, pointers, expressions, conditionals, loops, functions, string literals, simple declarations and calls to a minimal native runtime (console and descriptor I/O). Specify arithmetic, signedness and calling conventions explicitly; diagnose unsupported constructs. Add multi-file compilation, richer types, recursion, preprocessing and library linkage incrementally. Full ISO C and a native SDCC port are not required for 1.0. Keep the native compiler goal even if the interpreted-language milestone precedes it; do not substitute a scripting runtime for it.

## Acceptance gates

- Assemble original source containing labels, branches and calls; compare generated bytes with an independent reference and execute the binary on SM83.
- Compile C source with variables, control flow, function calls and runtime I/O. Change literals and logic on the handheld and verify changed executable bytes and behavior.
- Use ordinary user files for source and output; preserve existing output on failed builds. Apply the planned unified durable publication contract before claiming robust on-device output. Test syntax errors, unresolved symbols, bounds, excessive nesting, insufficient WRAM and out-of-space errors. Never silently overwrite input source.
- Measure code size, peak WRAM, scratch SRAM, elapsed compile time and output size. Avoid unbounded kernel stacks and unsafe bank switching; reject unsupported concurrent execution modes.
- Test actual PyBoy joypad-driven edit/build/run and then repeat on a physical GBC with supported cartridge. A matching desktop SDK may bootstrap the toolchain ROM but cannot perform any step in the on-device acceptance workflow.
- Demonstrate persistent source and native executable after reset; document exact supported syntax, ABI, limitations and recovery workflow.
- Self-hosting means compiling the compiler's own source on GBC and running the resulting compiler. Treat this as a separate research gate, not an existing capability.

Illustrative target workflow (not implemented yet):

    edit hello.s
    as hello.s -o hello.o
    ld hello.o -o hello
    run hello

    edit hello.c
    cc hello.c -o hello
    run hello

Current resource foundations: GBUFS 10 provides inline files and journaled output publication, plus bounded replacement (not general crash-safe writes). See [durability](DURABILITY.md). Verify full writes and valid GBX before publication. See [memory](MEMORY.md) for the current 20 KiB standalone limit and dynamic group workspace up to 16 KiB; compiler workspaces should favor standalone mode and bounded streaming. Alpha formats and APIs may change before the 1.0 compatibility review. Preserve user data and historical releases.
