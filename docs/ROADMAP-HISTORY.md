# Historical roadmap and milestones

**Archive:** chronological alpha notes, preserved for provenance. Obsolete limits and plans are intentional. Use [the current reference](ROADMAP.md) for present behavior.

# GB/UNIX development roadmap

Design target: Game Boy Color, native SM83 kernel, Unix/FUZIX-inspired source-level interfaces, text-first shell with graphical input, immutable ROM base, versioned writable system overlays. No assumption of FUZIX binary compatibility.

| Release | Scope | Status |
|---|---|---|
| 0.1 | Boot, shell, persistent text files | Implemented |
| 0.2 | Hierarchical SRAM filesystem, descriptors, ABI | Implemented |
| 0.2.1 | Merged VFS, ROMFS, larger SRAM extents, mount policy, migration | Implemented; emulator test pending |
| 0.2.2 | MBC5 128 KiB SRAM, staged system covers, shared allocator, binary-safe ABI, experimental IR transfer | Implemented; physical/emulator validation pending |
| 0.2.3 | Bounded history, journaled activation, rollback and immutable factory mode | Implemented; instruction-tested, emulator pending |
| 0.2.4 | Chained binary files, 16-bit offsets, expanded directory records, allocator integrity | Implemented; emulator pending |
| 0.3.0 | Native loader, memory arena, PATH lookup, executable command covers, reset recovery | Implemented; instruction-tested |
| 0.3.1 | Terminal hook, boot-success marker, banked application data | Implemented |
| 0.3.2 | Multi-block executable covers, link integrity | Implemented |
| 0.3.3 | Dense storage redesign and length validation | Implemented; instruction-tested |
| 0.4.0 | Restricted native C compiler, partial libc, adapted Unix utilities | Implemented; instruction-tested |
| 0.4.1 | Interactive stdin, FILE streams, literal formatting, compiler density, more utilities, Intel HEX packaging | Implemented; instruction-tested |
| 0.4.2 | Banked native and C modules, far-call ABI, experimental SDCC linker bridge | Implemented; SDCC invocation unverified |
| 0.4.3 | Initialized-data bridge, eight libc helpers, FUZIX uniq adaptation, tail/strings, six-bank executable covers | Implemented; actual SDCC still blocked |
| 0.4.4 | Verified SDCC, curses-style terminal, PyBoy smoke test | Implemented |
| 0.4.5 | SDCC argv, file descriptor bridges, two migrated FUZIX adaptations and new sum port | Implemented |
| 0.4.6 | Compact SDCC images, linked libc, FILE/formatting, editor, SDCC uniq | Implemented |
| 0.5.0 | Two-task cooperative scheduler, saved contexts and byte-mailbox IPC | Implemented |
| 0.5.1 | GBTop, dynamic single child, process inspection, termination, CGB terminal palettes | Implemented |
| 0.5.2 | Four task slots, 64 Hz active-time accounting, four-row GBTop | Implemented |
| 0.5.3 | Blocking receive/wait, timer sleep, idle accounting and GBTop active-time view | Implemented |
| 0.5.4 | GBTop per-cell color bars, CPU sorting, process names/details | Implemented |
| 0.5.5 | Persistent shell scheduler, background jobs and GBTop attachment | Implemented |
| 0.6 | Local devices, virtual filesystems and cartridge/system resource management | In progress |
| 0.6.0 | Live PROCFS/DEVFS, ps and resource baseline | Implemented |
| 0.6.1 | MBC5 ROM banking, fixed-bank reader and packed factory archive | Implemented |
| 0.6.2 | Mount ROM-backed factory applications and resources, remove SRAM duplicates | Implemented |
| 0.6.3 | Writable directory expansion, v9 migration and full allocation validation | Implemented |
| 0.6.4 | Inline small-file allocation and journaled compiler output publication | Implemented |
| 0.6.5 | WRAM ownership, task workspace leases, live inventory and native C memory API | Implemented |
| 0.6.6 | Integrated on-device self-test in the normal ROM | Implemented |
| 0.6.7 | Independent GBUFS/SRAM probes and failure codes after physical storage failure | Implemented; physical retest pending |
| 0.6.8 | Detailed on-device storage failure trace | Implemented; hardware result pending |
| 0.6.9 | Adaptive SRAM geometry and capacity-bounded GBUFS | Implemented; physical retest pending |
| 0.6.5.1 | Structural audit: source module separation (after 0.6.9) | Implemented |
| 0.6.5.2 | Shared kernel state and selected WRAM reservations | Implemented |
| 0.6.5.3 | Terminal service boundary | Implemented |
| 0.6.5.4 | Native foreground child lifecycle | Implemented |
| 0.6.5.5 | Independent G-Shell GBX, replaceable via writable overlay | Implemented |
| 0.6.5.5.1 | G-Shell performance pass: bulk console input and single redraw | Implemented |
| 0.6.5.6 | Boot init, configurable shell and recovery | Implemented |
| 0.7 | Graphics, windowing and graphical desktop | Planned |
| 0.8 | Serial, programmable IR, hardware control and GB Dock | Planned |
| 0.9 | Native assembler, linker, C-subset compiler and IDE | Planned |
| 1.0 | Stable standalone OS, native development and validated optional dock | Planned |
| Post-1.0 | Expand native C coverage; attempt compiler self-hosting | Research goal |
| Later / hardware expansion | Custom cartridge | Deferred |

