# Historical ABI implementation notes

**Archive:** chronological alpha notes, preserved for provenance. Obsolete limits and plans are intentional. Use [the current reference](ABI.md) for present behavior.

# GB/UNIX Alpha 0.6.7 — experimental SM83 ABI v4

The current on-cartridge filesystem is **GBUFS**. See [the GBUFS v10 specification](GBUFS.md) for the authoritative current binary layout; older sections below retain historical ABI notes.

This is an original, fixed-address jump table, not FUZIX or POSIX binary compatibility. Each entry is a three-byte JP instruction; callers use CALL to the table address. The ABI is available to trusted ROM and independently loaded GBX applications after OS initialization. All registers and flags are volatile unless a result is specified. Calls are synchronous, non-reentrant, and expect the OS memory map, SRAM enabled in bank 0, ROM bank 1 mapped at 0x4000, and a valid stack. No memory protection or pointer validation. Callers must provide valid buffers and NUL-terminated paths. The OS is not interrupt-safe. ABI version 4 is experimental and may change before stable release.

| Address | Name | Input | Result |
|---|---|---|---|
| 0x3000 | open | HL path | A descriptor (0–3), carry on error |
| 0x3003 | read | B fd, HL destination, C maximum bytes | A byte count, 0 at EOF |
| 0x3006 | write | B fd, HL source, C count | A bytes written |
| 0x3009 | close | B fd | A=0 |
| 0x300C | seek_end | B fd | A=0, offset set to EOF |
| 0x300F | truncate | B fd | A=0, file emptied and offset reset |
| 0x3012 | resolve | HL path | A VFS record index (255 = root; 0–47 SRAM; 48+ ROM), carry on error |
| 0x3015 | putc | A character | No defined return |
| 0x3018 | puts | HL NUL-terminated string | No defined return |
| 0x301B | create | HL path | A fd, opens existing or creates new regular file |
| 0x301E | mkdir | HL path | A=0 |
| 0x3021 | chdir | HL path | A=0 |
| 0x3024 | viewrender | none | Update visible output in screen buffer |
| 0x3027 | render | none | Copy screen buffer to hardware tile map |
| 0x302A | ir_sample | none | A=2 if light detected, A=0 otherwise; disables RP on return |
| 0x302D | ir_pulse | A=0 off, nonzero pulse | Emits bounded pulse (~80 us normal speed), LED off on return |
| 0x3030 | seek | B fd, HL absolute 16-bit offset | A=0; rejects offsets beyond EOF |
| 0x3033 | alloc | BC byte count | HL pointer, A=0; carry on failure, HL=0 |
| 0x3036 | bank_alloc | none | A=2..6, zeroed page; carry on exhaustion |
| 0x3039 | bank_free | B bank ID | A=0, carry on invalid/unowned page |
| 0x303C | bank_read | B bank, HL page offset, DE bank-1 buffer, C count | A=count, carry on error |
| 0x303F | bank_write | B bank, HL page offset, DE bank-1 buffer, C count | A=count, carry on error |
| 0x3042 | console_getchar | none (active native app) | A=byte, carry clear; A=255 and carry set on EOF |
| 0x3045 | far_call | B=code bank 1–6, HL=entry D000–DFFF | A=callee status, carry clear; A=255/carry set on rejection |

Except `resolve` and display routines, errors return A=255 and carry set; successful file operations clear carry. `resolve` only guarantees carry on failure (A unspecified); root is a successful A=255 with carry clear. The display routines have no status return. `putc`/`puts` append to the current command's 32-line output buffer. To refresh the physical screen, call viewrender and render.

Descriptors are 0–3, not Unix reserved streams. Open requires an existing regular file. Create opens or creates without truncating. SRAM handles are read/write; ROM handles are read-only. All four handles carry independent 16-bit offsets. Read/write transfer at most 255 bytes per call. Check carry to distinguish an error from a successful count of 255. Read returns zero at EOF; it never appends a NUL. Write preserves the suffix, can extend across chained blocks, and returns a short count if the pool fills or file limit is reached after partial progress (carry set only if no progress on error). A zero-byte write at a valid offset succeeds without allocating. Truncate resets the calling handle and releases tail blocks; other handles retain their offsets and must seek again if beyond EOF. Seek takes an absolute offset and rejects sparse seeks; seek_end sets the offset to EOF. Ordinary file maximum is 65,520 bytes, subject to shared pool availability. ROM covers may contain up to 24,584 bytes (49 blocks), except the terminal hook cover, which is limited to 255 bytes. Invalid journal state blocks writes. Cover activation, rollback, restore, history GC, changing factory mode and shell unlink invalidate all descriptors. Calls are synchronous, non-reentrant, with no pointer validation or memory protection. Checksum checking is additive and not cryptographic. ABI addresses happen to remain similar but cross-alpha compatibility is not promised.

## Example SM83 assembly (illustrative, to link at 0xD000 for GBX; or trusted ROM code)

```asm
    ld hl, filename
    call $301B       ; create/open
    jr c, failed
    ld [handle], a
    ld b, a
    call $300F       ; truncate
    jr c, failed
    ld a, [handle]
    ld b, a
    ld hl, message
    ld c, 5
    call $3006       ; write five bytes
    jr c, failed
    ld a, [handle]
    ld b, a
    call $3009       ; close
    ret
failed:
    ; production code should close an opened handle on failure
    ret
filename: db "demo", 0
message: db "hello"
; handle must reside in writable RAM, not cartridge ROM
```

## Memory reservations

OS state, buffers and terminal output use 0xC000–0xC67F, 0xC700–0xC7FF, and 0xCB00–0xCC9B (kernel scratch and patch/IR state), and 0xCD00–0xCEF8 (504-byte cache plus NUL); stack starts at 0xD000 and grows downward. The instruction tests use 0xC800 and 0xC900 for temporary caller buffers. Console input reserves C950–C985; applications must not use this fixed kernel area. ROM file records occupy bank 1 starting at 0x4000. Application loader state occupies CB60–CB6A, arguments CC40–CC65, header CC80–CC87. D000–DFFF (WRAM bank 1) is a 4096-byte native arena. Code and data occupy its beginning; remaining bytes form a bump heap. The kernel stack remains below D000; applications must balance their stack and must not change ROM/SRAM/WRAM banking or interrupt configuration. The jump table is in fixed ROM bank 0, extension code begins at 0x3100; history and chained-file code start at 0x5000 in permanently mapped ROM bank 1; font data occupies 0x2000–0x2FFF. `symbols.txt` contains internal labels for debugging, not stable application entry points.

