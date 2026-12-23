# GB/UNIX architecture V11 — proposal for review

**Status:** Phase 0 draft. No implementation, roadmap change, or acceptance of breaking changes is implied.  
**Review basis:** [ClaudReview.md](../ClaudReview.md), GitHub main d33879162308214043a0638caecbbb537f014427; released v0.7.3 at 7d264420d6cb51a5e4b6bad1f75e46ed34614c17. See [GBUFS](GBUFS.md), [ABI](ABI.md), [resource report](RESOURCE-REPORT.json), [catalog](PROGRAM-CATALOG.md), [roadmap](ROADMAP.md).  
**Local checkpoint:** Kitsune's unpublished v0.7.4 GBUI work is separate: 90/90 final regression modules passed; independent ROM SHA-256 matched bfe82ad32094c05a61718af541943dcbbb22650b13fc37a300bc02f180e413bf. Finish or preserve that checkpoint before branching implementation. Do not destroy or silently supersede it.

## 1. Product and design invariants

GB/UNIX is a standalone, native, Unix-flavored Game Boy Color OS, not a monolithic application. Preserve G-Shell, scripts, real byte streams, independently built GBX, replaceable applications, GBUFS-editable system paths, /rom read-only factory originals, deliberate factory reset, in-cart update capability and the original GNOME-2-inspired Desk/GBUI design. The desktop is a genuine application platform, not an overlapping compositor. It can remain a priority alongside the shell. The owner explicitly rejected dropping overlays and treating /usr/bin as permanently read-only. No pre-1.0 migration, ABI stability or save preservation is required; historical tags remain immutable. Keep trusted native applications, fixed-bank ISR, stack guards and banked-service non-reentrancy. Cooperative scheduling is the transition model; safe timer-driven application preemption is a 1.0 requirement.

### Assessment of Claude's review

Adopt one transaction format, derived allocation, stored sizes, a unified ROM tree, wider node handles, ordinary copy-up/whiteouts/bindings, native exec, generated ABI, mnemonic emitters and physical testing. Remove cover-specific stage/history/rollback **without removing editable overlays**. Do not assume XIP or numbered syscall dispatch saves space/time. A previous dispatch experiment projected only 70 bytes of table saving while 2,048 calls took 12 versus 10 frames ([ABI](ABI.md)); generation and deduplication are valuable independently. Short recovery boot stub must still load the trusted immutable recovery program even with an unmountable GBUFS. No auto-destruction of an arbitrary nonblank save by default; blank or interrupted fresh format resumes automatically. Decide release asset policy explicitly (ROM-only versus separate GBX/SDK packages).

## 2. GBUFS V11: guarantee and fault model

For an explicitly committed file transaction or namespace operation, after interruption at any completed SRAM byte-store boundary, reboot/replay exposes the complete old state or complete new state. Successful commit means the complete new logical state is recoverable. No space for a full replacement, no metadata record, failed read, malformed record, or oversized journal means refusal without publishing a prefix. An incomplete user transaction is discarded. An old file remains reachable until its replacement is published. The guarantee applies to the transaction, not arbitrary sequences of independent syscalls or several commands; copy, editor save and each redirected command use a transaction.

A full replacement needs free space to stage the complete resulting image alongside the old file; free space is not merely net file growth. Small same-length in-place overwrites are permitted only if all changed bytes, link/header checksums and any required record changes fit one redo log and no incompatible live reader exists. Otherwise fail without changing the file. Full disk cannot guarantee arbitrary-size overwrite without spare capacity. The SM83 has no MMU and native code is trusted. Model atomic completed SRAM byte stores, reset during formatting/preparation/commit/replay, repeated interruption and deterministic corruption detection. Not guaranteed: total battery failure, flashcart write-back loss, torn bits outside model, malicious mapper writes, or undetected checksum collisions. Fletcher-16 is an integrity check, not authentication. Real device tests separately qualify the persistence assumptions.

## 3. Proposed physical layout (candidate, not frozen)

Use 512-byte physical pages and 504-byte data payload. Geometry detection retains reserved byte 511 at the two independently verified BDFF/BFFF offsets in each 8 KiB bank. Metadata occupies a prefix of bank zero; remaining pages in bank zero and all later banks are eligible data. This avoids an 8 KiB volume being inline-only and expands the useful data pool. Initial record counts are a design target to benchmark, not an ABI commitment.

| Raw image | Records (32 B) | Record table | First data offset | Data pages | Max block payload |
|---|---:|---|---|---:|---:|
| 8 KiB | 32 | 0800–0BFF | 0C00 | 10 | 5,040 B |
| 32 KiB | 64 | 0800–0FFF | 1000 | 56 | 28,224 B |
| 64 KiB | 96 | 0800–13FF | 1400 | 118 | 59,472 B |
| 128 KiB | 128 | 0800–17FF | 1800 | 244 | 122,976 B |

Offsets below are raw offsets (bank zero A000 corresponds to offset 0000); all other pages use the actual mapper. Data-page ID is a 16-bit physical page index, FFFF = no chain; metadata pages are never allocatable. Use actual file sizes, not a 16-bit signed ABI return for lengths. A maximum file policy is chosen after streaming and staged-write tests, not automatically raised to the entire pool.

| Offset | Contents |
|---|---|
| 0000–003F | 64-byte superblock |
| 0040–01FF | Reserved header extension; no allocation map |
| 0200–07FF | 1,536-byte single physical redo log |
| 0800–(0800 + 32 × record count − 1) | Fixed-size records |
| Remainder | Data pages; no persistent allocation map |

Superblock draft: 00–03 magic bytes 47 42 55 0B hex (GBU plus format 11); 04 schema minor (00 initially); 05 lifecycle marker (00/FF blank, F1 formatting, A5 valid, written last on publish); 06–07 geometry KiB; 08–09 record count; 0A–0B first physical data page; 0C–0D page count; 0E–0F record size; 10–1F 128-bit build identity (host-generated digest of canonical immutable tree + filesystem/executable ABI, excluding self-referential checksum and RAM-header profile); 20–21 Fletcher-16 over immutable header fields excluding lifecycle marker, 22–3F reserved. Use little endian integers. Confirm marker values and exact checksum coverage in the shared schema before code; a marker alone is not evidence that arbitrary corrupt nonblank media is safe to erase. Do not put per-boot changes into this checksum; independent runtime state is volatile. If needed, a separately checksummed mutable header extent controls overlay activation.

