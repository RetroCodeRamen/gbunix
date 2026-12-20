# Re-architecture brief: GBUFS and platform

Next: fix the structural problems in GBUFS and the platform around it. Design first, no code yet.

## Ground rules

### Compatibility

We're still building the system from the ground up, so there is no backward compatibility with past releases: on-disk format, file API, syscall numbers, IDs, process model and existing saves can all change. Write no migration code.

The one rule: everything that ships in the build must work with the new design. That covers every factory program, the SDK and its headers, recovery, G-Shell, Desk and the other desktop apps, the editor, tools, tests and docs, not just the kernel. For each piece, either update it to the new design or keep a compatibility path for it. Prefer updating it; keep an old interface only where updating would cost more than the shim, and list every shim you keep with the reason. Nothing in the build may be left broken or silently relying on old behavior.

### Releases ship the ROM only

A release is the .gbc file and nothing else. No .sav files, demo saves or full saves in dist/ or in GitHub releases. On first boot with blank or unrecognized SRAM, the ROM detects the geometry and formats a fresh volume itself, then boots normally. Sample content that used to live in demo saves (demo.sh, repeat.txt, sample text and so on) ships as read-only factory files in the ROM (for example /usr/share/examples), where users can copy it. Remove make_demo_save and the committed .sav files. Tests that loaded a prebuilt save must instead start from blank SRAM, let the ROM format it, and create their fixtures through the file API or the host tool.

### Hard limits

- Resident ROM after this work must be lower than it is in v0.7.3.
- New kernel code uses mnemonic helpers, not raw opcode bytes, and registers every address in state.py.

## Part 1: GBUFS

### What's wrong

GBUFS has become the home of every system feature: storage, updates, factory recovery, revision history (covers) and per-file restore. Each release fixed a failure by adding another special case. We now have ten journal action types (A5 to AE) each with its own replay validator, two overlay mechanisms (covers and copy-up shadows), two ROM directory formats (legacy records and RFS1), and 246 of 255 VFS IDs used. Crash safety is defined per operation, so users can't predict what survives a power cut. Saves also depend on the ROM build that created them: tombstones and bindings use build-order IDs, and the header stores no ROM identity.

### Goal

GBUFS stores files and keeps them safe. Nothing else. Updates, history and factory-restore workflows move up into ordinary programs or conventions on the file API.

The guarantee, in one sentence: "A save either completed or it didn't, at any size that fits in free space, and the factory system is always recoverable from /rom."

### Design rules

1. Reachability is the truth. Rebuild the allocation map at every mount from records and chains; never journal allocation. The mount walk is also the integrity check and fails closed into recovery.
2. One physical redo log: validate fully, write extents (bank, address, length, bytes) plus Fletcher-16, set one marker, apply, clear. Replay only copies bytes. No new action types.
3. Whole-file atomic writes: build new contents in unreachable blocks, then one commit swaps head and size. Keep an in-place delta only for small overwrites when the pool is full.
4. Store file size in the record.
5. Remove covers, cover history, block owner and fingerprint bytes, and legacy ROM records. All factory files go in RFS1 with a directory table. History, if wanted, is a userland convention (for example, publish keeps name~).
6. Store a ROM build hash in the header. Key overlay state by RFS1 entry or path hash, not build-order IDs. On a mismatch, mount user files and ignore overlay state until the user confirms.
7. Two-byte node handles (class plus index) replace 8-bit VFS IDs.
8. Size the record table from the detected geometry.
9. Zero-copy file renames via bindings, copy-up on first write, real cross-directory mv.

These rules are the floor, not the ceiling. If a cleaner design meets the guarantee with less code, propose it.

## Part 2: Platform

### 1. Execution and process model (highest priority)

Four task slots and a 4 KB single-bank app limit shape everything. Desk already hit the size limit and was split into Files and fileview, and G-Shell -> Desk -> Files -> fileview -> program now uses all four slots, leaving nothing for background jobs or pipes. Design the execution model that removes this ceiling. Evaluate at minimum:

- `exec`: a process replaces its own image and keeps its slot and PID, so launchers and helpers stop stacking.
- Execute-in-place for factory programs from ROM, so they don't need a WRAM copy or a fixed 4 KB bank.
- A larger or multi-bank app format for programs that need more than 4 KB.