## Storage backend (save format 8)

128 KiB raw SRAM. Bank 0: GBU signature and format byte 8 at A000–A003; 48 writable 64-byte records at A010–AC0F; map AC10–ACFF (240 bytes); journal AD00–AD08; history AD10 onward; cover pointers BF00–BFFF. Ordinary record head block ID at +12; parent at +62, type at +63. Root ID 255; ordinary IDs 0–47, ROM IDs 48–91. Each ROM record is 64 bytes in mapped ROM bank 1 starting at 4000. For ROM commands, offset +60 holds a little-endian mapped entry point; cat still reads a textual manifest, not executable machine code. A004 is the persistent native-in-flight marker. Banks 1–15 contain 16 blocks of 512 bytes each. IDs 1–240 map to bank `1+(id-1)//16` and offset `512*((id-1)%16)`. Header: length low (+0), owner (+1; zero ordinary, ROM ID for cover), additive payload checksum (+2), additive base fingerprint (+3), length high (+4). Payload +5 through +508 (504 bytes maximum), next ID at +509 (zero=end). All nonfinal blocks are full (504 bytes), including covers. Byte +510 holds the bitwise complement of the next ID. A mismatch is rejected as an invalid link. Byte +511 reserved. Aggregate payload ceiling is 120,960 bytes; ordinary file limit is 64,512 bytes (128 blocks). Invalid block lengths greater than 504 are rejected. Public file calls restore SRAM bank 0. Descriptor entry: state (0 closed, 1 ordinary or immutable ROM, active cover head ID + 1 for a covered ROM file), file ID, offset low, offset high. No guaranteed power-loss atomicity for ordinary file updates; the patch journal protects pointer commits, not arbitrary filesystem writes. Offline `save_tool.py check` identifies allocation, checksum and chain-reference issues without changing the image.

Journal: AD00 owner ROM ID; AD01–AD05 desired active, staged, history 1–3 IDs; AD06 victim block; AD07 additive checksum; AD08 zero=empty, A5=committed/replayable, 5A=emergency reset. History address AD10+3*(ROM ID−48). Patch pointer address BF00+2*(ROM ID−48). Factory reset walks ordinary chains to rebuild the map. Recognized non-v8 saves are refused without writing. Use a fresh save.

## GBX executable ABI

Eight-byte header: ASCII `GBX`, byte 4 (ABI version), little-endian payload size (1–24576), extra code bank count (0–5), one reserved zero byte. The payload is a flat, fixed-address SM83 image linked at D000. Entry point is D000, not a relocatable object. Exact EOF required; truncated, oversized, trailing or unsupported images are rejected. The entire arena is zeroed before loading; the payload includes code and initialized data. HL on entry points to a NUL-terminated raw argument string (not argc/argv). Return with RET, A=exit code (zero success). Nonzero status is printed in hex. All application file descriptors are closed when it returns. No interrupts, isolation, forced termination or nested native execution. `alloc` is a bump allocator from the end of the image to E000 exclusive; no individual free, all allocations discarded at exit. Applications must avoid writing OS memory or changing banking directly. Use the banked-memory calls below.

Bare names resolve in /bin then /usr/bin; explicit paths resolve directly. ROM builtins have entry pointers; GBX covers on command files execute instead of the factory handler. Non-GBX text covers remain readable data and do not replace behavior. GBX covers may be up to 24,584 bytes including the eight-byte header; terminal syscall hooks are supported as described below; arbitrary replacement is not supported. Factory mode disables all installed native apps and covers; the ROM shell remains available. The in-flight marker is set just before calling native code and cleared on normal return. Reset/power loss during a native app causes the next boot to use factory mode. This is not a watchdog or a complete boot-transaction mechanism.

## ABI v4: banked data memory

The physical 32 KiB WRAM is now divided into 4 KiB fixed kernel memory (C000–CFFF), 4 KiB bank 1 (native image and bump heap), five allocatable 4 KiB data pages (banks 2–6, 20 KiB total) and bank 7 (terminal hook code). Native applications always execute in bank 1. Allocation returns a bank ID, not a raw pointer; pages are zeroed when allocated, released individually or discarded automatically at process exit. All four bank APIs require an active native process and preserve the bank-1 mapping on return. All registers/flags other than specified outputs are volatile. Bank copies use C800–C8FF as fixed scratch space while switching SVBK (FF70). Counts are 0–255, offset 0–4095, and offset+count must be <=4096. DE must point into D000–DFFF, and buffer+count must not exceed E000. Zero length is accepted for valid in-range arguments. Invalid bank, unowned bank or out-of-range buffer returns A=255 and carry. No cross-page automatic copies. No direct bank switching by application code. The harness models WRAM banking separately; hardware isolation does not exist.

## GBH/1 terminal hook

The public ABI entries 3015 and 3018 route character output through an optional active cover on `/lib/putc.hook`. Its format is `GBH` + byte 1 + 1–251 bytes of SM83 code linked at D000. A character arrives in A; return transformed character in A with RET. Leaf routine only: no syscalls, no banking, no interrupts, no kernel-state writes. The loader checks active cover owner, base fingerprint and additive checksum, then format and length. It copies the code into bank 7, calls it, and restores the caller’s mapped bank. Code is trusted, not sandboxed or instruction-validated. Kernel diagnostics, recovery, and normal shell echo use immutable internal output. `filter TEXT` explicitly uses the public output path. A malformed or corrupt cover falls back to identity. Hook code may be staged/activated/rolled back via normal patch commands. `app_sdk.py pack-hook` wraps assembled code. No arbitrary syscall patching or nested hook execution is supported. Active hook runs once per output byte, so it can reduce output speed. An interrupted native hook sets the same persistent in-flight flag A004 as applications (preserving an already-active marker); reset forces factory mode. A005 is a separate boot-in-progress marker written after filesystem format validation, before journal replay and cleared after initial rendering. Interruption in this interval causes factory mode on next boot; it is not a watchdog, nor a check of all startup paths.

Pre-1.0 policy: no backward compatibility guarantees or preservation requirement. Review compatibility at 1.0; keep current ROM, tools, SDK and tests consistent.

## C SDK (0.4.1)

The C compiler emits GBX/4 with static data and direct CALL instructions. HL on entry remains the raw argument string; CRT splits it into argc/argv. C numeric fds 3–6 map to kernel handles 0–3; C stdout/stderr 1/2 share terminal output; stdin (fd 0) is line-oriented keyboard input. C return value low byte maps to A on native return. See c_sdk/README.md for full supported subset and restrictions. New console_getchar entry at 3042; existing GBX header remains v4.