Record draft (32 B): 00 kind/free/file/dir/whiteout/reference; 01 flags (ordinary vs overlay, binding); 02–03 parent SRAM record index, FFFF root; 04–0F name[12] (11-byte name + terminator initially); 10–13 logical size uint32 LE; 14–15 first physical page; 16–17 immutable base entry reference or FFFF; 18–19 record generation; 1A–1B checksum; 1C–1F reserved. A directory anchor or factory reference carries no cloned file payload. Parent indices of writable objects refer to persistent SRAM directory anchors, not ephemeral merged VFS IDs. Every live record validates its type, parent ancestry, name, generation, size and chain. A zero-length file needs no data page. Nonempty short files initially consume one page; evaluate real demo and shell/editor storage costs before selecting an optional inline union. If small inline payload is retained, it is a record value updated by the same physical redo, never another journal action.

Data page draft: +0..1 next page index, FFFF end; +2..3 Fletcher-16 covering next, reserved/header fields and payload (checksum field excluded); +4..6 reserved, +7..510 504-byte payload padded deterministically, +511 reserved for geometry probes. End length is derived from record size; no legacy cover owner/base fingerprint. Validations: exact expected chain length, legal page range, no repeated/cyclic/shared links, termination at expected count, no orphan parent/duplicate sibling, checksums. Validate after replay, not before when record extents may be torn.

### Format and mount sequence

1. Identify supported mirrored geometry using reserved probe bytes, restore original samples, cap by cartridge header, reject disagreement. Do not probe a live metadata byte.
2. On uniform blank SRAM (00 or FF), set F1 formatting marker **before** writing any other format data; verify recognizable fresh-format sequence (blank-to-V11 header prefix). Explicit reset of nonblank media must first publish a recognizable reset-intent cookie before clearing metadata; no partial header is treated as a valid volume. If cut before first marker, still blank; if the formatting state/cookie is recognized, idempotently resume. Header checksum and marker are checked separately. A valid but damaged V11 journal/volume is not an invitation to auto-format.
3. Clear redo and record table, initialize necessary system/user anchors and header with correct geometry/build ID. Unreachable data pages require no erase. Validate written geometry and header; set valid marker last. Every byte cut must reformat safely or enter recovery without interpreting a partial table.
4. On valid mount, check geometry and log envelope, replay a valid committed log before reachability check; invalid marker/body fails closed. Walk all records and chains, check structure and payload checksum, derive a volatile allocation bitmap. Never journal allocation. Reclaim unreachable staging automatically. Keep a separate reservation set for uncommitted blocks; never hand them to another writer.
5. On factory build ID mismatch, never interpret old base indices against the new tree. Expose the factory view and a readable SRAM-only recovery tree, preserving user records and their persistent anchors. Pure user areas can mount without overlays only after unambiguous classification; conflicting overlays stay inactive until explicitly reset/rebound by exact canonical path or inspected/exported. Do not silently re-enable a mismatched hash. Pre-1.0 volunteers can instead explicitly format a fresh matching volume. No migration reader for v10.

### One physical redo log

Draft log header: 0200 single marker (00 EMPTY, A5 COMMITTED); 0201 log version=1; 0202–0203 extent count (1–16); 0204–0205 body byte count (max 1,526 including extent headers); 0206–0207 transaction sequence/debug identifier; 0208–0209 Fletcher-16 over header fields 0201–0207 and exactly the body bytes; 020A–07FF body. Each sorted, nonoverlapping extent is {SRAM bank u8, window offset u16 LE, length u16 LE, resulting bytes}; 5-byte per-extent overhead, positive length, cannot cross a mapper window (offset 0–8191). Total body count must equal all parsed extent headers and bytes; validate multiplication/addition without wrap. Unused bytes reserved. Before commit, validate the complete semantic operation against a stable graph and reserve/free-space state; serialize private writer ownership. Write complete new block chains out of reach and verify them. Validate all extent destinations, bounds, geometry, max count and bytes, no duplicate ranges, no marker/log/probe/hardware register destinations; record extents must lie in table; permitted in-place data extents must lie in a data page and not reserved probe byte; never journal mapper changes. Header ranges narrowly allowlisted. Write body and checksum, then commit marker last. Apply only bytes from validated body (no action dispatch), restore mapper, clear marker last. Reapply identical extents on every interrupted replay. Replay envelope validation must work even if targets already partially changed; full semantic graph validation follows replay. If bad journal, preserve it and refuse writable mount. Define precise bounded extent capacity in schema and test maximum before allowing compound operations. Completion/abort must handle process kill, watchdog, shell restart, failed mapping, clean close and reset. No interrupt reentry or unbounded DI.

Serialize one preparing writer initially; reader FDs either pin old chains until close or conservatively refuse conflicting replacement/delete (choose refusal for V11a to avoid reference counts). Reads see published records, writes see private staged state. Volatile reservation map survives cooperative yields; no worker may allocate reserved pages. On successful commit discard old ownership only once current readers cannot reference it; on abort free staged reservations. A killed process must not commit implicitly.

## 4. Filesystem interface and immutable namespace

Two-byte node handle: bits 15–14 classify 00 SRAM record, 01 immutable RFS entry, 10 synthetic device/alias, 11 reserved/sentinel (FFFF invalid); bits 13–0 index the selected class. Define a root object explicitly rather than treating an invalid handle as root. SRAM record parent FFFF is a separate on-disk parent sentinel. FDs are process-owned opaque descriptor numbers, not node identities. Use stable inode-like SRAM record index plus generation for conditional operations; hold CWD/FD identity across renames. Validate before dereference; 1-byte assumptions disappear from SDK, shell, virtual view, syscall returns and callers. Names/path limits initially retained and explicitly measured.

