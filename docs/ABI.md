# GB/UNIX native ABI — current reference

**Release v0.7.4 · system-call ABI 6 (development): 106 direct slots + numbered gate, 2 extended IDs · GBX5 images · GBUFS 10**

This is the original GB/UNIX ABI, not Unix/FUZIX binary compatibility. Prior alpha contracts are preserved in [ABI history](ABI-HISTORY.md). The current source, headers and tagged binary are authoritative; compatibility before 1.0 is not guaranteed.

## Calling conventions

Native code executes on SM83 at normal CGB speed. Every system call has a stable logical ID (see [System-call IDs](#system-call-ids-abi-6)). IDs 0–105: CALL the fixed three-byte JP slot at 3000 + 3×ID (3000–313B). IDs 107 and up: load the ID into A and JP (not CALL) to the gate at 313E, as the SDK stubs do. Raw assembly arguments are register-based; carry signals errors unless noted. File/byte operations usually return A=FF with carry set on failure, and A with carry clear on success (FF can be valid). Registers and flags are volatile unless documented. SDCC uses --sdcccall 0: stack arguments are 16-bit words, first at SP+2, result in DE, -1 denotes error unless specified. The GBX5 compiler runtime uses ordinary relocatable linker symbols for gb_puts/gb_putc/gb_getchar. See [SDK](../c_sdk/README.md) for the public C headers.

Kernel calls expect SRAM enabled and mapped to bank zero, ROM bank 1 mapped at 4000–7FFF, a valid stack, and correct WRAM arena. Do not directly manipulate mapper or interrupt state, invoke OS calls from interrupts, or rely on pointer validation. No hardware isolation. Calls are synchronous; some block and explicitly schedule other tasks. Keep fixed stack within CF00–CFFF, including call frames and IRQ headroom. Internal bank-15 services add one return address (two bytes) and transient register saves; the fixed public ABI and calling convention are unchanged. Large buffers should be static in D000–DFFF.

## Executable format

| Header offset | Meaning |
|---|---|
| 0–2 | ASCII GBX |
| 3 | ABI byte 05 |
| 4–5 | Payload length, little-endian 1–24576 |
| 6 | Number of additional 4 KiB code banks (0–5) |
| 7 | Image mode (low two bits); bit 7 indicates relocation |
| 8–9 | Required primary-segment memory bytes, including zero-filled BSS |
| 10–11 | Entry offset (zero in this implementation) |
| 12–13 | Relocation record count |
| 14 | System-call ABI the image was built for: 6, or 0 for an ABI-5 (direct-tier-only) image; other values are refused |
| 15 | Reserved (zero) |

GBX5 stores a 16-byte header, the payload, and ordered nonoverlapping relocation records. Each record is a little-endian u16 with the low 14 bits giving a payload offset and the high two bits selecting a 16-bit word (0), low-byte fixup with appended high byte (1), or high-byte fixup with appended low byte (2); 3 is invalid. The target must lie within the original D000-based image or its one-past-end pointer. The loader adds the actual load-address displacement. Root, fixed, and multibank images retain D000 entry; relocatable children may reside at any allocated 16-byte-aligned extent. The entire owned extent is cleared before loading. Entry uses HL for transient raw launch arguments; RET with A returns status. Use startup syscall 312F for stable arguments. GBX4 is temporarily accepted for transition tests as a fixed whole-bank image, not a promised compatibility contract. GBX is native code, not an emulator ROM.

GBX6 contains an 8-byte header (GBX/06, count 2–6, three zero bytes), then each little-endian u16 member size followed by a complete independently relocatable GBX5 kind-0/1 image. Each member is a pinned extent. Only one logical PID is scheduled; dormant segments occupy resource-only descriptor slots. Raw FAR_CALL (3045) uses logical 1-based member B and HL=D000 (entry only); return restores the caller segment. Timer preemption and blocking preserve the active segment mapping. No cross-segment pointers or GBX6 bump heap. GBX5 legacy fixed far calls retain their physical bank ABI. See [segmented development](GBX6-SEGMENTED-DEVELOPMENT.md).

| Flag | Mode | Restrictions |
|---|---|---|
| 0 | Ordinary native | 1–6 banks; bump heap in single-bank standalone mode and ordinary relocatable child extents |
| 1 | Compact SDCC | Single-bank image; relocatable extent reserves actual memory rounded up to 16 bytes; no bump heap |
| 2 | Prelinked pair | Exactly two banks; independently linked entries, automatically scheduled as root and peer |
| 3 | Cooperative leader | One bank; root when standalone, foreground child when nested, no bump heap |

Recovery resolves bare names /bin then /usr/bin. G-Shell resolves bare native names /usr/local/bin then /usr/bin. The dynamic spawn paths require explicit resolvable files. spawn accepts flag 0/1 only and is root-only, with no argument text; spawn_fg accepts 0/1/3, requires terminal ownership, copies up to 37-byte path and arguments each, and joins the existing group. Flag 2 and multi-bank children are rejected. Foreground spawn returns -2 for unresolved path, -1 other failure, positive PID on success.

## System-call IDs (ABI 6)

`c_sdk/syscalls.py` is the single registry; `c_sdk/sdcc/gbsys.h` (generated) defines `GB_SYS_<NAME>` for every ID, `GB_SYSCALL_ABI`, `GB_SYS_FIRST_EXT`, `GB_SYS_EXT_CAPACITY`, `GB_SYS_INVALID` and `GB_ENOSYS`. The ID, name and C prototype are the portable contract; another architecture binds the same IDs its own way and never runs GBX code. See [ABI expansion](ABI-EXPANSION.md) for the design and measurements.

| IDs | Tier | Binding on SM83 |
|---|---|---|
| 0–105 | Direct | CALL 3000 + 3×ID; raw register or SDCC stack ABI per entry (table below) |
| 106 | Gate | 313E itself; never a service |
| 107–234 | Extended (128) | A = ID, JP 313E; SDCC stack ABI; generated stub `LD A,#id ; JP 0x313e` in `gb.lib` |
| 235–254 | Reserved | ENOSYS |
| 255 | Invalid | ENOSYS, never assigned |

Gate contract: entered by JP with A = ID and the caller's return address on the stack. Resident handlers see the stack exactly as after a direct CALL (arguments at SP+2) and may block, yield and be resumed or preempted around as any direct entry. Bank-15 service handlers run under the service-bank rules with one gate frame (arguments at SP+4). The gate consumes A, HL and flags and never touches BC, DE (on dispatch), IME, SVBK or VBK. An ID it does not dispatch returns DE = −38 (GB_ENOSYS), A = FF, carry set, with BC and the stack unchanged. The gate is fixed-ROM kernel code and is never preempted; a timer interrupt there is declined and retried. Cost: +16 instructions per call to a resident handler, +17 to a bank-15 service, no extra stack beyond a direct thunk.

Extended IDs:

| ID | Name | Class | Arguments / result |
|---|---|---|---|
| 107 | sys_abi | service | sys_abi(field): 0 ABI 6, 1 direct IDs (106), 2 first extended ID (107), 3 one past the highest dispatched ID (109), 4 one past the last assignable extended ID (235); otherwise −1 with carry |
| 108 | sig_wait | resident | sig_wait(ticks): sleep until a caught signal is pending or 1–255 ticks pass; pending mask (not cleared) or 0 on timeout; −1 outside a group, bad ticks, or nothing caught. A signal recorded while waiting (proc_signal or Start+Select) wakes it at once; PROC_SIGNALS bit 7 shows the wait. Same blocking rules as sleep_ticks; each wake is a swap boundary |

## System calls

The complete direct-tier address map below uses current source labels; ID = (address − 3000) / 3. All numeric addresses are hexadecimal. See headers for exact C types.

| Address | Kernel label | Arguments / SDK call | Result |
|---|---|---|---|
| 3000 | sys_open | HL path | A raw FD 0–3 |
| 3003 | sys_read | B fd, HL buffer, C count | A read bytes; 0 EOF |
| 3006 | sys_write | B fd, HL buffer, C count | A written bytes |
| 3009 | sys_close | B fd | A=0 |
| 300C | sys_end | B fd | A=0; seek EOF |
| 300F | sys_truncate | B fd | A=0; truncate |
| 3012 | resolve | HL path | A VFS ID, 255 root; carry on failure |
| 3015 | api_putc | A character | Console character |
| 3018 | api_puts | HL string | Console string |
| 301B | sys_create | HL path | A raw FD; no truncation |
| 301E | sys_mkdir | HL path | A=0 |
| 3021 | sys_chdir | HL path | A=0 |
| 3024 | viewrender | None | Refresh viewport buffer |
| 3027 | render | None | Render buffer to LCD |
| 302A | ir_sample | None | A=2 light or 0; disables RP |
| 302D | ir_led | A 0/off or nonzero | Bounded IR pulse; LED off on return |
| 3030 | sys_seek | B fd, HL offset | A=0; absolute seek |
| 3033 | sys_alloc | BC size | HL pointer or 0/carry |
| 3036 | sys_bank_alloc | None | A workspace bank |
| 3039 | sys_bank_free | B bank | A=0 |
| 303C | sys_bank_read | B bank, HL offset, DE buffer, C count | A bytes |
| 303F | sys_bank_write | B bank, HL offset, DE buffer, C count | A bytes |
| 3042 | stdin_char | None | A input byte or FF/carry EOF |
| 3045 | sys_farcall | B bank, HL entry | A status |
| 3048 | term_clear | None | A=0 |
| 304B | term_cell | B row, C column, A tile | A=0 |
| 304E | term_refresh | None | A=0 |
| 3051 | term_key | None | A joypad mask |
| 3054 | term_clear | gb_clear() | void |
| 3057 | term_sdcc_cell | gb_cell(row,col,tile) | 0 / -1 |
| 305A | term_refresh | gb_refresh() | void |
| 305D | term_sdcc_key | gb_key() | mask / -1 |
| 3060 | sd_open | gb_raw_open(path) | raw fd / -1 |
| 3063 | sd_create | gb_raw_create(path) | raw fd / -1 |
| 3066 | sd_close | gb_raw_close(fd) | 0 / -1 |
| 3069 | sd_read | gb_raw_read(fd,buf,count) | 0–255 / -1 |
| 306C | sd_write | gb_raw_write(fd,buf,count) | 0–255 / -1 |
| 306F | sd_seek | gb_raw_seek(fd,offset) | 0 / -1 |
| 3072 | sd_end | gb_raw_end(fd) | 0 / -1 |
| 3075 | sd_truncate | gb_raw_truncate(fd) | 0 / -1 |
| 3078 | sd_resolve | gb_raw_resolve(path) | VFS ID / -1 |
| 307B | proc_yield | None | A=0; BC/DE/HL preserved on successful yield |
| 307E | proc_pid | None | A PID |
| 3081 | proc_send | B PID (1–255), A byte | A=0 |
| 3084 | proc_recv | None | A byte or carry on empty |
| 3087 | proc_status | None | A legacy peer exit status |
| 308A | proc_exit | A status | No return on success |
| 308D | sd_yield | yield() | 0 / -1 |
| 3090 | sd_pid | getpid() | PID / -1 |
| 3093 | sd_send | send(pid,byte) | 0 / -1 |
| 3096 | sd_recv | recv() | byte / -1 |
| 3099 | sd_status | peer_status() | legacy peer exit / -1 |
| 309C | sd_info | proc_info(pid,field) | value / -1 |
| 309F | sd_kill | proc_kill(pid) | 0 / -1 |
| 30A2 | sd_storage | storage_used() | allocated blocks / -1 |
| 30A5 | sd_poll | poll_key() | rising-edge mask, 0 none / -1 |
| 30A8 | sd_spawn | spawn(path) | PID / -3 / -4 / -1 |
| 30AB | sd_rowcolor | gb_rowcolor(row,palette) | 0 / -1 |
| 30AE | sd_recv_wait | recv_wait() | byte / -1 |
| 30B1 | sd_waitpid | waitpid(pid) | child exit / -1 |
| 30B4 | sd_sleep | sleep_ticks(ticks) | 0 / -1 |
| 30B7 | sd_cellcolor | gb_cellcolor(row,col,palette) | 0 / -1 |
| 30BA | sd_namechar | proc_namechar(pid,index) | byte 0–37 of a held PID's saved launch path (0 ends) / -1; full name source, since /proc/ps shows a 9-column basename |
| 30BD | sd_canwrite | gb_raw_canwrite(path) | 1 writable, 0 read-only, -1 missing |
| 30C0 | sd_rom_read | gb_rom_read(bank,offset,buf,count) | 0–255 / -1 |
| 30C3 | sd_publish | gb_publish(temp,target) | 0 / -1 |
| 30C6 | sd_meminfo | mem_info(field) | role/owner/stack sample / -1 |
| 30C9 | sd_bankalloc | bank_alloc() | bank ID / -1 |
| 30CC | sd_bankfree | bank_free(bank) | 0 / -1 |
| 30CF | sd_bankread | bank_read(bank,offset,buf,count) | 0–255 / -1 |
| 30D2 | sd_bankwrite | bank_write(bank,offset,buf,count) | 0–255 / -1 |
| 30D5 | sd_capacity | storage_capacity() | 0, 48, 112 or 240 blocks |
| 30D8 | sd_spawn_fg | spawn_fg(path,args) | PID / -2 / -3 / -4 / -1 |
| 30DB | sd_chdir | chdir(path) | 0 / -1 |
| 30DE | sd_mkdir | mkdir(path) | 0 / -1 |
| 30E1 | sd_console_pwd | gb_console_pwd() | 0 / -1 |
| 30E4 | sd_console_list | gb_console_list(path) | 0 / -1 |
| 30E7 | sd_console_reset | gb_console_reset() | 0 / -1 |
| 30EA | sd_console_readline | gb_console_readline(buf,title,restore_colors) | 0–37 / -1 |
| 30ED | sd_init_info | gb_init_info(field) | value / -1 |
| 30F0 | sd_init_ready | gb_init_ready() | 0 / -1 |
| 30F3 | sd_console_session | gb_console_session(enable) | 0 / -1 |
| 30F6 | sd_kill_gen | proc_kill_gen(pid,generation) | 0 / -1 |
| 30F9 | sd_replace | gb_replace_if(path,data,len,expected,expected_len) | 0 / -1 / -2 / -3 |
| 30FC | sd_init_switch | gb_init_switch(action,path) | query 0, failure -1, accepted handoff never returns |
| 30FF | sd_spawn_writer | spawn_writer(path,args) | non-terminal writer PID or -1 |
| 3102 | sd_bind | stream_bind(writer,foreground,input,output) | 0 or -1 |
| 3105 | sd_dirnext | dir_next(dir,start,entry) | ID, -1 end or -2 invalid directory |
| 3108 | sd_output_fd | stream_output_fd() | borrowed raw file output slot 3, otherwise -1 |
| 310B | sd_tiles | gb_tiles(first,count,bytes) | 0 / -1 |
| 310E | sd_tile_row | gb_tile_row(y,x,count,cells) | 0 / -1 |
| 3111 | sd_gfx_show | gb_gfx_show(page) | 0 / -1 |
| 3114 | sd_pointer | gb_pointer(x,y) | held joypad mask, -1 on failure |
| 3117 | sd_factory_reset | gb_factory_reset(0x4652) / gb_recovery_reboot() | nonreturning reboot, -1 if refused |
| 311A | sd_unlink | gb_unlink(path) | 0 / -1 |
| 311D | sd_restore | gb_restore(path) | 0 / -1 |
| 3120 | sd_openwrite | gb_raw_openwrite(path,truncate) | raw FD / -1 |
| 3123 | sd_rename | gb_rename(path,name) | 0 / -1 |
| 3126 | sd_rmdir | gb_rmdir(path) | 0 / -1 |
| 3129 | sd_input_read | gb_input_read(mode,event) | 0 / -1 |
| 312C | sd_keyboard_show | gb_keyboard_show() | 0 / -1 |
| 312F | sd_startup | gb_startup_arg(which,buf) | 0–37 / -1 |
| 3132 | sd_proc_next | proc_next(after) | next held PID / -1 |
| 3135 | sd_spawn_stage | spawn_stage(path,args,foreground) | staged PID or spawn error |
| 3138 | sd_swap | proc_swap(pid,generation,op) | 0 or -1..-9 (V11 M3 prototype; see [M3](M3-BACKING-DEVELOPMENT.md)). M3b op 3: proc_swap(0,mode,3) sets the opt-in automatic policy (root only), returns the previous mode 0/1; see [M3b](M3B-AUTOMATIC-BACKING.md). No new slot. |
| 313B | sd_signal | proc_signal(pid,generation,sig) | 0 or -1..-4 (V11 M4a; see [M4a](M4A-SIGNALS.md)). sig 0 probe, 2 SIGINT (130), 9 SIGKILL (137), 15 SIGTERM (143); proc_signal(0,mask,0x40) sets the caller's catch mask, proc_signal(0,0,0x41) reads and clears its pending mask. |

## Startup contract

gb_startup_arg(which,buf) copies the calling process's own launch name (which 0, GB_START_NAME) or raw argument text (1, GB_START_ARGS) into buf and returns its length 0–37. At most 37 bytes and a NUL are written. The whole 38-byte buffer must lie in the caller's D000–DFFF arena, so it must be static or arena storage and not an SDCC stack local in CF00–CFFF. A selector other than 0 or 1, or any other buffer, returns -1 and writes nothing. The kernel selects the source: a dynamically spawned group child (spawn, spawn_fg, spawn_writer) reads the copy the kernel saved when it spawned that PID. That copy does not change when the child yields or when siblings spawn. Every other native context (standalone or recovery launch, init-selected shell, session root, prelinked peer, foreground attached to persistent recovery) reads its launch command exactly as SDK startup did before 312F. Legacy spawn passes empty argument text. The call does not yield, block, or change the mapper or interrupt state. It maps context bank 6 transiently, as proc_namechar does. The SDK startup headers argv_start.h and shell_args.h use only this call; no shipped SDK header reads kernel WRAM for arguments. See [M1a results](M1A-STARTUP-ARGS.md).

## Unified input

See [INPUT.md](INPUT.md) for the ten-byte foreground event and logical key/button contract. The SDK supports PAD, POINTER and TEXT modes; the latter translates virtual-keyboard actions to ASCII/control. The kernel snapshots held keys on ownership transfer. This is a frame-sampled stream, not an IRQ queue. Legacy raw calls share the same button history.

## Graphics

Only the active terminal owner can use the [graphics API](GRAPHICS.md). Upload 1–8 tiles wholly within indices 0–255 or write 1–20 interleaved tile and attribute pairs within a single visible row. Both require the complete input in D000–DFFF. Show page 0 for text or 1 for graphics. The raw text blit leaves page selection unchanged. Terminal refresh selects text after checking ownership. Rebuild the canvas after lending the terminal to another process. gb_pointer takes screen pixels in the ranges 0–159 and 0–143. Upload the cursor to VRAM bank 1 tile 255. On the graphics page the call presents object 0 at the next frame and returns the held button mask. Selecting either map hides the object.

## Init control

gb_init_switch takes a 16-bit action and a 16-bit path pointer. Action 0 queries restart permission, 1 rereads the configuration, 2 selects an absolute path once and 3 enters ROM recovery. Only action 2 reads the path. Its 1–37 printable non-space ASCII bytes and NUL must all be in D000–DFFF. A rejected call returns -1. Acceptance ends the entire session before resolution. A failed load goes to recovery. Only the ready init group leader owning the terminal can use all four operations. A direct foreground child owning the terminal while PID 1 waits for it may use 0 and 1. See [init](INIT.md).

## File and memory contracts

- VFS IDs: writable 0–111, legacy ROM/virtual 112–175, factory archive 176–239, root 255. IDs are not durable handles. Four raw descriptors 0–3 per task; C runtime reserves streams 0/1/2 and maps raw descriptors to 3–6. Raw reads/writes at most 255 bytes; C runtime chunks larger requests. Partial writes and EOF are meaningful; no implicit NUL. Seek unsigned 16-bit absolute at or below EOF. No sparse files. An ordinary inline write or promotion commits its complete result; a chained write commits each bounded delta (at most 224 bytes) or newly prepared block. A reset may expose a committed prefix of a larger write, including one 255-byte raw call. A full pool does not prevent overwriting existing bytes; allocation failure returns the committed prefix or carry error if zero bytes committed. Use gb_replace_if or prepare a complete file and gb_publish for all-or-nothing replacement. Create opens an existing writable file or copies up an ordinary factory file, or creates a missing file. Raw read-open on a factory file still returns an immutable descriptor. Invalid journal blocks mutation. /rom is always read-only. [GBUFS](GBUFS.md) describes layout and limits.
- gb_replace_if accepts five 16-bit arguments under SDCC call 0. Path and buffers must remain valid in caller-accessible WRAM. The new length is 0–224. Expected length FFFF requires a missing file, FFFE allows either state, and 0–224 requires identical existing bytes. Return 0 on success, -2 for block exhaustion, -3 for comparison conflict and -1 for other errors. The gb_replace macro selects FFFE. No yield occurs. Existing ordinary descriptors retain record IDs and byte offsets; short factory replacement creates a first shadow. See [recovery and limits](DURABILITY.md).
- gb_raw_canwrite distinguishes writable files/devices, read-only nodes and unresolved paths. Prefer it over hard-coded record ID tests. gb_publish consumes a complete ordinary staged file and replaces an existing writable file or an ordinary factory file at its canonical path. It accepts a tombstoned factory target, but not a missing non-factory target, and does not validate GBX contents. Both paths must differ, every active descriptor must be closed, and group callers must own the foreground terminal with no background attachment or stream route. First shadows reuse the source record (A7 redo journal). Existing writable targets retain their record ID (A5 journal). /rom and virtual files are not mutable targets. gb_factory_reset accepts magic 4652 only from the verified active native recovery entry, invalidates SRAM metadata, and reboots without returning. Magic 5242 reboots without invalidating SRAM. It does not securely erase unused data blocks.
- gb_rom_read: bank 0 through declared ROM count minus one (9-bit MBC5), offset 0–16383, count 0–255. Crosses at most one bank; rejects beyond-ROM before copying. Buffer wholly within current D000–DFFF arena. Restores ROM bank 1.
- Raw allocation (3033): ordinary relocatable children grow their own live extent in place in 16-byte granules; newly reserved memory is zeroed and accounted in PROC_BYTES. Zero, overflow, mapped-bank mismatch, a neighboring extent or bank boundary, or unsupported image kind fail without changing ownership. Allocated addresses remain valid until exit/kill; there is no individual free. Compact SDCC and leader children do not expose this heap. The existing standalone bump allocator remains unchanged.
- Bank copy: offset 0–4095, count 0–255, offset+count <=4096, buffer in current D000–DFFF arena. No automatic crossing. Standalone leases banks 2–6 excluding code; group leases 5,4,3,2 if vacant and unleased. Multiple leases, owner-only access, zeroed on allocation and reclaimed at exit. See [memory](MEMORY.md).
- mem_info fields 0–7 give bank roles: 0 free, 1 kernel, 2 code, 3 workspace, 4 context, 5 hook, 6 task, 7 shell, 8 reserved. Fields 8/10/11/12 give owners of banks 5/2/3/4 (0 none); 9 gives current stack margin SP−CF00 or -1, not a watermark. Field 13 is invalid. Field 14 reports estimated global peak depth since boot in bytes. Field 15 returns max(0, SP−CF0A) within CF00–CFFF, otherwise -1. Both measurements include the query frame where applicable. See [stack contract](STACK-SAFETY.md). Physical availability differs from launch eligibility.
- Raw far_call requires standalone active app, declared code bank 1–6 and entry D000–DFFF. Mapping restored. No far calls in group mode.

- The writable-open mode is 0 (preserve existing bytes) or 1 (atomically truncate). Copy-up allocates only as many new blocks as needed. Atomic truncate of a writable file releases its entire chain and resets the descriptor offset. Raw truncate cannot target immutable descriptors.
- The A8 namespace operations require a clean journal, no open descriptors or incompatible live stream/background ownership, and ordinary editable paths. Unlink masks a factory file even after deleting its shadow. Restore removes the shadow/mask and bypasses legacy active cover bytes for files. Rename accepts a single replacement component in the same parent and refuses collisions. Directory bindings keep stable identities. Rmdir requires an empty effective directory, no conflicting current directory, and no active or saved CWD referring to the directory (unstarted peers refused). Root, /home anchor, /rom and live virtual mounts are protected. See [overlay lifecycle](OVERLAY-LIFECYCLE.md) and the [GBUI rmdir guard change](GBUI.md).

## Processes and scheduling

Cooperative process groups over a generated descriptor table (`kernel/proctable.py`, `dist/PROCESS-LAYOUT.json`). A PID is a logical 15-bit identity: the root is PID 1, and children get 2–32767 in increasing order, wrapping to the lowest free value and never reusing a PID that is still held. A PID implies nothing about the descriptor, the WRAM bank or the launch order. Do not assume PIDs are small or contiguous. Enumerate with proc_next and confirm identity with PROC_GENERATION. PID 0 is system accounting, not a process. Persistent recovery mode runs the ROM shell or attached native app as PID 1. There is no independent init task.

**Preemption (V11 M2d).** Group members are also preempted by the 64 Hz timer. A dispatch is due after QUANTUM (2) ticks of the running task, when another descriptor is NEW or READY. It happens only at an application instruction boundary with IME on: the interrupted PC lies in the task's own executable extent, SVBK is its bank, VBK is 0 and ROM bank 1 is mapped. Interrupts that land in the kernel, a banked service, a hook or a DI region never switch tasks. A due dispatch that met kernel code is retried on the next real timer interrupt; M2e removes the synthetic SDCC-return IRQ. The kernel is not reentrant and is never preempted. Rules for trusted native code: code that changes a mapper register (ROM 2000/3000, SRAM 4000, SVBK FF70, VBK FF4F) or depends on PPU timing outside a kernel call must keep IME off until the kernel's state is restored (diagsram and storcheck do so). A task with IME off cannot be preempted. Raw `yield` still returns A=0 with carry clear and preserves BC, DE and HL. A preempted task resumes with every register and flag, SP and PC exactly as interrupted. Standalone (non-group) programs are never preempted. See [M2d](M2D-PREEMPTION.md).

Admission is variable. A launch needs a free descriptor (else -3, SPAWN_NODESC) and an executable extent (else -4, SPAWN_NOMEM, or -5, SPAWN_FRAGMENTED). This build's descriptor limit is reported by PROC_SYS_CAPACITY (9 descriptors, bound by verified fixed-WRAM table placement; bank 6 holds one pinned 256-byte context page per descriptor). That is a storage limit, not a process policy. Executables use first-fit pinned extents in pool banks 2–5. Workspace leases take the highest entirely free bank; leases and executable extents never overlap.

| proc_info field | Meaning |
|---|---|
| 0 PROC_STATE | 0 exited, 1 new, 2 running, 3 saved runnable, 4 blocked (mailbox or pipe), 5 waiting for a child, 6 sleeping; -1 if the PID is not held |
| 1 PROC_DISPATCHES | Dispatches, saturate at 32767 |
| 2 PROC_FDS | Open raw descriptors |
| 3 PROC_MAIL | Mailbox full 0/1 |
| 4 PROC_EXIT | Exit byte when exited; -1 if live |
| 5 PROC_TICKS | 15-bit sampled active ticks including synchronous I/O, excluding observed pending-at-dispatch ticks; wraps mod 32768 |
| 7 PROC_PARENT | Parent PID or 0 |
| 8 PROC_GENERATION | Session-unique birth stamp 1–32511, never repeated |
| 9 PROC_CAN_KILL | Caller-relative live kill permission 0/1 |
| 10 PROC_BANK | WRAM bank holding the executable; 0 once exited |
| 11 PROC_WAITPID | PID this process is blocked waiting for, else 0 |
| 12 PROC_BASE | Actual executable load address (unsigned), or 0 for exited process |
| 13 PROC_BYTES | Allocated extent in bytes, or 0 for exited process |
| 16 PROC_SIGNALS | V11 M4a: pending signals (bit 0 SIGINT, bit 1 SIGTERM) and caught signals (bits 4–5); 0 once exited |

proc_info(0,field) returns system values: 5 idle ticks, 6 persistent recovery mode 0/1, 10 descriptor capacity, 11 descriptors held, 12 table epoch (changes on every spawn, exit or collection), 13 entirely free executable/workspace banks, 14 free pool bytes and 15 largest contiguous pool span, and 16 observed scheduler-switch ticks (modulo 32768). proc_namechar(pid,index) reads the saved launch spelling of any held PID, up to 37 bytes and NUL-terminated. It is not necessarily canonical. proc_next(after) returns the smallest held PID greater than `after`, or -1. Start at 0. Held means running, blocked, sleeping, an uncollected zombie, or a finished parentless job not yet replaced. A process that stays held is never skipped or repeated by a cursor, whatever spawns or exits between calls. mem_info(16+b) returns the first live descriptor’s logical PID in bank b, the workspace lease owner, or 0; enumerate PROC_BANK and PROC_BASE for all co-residents. The bank-owner fields 8 and 10–12 also return PIDs.

Timer vector 0050 accounts active time at 64 Hz, including synchronous I/O and waits. The ISR preserves all mappings and dispatches only under the M2d predicate above, through the same save path as yield. Its work is bounded by the descriptor count: one sleep-counter scan and one tick increment. Standalone apps also run with the timer enabled. Start+Select (without A/B) sends SIGINT to the current non-root terminal owner: unless it catches SIGINT (V11 M4a), it ends with status 130 for its waiting parent. The scheduler executes it at a safe boundary, not in the IRQ; an unrelated background job continues. A deliberate A+B+Select+Start hold during native execution can abandon the session through the fixed reset path. See [eligibility and exclusions](SCHEDULER.md). Context copies mask interrupts and preserve live stack bytes in the descriptor's pinned bank-6 page, with a two-byte integrity header (SP mirror and checksum). A save or restore copies only that task's 256-SP live bytes. The 256-byte reservation includes a four-byte guard. A timer fault stops execution after restoring kernel mappings. Sleep 1–255 ticks; a wake does not guarantee immediate dispatch. send is nonblocking, one byte per mailbox (255 is valid). recv fails when empty; recv_wait suspends. The scheduler HALTs if only sleepers remain, and an all-blocked group returns status 125. An attached recovery leader instead resumes its wait with 125 after the blocked child tree is cancelled. A runnable or sleeping peer prevents this group-wide deadlock test. peer_status is legacy: the root sees descriptor 1, any child sees the root. Raw proc_send (3081) addresses PIDs 1–255 only; use send() for any PID.

A foreground child inherits its caller's CWD and starts with empty descriptors and terminal ownership. A parent-owned child keeps its identity (PID, generation, name and exit status) after exit as a zombie until the parent calls waitpid. The zombie holds no WRAM bank and no descriptors. waitpid returns the status once; the identity then ends, and the PID no longer resolves. PROC_EXIT and peer_status only inspect. When a parent leaves, the kernel terminates its dynamic descendants, ends their identities and restores the terminal to the surviving caller. Prelinked peers and parentless recovery bg jobs have separate lifetimes. A finished parentless job keeps its status until its descriptor is reused.

Use proc_kill_gen for retained identities, or proc_signal (313B) for Unix-style signals with the same identity and authority checks; see [M4a signals](M4A-SIGNALS.md). It checks the PID and the 15-bit generation against the same descriptor, plus live state and permissions, in one synchronous operation. proc_kill targets the current holder of the PID. PID 1 and self are protected. Root may terminate any process, parents their children, and a terminal-owning direct child of root may terminate a direct sibling with no pending foreground wait. Status 143 indicates termination. All exits reclaim descriptor snapshots, mailbox, sleep state, the executable extent and leases. Persistent root cannot use recv_wait or explicit proc_exit.

Generations come from one session counter. Launches are refused (-3) once fewer than 256 stamps remain. Use bgstop and start a new group when exhausted. Discard all handles between sessions. G-Shell and GBTop require 30F6, 30FC and 3132. See [scheduler contract](SCHEDULER.md).

## Terminal and console

Zero-based 20×18 coordinates; tile high bit inverse; palettes 0–7. Drawing/input require foreground ownership. Background text output suppressed except legacy prelinked shared-output case. Shared display, not per-process snapshot. Handoff resets input; parent redraws on return. Poll waits frame boundary and returns rising-edge mask; key blocks until press/release. Input waits yield to peers.

gb_console_pwd/list emit text; gb_console_reset clears output only. gb_console_readline needs 38 writable bytes, title NUL-terminated or 20 readable cells, restore_colors 0/1; length 0–37 or -1 EOF/error, NUL terminated, no output echo. stdio getchar/fgets use separate line-stream semantics. gb_console_session(0/1) root terminal owner only, resets metadata; session retains 32 output rows and 32 submitted root commands. See [console session](CONSOLE-SESSION.md).

## Init, hooks and recovery

Recovery-only call 3117 accepts 0x4652 for confirmed logical factory reset or 0x5242 for non-destructive reboot; the SDK exposes gb_recovery_reboot(). Both require the verified standalone factory entry. AA protects inline writes; AB/AC protect bounded block modifications, promotion and link publication. Larger writes can expose a committed prefix; see [block durability](BLOCK-DURABILITY.md).

gb_init_info fields 0 capabilities, 1 layout, 2 reason, 3 last exit, 4 ready. gb_init_ready acknowledges init-selected root, idempotent; first input prompt acknowledges automatically. Dock probe always returns 0; no runtime watchdog. See [init](INIT.md) for values.

GBH/1 terminal hook: legacy /lib/putc.hook cover, GBH + byte 1 + native code, max 255 bytes including header, executes in WRAM bank 7. A input/output character, RET; trusted, bounded, must not call kernel or switch banks. Factory mode bypasses. No cryptographic authentication. See [historical hook notes](ABI-HISTORY.md).

## Stream binding in 0.6.5.9

Include c_sdk/sdcc/streams.h. Values use SDCC call 0. Only one binding may be active per group. A terminal owner prepares the producer with spawn_stage(path,args,0) and the final stage with spawn_stage(path,args,1). Neither can run before stream_bind commits both endpoints, even if a timer interrupt dispatches another task. Ordinary spawn_writer/spawn_fg are immediately runnable and are not eligible for binding. Cancel and collect staged children if setup fails.

Call stream_bind(writer,foreground,input,output) with writer zero for a single-stage redirect. Both PIDs must refer to distinct staged direct children when writer is nonzero. Staged children retain their reserved extent and identity, are reported as blocked, cannot dispatch or be waited on until bound, and can be killed and reaped. Binding makes both runnable only after all routes have validated. Only foreground may hold the terminal. For input and output pass an open raw descriptor or -1. The kernel duplicates descriptor state into slots 2 and 3 of the respective children before native entry. A file output owner can borrow slot 3 through stream_output_fd() for checked block writes. Never close the borrowed slot. An error in redirected character I/O terminates the stage with status 1. A write after reader closure terminates the writer with status 141. Read returns EOF after the final byte drains.

dir_next(dir,start,entry) requires 13 writable bytes. The iterator copies a visible name, appends / for a directory, and returns the ID. Start at zero and pass the last ID plus one to advance. For parent traversal set dir to -1 and start to a record ID or 255 for the current directory. This mode copies a component and returns its parent. See [streams](STREAMS.md).

## ABI evaluation history

The 0.7.2 [consolidation](CONSOLIDATION.md) measured a fully numbered RST entry for every ID (+41% instructions, +20% frames, 70 B saved only if all slots retired) and kept the jump table. ABI 6 keeps every direct slot and adds the numbered gate only for new IDs, where it saves fixed ROM (2 B per service instead of a 3 B slot plus a 9 B bank-15 thunk). See [ABI expansion](ABI-EXPANSION.md).