## 0.2.2 acceptance criteria — writable system covers

- Keep ROM immutable. Use stable ROM file IDs and explicit overlay metadata; do not confuse legacy root shadowing with a patch.
- Resolve active replacement first, ROM base otherwise. Historical revisions are not automatically active. Direct writes to immutable ROM remain rejected; patch commands stage modifications explicitly.
- Introduce binary-safe length-based storage and reusable blocks. Maintain a documented SRAM budget, storage exhaustion checks and migration from format 3.
- First prove a replacement of `/boot/version` (ordinary data) and a ROM text resource; the same lookup must work through shell and descriptor ABI. Provide a factory view that bypasses covers.
- Stage a replacement, validate base identity/checksum and length, then activate. On failed validation or insufficient space leave the original active. No execution patches until loader and recovery are present.

## 0.2.3 acceptance criteria — history and recovery

- Per-file revision IDs, active revision pointer, previous revision retention and factory revision 0. Full replacement first; optional differential patches later, with explicit base checksum and bounded reconstruction.
- Commit staged data and checksum before switching active metadata. Use redundant commit records with checksums or an equivalent crash-safe protocol. Test interruption at each write boundary.
- `patch list`, `patch stage`, `patch commit`, `patch history`, `patch rollback`, `patch restore`, `patch verify`, `patch gc` (names subject to input constraints). Keep revision metadata outside the visible merged namespace or expose it through explicit read-only views.
- Immutable ROM recovery path: boot chord before overlay activation, factory boot ignores covers, preserve user data, and validate patches. Boot success marker and fallback after failed boot.
- Test reboot, rollback across multiple revisions, storage exhaustion, corrupt data/metadata and interrupted commit. Keep the last known-good revision pinned. Do not enable native code patches until 0.3.

## 0.3 acceptance criteria — executable and dispatch integration

- Implement independent SM83 program loading and a versioned ABI, memory reservations, bounds checks and exit to shell. Support ROM-backed native code and bounded executable WRAM region; do not assume SRAM capacity equals directly mapped executable memory.
- Use stable file identity and entry metadata for actual executable files in `/bin` and `/usr/bin`; existing text manifests are only interim descriptors. PATH resolver consults active cover. Factory executable must always remain available to recovery.
- Introduce writable dispatch for selected patchable kernel services; immutable boot and recovery are not replaceable. Validate ABI, base hash, entry points and memory budget before activation. No hardware memory isolation; native patches are trusted code.
- Test original and patched execution, manual rollback, rejection of malformed or oversized programs, and boot with all covers disabled.

## Constraints and decisions

The standard build uses a 32 KiB ROM and declares 128 KiB battery-backed SRAM with non-rumble MBC5, on stock GBC hardware with an appropriately equipped cartridge. Target maximum: 8 MiB ROM (512 banks) and 128 KiB SRAM (16 banks); use 9-bit ROM bank IDs and fixed-bank trampolines when expanding ROM. Current build actually uses ROM banks 0 and 1 only. A custom cartridge may expand storage later but is not required for the current build. 0.2.1 uses fixed extents rather than a shared allocator to preserve existing file IDs and simplify migration; this is interim. Device files, live proc files, native executable covers, real rollback and crash-safe commits are not implemented in 0.2.1.

## 0.2.2 implementation notes and next acceptance criteria

- 240 reusable 512-byte blocks span SRAM banks 1–15, shared by regular files and staged/active covers. Bank 0 preserves metadata and old migration extents. One-block/255-byte payload and 24-record limits remain. Next extend metadata capacity, chain blocks with 16-bit offsets and lengths, and reclaim old extents after migration support is stable. Add integrity checking/rebuilding of allocation metadata.
- Full replacement covers work through the VFS and ABI; immutable ROM view, explicit staging/activation, factory restore, and checksum fallback work. Prior active non-factory revisions are released; no historical rollback yet. Add revision retention, strong checksums, redundant commit records, recovery boot chord, and fault-injection tests in 0.2.3.
- IR transport v0 uses bounded pulse-pair frames with length and CRC-8. Digital loopback passes, physical range and timing remain untested. For the device layer, expose `/dev/ir` where useful. Reliable packet framing, acknowledgements, retries, larger transfers, discovery and patch import/export may be deferred until the transport hardware is ready. Never auto-activate incoming files. Consider normal/double-speed compensation and real-hardware timing calibration.
- No arbitrary ROM overlay execution yet. Loader will need a mapped ROM path, executable WRAM reservation and 9-bit bank-aware access.