### Console input

CALL 3042 from a running native app. Blocking and synchronous: the first read opens the keyboard line editor, waits for a line of up to 37 characters and appends LF. Further reads consume the buffered bytes; another line opens when the buffer empties. B+Start signals EOF (discarding unsubmitted input). EOF persists until the next native app. The input editor temporarily owns the shell command buffer, and uses a separate copy of the application arguments. It restores normal controls when the app returns. All registers volatile. No interrupts, asynchronous input, pipes or hardware watchdog. Console rendering and key handling are tested with instruction-level joypad events; real LCD timing remains unverified.

## 0.4.2 banked executable extension

GBX/4 header byte 6 is the additional bank count `floor((payload_length-1)/4096)`, byte 7 must be zero. Bank 1 starts at file payload offset 0, bank 2 at 4096, and so forth. Pad every non-final image to 4096 bytes; link each image at D000. Loader reads exactly the declared bytes and clears unused tail bytes. Entry in bank 1 is D000; raw command-line HL contract unchanged. At most 6 banks (24 KiB) may be code. A single-bank image retains its trailing bump heap; a multi-bank image has no bump heap. Banks occupied by code are reserved in the allocation mask; remaining banks 2–6 may be allocated, copied or freed only from bank 1. Page allocation/copy/free reject code-bank access. Bank 7 is reserved.

CALL 3045: B=target loaded code bank, HL=target mapped address. Validates active application, bank ownership and address range; does not validate instructions or ensure target is within non-padding bytes. Calls target with registers volatile, restores previous bank on return, A=callee status, carry clear; rejection A=255 and carry set. Other registers/flags are unspecified. Nested calls supported; stack remains fixed below D000. No pointer transfer between banks, no reentrancy guarantees or hardware isolation. From a secondary code bank, terminal and file syscalls may use its local pointers; the banked data API and heap allocator reject calls from secondary banks. Terminal hook temporarily maps bank 7 and restores the calling bank. Application exit clears ownership, closes descriptors and restores bank 1. Persistent execution marker is set for entire application, including nested calls.

C SDK `far_call(bank)` targets D000 in that bank and returns 0..255 or -1 on invalid bank. `banked_cc.py` links each module independently, secondary modules must have `main(void)`. Runtime and globals are private to each bank; there is no automatic cross-bank linking or shared C data.

0.4.3 increases executable cover capacity to 24,584 bytes (49 blocks, last block at most 392 bytes); all six GBX code banks can be loaded from an active cover. The independent copy, bounded validation, recovery journal and rollback semantics are unchanged. Hook covers remain limited to 255 bytes.


## 0.4.4 terminal extension

| Address | Call | Input | Result |
|---|---|---|---|
| 3048 | term_clear | none | A=0 |
| 304B | term_cell | B=row, C=column, A=tile | A=0 |
| 304E | term_refresh | none | A=0 |
| 3051 | term_key | none | A=joypad mask |
| 3054 | SDCC gb_clear | none | void |
| 3057 | SDCC gb_cell | three stack words: row, column, character | DE=0 or -1 |
| 305A | SDCC gb_refresh | none | void |
| 305D | SDCC gb_key | none | DE=mask or -1 |

Raw calls require an active native application; failure is A=255/carry set. The screen buffer at C100 has 360 cells, separate from shell scrollback. Clear fills spaces; cell accepts rows 0–17, columns 0–19, ASCII 32–126 with optional bit 7 inverse. Invalid coordinates or characters are rejected before writing. Refresh copies to the hardware map. Key waits for release, a fresh nonzero mask, then release; right=1, left=2, up=4, down=8, A=16, B=32, Select=64, Start=128. Shell banner and controls restore on native return. No scrolling or asynchronous events. SDCC wrappers use __sdcccall(0) and reject nonzero high argument bytes for cell. See c_sdk/sdcc/curses.h for source-level helpers.

## 0.4.5 SDCC filesystem extension

| Address | SDCC call(0) stack arguments (16-bit words) | DE return |
|---|---|---|
| 3060 | open(path) | raw fd 0–3 or -1 |
| 3063 | create(path) | raw fd 0–3 or -1 |
| 3066 | close(fd) | 0 or -1 |
| 3069 | read(fd, buffer, count) | 0–255 or -1 |
| 306C | write(fd, buffer, count) | 0–255 or -1 |
| 306F | seek(fd, absolute offset) | 0 or -1 |
| 3072 | end(fd) | 0 or -1 |
| 3075 | truncate(fd) | 0 or -1 |
| 3078 | resolve(path) | VFS ID 0–255 or -1 |

All raw calls are trusted, synchronous and non-reentrant. Counts above 255 and descriptor words with a nonzero high byte are rejected. Root resolve ID 255 is distinct from -1. The C wrapper adds descriptors 0/1/2 for streams, translates file descriptors 3–6, enforces access modes and splits reads/writes up to 32767 bytes into kernel-sized chunks. Seek is absolute, not POSIX lseek. No pointer isolation.

The optional SDCC --argv profile links code at D040–DBFF and reserves DC00–DFFF for static data, including startup arrays. Startup copies the command name and arguments from C020 and CC40, splits spaces, and constructs a null-terminated argv vector; shell input is limited to 37 characters, no quoting or expansion. Full 4 KiB GBX image reserved, no heap. The main(void) profile still uses DF00 data base. Use static buffers, not large stack locals: the stack starts at D000 and shares fixed WRAM above the CD00–CEFF filesystem cache. Deep recursion or large locals can corrupt kernel state.

## 0.4.6 compact SDCC images

GBX/4 byte 7 now accepts 0 (normal) or 1 (compact single-bank image, heap disabled). Flag 1 is rejected for multi-bank images; all other values are rejected. The kernel clears the whole application bank before loading the stored payload and reserves the complete bank by setting the bump-heap limit/start to E000. Omitted zero-initialized data is therefore valid and cannot be overwritten by the raw allocator. The application is trusted as before.

The SDCC SDK compiles application and runtime source separately, links an indexed object archive, probes the linked code end, then relinks the static-data area immediately following code on a 16-byte boundary. Linker map bounds and section overlap are validated before packaging. Initialized values are copied to their target addresses; redundant initializer bytes and trailing zero bytes are omitted. Code, static data and BSS must fit in D000–DFFF; the first 64 bytes remain the CRT bridge. No SDCC heap or automatic far linking. This replaces the fixed DF00/DC00 layout described in previous release notes.