Recommend one combination, with its cost in resident ROM, WRAM and launch time, and show how Desk, Files and fileview would use it.

### 2. Kernel owns policy that belongs in libraries

The on-screen keyboard rendering, readline, line history and the resident repair monitor all live in the kernel, and the syscall table grows every release (101 slots, with term_clear and term_refresh still listed twice). The kernel should arbitrate hardware: input sampling, display ownership, storage, memory and scheduling. Move keyboard appearance, line editing and history into a shared SDK library that apps link. Reduce the resident monitor to "load recovery or show an error." Generate the syscall table, SDK headers and ABI docs from one source of truth, and remove the duplicate slots.

### 3. The kernel must be readable by a person

Most kernel code is raw opcode bytes in emit() calls. Add a mnemonic layer and migrate modules to it as they are touched in this work, with "ROM still byte-identical" as the gate for pure refactors. Emit an annotated listing (address, bytes, mnemonic, label) into dist/ on every build. The goal is that I can read and fix a scheduler or filesystem bug by hand.

### 4. Real hardware is part of the release gate

Validation today is the instruction harness and PyBoy; physical coverage is "owner reported success, exact coverage unspecified." Define a short physical test pass (cold boot and first-boot format, shell, a pipe, editor save, Desk and Files, a power cut during a save) for a real GBC and the flashcarts we support, produce a checklist and result template, and make it required before any release that changes storage, timing or the process model.

### 5. Product focus (my decision, you propose)

The roadmap currently points at a desktop, an on-device C compiler, a Lua or BASIC interpreter, the Dock and in-cart updates. My working position: the identity is a real Unix-flavored computer where you write a program on the device and run it, with the shell and pipes at the center. Desk is a friendly launcher and file browser on top, not the main event. Propose a roadmap through 1.0 that serves that goal, say what to cut or defer, and list the decisions you need from me. Don't change the roadmap docs until I approve.

## Phase 0 deliverable

Write docs/ARCHITECTURE-V11.md and stop for my review. Do not write code in Phase 0. It contains:

- The GBUFS guarantee and fault model.
- The full SRAM layout with offsets, record and block formats, and the first-boot format sequence, including power loss during formatting.
- The new file API.
- A table mapping every current GBUFS operation and action type (including all A8 sub-actions) to prepare and commit extents.
- The recommended execution and process model, with costs and how Desk, Files and fileview use it.
- What moves out of the kernel into the SDK, what is deleted, and the generated syscall table plan.
- An inventory of every program, tool and SDK component in the build affected by this work, with its plan (update or shim, and why).
- Resident ROM, bank 15 and WRAM estimates against today's numbers.
- The physical test checklist.
- The proposed roadmap to 1.0.
- Open questions for me.

## After approval

One commit per stage. At every stage the whole build works: all factory programs, the SDK, tools and tests updated together, and all tests green (rewrite tests that assumed old behavior or prebuilt saves).

1. Derived allocation and first-boot formatting from blank SRAM.
2. Physical redo log (port AA and AB first).
3. Stored size and whole-file writes, used by the editor and > redirection.
4. Remove covers and legacy ROM records; move sample files into the ROM.
5. Node handles, RFS1-keyed overlay state, ROM hash.
6. Geometry-sized records, file bindings, copy-up on first write, mv, Fletcher-16.
7. The approved execution and process model; update Desk, Files and fileview to use it.
8. Move keyboard, readline and history into the SDK; shrink the monitor; generated syscall table.

The mnemonic migration and annotated listing happen alongside each stage, for every module the stage touches.

## Acceptance

- The store-boundary harness shows every GBUFS mutation ends in the complete old or the complete new state.
- A blank cartridge of every supported SRAM size boots, formats itself and reaches the shell.
- Every factory program runs against the new filesystem and process model.
- Opening a program from Files leaves at least one task slot free.
- dist/ and the release contain only the ROM (plus the annotated listing and layout reports).
- save_tool shares one layout definition with the kernel.
- The full suite passes on 128 KiB and 32 KiB.
- One journal format and one replay routine; no duplicate syscall slots; the syscall table is generated.
- Resident ROM is lower than in v0.7.3.
- The physical test pass is completed and recorded.
- Report before and after numbers for resident ROM, bank 15, cold boot (including first-boot format time), ls /usr/bin, editor save, a 4 KB write, Desk launch, and opening a program from Files.