## 0.2.3 delivered / deferred

- Three relative history slots per file, factory revision 0, preview and validated rollback, journaled activation/restore/rollback/GC; 16 full-history commit power-cut snapshots tested. Explicit factory mode (Start+Select), corrupt-journal write lock and emergency overlay reset preserving ordinary file records.
- Permanent revision IDs, pinned last-known-good policy independent of the three-slot retention cap, differential patching, stronger checksums, automatic boot-success watchdog and comprehensive power-cut testing remain future work. Boot-success fallback is required before enabling native system patches in 0.3.
- 0.2.4: replace the ABI and save layout where useful; chained blocks, 16-bit offsets, larger metadata, cross-bank files, exhaustion and reclaim tests. Legacy migration is not a release requirement. Existing IR protocol stays 255-byte maximum until chunked transfer is introduced.

## Alpha engineering policy (0.2.4 onward)

We control the whole project and there are no external consumers yet. Break internal APIs, file formats, memory layouts and tools when it improves the design. Update all current callers, tests and documentation together. Do not silently destroy existing user data: refuse old saves or provide an explicit export/migration tool only when useful. No backward compatibility requirement before 1.0, even if an external developer ecosystem emerges earlier. Review the compatibility policy at 1.0.

## 0.2.4 delivered / deferred

- 48 directory records, chained ordinary files (up to 61,200 bytes total), four 16-bit descriptor offsets and absolute seek. Read/write remain bounded to 255 bytes per call; short writes report progress.
- Full 240-block allocation exercised, cross-bank binary overwrite, truncate, unlink, corruption check, recovery of ordinary allocation map, legacy save refusal. Offline checker and importer.
- 255-byte patches, scripts and IR frames deliberately remain bounded; large inputs explicitly rejected. Remaining physical block space is reserved. Future block redesign can reclaim it without maintaining v6 compatibility. Ordinary writes are not journaled; on-device full fsck and comprehensive crash recovery remain future work.
- Next: 0.3 native loader, real executable records and PATH resolution, memory allocator. Keep executable patching gated on automatic failed-boot recovery; split into 0.3.x slices if needed.

## 0.3.0 outcome and next slice

- GBX/3 fixed-address 4 KiB image loader, 16-bit chained file reads, raw argument string, exit status and descriptor cleanup, per-application bump allocator. Standalone SDK packer and five sample applications, demo save and /usr/bin installer.
- ROM command records now contain mapped entry pointers; PATH lookup uses filesystem identity instead of a shell command-name comparison table. Command-level binary overlays and factory restoration work. Builtin manifests are still readable descriptions, not exported raw binaries.
- Persistent interrupted-app marker triggers one factory-mode boot; factory boot chord remains available. No automatic startup patch execution or watchdog.
- Deferred to 0.3.1: writable kernel syscall dispatch, true boot-success tracking, improved patch validation and stronger isolation where software allows. Expand executable memory beyond one bank and patch payload capacity before a public SDK. Consider 508-byte payload blocks to reclaim wasted SRAM, then move to a small C runtime and FUZIX utility ports. No compatibility promise between alphas.

## 0.3.1 outcome

- ABI v4; five allocatable 4 KiB WRAM data pages in banks 2–6; 4 KiB code/heap bank 1; bank 7 reserved for executable terminal hooks. Copy-based access, bounds checks, zero-on-allocation, page release and automatic cleanup. Native image remains 4 KiB.
- Public `putc`/`puts` dispatch through a versioned GBH/1 character-transform cover on `/lib/putc.hook`. Existing patch transaction/history and factory mode apply. Immutable internal terminal output is not hooked. Trusted native leaf code only; other kernel services are not yet patchable.
- Persistent boot-in-progress marker, reset during hook recovery, six demo apps and two hook files. Existing v6 disk layout retained for engineering simplicity; GBX/3 is intentionally incompatible.
- Deferred storage redesign and large executable covers to 0.3.2, before C runtime: reclaim reserved half-block payload, update metadata/offsets/checksums and all tools together, support multi-block immutable cover chains and journaled reclamation; retain factory recovery. Expand actual executable banking only once code trampolines and relocation strategy are designed. No backwards compatibility requirement.
- 0.4 remains the small C library and FUZIX utility source ports. Full emulator/hardware and physical optical IR testing remain pending.