## 0.5.0 cooperative process groups

GBX/4 flag byte 7 value 2 requires exactly two code banks (header byte 6 = 1); ordinary flags 0/1 retain their prior behavior. The image is two independently linked D000 entry points, first bank padded to 4096 bytes, second bank up to 4096. Both are launched automatically and run to return or explicit exit. PID 1/2 are local to the group. The foreground shell is suspended; it resumes after both tasks terminate and reports PID 1's exit code. No spawn/fork/exec or general wait yet.

| Address | Raw register ABI | Result |
|---|---|---|
| 307B | yield() | A=0, carry clear; BC/DE/HL preserved |
| 307E | getpid() | A=1 or 2 |
| 3081 | send(B=destination PID, A=byte) | A=0 |
| 3084 | recv() | A=byte, including 255 on success |
| 3087 | peer_status() | A=peer exit byte if exited |
| 308A | exit(A=status) | does not return within group |
| 308D | SDCC yield() | DE=0 or -1 |
| 3090 | SDCC getpid() | DE=PID or -1 |
| 3093 | SDCC send(pid,byte) | DE=0 or -1 |
| 3096 | SDCC recv() | DE=byte or -1 |
| 3099 | SDCC peer_status() | DE=exit byte or -1 |

All raw failures use A=255 and carry set. Outside a group all these calls fail. Mailboxes hold one byte per recipient; send to self, nonexistent/exited peer or full mailbox fails; empty recv fails; peer_status fails while peer is alive. Values are not shared pointers. Yield is a no-op if the peer has exited. Call only at application boundaries, not from kernel code or a hook.

Process table C680-C691 holds state, current PID, saved SP, exit status and mailboxes. The stack lives at CF00-D000; each suspended task's complete 256-byte fixed-stack snapshot is stored in bank 6 at D000 or D100, with descriptor tables D200/D210 and CWD D220/D221. BC/DE/HL are preserved on the saved stack; AF is the syscall result. The shell's original stack frame is restored at group completion. The root and peer each inherit the launch CWD and have separate descriptor tables (four descriptors each); closing/exiting one task does not close the other's descriptors. Shared filesystem storage, shell scrollback, and kernel scratch remain global; syscalls run synchronously to completion. No concurrent kernel entry. Guard at yield rejects a stack pointer below CF00; this cannot undo corruption caused by a prior overflow. Use small stack locals. Code/data in banks 1/2 are private by convention, not hardware-protected.

The bank allocator, bump heap and far-call API are unavailable to groups. Bank 6 is scheduler scratch; bank 7 remains hook storage. Line stdin reports EOF and full-screen terminal calls reject group execution; output is shared. No timer, blocking queue or signal scheduling. A task that fails to yield or return can hang the group. Native reset recovery remains active for the entire group. Existing single-task applications remain supported.

## 0.5.1: dynamic child and color terminal

GBX/4 flag 3 requires a single-bank image and enters a cooperative group with PID 1 initially alone. It reserves the full application bank (no heap). PID 1 may spawn a regular flag-0 or flag-1 single-bank executable by exact path (NUL-terminated, maximum 37 bytes) into PID 2 while its slot is vacant/exited. The image header and exact payload length are checked before making the child runnable; the child bank is cleared, the loader's temporary descriptor closed and the parent bank restored. PID 2 inherits the original group launch CWD, with independent empty descriptors. For the SDCC argv profile it receives the path as argv[0], no arguments. Repeated spawn resets the peer dispatch count, mailbox and exit state. The monitor is still foreground-only.

| Address | SDCC call(0) API | Result |
|---|---|---|
| 309C | proc_info(pid,field) | integer or -1 |
| 309F | proc_kill(pid) | 0 or -1 |
| 30A2 | storage_used() | allocated block count 0–240 or -1 |
| 30A5 | poll_key() | rising-edge joypad mask, 0 if none, or -1 |
| 30A8 | spawn(path) | PID 2 or -1 |
| 30AB | gb_rowcolor(row,palette) | 0 or -1 |

proc_info fields: 0 state (0 exited/vacant, 1 new/ready, 2 running, 3 suspended), 1 dispatch count (saturates at 32767), 2 open file descriptors, 3 mailbox full flag, 4 exit status (only valid when exited). Counts are dispatches, not CPU time. Kill is restricted to group leader terminating PID 2; it sets exit status 143 and clears the peer descriptor table and mailbox. No asynchronous cancellation/preemption. Poll waits for a frame boundary, not a button, and is available to the foreground owner. Group leader owns full-screen clear, cell, refresh, color and poll; blocking terminal input and line stdin are still disabled for groups.

CGB terminal color is row-granular in this release. Rows 0–17 accept palette indices 0–7; invalid values are rejected. Palette 0 is the shell palette; 1 navy, 2 teal, 3 green/dark cyan, 4 amber, 5 red, 6 gray, 7 blue. Four RGB555 entries per palette are initialized at boot. The font uses color indices 0 and 3. The row palette buffer is at C6D0; refresh copies attributes to VRAM bank 1 and restores VBK=0. Clear resets row palettes, and native return clears hardware attributes so the shell resumes in palette 0. This is not arbitrary per-cell color or a general graphics API.

## 0.5.2: four task slots and timer accounting

This section supersedes the two-slot limits and scheduler scratch addresses in previous alpha notes. Flag-2 images remain prelinked pairs; flag-3 group leaders may dynamically spawn up to three single-bank children. Root has PID 1, child slots PID 2–4. Spawn selects the lowest vacant/exited slot, validates the image, clears the task bank and stores its launch path. An occupied slot is never overwritten. Each child receives its own argv[0], no additional arguments, an empty descriptor table and launch CWD. A reused slot resets dispatch/tick/exit/mailbox state. Only the leader may spawn or kill children. A kill sets status 143, clears that task's descriptor snapshot and mailbox, and leaves the others runnable. send/recv accepts all four local PIDs, subject to the same one-byte mailbox rules; peer_status retains its original root/PID2 convention, so use proc_info(pid, PROC_EXIT) for other children.