One RFS1 successor (call it RFS2 to avoid format ambiguity): one canonical sorted directory tree with parent index, name, type, absolute ROM offset, exact size, attributes and build digest. Include directories, all legacy static text, factory executables, README/sample data in /usr/share/examples, and trusted immutable recovery. Dynamic /dev and /proc remain kernel-generated, not static files. /rom is read-only view of same bytes, not a duplicate namespace/image. Resolve ordinary prefix via persistent SRAM anchors, then RFS child lookup; prefer ordinary records; whiteouts hide a factory name. Factory alias records reference immutable bytes without copying; first write stages a new complete file; rename changes parent/name metadata and whiteouts as necessary, including directories with stable anchor identity. A path hash may accelerate lookup; never use a collision-prone hash alone as persistent identity. Build ID guards index reuse. /rom and virtual-device roots remain protected; ordinary system applications are replaceable, including recovery's ordinary path, while trusted boot loads original recovery. A destructive factory reset formats logical metadata; per-path restore is atomic; a bulk userland restore loops explicit transactions, not an atomic batch unless separately designed.

Proposed native API (names provisional): fs_open(path, flags); fs_read(fd, buf, count); fs_seek/get_size/stat; fs_begin(path, mode, expected identity or ABSENT); fs_write/seek/truncate on private FD; fs_commit(fd); fs_abort(fd); fs_close(fd) with explicitly documented writer contract (default abort unless committed); fd stream bindings; fs_mkdir, fs_unlink, fs_rmdir, fs_rename(src,dst), fs_restore(path), fs_readdir(cursor), fs_chdir. Use 16-bit transfer lengths and a uint32 size/offset through bounded pointer structs or documented registers, return negative error without confusing valid FF/FFFF. SDK write/close defaults must be audited; editor, installer, cp, shell redirection and Paint check every error and commit explicitly. Insert atomic create-if-absent and expected generation/old contents compare in preflight; no check-then-use race. Pipe endpoints remain genuine streams; > redirects into a private transaction and commits only on successful command per agreed status semantics, >> stages old+append. No transaction commits on failed pipeline/kill/abort. Small overwrite delta is internal plan choice, not a public alternate save protocol.

### Mapping existing redo actions to the one extent format

| v10 | Preparation and commit in V11 |
|---|---|
| A5 staged publish | Validate source/dest, pin completed stage chain; atomically change destination record/clear stage record, preserving old until marker. |
| A6 short replacement | Stage resulting bytes or small record inline/delta; compare identity/content; publish exact new record. |
| A7 first shadow install | Validate complete staged content and destination; publish ordinary shadow with source transferred/cleared; no payload duplication. |
| A8.1 unlink | Validate live references; clear ordinary record and/or publish whiteout record. |
| A8.2 restore | Clear shadow/whiteout/reference, expose immutable original. |
| A8.3 copy-up | Build private chain only when writing; commit new ordinary record and binding. |
| A8.4 factory rename | Create zero-copy reference at destination plus old-name whiteout; no chain copy. |
| A8.5 ordinary rename | Change source parent/name; clear/whiteout old base and replace destination only if requested/validated. |
| A8.6 directory binding/rename | Preserve SRAM anchor index, update parent/name/binding and old-name whiteout; reject descendant moves. |
| A8.7 directory restore | Rebind original path if conflict-free, preserve children/identity; clear obsolete whiteout. |
| A8.8 truncate | Publish size zero and no chain; old blocks become unreachable. |
| A8.9 rmdir | Resolve effective empty directory, exclude active/return/saved CWDs; clear anchor or hide factory via whiteout. |
| A9 legacy cover activation/history | Delete protocol; install is ordinary staged fs_commit/rename; optional history is userland copies and ordinary names. |
| AA inline write | Single record extent, or staged block and record; never new action. |
| AB block delta | Same-length bounded overwrite using complete resulting byte/checksum extents or full COW. |
| AC new block/link | New complete chain stays unreachable; commit record head/size, no persistent allocation updates. |
| AD legacy cover stage | Delete protocol; userland creates private/staged ordinary file. |
| AE cover discard | Delete protocol; abort staging or unlink ordinary file. |

Also create/mkdir = new record; cross-directory mv = parent/name update plus replacement/whiteout edits in same transaction; reject root, stale handles, directory cycles, use by CWD/FD, stream/owner conflicts and extents overflow. Atomic multi-record reset is explicitly out of scope initially; full factory reset uses format state protocol. IR receive, capture, utilities and on-device development output use the same write transaction. Verify every semantic operation at all byte boundaries and repeat replay boundaries, including full pool, exact fit, no record, rename collisions, last page and formatted geometry.

## 5. Execution model: dynamic processes, executable extents, exec and optional backing

**Architecture refinement:** [Process, memory and backing-store architecture review](PROCESS-MEMORY-REVIEW.md) is the detailed execution/memory implementation specification and acceptance matrix. It supersedes earlier suggestions of fixed-size logical tables or whole-bank allocations as the end state. Admit dynamically sized native processes by actual available resources; eight and sixteen are workload targets, not policy limits. GBTop must enumerate every live, blocked, swapped and unreaped process with generation-checked controls, scrolling and byte-accurate resource accounting.

A v0.7.3 fact: GBX4 already permits up to six banks for standalone hand-built images with farcall, but compact SDCC and dynamic cooperative spawn limit an app to one bank. PID currently doubles as WRAM bank. Do not confuse loading larger standalone images with cooperative multi-bank support.

**Recommend removing the four-process design ceiling**, not merely increasing a hardcoded constant. Implement exec in a fixed-bank trampoline and decouple logical PID/identity from process-table index, current mapped bank and physical bank ownership. A process owns a primary bank and optionally additional code/data/workspace banks; a completed unreaped child owns an exit identity, not an executable bank. Maintain a generation-checked handle for parent/wait, terminal, mailbox, stream, kill and GBTop operations. Use table-driven state transitions, runnable selection, context addressing, ownership and cleanup; eliminate four-wide bitmasks, state encodings that embed a slot number, unrolled slot branches, hardcoded PID-to-SVBK checks and SDK/UI assumptions. Audit timer wakeups, blocked group recovery and every resource owner independently. Keep bounded cooperative scheduling during migration. Add safe application-only timer preemption; defer a pending dispatch while kernel transactions, mapper transitions, banked services or hooks are active. The fixed-bank interrupt path and non-reentrant kernel remain protected.