## 0.3.2 outcome

- v7 save format, no migration. Ordinary files and ROM covers share the chain allocator. Full GBX image plus header (4,104 bytes) can be staged, committed, executed and rolled back. Hooks remain 255-byte covers.
- Validates every cover block before resolution; independent copy ownership, immutable fallback on corruption, link complement validation and offline checks. Multi-block history eviction uses existing journal replay; 18 interruption points tested.
- Density unchanged: 240 blocks, 255 payload bytes each. This is not to maintain backward compatibility; a dense block design requires changes to the cache, lengths, block addressing, shell/IR callers and recovery simultaneously.
- Next 0.3.3: replace storage design with near-full 512-byte payload blocks or another dense layout; use 16-bit lengths/offsets as appropriate, revise cache and allocation, verify on all 16 banks, then proceed to C runtime. Larger native code banking, broader hooks and robust IR remain outstanding.
- Standing alpha policy confirmed: no backward compatibility requirement whatsoever until 1.0 review; all internal structures and tools may change. Prioritize working current releases and avoid destroying old saves.

## 0.3.3 outcome

- Clean v8 filesystem: 504-byte payload per 512-byte block, 240 blocks, 120,960 aggregate payload bytes (118.125 KiB). 16-bit block lengths and offsets; 64,512-byte ordinary file ceiling. Eight bytes overhead per block. Shared ROM cover chains now need at most nine blocks; 4,104-byte cover cap and 255-byte GBH hook cap remain.
- Cache moved to fixed WRAM CD00–CEF8; updated ordinary I/O, VFS overlays, history reclamation, loader signature checks and offline tooling. Existing ABI v4 retained because signatures remain suitable, not due to a compatibility requirement. Old saves are refused.
- Full 240-block runtime write/reclaim verified, plus boundary tests, partial writes at the file limit and pool limit, malformed length rejection, native execution, hook rollback, history and journal fault injection. Stronger checksums and on-device full fsck remain outstanding.
- Next 0.4: minimal C runtime and FUZIX-source utility ports, standard streams and argument handling, begin with separately compiled simple utilities and a reproducible compiler toolchain. Future native bank-aware executable support, robust transport, scheduler and UI remain planned.
- Compatibility policy unchanged: no backward compatibility requirement before 1.0; change internal structures freely when useful.

## 0.4.0 outcome

- Independent C-to-SM83 restricted compiler and partial libc, argc/argv, stdout/stderr, numeric descriptors and chunked binary I/O; nine compiled apps with demo save. Two FUZIX adaptations (`wc`, `cmp`), original `head` and `grep`, equivalent `true` and `false`.
- SDCC/GBDK unavailable in this build environment; compiler is intentionally incomplete and not standard C. Prioritize SDCC integration, conventional signed semantics and real stdin/stdio in 0.4.1 before wider FUZIX imports. Then 0.5 multitasking/IPC.
- Preserve no alpha backward compatibility unless useful. Review compatibility at 1.0. Native apps remain limited to 4096-byte images.

## 0.4.1 outcome

- Added native `console_getchar` at 3042 and line-oriented fd 0; EOF and keyboard editing tested. Added unbuffered FILE-style stream functions, direction checks and EOF/error state, literal printf/sprintf/snprintf specialization, and small string functions.
- Rebuilt all C apps; original basename, dirname, capture, streamdemo, readline and fmtdemo added. Reduced image size with dead static-data elimination and shorter boolean/if code.
- Added verified Intel HEX to GBX adapter for external linked images. No SDCC installed; DNS lookup to Debian mirror failed. Do not confuse this adapter with verified SDCC integration.
- Next 0.4.2: get a mature compiler in a suitable build environment, define conventional CRT/linker/ABI, add bank-aware code or overlays, then port larger FUZIX utilities. General signed C semantics and real variadic calls remain unimplemented in interim compiler.
- Pre-1.0: freely replace formats, APIs, ABIs, memory maps and tools. Review backwards compatibility at 1.0.