WRAM 1–4 contain task code/data, bank 5 remains unused by the scheduler, bank 6 contains context snapshots, bank 7 retains hook storage. The fixed active stack remains CF00–CFFF. Bank-6 stack snapshots occupy D000–D3FF, four 16-byte descriptor snapshots D500–D53F, CWD bytes D540–D543, four 38-byte path slots starting at D550. Process metadata includes original C680–C695 fields for PIDs 1/2, additional state at C6E2–C6F3 and 16-bit tick counters C6F6/C6F8/C6FA/C6FC. No hardware memory protection or deep-stack isolation. Interrupt entry needs six additional bytes of active stack (hardware PC plus AF/HL saved by the handler); keep stack usage small.

The timer interrupt is enabled only during a group, at vector 0050, with TAC=4 and TIMA/TMA=192 at normal speed (4096 Hz timer input, 64 Hz overflow). It preserves AF and HL and does not switch banks or enter filesystem code. It samples the current PID, counting active elapsed ticks including synchronous kernel work and waits. Counters wrap modulo 32768 (512 seconds). proc_info(pid,5) returns the atomic 15-bit tick count. Context copies disable interrupts; time attribution around transitions is approximate, and pending timer ticks may be delayed or lost during critical sections. This is not a preemptive scheduler or idle-adjusted utilization metric. Timer and interrupt enable are cleared on group completion.

Round-robin yields select the next live task, skipping vacant/exited slots, wrapping after PID 4. A lone task's yield returns immediately. No blocking, general wait, signals, background jobs or global PID namespace. GBTop 0.2 uses the existing 58 ABI entries; no new fixed jump-table addresses in this slice.

## 0.5.3: blocking and idle accounting

Three SDCC call(0) entries extend the ABI (61 total):

| Address | Call | Result |
|---|---|---|
| 30AE | recv_wait() | mailbox byte 0–255, or -1 outside a group / context failure |
| 30B1 | waitpid(pid) | child exit byte, or -1 on invalid request |
| 30B4 | sleep_ticks(ticks) | 0 after wake, or -1 on invalid request |

recv_wait consumes an available mailbox immediately, otherwise suspends the task until send wakes it. send remains nonblocking and fails if a mailbox is full. waitpid is leader-only for previously allocated child slots 2–4; it returns an exited child's stored status without consuming it. An active child wakes the leader on return/exit/kill. No POSIX wait flags or status encoding. sleep_ticks accepts 1–255 ticks (64 Hz), is group-only, and returns after the timer wakes the task and the cooperative scheduler dispatches it. No preemption guarantee; a non-yielding task can delay wakeup. The timer handler does not execute task code or change banks.

Internal state 0 is vacant/exited, 1 new, 2 saved runnable, 3 waiting for receive, 4–7 waiting for PID 1–4, 8 timed sleep. proc_info(pid, PROC_STATE) returns the public states 0–6: exited, new, running, saved runnable, blocked receive, child wait, sleeping. The new countdowns live at C9A0–C9A3, idle ticks C9A4–C9A5, allocated-slot bit mask C9A6. These are reserved kernel scratch during groups. The ISR decrements each sleeping task's countdown and makes it runnable at zero. The scheduler skips blocked/sleeping tasks. If none runnable and any sleeper exists, PID=0 marks an idle HALT until the next timer interrupt; no external interrupt wake sources are enabled. If all live tasks are blocked with no possible timer wake, the group aborts with root status 125, clears task states/mailboxes and returns to the shell. This is deliberate deadlock recovery, not per-task cancellation.

proc_info(0, PROC_TICKS) returns the group's idle counter; other fields for PID 0 are rejected. Active ticks for each task and idle ticks wrap modulo 32768. GBTop uses successive deltas across all four slots plus idle, calculates integer percentages of the measured interval, and shows idle separately. Values are quantized, rounded down and include active synchronous I/O and display waits. They are not hardware instruction counts or preemptive CPU utilization. The active stack and interrupt restrictions from 0.5.2 remain.

## 0.5.4: per-cell color and launch metadata

Two SDCC call(0) ABI entries extend the table to 63:

| Address | Call | Result |
|---|---|---|
| 30B7 | gb_cellcolor(row,col,palette) | 0 success / -1 invalid or unauthorized |
| 30BA | proc_namechar(pid,index) | launch-path byte 0–255 or -1 |

gb_cellcolor accepts rows 0–17, columns 0–19 and palettes 0–7. The existing gb_rowcolor fills an entire row; cellcolor overrides individual cells. Attributes are packed as two four-bit nibbles per byte at CA00–CAB3 (even column low nibble), rendered to VRAM bank 1, and cleared on terminal clear/native return. Terminal ownership rules remain unchanged: outside a group a native application may draw; inside a group only the leader may draw. The kernel preserves the original text tile map and restores VRAM bank 0. This is tile-level palette selection, not arbitrary RGB per pixel.

proc_namechar reads the zero-padded 38-byte launch path for an allocated group slot, including exited slots until reuse. Index 0–37 and PID 1–4 are valid; unused slots fail. The root stores the command token, dynamic children store their supplied filesystem paths, and a prelinked peer stores [peer]. Paths are copied into bank-6 process records and the active code bank is restored before returning. No global process namespace is exposed yet. No compatibility promises before 1.0.

GBTop's CPU percentages remain interval samples, including synchronous kernel work and display waits; brief work can occur entirely between 64 Hz ticks. Dispatch counts are a separate measure of task progress. RAM bars count logically reserved banks (kernel, context and hook reservations plus live task banks), not allocated bytes. SRAM bars count allocated blocks. The monitor uses rounded 10-cell bars, integer percentages, PID-stable selection, and five-character abbreviated names in the table; details expose up to 11 characters of basename.

## 0.5.5: persistent shell context

The ABI remains at 63 entries. proc_info(0, PROC_PERSISTENT), field 6, returns 1 in persistent background mode, 0 in a legacy foreground group; it fails outside an active group. PID 1 represents the ROM shell when idle, or the current attached single-bank foreground app. PIDs 2–4 are background children. The root command name changes to the foreground executable and back to shell; root accounting is cumulative across both. The scheduler is entered from the shell main loop once per iteration, and from explicit yield/sleep in native code. BG and foreground-active flags are at C6D0/C6D1; saved stack and descriptor locations are unchanged. No separate fifth application bank is allocated.

bg PATH initializes persistent mode if necessary, then uses the existing spawn loader for an exact flag-0/1 single-bank image. New children inherit the actual launch CWD and receive no command arguments (HL points to an empty string; SDCC argv[0] is the launch path). The existing foreground loader accepts single-bank images only in persistent mode, including flag 3 (attached rather than a new group). Root return resumes the shell, not proc_finish. Native ACTIVE is restored per dispatch, and the root console owner flag is cleared on foreground return. Child output through api_putc/api_puts is suppressed. Background tasks cannot own full-screen or blocking input; foreground line input and blocking key calls remain disabled in group mode. Root recv_wait, waitpid and explicit proc_exit are rejected in persistent mode to protect the shell context. Root sleep_ticks and yield are supported. Jobs can remain blocked until a sender wakes them or the shell kills them.