Bank 0 fixed/stack, bank 6 snapshots, bank 7 hook, banks 1–5 executable/workspace pool. With those reservations unchanged, five single-bank resident tasks (including the shell, if resident) are the physical ceiling when there are no workspace leases, staging banks or extra code pages. A multi-bank program reduces that capacity. Make bank 5 usable for an executable as well as workspace. Initially keep existing reservations, then measure whether history migration to G-Shell and hook removal/replacement can safely reclaim capacity; do not count reserved banks twice. Logical entries must not be rejected solely because PID exceeds the number of WRAM banks. Each launch must preflight actual executable, context, workspace and descriptor resources and report the exhausted resource. Never silently evict a live lease or discard an unreaped exit.

### Process capacity targets and memory budget

- First resident-only implementation: dynamically allocated process descriptors, with eight logical entries as an initial qualification workload and at least five simultaneously resident one-bank native processes in the idle reservation layout. Eight entries alone do not mean eight runnable native processes. Report resident, nonresident, blocked, zombie and available logical entries separately. Size the table from a generated memory map, not duplicated constants.
- Current bank-6 per-task allocations total 349 bytes (256 stack snapshot + 16 saved FD bytes + 1 CWD + 38 path + 38 args), excluding fixed process metadata and additional shared scratch/history. Eight such contexts would require 2,792 bytes, sixteen would require 5,584, before overhead. Audit actual lifetime/storage, move shell-owned history out of the kernel where appropriate, reuse only nonoverlapping scratch and preserve the integrity mirror/checksum. Retain the 256-byte active stack, four guard bytes and six-byte interrupt allowance unless independently requalified.
- Second feasibility milestone: support at least eight simultaneously live, independently compiled cooperative native processes through variable-sized relocatable executable extents, dynamic context storage and, where justified, measured backing architecture, not by labeling zombies or shell subcommands as tasks. Qualify a sixteen-process workload if the measured memory and timing budget allows; neither number is a permanent table ceiling. Failure to reach eight is a documented engineering blocker/tradeoff for review, not permission to pretend an arbitrary count is a hardware restriction. Provide memory-derived admission limits; no unlimited-process promise.
- Prioritize smaller colocated/relocatable images, dynamic context storage and multi-bank segment support; compare optional SRAM-backed suspension and XIP with separate writable state. An opt-in swap prototype may reserve ephemeral blocks from proven free capacity under GBUFS ownership, never untracked raw sectors or journal/probe areas. Swap is volatile across cold boot; interrupted copies cannot publish a filesystem change, and remount must safely reclaim any temporary reservation. Swap existing RAM-linked GBX images at cooperative safe boundaries, preserve complete mutable image/leases/context and handle every exhaustion or failed copy without corrupting a runnable task. Do not suspend a task inside a banked service or interrupt, or evict a pinned bank. Use bounded copy routines and restore actual mapper state. Prefer resident runnable tasks to avoid thrashing while ensuring eventual service to swapped runnable tasks. Keep swap optional and no support dependent on a Dock.
- Illustrative only: with five resident 4 KiB images, eight live tasks would need at least 12 KiB of image backing; sixteen would need at least 44 KiB, excluding contexts, metadata, leases and staging. With 504-byte V11 payload pages these backing images require 27 and 99 pages (13,824 and 50,688 physical bytes), respectively. A full-bank eviction plus reload moves 8 KiB of image bytes per bank exchanged, so explicitly benchmark context-only switches versus backing-store switches, on both SRAM profiles. No promise that an 8 KiB or full volume can support swapping. Avoid reserving large permanent storage unless justified by measurement.

Compiler uses separate code modules and fixed far-call stubs, preserving mapper and IRQ contract. Main stack remains guarded. Use caller's mapped data bank or bounded transfer buffer; independent compiled overlays load normally.

exec(path,args) resolves ordinary path and validates whole image/ABI before replacing old code. Copy arguments to stable scratch, validate startup bank requirements, reserve transient staging bank(s), then commit in resident trampoline. If insufficient staging capacity, return error with old image, PID, terminal, CWD, ownership and state intact. For unexpected failure after irreversible replacement, supervisor performs safe terminal/FD/resource cleanup, reports error; no return into overwritten code. Success does not return to caller; fresh stack entry, preserve PID and process lifetime generation, parent/wait relation, terminal, CWD and explicitly inherited descriptors/stream routes; close-on-exec and workspace/mailbox policy explicit, avoid stale image-specific GBTop requests (image epoch or re-query). Existing stack guard, scheduler checks and emergency-break behavior remain. Tests: failed exec at every validation stage, PID/generation preservation, stale termination request, inherited pipe endpoints, FDs cleanup, kill during prepare, mapper and stack restore, background pressure, terminal exit, watchdog.

Desktop launch flow without nested Desk: G-Shell PID1 waits; Desk PID2 execs Files PID2 with bounded return route; Files spawns fileview in PID3, reaps it, then spawns editor/selected GBX in PID3; Other process entries and unleased banks remain available on an otherwise idle system. Files closes by execing Desk; Desk deliberately exits to G-Shell. With v0.7.4 fileops/filecopy helpers, same reap-before-next flow. Preserve folder/selection return token in copied arguments or bounded owned state; do not require an updateable helper file to be irreducibly trusted. Explicit exit semantics remain. Existing background jobs and leased pages can consume capacity; report actual exhaustion honestly.

XIP is a measured feasibility branch, not a release prerequisite. A ROM executable must be linked to 4000–7FFF with code/data separation, stay in one 16 KiB mapped window or have bank-aware call stubs, save/restore mapper on syscall entry and scheduling, and retain separately loadable editable GBX overlays. Bank 1 mapped resident kernel assumptions and bank 15 leaf service contract make XIP an architectural change, not simply changing entry address. Check fixed trampoline, IRQ, mapper, relocation and archive padding, launch and syscall frame benchmarks. Do not ship duplicate ROM/RAM code merely to save launch time without quantified net benefit. Prefer multi-bank loaded native format for first production version; compare XIP as a potential way to increase concurrency and reduce backing traffic. A firmware execution bank is not a separate process by itself. Factory XIP must not bypass overlays or make user installs impossible.

## 6. Kernel/SDK/tooling boundaries