## 0.4.2 outcome
- GBX/4 explicit banked payloads, up to 24 KiB in banks 1–6; new far call ABI at 3045 with nested mapping restoration. Protect code banks from data allocator. Bank 7 remains hooks; hooks restore caller bank.
- Two new demo apps: `fardemo` (assembly), `cbank` (three independently compiled C modules, file I/O in secondary bank). Total 23 installed demo executables. C module tool is not automatic banked linking.
- Experimental SDCC bridge with fixed startup and stack-convention console wrappers, tested on synthetic linked SM83 image. SDCC unavailable (no installed compiler, DNS failure); no claim of end-to-end compiler validation. Next 0.4.3: get actual SDCC build and test, complete CRT including initialized data/argc, add libc and genuine source ports. Multi-bank system covers and automatic linking still outstanding.
- No pre-1.0 backward compatibility requirement; retained disk layout because the changes do not require a redesign. Full hardware and emulator validation still required.

## 0.4.3 outcome
- Maximum cover 24,584 bytes / 49 blocks; supports all six GBX code banks. Tested bank 6 far call, persistence, source independence, restore and rollback. GBH unchanged.
- Three new native C utilities: `uniq` (public-domain FUZIX algorithm adaptation), `tail` and `strings` (original implementations). 26 demo executables. Eight new libc string/character helpers.
- SDCC packer accepts validated paired `_INITIALIZER` / `_INITIALIZED` sections and materializes initialized data in the GBX payload. Synthetic linker-image execution passed; no actual SDCC binary available (DNS failure), no claim of complete toolchain validation. `test_sdcc_real.py` is the explicit acceptance gate. Conventional argc/argv for SDCC, broader libc, automatic far linking and curses remain unimplemented.
- Next: 0.4.4 prioritize a real SDCC environment and terminal API; do not expand the interim compiler indefinitely. Then 0.5 scheduler and IPC. Compatibility review at 1.0 only; formats, APIs and architecture may change freely until then.


## 0.4.4 outcome

Real SDCC 4.6.2 freestanding compiler/linker/loader path verified, including initialized and BSS data. Four native terminal calls and four SDCC wrappers, small curses-style header and independent interactive menu. 29 executables in demo save. PyBoy 2.9.0 verified actual ROM boot, joypad, SDCC demos, menu, SRAM write/read and persistence. Full libc/POSIX, new upstream ports, multitasking and physical hardware validation remain future work.

## 0.4.5 outcome

Eight actual SDCC programs, 34 native apps overall. Conventional argument startup, 9 stack-call filesystem bridges, access-mode enforcement, binary chunking, absolute seek, truncate and append. New upstream sum adaptation retains original public-domain notice; wc/cmp adaptations compile with both compilers. Full POSIX, FILE/printf for SDCC, automatic bank linking and deeper terminal apps remain deferred. Prioritize smaller SDCC images and library linking before scheduling.

## 0.4.6 outcome

Compact SDCC GBX payloads, dynamic code/data layout, separately compiled indexed libc archive, unbuffered FILE streams and bounded variadic printf/snprintf. Native 200-byte text editor and migrated FUZIX-derived uniq. Default and complete saves separate to leave directory capacity. No new upstream source port, ROM-resident application loader, general allocator or full POSIX added in this slice. Prioritize process state, stack architecture and cooperative scheduler before expanding applications further.

## Networking and external hardware policy

Networking is optional and is not a prerequisite for 1.0. GB/UNIX must remain fully useful offline on a stock Game Boy Color with its supported cartridge. Prioritize process management, IPC, local filesystem/device interfaces, terminal and graphics, and the SDK. Generic descriptor ownership, blocking/wakeup semantics and a byte-stream device abstraction should accommodate future transports without implementing network protocols now. The planned ESP32 link-port accessory will own Wi-Fi, TCP/IP, DNS, DHCP, TLS and socket buffers. GB/UNIX will eventually expose a small socket-like API over a framed, flow-controlled synchronous serial protocol, with disconnect/error handling and a mock transport for tests. Do not commit to packet formats, timing, pinout or a native TCP/IP stack before the accessory is prototyped. A native stack is only worth revisiting for a raw-packet network adapter or an explicit educational goal. Existing IR functionality remains; expanded transport is optional and hardware-gated. No release tag or executable change is needed for this roadmap decision.

## 0.5.0 outcome

A flag-2 GBX image launches two prelinked tasks in WRAM banks 1 and 2. The scheduler saves/restores BC/DE/HL and the return frame, stack snapshot, descriptor table and CWD; PID-local mailboxes, explicit exit and peer status are implemented. Bank 6 holds context snapshots. Root exit status is reported after both tasks terminate. No dynamic spawn, arbitrary background tasks, preemption, blocked-process scheduler, kernel reentrancy, protected memory, or network stack. Full-screen terminal and blocking console input are disabled for groups. The next slice should improve lifecycle and wait semantics before adding more task types. ESP32 networking remains hardware-gated after 1.0.

## 0.5.1 outcome