jobs shows allocated child slots, state and basename; kill PID terminates an active child with status 143; bgstop discards all children and disables the timer/group. Exited slots are reusable, with no persistent PID identity across reuse. The native-inflight marker remains set while live jobs exist; reset recovers to factory mode and does not resume stale WRAM. The shell blocks rm/rmdir/rename, patch and ir while persistent mode is enabled to avoid invalidating saved descriptors, directories and overlay state. These are coarse alpha restrictions, not comprehensive Unix resource protection. Background stdout is discarded, no shell ampersand syntax or argument passing yet, and trusted code can still monopolize the CPU or corrupt memory.

## 0.6.0: live virtual files and character devices

64 ABI entries. SDCC call(0) address 30BD is gb_raw_canwrite(const char *path): 1 writable user file or null/zero, 0 existing read-only node/directory, -1 unresolved path. The C open implementation uses this permission probe. DEVFS and PROCFS are special VFS IDs appended after existing immutable nodes. Virtual nodes cannot be patched. Null reads EOF, zero returns requested bounded count of zero bytes, both discard writes and accept truncate as a no-op. Seek/end use the zero-length representation. Proc files are generated into the shared cache on each read and stay below 255 bytes. Fixed-width fields, but no atomic multi-read snapshot. No uptime clock outside scheduler groups. C6D2–C6D9 reserved VFS scratch. Font at 2C00 contains 1024 single-bitplane bytes, expanded at boot. No scheduler changes or ROM banking yet.

## 0.6.1: bounded MBC5 ROM banking

65 ABI entries. SDCC call(0) 30C0: int gb_rom_read(unsigned int bank, unsigned int offset, void *buffer, unsigned int count). Returns transferred count 0–255 or -1 for invalid ranges. Offset 0–16383 within the selected bank, bank 0 through the ROM header's bank count minus one, including 9-bit bank numbers. Crosses at most one 16 KiB boundary and rejects beyond-ROM reads before transferring any bytes. Destination must lie wholly in the currently selected D000–DFFF WRAM bank. Trusted callers must provide a safe buffer; this is not memory protection.

Kernel ROM bank 1 is the entry/exit invariant. The reader resides in fixed bank 0, validates before mapping, masks interrupts during copying, writes MBC5 low and high bank registers, restores bank 1 and the scheduler's normal interrupt policy. It never switches SRAM or WRAM and never calls bank-1 code while another ROM bank is mapped. Calls are synchronous and non-reentrant; not callable from an ISR. Scratch C6DA–C6E0 is reserved. Timer ticks may be delayed while masked. Caller must not directly manipulate the mapper.

RFS1 archive starts at physical offset 0x8000: magic RFS1, little-endian u16 record count and u16 record size (20). Each record is 12-byte NUL-padded ASCII name, u32 physical ROM offset, u16 length, u16 reserved zero. Payload bytes are concatenated without bank padding; whole image padded with FF to a supported power-of-two size. ROM-MANIFEST.json records the deterministic index and hashes. 41 GBX images are present in ROM, but not yet VFS nodes. Existing SRAM-installed apps remain in saves. No direct execution from switchable ROM yet.


## 0.6.2: mounted factory ROMFS

ABI remains 65 entries. Factory IDs 112–152 are appended after the 64 legacy ROM/VFS records. Existing IDs and the v8 SRAM layout are unchanged. CAB4–CAF3 holds a synthesized directory record; C6E1 flags the boot-validated archive header. Records are fetched via the fixed-bank ROM reader, checking header magic/count/record size, names, reserved bytes, lengths and extent bounds. This is bounds validation, not runtime cryptographic authentication.

Open/read/seek/end/close work with 16-bit offsets and immutable archive extents; write/create/truncate reject factory nodes. Loader and spawn use the same descriptors and copy code into WRAM, not XIP. Internal ROM reads may target kernel buffers; the public gb_rom_read still restricts destinations to current application WRAM. The 4-byte descriptor is unchanged. Factory files are outside legacy SRAM cover/history metadata.

Writable same-name /usr/bin entries precede factory entries; ls merges names and deletion reveals the immutable original. Existing saves are not automatically deduplicated. Factory recovery disables native execution. No scheduler, save format or timing changes.


## 0.6.3: v9 writable metadata

This section supersedes the v8 physical layout and ROM IDs above. ABI remains 65 calls, but file IDs are opaque and shifted. The signature is GBU followed by byte 09. Bank 0: header A000–A00F, 112 records of 64 bytes at A010–BC0F, block allocation map BC10–BCFF, journal BD00–BD08, history BD10+3*(ROM ID−112), cover pointers BF00+2*(ROM ID−112). User IDs 0–111, legacy ROM/VFS IDs 112–175, factory IDs 176–216, root 255. Descriptor layout and physical data blocks remain unchanged.

Ordinary files can span 130 full 504-byte payload blocks, at most 65,520 bytes (within the existing unsigned 16-bit offset). Total pool remains 240 blocks and 120,960 payload bytes. No sparse seeks; empty files still require one block. No general-purpose crash journal or atomic replacement has been added. Existing versioned overlay pointer recovery remains intact.

Signed older saves halt without being reformatted. The offline migrate-v8 command converts intact ordinary user files and directories, retaining all data banks, remapping legacy ROM parents by +64, and validating allocation, chain integrity and directory ancestry. It refuses pending recovery or any cover/history revisions, and never overwrites the source or an existing destination. User IDs remain fixed within converted saves. Alpha format/ABI compatibility remains unpromised until 1.0.

## 0.6.4: inline files and journaled publication (v10)

66 calls; GBU format byte 0A. Same 112 records, IDs, map and physical block layout as v9. Ordinary record +12 is chain head; zero means inline with +13 length (0–47), +14 additive checksum, +15..61 binary payload. New files are inline; growth beyond 47 promotes to a chain. Failed allocation preserves previous bytes and offset. Chain truncation retains its head. Inline writes/promotion are not crash atomic.

SDCC call(0) 30C3: int gb_publish(const char *temp,const char *target). 0 success, -1 rejection. Distinct existing writable ordinary files only, all descriptors closed, no process group. Validates storage integrity, not GBX semantics. Target keeps name/parent; source removed, prior target chain reclaimed. Cannot create a missing target.