- Kernel retains hardware sampling, terminal/VRAM ownership, simple bounded hardware primitives, storage, process/memory arbitration, clock and ISR. Keep lowest-level console output and trusted recovery loader/error path. No raw mapper register use by ordinary apps.
- SDK line editor, keyboard presentation and app-specific interaction own policy. G-Shell owns history (including draft/recall). Device-independent input stays kernel API; desktop uses GBUI. Diagnostic/recovery programs use shared library with minimal dependencies. Test size impact: v0.7.3 GBTop 4016 B, editor 3838 B, Desk 3801 B and Files 3395 B; v0.7.4 Files only 77 B linked arena tail. Do not link full keyboard into each app before multi-bank/optional modules. Prototype selectively linked libraries, optional shared runtime or native input service only if actual ROM/WRAM/latency improves. History and keyboard must work independently of Dock.
- Verified immutable recovery GBX reads/repairs safe raw volume even if mount fails; stub offers trusted load/error and explicit approved reset path, not a full duplicate shell. Preserve data on ordinary corruption; explicit deliberate factory reset.
- One machine-readable syscall specification: symbol, ID, parameter/return convention, affinity (fixed/mapped/service), blocking/IRQ/mapping contract, result type, generated assembly entry, C wrappers + asm SDK constants + ABI docs + assertions. Deduplicate clear/refresh through distinct ABI wrappers only if needed. Compare fixed CALL table with dispatch prototype; only change dispatch if measured overall savings and blocking/mapper tests pass. Rebuild every app; no v4 compatibility layer required. Every retained adapter documented and tested.
- Introduce mnemonic emit helpers for touched kernel modules; shared state inventory and SRAM schema generated/validated, HW registers named; ban new magic opcode sequences except verified documented raw data or unsupported instruction. Pure refactors must emit byte-identical ROMs against exact input. Emit address/bytes/mnemonic/label annotated listing and validate code vs data and bank offsets; include layout and symbol reports. Host save_tool imports the same versioned pure layout schema as emitter; no duplicated math. Preserve historical tests/results, not old v10 runtime code.

## 7. Whole-build impact inventory

Every factory executable is checked against the format and ABI. From the 61-program v0.7.3 catalog (plus three unpublished 0.7.4 programs):

| Group / apps | Implementation disposition |
|---|---|
| gsh, sh, recovery, install | Update PATH/handles, transaction redirection, history/keyboard, startup/recovery, staged deployment and exec; no obsolete patch special cases. |
| desk, files, fileview, edit, paint; candidate fileops, filecopy, guidemo | Update shared picker/GBUI, node/stat, transactional saves/copy, exec return route; test modal input and full disk. |
| basename, dirname, cat, cmp, grep, head, ls, pwd, sdcp, sdwc, sdcmp, sduniq, sort, strings, sum, tail, uniq, wc, capture | Rebuild raw/SDCC FDs and stream wrappers, handle errors/commit, exact size/seek/dir; pure text utilities retain source if contract unchanged. |
| echo, false, true, sdstream, streamdemo, readline, termdemo, sdfmt, fmtdemo, sdargs, args, hello, sdhello, chello, sddata, cblock, cfile, filedemo | Rebuild bridge, update I/O/keyboard demos and stream contracts; smoke every binary. |
| allocdemo, bankdemo, bigdemo, cbank, fardemo, procdemo, gbtop, topworker | Audit PID/bank assumptions, multi-bank/alloc ownership, new image format and generation; rebuild. |
| diagdisk, diagfs, diagpeer, diagsram, hwtest, storcheck, tracepool | Update geometry + probe layout, transactions, no prebuilt fixture, new process mapping; independent real PyBoy and hardware diagnostics. |
| putc.hook and factory non-GBX nodes | Rebuild hook format/contract and archive in RFS2; verify no legacy special cases. |

SDK: app_sdk.py, process_sdk.py, banked_sdk.py, banked_cc.py, cc.py, format_lower.py, runtime.c, include/, examples/, banked_examples/, ihx2gbx.py, sdcc_build.py, build_apps.py, build_sdcc_apps.py, SDCC headers (gbunix, process, memory, streams, unistd, stdio, fcntl, gfx, input, mouse, ui, gbui, curses, shell_args/path, argv_start, ctype/string), libs and ports: regenerate ABI/glue, update actual semantics, keep pure math/string/format functions where unchanged. Rebuild host C-subset, handwritten native and SDCC products, including diagnostics. No retained old ABI shim planned; temporary internal development adapters identified and removed before release. SDK source convenience wrappers may remain if they call only V11 transactions (document size/commit/error behavior).

Kernel: build, state, kernel_boot, sram_geometry, romfs/rompack, inlinefs/chains/blockredo/replace/publish/overlay/covers/history, sdccfs/virtualfs/infrared, native/spawn/processes/lifecycle/blocking/background/resources/bankhooks/stack/supervisor/init/clock/procview, rombank/services, stdin/input/console_core/console_history/terminal/shell_ui/shell_view/shell_dispatch/monitor/messages, graphics/color/font/extensions: migrate by dependency and replace old storage modules rather than retaining dual runtime. Retain invariant checks and hardware helpers; no whole-kernel rewrite in one commit.

Tools: save_tool/qualify/package_qualification use generated layout and blank-fixture generation; remove make_demo_save from new product release and committed saves in current tree only (historical tags unchanged). build_hwtest, verify_reference, stack_audit, resource_report update compiled catalog, sizes, addresses, listing, geometry. capture_screenshots, desk_art retain actual rendering and CLI. Current maintenance/editor/desktop/graphics/handoff/input/streams/dispatch/shell/stack/recovery/blockredo/replace/overlay/overlay_lifecycle benchmarks update fixtures and selection by tagged version; historical comparison scripts may remain in tagged source, not require old-format kernel shims. Test modules cover every operation and subsystem; replace v9/cover-specific compatibility tests with V11 whiteout/restore/mount/fault cases, preserve historical tagged results. No silent removal of behavior or skipped tests. All 61/64 binaries cataloged and smoke-tested; factory app diagnostics include real independently compiled tests.

## 8. Staged implementation and gates