GBTop is a genuine native monitor, built with SDCC. It dynamically loads an ordinary single-bank peer executable from the filesystem rather than bundling its worker. The process API exposes states, dispatch counts, open descriptors, mailbox occupancy and exit status, with leader-only kill and frame-paced input. CGB row palettes support colored headers, selected rows and warnings. PyBoy verifies VRAM attribute selection and restoration, custom app launch and natural/forced exits. Remaining: system-wide monitoring outside a two-task foreground group, additional task slots, blocking IPC and wait, timer-based runtime accounting, process names beyond the launch path, and a live procfs. No native TCP/IP work.

## 0.5.2 outcome

Four native cooperative contexts, dynamic spawn into PID 2–4, independent per-task paths, descriptors, stack snapshots, data and mailboxes, selective kill and slot reuse. Hardware timer interrupt measures active elapsed ticks at 64 Hz. GBTop 0.2 defaults to three worker processes, with a four-row color table and Start toggle between ticks and dispatches. PyBoy verifies all four hardware counters advance at the expected aggregate rate, selective kill freezes only the selected counter, and timer shutdown on shell return. Still foreground groups, not preemption or system-wide monitoring. Blocking IPC/wait and idle-aware utilization remain next; networking stays deferred. Physical GBC testing is the next hardware validation gate.

## Release checklist — README screenshots

Starting with the 0.5.2 gallery, actual emulator screenshots are a release deliverable for every minor milestone: 0.6.0, 0.7.0, 0.8.0, 0.9.0, 1.0.0, and subsequent X.Y.0 releases. Patch releases do not require a refresh unless a substantial visual change warrants one.

- Build and test the exact release ROM and its matching demo save.
- Capture real rendered LCD frames from that build, using normal joypad input. Use CGB mode, preserve the native 160×144 PNGs, and avoid mockups or reconstructed tile-map images.
- Show the shell, the major features of the new milestone, and representative existing applications. Refresh the capture scenarios when the UI or commands change.
- Store screenshots in `docs/screenshots/<version>/`, with a capture manifest recording the version and ROM/save SHA-256 hashes. Keep previous version folders.
- Update the README gallery and its version caption, review every PNG for readability and correct UI state, and verify the relative image paths.
- Include the screenshot changes in the release source commit **before** creating the tag and matching source archive. Do not move or rewrite historical release tags.

The baseline gallery was captured after 0.5.2 was published; it is a documentation-only follow-up. Its manifest identifies the original released ROM and save. The reusable capture tool is `tools/capture_screenshots.py`; run with the release's version and adapt the UI scenarios as needed.


## 0.5.3 outcome

Blocking receive and leader waitpid now park the task instead of polling. Timer-driven sleep wakes tasks after 1–255 ticks; the idle scheduler halts when no task is runnable but a sleeping task can wake. Entirely deadlocked groups abort to the shell with status 125. GBTop 0.3 uses actual idle and active tick deltas for a percentage view, retains ticks/dispatch modes, and shows blocked, waiting and sleeping states. Four foreground tasks remain the limit. Send still uses a nonblocking one-byte mailbox; no buffered pipes, preemption, background shell or system-wide process namespace. Physical validation remains pending. The 0.5.2 screenshot gallery is intentionally retained until the next minor milestone.

## 0.5.4 outcome

GBTop 0.4 uses per-cell CGB palettes for three utilization bars (CPU active share, SRAM allocation, and reserved WRAM banks), state indicators and highlighted selection. It sorts by PID or sampled CPU share, retaining the selected PID even when rows reorder. The details view shows the saved executable basename, cumulative ticks and descriptor count. Kernel launch-path metadata is available through proc_namechar; prelinked peer is labeled [peer] because it has no independent filesystem path. Terminal attribute storage is packed into 180 bytes of fixed WRAM. The monitor remains confined to its foreground process group. The README screenshot gallery stays at 0.5.2 until a minor milestone.

### Background job architecture gate

The current scheduler is entered from the native loader with a saved parent shell stack and returns only when its group terminates. The shell and foreground application currently share global command, terminal, loader, VFS scratch and active-stack state. Do not make a background job by simply returning early from proc_run: that would invalidate saved shell frames and could cause the next launch to overwrite a live task bank.

Next, introduce a scheduler-owned shell context and persistent task table, with explicit memory bank ownership across launches and a foreground console owner independent of PID. Move shared launch arguments, working directory and descriptor context into task-owned records. Keep kernel calls synchronous/non-reentrant initially. Give the shell a frame-paced cooperative scheduling boundary and let it wait for foreground completion without destroying unrelated tasks. Define process creation, cleanup, exit collection and reset recovery before exposing background launch commands. Then let GBTop attach to the persistent table without spawning demo workers and add ps/procfs inspection. Verify background tasks survive shell commands, two launches cannot overwrite each other, and console input ownership is exclusive. Retain the existing 32 KiB WRAM budget and offline-first hardware policy; no preemption or networking is required.