Journal BE00..BE05: source ID, target ID, old head, new head, additive checksum of first four bytes, marker (0 empty, A5 committed). Marker written last. Replay copies source +12..61 to target, clears source first name byte, frees old chain, clears marker. Source data fields remain intact for replay. Invalid journal forces factory/write-blocked mode; patch reset refuses pending publication. Existing overlay journal separate. Tested 236 individual SRAM-write cut snapshots. General ordinary-file crash atomicity remains unimplemented.


## 0.6.5: bank ownership and native workspace API

71 jump-table entries. Existing raw bank APIs at 3036/3039/303C/303F now support an exclusive group lease on bank 5, in addition to the previous standalone allocator. Caller must be active and mapped to its own PID bank (or bank 1 standalone). Standalone code banks are unavailable for allocation. Group banks 1–4 are reserved task slots, bank 6 context snapshots, bank 7 hooks. CB7D is the group lease owner PID (0 free). Allocation clears 4096 bytes; copies are bounded to 255 bytes using fixed C800 bounce storage and restore the caller mapping. Exit, kill, root return and group teardown release leases. No preemption or hardware protection.

New SDCC call(0) entries (DE result, -1 error):

| Address | Signature | Result |
| --- | --- | --- |
| 30C6 | int mem_info(unsigned int field) | Bank role, bank-5 owner, or stack sample |
| 30C9 | int bank_alloc(void) | Allocated bank ID or -1 |
| 30CC | int bank_free(unsigned int bank) | 0 or -1 |
| 30CF | int bank_read(unsigned int bank,unsigned int offset,void *buf,unsigned int count) | Count or -1 |
| 30D2 | int bank_write(unsigned int bank,unsigned int offset,const void *buf,unsigned int count) | Count or -1 |

mem_info fields 0–7 identify bank roles (0 free, 1 kernel, 2 code, 3 workspace, 4 context, 5 hook, 6 task, 7 shell, 8 vacant reserved task). Field 8 gives bank-5 workspace owner PID (1 standalone, 0 no workspace). Field 9 samples stack pointer minus CF00 (0–255 or -1 if outside reserved region). Sampling includes the call frame and does not measure peak usage. Existing stack-switch check remains; no new general overflow guard. See [memory ownership](MEMORY.md). GBUFS v10 unchanged.

## 0.6.6: integrated self-test

ABI remains 71 entries, GBUFS v10 unchanged. The normal ROM includes hwtest, diagdisk and diagpeer; see docs/HARDWARE-TEST.md.

## 0.6.7: storage diagnostics

ABI and GBUFS v10 unchanged. Independent inline, raw SRAM mapping and full-pool diagnostics; see docs/HARDWARE-TEST.md.

### 0.6.9 capacity query

30D5: SDCC call(0) storage_capacity(void), returns in DE the number of usable 512-byte GBUFS data blocks (0, 48, 112, or 240). storage_used() counts only within that geometry. All existing entry addresses unchanged.

## 0.6.5.4: foreground native execution

This supersedes the PID-1-only wait and terminal restrictions in historical sections.

| Address | SDCC call(0) | Result |
|---|---|---|
| 30D8 | int spawn_fg(const char *path,const char *args) | Child PID or -1 |
| 30B1 | int waitpid(int pid) | Exit byte (0–255), or -1 |
| 309C | int proc_info(int pid,int field), field 7 (PROC_PARENT) | Parent PID, 0 if none |

A flag-3 single-bank leader (or a native task already in a group) can launch an exact-path flag-0/1/3 single-bank GBX image, up to 4096 payload bytes, using spawn_fg. The caller must own the terminal. Paths and argument text are NUL terminated, at most 37 bytes each. An empty argument string is valid; SDCC argv startup copies the path and splits text on spaces (no quoting or expansion). The raw native entry receives HL pointing to the argument text; copy it before yielding or spawning another task. Arguments are copied before switching banks and saved with the task launch context. The child inherits the actual caller CWD and has an independent empty descriptor table.

On success terminal ownership transfers to the new PID immediately; the caller should waitpid on that PID. This works recursively within the four-slot scheduler. An exited foreground slot is reserved until its parent collects the status. Wait checks the parent link, not just a PID number. Legacy exited status remains readable until slot reuse. Return, explicit exit and permitted kill restore ownership to the parent or recovery context, release the workspace, clear descriptor/mailbox state, and wake a blocked waiter. Kill returns status 143; PID 1 can kill other tasks and a nested parent can kill its own child. Orphans are reparented to the live root or detached if none exists. Persistent ROM shell jobs retain their detached semantics.

Drawing, palette, key and line-input services use the foreground PID. The line-input buffer is reset on handoff and restoration; display contents are shared rather than snapshotted. Dynamic background output is suppressed; legacy prelinked pairs retain shared text output when no foreground child owns the terminal. The scheduler is still cooperative; blocking joypad input does not run other tasks. Trusted native code has no hardware memory protection. Legacy spawn(path) remains root-only and passes empty argument text. GBUFS format and GBX ABI header remain unchanged. Independent G-Shell and boot-time selection are not yet implemented.

## 0.6.5.5: independent G-Shell and shared console services

78 jump-table entries; GBUFS format 10 and GBX ABI header unchanged. New SDCC call(0) entries:

| Address | Function | Result |
|---|---|---|
| 30DB | int chdir(const char *path) | 0 / -1 |
| 30DE | int mkdir(const char *path) | 0 / -1 |
| 30E1 | int gb_console_pwd(void) | 0 / -1 |
| 30E4 | int gb_console_list(const char *path) | 0 / -1 |
| 30E7 | int gb_console_reset(void) | 0 / -1 |

Directory changes use the current process CWD. mkdir uses normal VFS policy. The three console calls require terminal ownership. pwd and list write to the kernel console buffer without invoking recovery command parsing; reset clears output, cursor and viewport. The shared input renderer is used by both recovery and native stdin. G-Shell itself is a separate SDCC-compiled flag-3 executable, with no calls to private ROM dispatch or direct kernel memory addresses. The factory path is /usr/bin/gsh (the current writable-overlay mount), and an SRAM file of the same name shadows it. The existing /bin directory remains reserved for ROM recovery records. Shell selection and boot init follow in 0.6.5.6.