0. **Checkpoint & approve**: preserve/finish 0.7.4 with its existing release policy before changing release rules; fetch main review, avoid overwriting local dirty tree. Review this spec and approve open choices. Pin v0.7.3 and checkpoint baselines, capture bank/ROM/WRAM/stack, run all regression/qualification modules.
1. **Schema + build infrastructure**: shared geometry/ABI/state descriptors, mnemonic layer/listing and byte-identical refactors; test blank fixture generator and release script in development branch. Prototype derived mount and first-boot format. Initially preserve old functionality in working build; do not claim V11 until switch complete. Run fault and four-geometry tests.
2. **One physical redo engine**: port AA and AB first; generic bounds and replay validation, tear and repeated replay snapshots. Prove no log or reserved-byte writes. Port metadata mutations. Rebuild every app.
3. **Private staged writes**: stored sizes, COW commit/abort and full-pool bounded delta, FD pin/refuse semantics; edit/paint, installer, copy, shell > / >>, IR/capture and all write clients. Test 0, inline threshold equivalent, 504/505, 4 KiB, max file, exact fit and exhaustion, failed child/kill, recovery. No prefix published. Physical gate before release.
4. **Unified immutable tree + node handles** (together): RFS2 includes legacy text, samples and binary files; 16-bit node IDs, ordinary overlay lookup, immutable factory recovery; remove covers/history special code, update all callers and build tools in same stage. Build hash and mismatch/quarantine behavior. Verify catalog including last + many more synthetic entries.
5. **Finalize V11 namespace/geometry**: geometry-sized records, binding/whiteout/ref semantics, clean cross-directory mv, restore, logical full reset, all old journal actions removed. Run entire fault matrix and independent clean build. A format transition must use fresh saves, not migration or silent mixed layout. No official release until full physical qualification.
6. **Execution feasibility and integration**: early private exec/multi-bank probe can inform design without changing production baseline. After file interface stabilizes, integrate safe exec, decouple PID/bank and replace four-specialized scheduler paths with a table-driven process manager. Add bank 5 executable allocation, dynamic descriptors and context storage, relocatable variable-size executable extents, audit all factory applications and identity consumers. Replace GBTop's fixed arrays with complete scrollable process enumeration and generation-checked actions; show physical allocation, shared banks, backing and context accounting. Prove five resident processes, then prototype optional backing after V11 allocator integration and compare compact-state/XIP alternatives for eight simultaneously live native processes (sixteen-process workload stretch). Rebuild GBX/SDK and Desk/Files workflow, measure resource budget. Compare swap and XIP separately; ship only proven designs. Full lifecycle/stack/IRQ/mapper tests, physical gate. Report the achieved capacity by memory profile; if the eight-live-process goal is blocked, document and review actual evidence before closing this milestone.
7. **Userspace policy and recovery**: generated ABI/dedup, SDK keyboard/readline, G-Shell history, tiny trusted recovery boot, remove resident duplicate command/UI code; measure app and kernel footprints and latency. Keep full system functioning after each stage, including independent recovery. Physical gate if timing/process/storage changed.
8. **Integration and roadmap continuation**: fresh ROMs, all programs run, actual 32/128 KiB PyBoy + physical, clean reproducible build, checksum/download verification, docs/manual updated. Do not book a release number or publish until approvals and acceptance. One reviewed commit per stage (or small atomic subcommits for readability); no stage published with broken shipped components. Existing historical releases/tags retained.

## 9. Measurable resource and acceptance budget

Published v0.7.3: 256 KiB ROM, 32 KiB WRAM; 1,718 fixed + 930 mapped resident bytes free = 2,648 of 32,432 usable (29,784 occupied); service bank 15 free 9,400; archive padding 83,015; 101 slots; 4 tasks; 256-byte stack, 4 guard + 6 IRQ, 246 ordinary. Local unpublished v0.7.4: 1,613 + 930 = 2,543 free; 64 apps; 73,620 archive padding, no added fixed WRAM. Baseline is v0.7.3 unless otherwise stated.

Hard gate resident occupied <29,784 bytes (free >2,648 bytes); stretch target >=4,096 free, no assertion until actual link. Keep bank 15 independently accounted (not conceal resident growth by bank relocation); profile total kernel, app archive and WRAM. A 256-physical-slot bitmap is 32 bytes; reservation bitmap another 32; 128-record visited bitmap 16 bytes. Working estimate <=96 extra runtime bytes (prefer reuse scratch), existing 512-byte I/O block buffer, no full-file WRAM buffer. Stage compressed bitmaps and per-owner state; budget at link, no claim of unchanged stack until audit. Exec transient staging 4 KiB per new image bank; highest concurrency reduces free workspace; at five one-bank resident tasks no additional physical pool bank if the current reserved banks are retained. Count descriptor/context and backing-store capacity independently of the bank pool. Multi-bank/XIP/swap are feasibility-bound, not hypothetical savings. Keep service routines bounded, leaf, no yielding with mapper changed.

Benchmark before/after each slice on the exact ROM + symbols: cold boot blank and full (mount scan cost), ls /usr/bin, raw/native shell/pipe and full redirection, editor save and 4 KiB replace, overwrite at full pool, copy and rename/mv, recovery, Desk/Files launch/open and return, exec success/refusal and two-bank calls. Count actual SM83 instructions, SRAM byte writes, mapper changes, context snapshot bytes written/read, stack low-water, repeated normal-speed PyBoy frames and sample IRQ checks. Resource report separates linked code/static/tail and fixed WRAM. No theoretical speedup accepted. Full old/new byte-cut harness, repeated replay, corrupt log/tree and geometry/probe checks; both headers actual PyBoy; all factory apps actual native smoke plus integration; independent clean toolchain build and compare ROM/listing/manifests; generated syscall address/call convention checks. New desktop workflow must leave at least one allocatable process identity and bank on an otherwise idle system and preserve intentional exit. Process acceptance workloads: five resident tasks (including shell), eight live native tasks for expanded-capacity milestone, mixed sleep/wake and mailbox operations, concurrent pipelines/background jobs within stream limits, repeated generation/PID reuse and unreaped identities, parent/orphan and foreground termination, bank lease exhaustion, swap pressure/read failure/reset/full volume where applicable, and safe deadlock recovery. Verify each live task's independent mutable state and exact resource reclamation. Report context-only and swap round-trip instruction/frame counts, bytes transferred, interrupt-disabled duration, stack peak and scheduler scan costs.