## 0.5.5 outcome

Persistent scheduler mode uses PID 1 for the ROM shell or its current single-bank foreground application; child slots 2–4 survive shell commands and GBTop attachment/detachment. The shell yields at its main-loop boundary. The loader rejects multi-bank images while jobs are active; worker output is discarded, and destructive directory/system operations are guarded. The background launch path and CWD are copied into task records; each task retains independent descriptors and saved stack. The reset marker remains set while a worker is alive, but jobs are not persisted across reset. GBTop 0.5 attaches to existing jobs rather than spawning a demo group, and leaves them alive when closed. Legacy foreground groups remain supported. Shell commands: bg PATH, jobs, kill PID, bgstop. The final tests exercise actual emulator joypad entry, multiple workers, shell/native application execution, attachment and detachment, selective kill, and reset recovery.

Remaining: independently scheduled shell/foreground contexts, richer argument passing and console routing, wait/reap semantics, PID generations and foreground blocking input while jobs are active. Timer accounting includes shell polling, and ordinary non-yielding commands still monopolize the CPU. No preemption, protection or networking. 0.6 begins local devices/procfs; refresh the full README gallery at that milestone. Physical GBC testing is now the next validation gate.


## Resource utilization requirement

Use the entire useful CGB and MBC5 resource envelope, not an arbitrary 32 KiB ROM limit. Prioritize banked ROMFS and factory executables before adding large application suites. Preserve writable SRAM for user data, installed software and overlays. Account for all memory and devices without allocating resources merely to fill them.

See [resource architecture and release gates](RESOURCE-PLAN.md). Extend the 0.6 cycle as necessary. Each release must report actual ROM size, SRAM blocks and records, WRAM reservations and known conflicts. Preserve the tagged 0.5.5 hardware-test baseline. Hardware-dependent timing changes require validation; ESP32 networking remains deferred.

## 0.6.0 outcome

Live proc files, null/zero devices, native descriptor support, measured resource report, byte-identical compressed font and ten real screenshots. ROM directory full at 64 entries; full demo has zero free writable records. Next: safe ROM banking and factory ROMFS. Physical testing remains pending.

## 0.6.1 outcome

128 KiB image, eight banks, all 41 GBX executables packed deterministically, bounded 9-bit bank reader, overlap guard, exact byte comparison and real PyBoy tests with release and 512-bank fixture. Existing saves retain duplicate apps. Next: make the archive a real VFS filesystem and restore writable capacity. Physical validation pending.

## 0.6.2 outcome

All 41 factory executables mounted through VFS and loaded from ROM into WRAM. Blank saves work; demo/full use nine blocks and leave 39 writable records. Existing v8 saves preserved; writable shadows take precedence. Legacy overlays remain intact; archive-specific versioned patching deferred. Next: writable metadata and directory capacity, full stress validation.


## Native development is a 1.0 release requirement

GB/UNIX must support writing, compiling, linking, saving and executing a real native SM83 program entirely on a stock Game Boy Color (GBC, not GBA) with the supported cartridge. Desktop SDCC remains supported but is not a dependency of the handheld workflow. The existing Python/pycparser compiler is host-side, not an on-device compiler.

See [the native toolchain plan](NATIVE-TOOLCHAIN.md) for stages, resource constraints and acceptance tests. 0.6.4 provides inline storage and journaled output publication; resource management and graphics are next. Preserve an executable/working-data model capable of multipass tools. Self-hosting and broader C conformance are post-1.0 research goals.

## 0.6.3 outcome

V9 expands fixed writable records from 48 to 112 in the same 8 KiB metadata bank, relocates map/journal/history, raises per-file cap to 65,520 bytes and preserves all 240 blocks. Full allocator stress and overlay power-cut regression passed. Explicit offline v8 migration for intact ordinary files; older signed saves are refused unchanged, overlays/pending recovery are not migrated. Next: compact small-file allocation and safe output publication for the native compiler, then resource ownership. General ordinary-file crash atomicity and dynamically expandable directories are not implemented.

## 0.6.4 outcome

V10 supports 47-byte inline files, promotion, failed-allocation preservation, gb_publish for existing writable outputs, and 236 publication power-cut snapshots. Demo/full use two blocks and seven inline files. Offline v8/v9 migration compacts tiny files. Full allocation stress passed. Next: bank ownership, measured resource inventory and compiler workspaces. Fixed directory records and general crash atomicity remain limitations.

### Filesystem identity