Limitations: one 37-byte input line; arguments split on whitespace, no shell expansions or pipes. Background launch uses the legacy no-argument spawn and progresses at cooperative scheduling points, not while stdin blocks. G-Shell reaps finished background jobs before launching another process to avoid stale PID reuse; live jobs are killed when the shell exits. Since 0.6.5.8.1 foreground launch also accepts single-bank flag-3 images, joining the existing group. Cat renders at most 608 bytes per invocation. Scrollback is per command until 0.6.5.7.

## 0.6.5.5.1: native line input and foreground error distinction

79 jump-table entries. New SDCC call(0) at 30EA:

    int gb_console_readline(char *buf, const char *title, unsigned int restore_colors);

Caller must own the terminal and supply a valid 38-byte buffer and a title pointer (NUL terminated or 20 readable bytes). The title is truncated/padded to 20 cells; the next row is a separator. restore_colors must be 0 or 1; 1 clears and renders the palette attributes after a fullscreen child. 0 leaves attributes alone. The shared joypad editor produces 0–37 bytes plus NUL; return is length, or -1 for EOF/invalid argument/no terminal ownership. The line API does not echo submitted text to the output buffer or perform an intermediate redraw, and consumes the whole line without leaving bytes in the standard input stream. EOF remains set until reset or the next line request. libc getchar/fgets retain their previous echo/stream semantics. C953 is the transient raw-line flag, reset by stdin_reset; no new process context or disk allocation.

Foreground spawn at 30D8 now returns SPAWN_NOTFOUND (-2) for an unresolved path when a slot is available; -1 for all other failures. Successful PID is positive. Legacy background spawn still returns -1 for failures. Callers should check <0 instead of assuming exactly -1. This pre-1.0 ABI refinement avoids resolving an executable twice; validation and resource/terminal ownership checks remain intact.

G-Shell uses the line API, performs one prompt render per command, restores colors after successful foreground children, and uses a 33-byte application-local cat buffer. The shell stays independently linked and replaceable. It requires this updated kernel ABI. No GBUFS format change, dynamic task-bank allocation, persistent history or init in this slice.

## 0.6.5.6: boot supervisor

81 jump-table entries; new SDCC call(0) status APIs at 30ED (gb_init_info(field), 0–255 or -1) and 30F0 (gb_init_ready(), 0/-1). Fields 0–4: capabilities, layout, reason, last exit, ready. Constants in gbunix.h. The selected root can acknowledge startup; the interactive stdin line renderer does so after drawing. This clears the existing SRAM pending marker. Before acknowledgement, reset triggers factory recovery. No post-ready watchdog or package rollback. Seven fixed-WRAM bytes C9D8–C9DE reserved. GBX header and GBUFS format unchanged. See [INIT.md](INIT.md).

## 0.6.5.7: console session

82 entries; gb_console_session(unsigned int enable) at 30F3, accepts 0/1 and returns 0/-1. Active group root with terminal ownership only. Resets output/history metadata; gb_console_reset clears output only. Child stdin excluded. Five fixed-WRAM bytes C9DF–C9E3, 1254 bytes in reserved context bank 6 D700–DBE5. No GBX or GBUFS format change. See [CONSOLE-SESSION.md](CONSOLE-SESSION.md).

## 0.6.5.8: dynamic group workspace (allocator slice)

GBX header 4 and the 82-entry jump table are unchanged. Existing bank_alloc/free/read/write APIs now lend unused executable banks 2–4 in addition to bank 5, in priority order 5, 4, 3, 2. Multiple leases per PID are permitted, subject to actual occupancy. Cross-PID copy/free is rejected. Each lease is cleared on allocation; exit, cooperative kill and teardown reclaim all pages owned by the exiting PID. Spawn skips leased slots even if their process state is vacant; it does not evict, relocate or overwrite a lease. A pending foreground status remains separately protected from PID reuse. Exhaustion returns -1 before opening a new executable.

mem_info fields 10–12 query workspace owner for banks 2–4; field 8 retains bank-5 owner. Roles 0–7 retain their meanings; vacant loanable slots now report FREE rather than RESERVED. Role 8 denotes a reserved, exited root slot. An executable bank's owner remains its PID. Group context (bank 6), terminal hooks (bank 7), stack and console history are unchanged. Standalone allocation behavior is unchanged. Three additional fixed WRAM bytes at C9E4–C9E6; bank-5 owner stays at CB7D. See MEMORY.md.

This is the allocator portion of 0.6.5.8. Process-supervisor and nested GBTop launch are not implemented in this slice. No arbitrary preemption or hardware protection.

## 0.6.5.8.1

Flag-3 single-bank images join the current scheduler via spawn_fg, retaining terminal-owner and payload checks. Flag 2, unknown flags and legacy background flag-3 spawn are rejected. Kill authority unchanged: PID 1 can kill peers, other tasks only their children. PID 1 cannot be killed. No new syscall or preemption.

## 0.6.5.8.2: process supervision fields

Existing proc_info (0x309C) fields 8 (PROC_GENERATION) and 9 (PROC_CAN_KILL) return the session-local slot launch generation (0 never used; 1..32767, wraps to 1) and caller-relative live kill permission (0/1), respectively. PID 0 is not accepted for these fields. No jump-table additions. Generation increments only after successful validated spawn, not failed launch, and sampling/confirmation must not be carried across a generation change. PID 1 starts at generation 1; persistent recovery attachment advances its launch identity. Generations reset on group initialization, not global identities.

The existing proc_kill now rejects self and PID 1. Root and direct parents retain peer/child authority. A current terminal-owning direct child of PID 1 may additionally terminate a live direct sibling of PID 1 that has no pending foreground wait. Other callers are denied. Query and enforcement use the same policy. This is cooperative control of trusted native code, not hardware isolation. Kill still returns exit status 143 and releases descriptors, mailbox and workspace. No arbitrary interruption of non-yielding tasks.

The unreaped mask protects an exited task owned by a different nonzero parent from new launches; waitpid clears its bit and still supports repeated waits until reuse. Existing same-parent legacy reuse is retained; pending foreground statuses remain protected independently. Orphans have their ownership reservation cleared. Free physical WRAM can still be leased even if a PID's exit record is protected. A different parent may receive -1 for launch exhaustion until the owner reaps. Kernel launch validation and terminal restoration are unchanged.

## Maintenance 0.6.5.8.2.1

Retains all 82 jump-table entries and field meanings. Stack snapshots copy saved SP through CFFF, not the unused prefix. Blocking line input and key-release/key-wait loops yield when waiting. No asynchronous preemption or new public ABI.