## 10. Releasing and physical qualification

Proposed release policy: two ROM profile binaries (128 KiB and 32 KiB headers as needed), **no distributed or committed saves in new main**; build listing/layout/checksum in repository and release notes or assets per owner decision; GitHub automatically provides tagged source archive. Reproducible independent GBX binaries remain a build output and can be extracted from the factory archive, imported/installed from userland or Dock; don't discard the independent SDK or ability to update apps. Embed read-only optional sample files in the ROM, only copy on request. Generate all test fixtures from blank mount and host tool. Do not remove old tags/assets or relabel older releases. Confirm ROM-only assets vs separate SDK/app download bundles before changing release workflow.

Physical release gate (owner executes on real GBC; emulator is not proof): disposable matching blank cart/save, test supported flashcart/geometry pair, no firmware changes. Record model, cart/loader version, actual SRAM size, ROM SHA, battery/power, observed times/notes. Cold boot format (both supported headers where available), blank restart, boot factory recovery and normal overlay, G-Shell pwd/ls/pipe and redirection, create/update 4 KiB or available-size file, editor save/abort, Desk D-pad pointer and Files preview/launch/intentional exit, exec PID and background continuity, diagnostics, cold reboot and verify exact persisted bytes, in-cart install/restore, explicit factory reset. Controlled power-interruption test with disposable files and cartridge persistence behavior understood: a test workload stages known old/new data and reports state; cut at user-approved point, boot, verify old OR complete new and inspect returned save; repeated cases. Flashcart caches may defer all SRAM persistence; record as limitation, never claim physical atomicity from host fault injection. Do not jeopardize user data/firmware. If physical owner validation pending, keep candidate labeled development/emulator-tested, not final official storage/process/timing release. Test 8/64 KiB in harness even if cart unavailable; document hardware coverage.

Result template: build/tag/hash | GBC/cart/header | first boot time | normal boot time | shell/pipe | editor/4K transaction | old/new after cut | recovered allocation/checksum | Desk/Files/exec | HWTest counts | persistence after cold boot | failures/photo/save hash | tester/date. Check returned save offline on copy.

## 11. Provisional roadmap through 1.0

- Preserve v0.7.4 GBUI independently; next 0.7.x architecture stabilization with V11 filesystem, exec/banks and shared SDK. Maintain GTK-like original tile toolkit (full-screen app, modal, consistent menus/title bars). Afterwards widgets, graphics-native editor, application association/registration and file management. No overlapping compositor.
- Shell: quoting, variables, exit status, script/pipeline correctness and transactional redirection; native component install and restore inside GBUFS throughout.
- 0.8 optional Dock input/storage/network transport, built on device-independent events and native APIs; standalone without Dock remains a requirement. Do not require network to program.
- 0.9 native assembler/linker/GBX writer, editor and run/debug flow on-device. Prototype bounded structured BASIC or Lua subset, choose by measured memory/executable/interactive ergonomics. Python subset only if credible within constraints; no Forth preference. Preserve a practical native C-subset compiler as goal; native toolchain first, do not promise full standard C. Optimize/defer expanding language features rather than sacrificing standalone workflow.
- 1.0 prove physical full-system bootstrap, durable storage, standalone source-to-native executable, shell plus usable desktop, optional Dock, published API/format freeze and compatibility policy. Only then commit to backward compatibility.

## 12. Decisions needed from AJ

1. Approve V11 transaction model: explicit commit; full-file staging space; bounded same-length full-pool delta only; no silent partial saves.
2. Confirm ROM-only release assets (two ROM profiles, committed source/listings and checksums; independent GBX extraction/build) or retain separate app/SDK packages? Prior policy shipped source/GBXs/checksums with saves; no new saves either way.
3. Confirm first-boot policy: auto-format blank or recognizable interrupted format, prompt for explicit destructive reset on nonblank incompatible/corrupt data (recommended); same-format different build does not activate old overlays until explicit resolution. No legacy migration.
4. Owner direction: do not retain the arbitrary four-process ceiling. Implement flexible identity/bank allocation; five resident tasks as the first measurable gate, dynamic logical entries and eight live native tasks as expanded-capacity workload targets, sixteen as a stretch; never impose these values as permanent process ceilings. All processes visible in GBTop including nonresident and unreaped. Choose backing/compact state/XIP only after measured feasibility; no fixed four-slot SDK or memory-map assumptions. Exact achievable capacity and tradeoffs remain to be validated.
5. Desktop vs shell: preserve both as core experiences; sequence based on dependencies. Keep native C-subset goal before 1.0, choose structured BASIC/Lua by prototype. Confirm or change priorities.
6. Confirm official release requires owner physical pass for storage/timing/process changes, with development ROM candidates available beforehand.
7. Confirm V11 record/filename and geometry sizing tradeoff (initially 11-byte names, 32/64/96/128 records, full 504-byte pages; measure small-file overhead before freeze). Other limits adjusted only after measurements.

The original draft stopped here for owner review. Implementation now proceeds on the V11 development branch; numerical targets remain acceptance goals until measured. See [M2b](M2B-EXECUTABLE-EXTENTS.md), [M2c checkpoint 1](M2C-PACKED-CONTEXTS.md), [M2c checkpoint 2](M2C2-FAST-CONTEXTS.md) [M2c checkpoint 3](M2C3-PINNED-CONTEXTS.md) and [M2d preemption](M2D-PREEMPTION.md). The current layout puts shell history in bank 7 above the hook payload. Bank 6 holds one pinned 256-byte context page per descriptor plus the descriptor arrays, with 9 descriptors limited by fixed-WRAM table placement.


## Scheduling architecture — approved direction (2026-12-20)

FUZIX is a useful functional reference, not an ABI or UI target. Native GB/UNIX
already executes independent programs; cooperative yield-only scheduling is
a development constraint, not a fundamental SM83 hardware requirement.
Safe preemptive application execution is a GB/UNIX 1.0 acceptance requirement,
before returning to major desktop feature work.

- M2c: measured variable-length saved contexts, descriptor storage and memory
  admission; preserve stack checks, complete register snapshots and lifecycle
  cleanup. Increase descriptor capacity only from verified available storage.