The original filesystem developed for GB/UNIX is named **GBUFS** (GB/UNIX File System). See [the current filesystem format specification](GBUFS.md). Keep this specification synchronized with implementation changes before each release; formal compatibility remains a 1.0 review item.

## 0.6.5 outcome

Standalone five-bank allocator exposed to SDCC, exclusive group bank-5 lease, cleanup on exit/kill/root return/bgstop, live pages and meminfo, GBTop kernel bank accounting, bounded stack position query. No change to GBUFS v10 or scheduler fundamentals. Hardware protection and peak stack instrumentation remain unimplemented. Next: device ownership and graphics transfer contracts.

### Pre-1.0 development policy clarification

All alpha test volumes are disposable. We can wipe and rebuild test storage, replace formats, ABIs and internal designs freely until 1.0; do not constrain new architecture to preserve disposable alpha test data. The integrated hwtest app runs against the regular kernel and may use disposable scratch files. No separate test image is required. Review compatibility at 1.0.


## Current roadmap override — 0.6.5.x structural series

This series follows 0.6.9, not a rollback. Historical tags remain intact. This section supersedes older forward-looking plans.

- 0.6.5.1: separate boot, shell UI, console core, command dispatch and SRAM geometry emitters.
- 0.6.5.2: centralize shared ownership state, validate selected WRAM reservations and test terminal ownership (implemented).
- 0.6.5.3: terminal service boundary, retain 32 lines (implemented).
- 0.6.5.4: native process execution and lifecycle (implemented).
- 0.6.5.5: independent G-Shell executable (implemented; manual launch, writable override).
- 0.6.5.5.1: G-Shell optimization (implemented; benchmarked against ROM recovery).
- 0.6.5.6: init, configurable shell, boot-ready marker, immutable recovery and capability/layout contract (implemented). No resident slot. Actual dock handshake, external input and optional service startup follow with drivers in 0.8. See INIT.md.
- 0.6.5.7: 32-row session scrollback, 32-command history and draft recall/editing (implemented). See CONSOLE-SESSION.md.
- 0.6.5.8: dynamic WRAM allocation, multiple page leases, owner queries, spawn exhaustion and cleanup (implemented).
- 0.6.5.8.1: native GBTop inside G-Shell, live process and WRAM monitoring (implemented).
- 0.6.5.8.2: expanded process management, generation identity, protected exit status and executable launching (implemented).
- 0.6.5.8.2.1: maintenance review, resident ROM headroom, active stack copies, faster launch/monitor, background progress during input (implemented).
- 0.6.5.8.3: supervised shell transitions, replacement and recovery (next).
- 0.6.5.9: G-Shell scripts, native byte-stream pipes and file redirection. See [SHELL-SCRIPTING.md](SHELL-SCRIPTING.md).
- Before 0.7: real GBC/flashcart validation is mandatory; resolve failures before graphics.
- 0.7: native graphics, primitives, events, windowing, C SDK, optional desktop shell, file manager, launcher, editor.
- 0.8: link-port driver, programmable IR sensor/LED, reliable GBC-to-GBC IR transfers, GB Dock firmware/protocol, I2C keyboard/mouse, storage, networking and physical integration. Dock hotplug must hide the on-screen keyboard only when a physical keyboard is available, reclaim the display, map buttons to secondary functions, support Up/Down command history and independent scrolling, restore handheld input on disconnect. Verify electrical levels and synchronous serial timing.
- 0.9: native assembler/linker, GBX packaging, C-subset compiler and integrated editor; works without dock.
- 1.0: standalone operation AND working optional GB Dock are release gates, with physical validation and compatibility review.
- Later: flashcart firmware research and custom cartridge.

### Replaceable system environment and updates

G-Shell (gsh, pronounced G Shell) must be an independently launched native application, not a kernel subsystem. A small init selects the configured shell, launches it, and falls back to immutable recovery if it cannot run. Other system services and utilities should be independently replaceable wherever the hardware and ABI permit. Writable, versioned system packages must be installable without reflashing the ROM, with staged validation, transactional activation, boot-success tracking and rollback. The future ESP32 dock can transport update packages; the OS remains responsible for validation, activation and recovery. Kernel ROM itself remains immutable unless a separately validated flashcart-specific mechanism is available.

### Shell resource audit and system task manager

See [SHELL-AUDIT.md](SHELL-AUDIT.md) for measured 0.6.5.4 versus 0.6.5.5 results and the GBTop supervisor proposal. During init and structural integration, address redundant console redraws, vacant task-bank reservations and system-wide monitor attachment. Provide validated launch and confirmed shell restart through init, not by permitting arbitrary root kills. Preserve recovery and distinguish cooperative task termination from hard-hang recovery.