- M2d: fixed-bank timer interrupt captures full application context, including
  AF, BC, DE, HL, SP, PC and required mapper state. Software tracks kernel
  entry/exit and critical regions; defer scheduling until the outermost safe
  boundary. No interrupt-driven filesystem writes or swapping. Cover every
  raw/SDCC syscall, nested kernel call, hook, mapping transition, init and
  recovery path. An IRQ that interrupted a trusted native application may
  request dispatch without waiting for its next syscall or yield.
  *Implemented in M2d (development branch):* the fixed-ROM ISR dispatches
  only when the interrupted instruction is provably application code
  (descriptor identity and state, PC inside its executable extent, SVBK,
  VBK and ROM-bank-1 signature) with SP headroom. The kernel is never
  preempted. A request that meets kernel code is deferred, and is
  re-raised at a common SDCC result exit or at the next tick. Kernel
  entry/exit is established structurally (jump table in fixed ROM, kernel
  code never in a task's WRAM extent, no kernel-to-app callouts in group
  mode), not by a depth counter. See the review note in M2d.
- M2e: bounded round-robin quantum, fairness/CPU accounting, priority policy
  if justified, generation-safe interruption/termination; GBTop observes
  real identities and cannot create demonstration workers. Keep emergency
  recovery. No privileged mode or isolation is claimed.
- M3: optional SRAM-backed process suspension after durable GBUFS allocation
  and preemption invariants pass. Storage copying remains synchronous at safe
  kernel boundaries. Preserve overlays and editable system paths.
  *M3a prototype (development branch, not M3 completion):* explicit,
  generation-checked `proc_swap` (ABI 3138) suspends one live, non-root,
  unsegmented, lease-free process to ephemeral GBUFS blocks (map value 2,
  tagged, verified before the WRAM extent is released) and resumes it to
  the same bank and address. No automatic eviction, IRQ-time copying or
  extra descriptor capacity. See [M3 work log](M3-BACKING-DEVELOPMENT.md).
  *M3b (development):* an opt-in, root-controlled policy (`proc_swap(0,1,3)`,
  off by default and at every group start). A spawn with no fitting extent
  may suspend at most one eligible victim whose removal provably makes the
  image fit; automatic suspensions (record origin byte) are restored to
  their exact original range at SDCC yield/sleep/recv/waitpid boundaries
  once it is free. Explicit suspensions are never resumed automatically.
  No relocation, no GBX6 or lease backing, no new descriptor. See
  [M3b](M3B-AUTOMATIC-BACKING.md).
  *M3c (development):* G-Shell, the session root, exposes the policy as
  `swap [on|off]` over the same op (no new ABI; default off; a non-root shell
  is denied), and `jobs` shows suspended jobs as `swapped`. Freeing a
  workspace lease with `bank_free` now also requests a restore pass. See
  [M3c](M3C-BACKING-INTEGRATION.md).
- M4: supervision, Unix-style signal semantics and resource objects; validate
  physical CGB and publish only fully qualified matching artifacts.
  *M4a (development):* `proc_signal(pid, generation, sig)` (slot 313B)
  checks PID, generation and the existing kill authority in one system
  call. Probe 0; SIGINT 130, SIGKILL 137 and SIGTERM 143 terminate through
  the ordinary lifecycle. SIGINT and SIGTERM may be caught, which only
  sets a pending bit that the process polls (`sig_pending`). The kernel
  never calls a handler from the IRQ or scheduler. A repeat while pending
  escalates to the default action. Start+Select is SIGINT to the terminal
  owner. One bank-6 byte per descriptor; no fixed WRAM, ISR or
  context-switch change. See [M4a](M4A-SIGNALS.md).
  *ABI expansion (development):* system-call ABI 6. The 106 direct slots
  are kept as the hot path. A numbered gate at `$313E` (A = ID, entered by
  JP, so resident handlers keep the direct-call stack) dispatches extended
  IDs 107–234 from a 2-byte-per-ID fixed-ROM table. Bank-15 services need
  no thunk. Undispatched IDs return ENOSYS (−38) with carry. Stable logical
  IDs live in `c_sdk/syscalls.py`, the portable contract for the planned
  x86 SDK. New: `sys_abi` (107) and the blocking `sig_wait` (108), which
  wakes on a recorded signal. +16/+17 instructions per gate call; fixed
  ROM −213 B. See [ABI expansion](ABI-EXPANSION.md).
  *M4b (development, TanuX):* userspace supervision with no kernel change.
  G-Shell `kill [-INT|-TERM|-KILL|-N] PID` passes the generation it reads to
  `proc_signal`. Plain kill is SIGKILL (137, uncatchable). Authority is
  entirely the kernel's. PIDs are never reissued within a session (births
  stop before PID_MAX), so a stale PID is refused. `jobs` shows `done N` and
  `pending`. GBTop shows signal state (`!` pending, `c` catching) and keeps
  its forced kill (143). Both programs stay in one bank each: GBX6 migration
  was measured as unnecessary and deferred. G-Shell has 11 B spare, GBTop
  23 B. See [M4b](M4B-SUPERVISION.md).

Acceptance: independently compiled infinite-loop user task does not freeze
G-Shell; GBTop can terminate it and other runnable tasks make progress. Force
IRQ at every critical boundary, validate mapper state and complete registers
after arbitrary instruction-boundary resumes, exercise guard headroom, sleep
wakeups, filesystem fault cuts, launch/exit/orphan/kill, real 32/128 KiB
PyBoy profiles and physical GBC. Measure quantum, wake latency, ISR cost,
context traffic, stack and ROM, not assumed benefits. Trusted native code
can still disable IRQs or corrupt shared memory; no MMU or privileged mode.

Current M2e candidate: [scheduler accounting and foreground interruption](M2E-SCHEDULING.md).
Current M3 stage: [M3a explicit SRAM-backed suspension prototype](M3-BACKING-DEVELOPMENT.md);
M3b [automatic policy](M3B-AUTOMATIC-BACKING.md) and M3c
[G-Shell integration](M3C-BACKING-INTEGRATION.md) in development.
Current M4 stage: [M4b userspace supervision](M4B-SUPERVISION.md) on [M4a signals](M4A-SIGNALS.md); later kernel services use the [ABI 6 extended tier](ABI-EXPANSION.md).
