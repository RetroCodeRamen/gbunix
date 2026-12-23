# Historical C SDK implementation notes

**Archive:** chronological alpha notes, preserved for provenance. Obsolete limits and plans are intentional. Use [the current reference](README.md) for present behavior.

# GB/UNIX C SDK — alpha 0.6.7

This is a real experimental native-code compiler for a restricted subset of C. It uses the host C preprocessor and pycparser to parse source, then generates SM83 machine instructions and packages them as GBX/4. It does not execute C on the host, interpret C on the handheld, or select prewritten binary templates. This is not SDCC or a standards-conforming C compiler. A separate freestanding SDCC 4.6.2 SM83 profile is now verified; see 0.4.4 below.

## Build

Requires Python 3, pycparser (tested 3.0), and `cpp` (GCC preprocessor on Linux, or a compatible `cpp` executable on PATH). On Windows, use WSL or an equivalent environment. No Game Boy assembler is required for this SDK.

```
python -m pip install -r c_sdk/requirements.txt
python build.py
python c_sdk/build_apps.py
python -m tools.make_demo_save
python -m tests.test_c
```

Compile any supported C source independently:

```
python c_sdk/cc.py c_sdk/examples/chello.c hello.gbx --name hello
python -m tools.save_tool import dist/gbunix-0.4.4-demo.sav hello.gbx myhello new.sav --bin
```

Close the emulator before replacing its raw battery save with `new.sav` (renamed to match the ROM). Then type `myhello one two`. `argv[0]` is the compile-time name, not the invocation path; subsequent entries are split on ASCII spaces. Quoting/escaping is not implemented. `argv[argc]` is null. The shell limits command input to 37 characters.

## Supported C subset

- Functions, direct calls, `main(void)` or `main(int argc, char **argv)`, local/global scalar variables, fixed-size one-dimensional arrays, pointers, address/dereference, pointer indexing, string and character literals.
- If/else, while, for, break, continue, return, arithmetic addition/subtraction, bitwise &, |, ^, logical operators and comparisons, increment/decrement, compound assignments for supported operators.
- All integer values use 16-bit modular arithmetic except `char` storage, which is unsigned 8-bit. Relational comparisons are **unsigned even for `int`**. Use `== -1` to test I/O failure. No general signed arithmetic semantics, multiplication/division/modulo, shifts, floating point, structs/unions, enums, typedefs, function pointers, general variadics (literal printf family is special-cased), switch, recursion or multiple translation units. Some syntax may parse but is not supported; this compiler is experimental and does not comprehensively validate C semantics or pointer safety. Local and parameter storage is static; no recursion or reentrancy. Zero-initialized image, code, static storage and heap share 4096 bytes. Kernel stack is separate but finite; avoid large expression depth. Return value low byte is shell exit status. `exit()` currently supported directly in main only. `malloc` uses a bump allocator and all memory is reclaimed at exit; no `free`.
- Header names are familiar but interfaces are intentionally partial; partial FILE abstraction and literal printf-family formatting are available. stdout/stderr (1/2) share the terminal; fd 0 reads line-oriented keyboard input. No pipes, redirection, errno, general varargs or complete POSIX compatibility. Files are descriptors 3–6. `open(path,0)` opens an existing file, `open(path,1)` creates or opens; this is not POSIX flag semantics or enforced read-only open. Use `truncate(fd)` explicitly for replacement. `seek` is absolute and cannot exceed EOF. `read`/`write` split requests into <=255-byte kernel calls; count limit 32767; return actual count or -1. `puts` appends newline; `print` does not. `print_uint` prints decimal 0–65535. No native app is isolated from kernel memory.

## Utility provenance

See PORTS.md. `wc` and `cmp` are adapted from the identified FUZIX utility designs/source, with restricted command-line functionality. `head` and `grep` are original compatible subsets, not copied FUZIX source. `true` and `false` are trivial equivalent implementations. All are distributed as C source and independently compiled GBX files.

## New in 0.4.1

- `FILE*` is an opaque handle token, never dereference it. `fopen` supports `r`, `w`, `a`, optionally `b`; no `+` modes. `fclose`, `fgetc`, `fputc`, `fputs`, `fgets`, `fread`, `fwrite`, `feof`, `ferror`, `clearerr`, `getchar`, `stdin`, `stdout`, `stderr` supported. Stream access direction enforced separately from numeric descriptors. Streams are unbuffered, binary-capable, and limited to four open disk streams. EOF/error flags are per descriptor; do not mix raw close/reopen with FILE handles. `fread`/`fwrite` are byte-at-a-time and return complete item counts. Append seeks to EOF when opened, not before every write; no concurrent writes.
- `read(0, ...)` returns up to one submitted line per call. B+Start cancels pending input and signals EOF; Start inserts LF. `getchar()` consumes bytes from the same line buffer.
- `printf`, `sprintf`, `snprintf` support literal format strings and `%s`, `%c`, `%d`, `%i`, `%u`, `%x`, `%X`, `%%`. No field widths, flags, precision, length modifiers, floating point or dynamic formats. Compiler specializes each call; this is not a variadic calling convention. `%d` interprets the value as signed 16-bit even though general comparisons remain unsigned. `snprintf` truncates and terminates when cap > 0, returns the full intended length (16-bit); `sprintf` requires sufficient buffer.
- Added `strcpy`, `strchr`, `memcpy`, `memset`, `memcmp` (nonoverlapping buffers for memcpy). All remain limited to the experimental compiler's type model; no standard typedefs, recursion, or complete C semantics.
- Dead static storage elimination and shorter branch code reduce image size.

### External toolchain packaging

`python c_sdk/ihx2gbx.py linked.ihx myapp.gbx` accepts checksum-validated Intel HEX containing native SM83 code/data linked into D000–DFFF, with executable entry at D000. It rejects overlapping or out-of-range records and fills holes with zero. Your external CRT must preserve the loader contract (HL raw argument string, balanced stack, A status, RET); all required initialized data must be in the image and memory beyond it must be allocated or reserved. The converter was tested with actual SM83 code; compiling/linking with SDCC and a conventional CRT has not been verified. No external compiler is bundled.

Run `python -m tests.test_stdio` and `python -m tests.test_format` after rebuilding and generating the demo save.

## 0.4.2: Explicitly banked C modules

`python c_sdk/banked_cc.py app.gbx primary.c secondary.c ...` compiles one to six C sources independently. Each source has its own main; only primary may accept argc/argv. Each module must fit in 4 KiB. Include `<gbbank.h>` and call `far_call(2)` to execute the entry of the second bank. Return codes are 8-bit; -1 means invalid target. Modules have independent static data/runtime; no automatic linker, arbitrary cross-bank calls or pointer sharing. Multi-bank programs have no bump heap; file I/O and console calls from overlays are tested.

Example: `python c_sdk/banked_cc.py apps/cbank c_sdk/banked_examples/main.c c_sdk/banked_examples/second.c c_sdk/banked_examples/third.c`.

## Experimental SDCC bridge

With an installed modern SDCC containing the SM83 backend, try `python c_sdk/sdcc_build.py c_sdk/sdcc/hello.c hello.gbx`. It invokes the compiler with `-msm83 --sdcccall 0 --no-std-crt0 --code-loc 0xd040 --data-loc 0xdf00`. The packer reads the linked Intel HEX and ASlink map, rejects unsupported startup sections and adds a fixed CRT and console bridges. The small profile accepts `main(void)`, zero-initialized and paired initialized data sections, no heap and no general standard library. `gb_puts`, `gb_putc` and `gb_getchar` are provided in `sdcc/gbunix.h`; bridge uses the SDCC version-0 stack argument / DE return convention. Code area D040–DEFF, data DF00–DFFF. A real SDCC invocation could not be tested; synthetic linker output tests prove machine-code bridge execution, not compiler integration. The adapter may require adjustments for the actual linker map/sections. See https://sdcc.sourceforge.net/doc/sdccman.pdf and https://gbdk.org/docs/api/docs_toolchain_settings.html.

## 0.4.3 additions
`strncmp`, `strncpy`, `strrchr`, `memmove`, `isdigit`, `isalpha`, `toupper`, `tolower` are available in the interim SDK. Character helpers are ASCII-only. `strncpy` follows its usual zero-padding and non-termination-on-truncation semantics. `memmove` handles overlapping byte buffers. New utilities: `uniq [-c|-d|-u] FILE` (text lines at most 128 bytes, no stdin, combines adjacent equal lines and normalizes trailing newline), `tail [-N] FILE` (two forward passes, default 10 lines), `strings FILE` (ASCII printable runs at least four bytes). All are native GBX binaries.

The SDCC bridge supports `_INITIALIZER`/`_INITIALIZED` of equal length and disjoint code/data areas; initialized bytes are placed into the executable before load, and remaining data starts zero. Still requires `main(void)` and the limited console bridge, not the interim SDK's full libc. Try `python -m tests.test_sdcc_real` on a host with SDCC installed. The test invokes SDCC itself and verifies runtime output, including initialized and zeroed globals. Exit 77 means skipped, not passed. Actual SDCC was unavailable for 0.4.3. No claim of POSIX or full C compliance.

## 0.4.4: actual SDCC

Verified with GBDK SDCC 4.6.2 #16705 Linux SM83. The adapter uses --nostdlib, --no-std-crt0 and --sdcccall 0. It now accepts real ASlink _INITIALIZER in the reserved data region, as well as code-region initializers, checking lengths, bounds, and overlap. Direct HEX writes into BSS or initialized destination storage are rejected. The image reserves all 4096 bytes; no heap in this profile.

```sh
python c_sdk/build_sdcc_apps.py --sdcc /path/to/sdcc
python -m tools.make_demo_save
python -m tests.test_sdcc_real /path/to/sdcc
python -m tests.test_terminal
```

The three original precompiled SDCC programs are sdhello, sddata and termdemo. Build your own via sdcc_build.py source.c app.gbx --sdcc /path/to/sdcc. The original profile uses main(void). See 0.4.5 below for the additional argv and descriptor profile; no default SDCC library or automatic bank linking.

sdcc/curses.h is a single-translation-unit subset: LINES=18, COLS=20, initscr, clear, move, addch, addstr, mvaddch, mvaddstr, refresh, getch, attron/attroff(A_REVERSE), endwin. Printable ASCII, no wrapping or scrolling; clipped writes return ERR. getch maps directions to KEY_UP/DOWN/LEFT/RIGHT, A=LF, B=Escape, Start=CR, Select=Tab; combinations prioritize first recognized key. No WINDOW objects, printw, keypad settings, echo modes or complete curses semantics. Kernel restores shell on return. Existing interim compiler and partial libc still build previous utilities; new FUZIX ports deferred.

## 0.4.5: SDCC application portability

Use --argv for a program declaring int main(int argc, char **argv). argv[0] is the command spelling; spaces split arguments and argv[argc] is NULL. No quoting or expansion. The generated startup copies the argument string before interactive input can modify shell buffers. The older main(void) profile remains available. Code/data are bounded by D040–DBFF / DC00–DFFF in the argv profile. Large buffers must be static: the shared fixed-WRAM stack has only a small margin above the filesystem cache. No dynamic allocation in either SDCC profile.

Headers under sdcc/ now include unistd.h, fcntl.h, stdio.h, string.h and ctype.h. The functions are single-translation-unit static implementations. open(path, flags) supports O_RDONLY, O_WRONLY, O_RDWR, O_CREAT, O_TRUNC, O_APPEND; no permissions argument, O_EXCL or nonblocking. Writable opens on ROM rejected. close, read, write, seek (unsigned absolute position), truncate; file descriptors 3–6; stdin 0 returns at line end, stdout/stderr 1/2 are console text, not redirected byte streams. Read/write counts at most 32767, partial transfers preserved. No errno, FILE streams, printf, lseek, stat or full POSIX. stdio includes puts, putchar, getchar, print and print_uint. string includes strlen, strcmp, memcpy, memset. ctype includes isspace, isdigit, isalpha.

```sh
python c_sdk/sdcc_build.py source.c app.gbx --argv --sdcc /path/to/sdcc
python c_sdk/build_sdcc_apps.py --sdcc /path/to/sdcc
python -m tools.make_demo_save
python -m tests.test_sdcc_fs /path/to/sdcc
```

New binaries: sdargs, sdcp, sdwc, sdcmp, sum. The last is an actual upstream FUZIX utility adaptation with public-domain attribution. The earlier wc/cmp adaptations compile unchanged in logic with SDCC; their large buffers are static in the SDCC profile. Legacy commands remain in the demo. No project-wide license change.

## 0.4.6: linked libc and compact images

The tested GBDK SDCC 4.6.2 profile requires SDCC, sdar and the matching SM83 stdarg header (GBDK include/asm/sm83/stdarg.h). The builder separately compiles the application and runtime modules under sdcc/lib, archives the latter into gb.lib, and links referenced object modules only. This is static linkage, not a resident shared library. Descriptor modes are now owned by one library translation unit. The argv startup still wraps one user source file; arbitrary multi-file application projects are not exposed by the CLI yet.

Two links determine a compact data base directly after code. The packer materializes initializers, drops redundant initializer storage and strips trailing zero bytes. GBX/4 flag 1 reserves all 4096 WRAM bytes while omitting zero-filled tail storage; no heap in the SDCC profile. Code and data/BSS bounds are checked. This supersedes the fixed DC00/DF00 layout in older notes.

stdio.h now declares FILE, stdin/stdout/stderr, fopen/fclose, fgetc/fputc, fgets/fputs, fread/fwrite, feof/ferror/clearerr and fflush. Streams are unbuffered; fflush does not implement durability or a write cache. Modes r/w/a, optional + and b; standard streams remain console-backed. Four file descriptors remain. fread/fwrite report complete elements; partial records may be transferred. No fseek/ftell/ungetc or errno. printf and snprintf accept dynamic format strings and actual varargs: %%, %c, %s, %d, %i, %u, %x, %X. Use matching 16-bit argument types (cast -32768 to int on this target); no long, floating point, width or precision. Unsupported formats return -1. snprintf returns would-have-written count, allows size zero, and terminates if size is nonzero. Formatter is non-reentrant.

New programs: sdstream, sdfmt, edit, sduniq. The existing FUZIX-derived uniq now also compiles with SDCC; its buffers are static to avoid consuming the small shared stack. Editor is bounded to 200 bytes, printable ASCII and LF, and uses non-atomic truncate/write on save. New applications still cannot use an SDCC heap, standard full libc or automatic bank linking.

```sh
python c_sdk/build_sdcc_apps.py --sdcc /path/to/gbdk/bin/sdcc
python -m tools.make_demo_save
python -m tools.make_demo_save --full
python -m tests.test_sdcc_runtime /path/to/gbdk/bin/sdcc
```

## 0.5.0: cooperative process groups

Include sdcc/process.h for getpid(), yield(), send(pid, byte), recv(), peer_status(). All return int; -1 indicates failure (empty/full mailbox, peer live, or outside group as appropriate). Each task owns its own banked code/static data, saved stack and file descriptors. The group shell is synchronous; return from main terminates that task. Other task continues until it exits. Root exit status is the shell result. No dynamic creation, blocking wait, background jobs or memory protection. Console output shared, no interactive stdin or curses in groups. Use small stack locals; no heap or far calls.

```sh
python c_sdk/sdcc_build.py c_sdk/sdcc/proc_root.c root.gbx --sdcc /path/to/sdcc
python c_sdk/sdcc_build.py c_sdk/sdcc/proc_peer.c peer.gbx --sdcc /path/to/sdcc
python -m c_sdk.process_sdk root.gbx peer.gbx group.gbx
```

Install group.gbx as a native app using save_tool.py. process_sdk validates single-bank inputs and packs two entry points. The default procdemo is built the same way by build_sdcc_apps.py. Test with test_processes.py using actual SDCC. Full details in ABI.md.

## 0.5.1: monitor and CGB color

Use process.h for spawn(path), proc_info(pid,field), proc_kill(pid), storage_used() and poll_key(). A leader built with the normal SDCC builder can be converted to a single-bank flag-3 GBX using process_sdk.pack_leader(image). The group leader may load one ordinary single-bank child from the filesystem; the child must yield or exit. This is not fork/exec or a background job. See ABI.md for state and accounting fields and restrictions.

The gbunix.h function gb_rowcolor(row,palette) sets one terminal row's CGB palette (0–7). Call after gb_clear() and before gb_refresh(). Palette 0 is default, 1 navy, 2 teal, 3 green/dark cyan, 4 amber, 5 red, 6 gray, 7 blue. Terminal colors reset on clear and native return. The foreground leader may use these services while its peer is suspended.

Run `gbtop` or `gbtop /usr/bin/sdhello`. The separately installed topworker demonstrates descriptor and mailbox counters. Run test_spawn.py with the actual SDCC path and test_pyboy.py to verify dynamic loading, color and lifecycle.

## 0.5.2: four cooperative tasks

process.h defines PROC_MAX=4 and PROC_TICKS=5. A flag-3 group leader can call spawn(path) three times to load independent single-bank children into PID 2, 3 and 4. When a child exits or is killed, that slot can be reused. Each new task receives its own launch path in argv[0], private code/data and saved stack, and an empty descriptor table. send(pid,byte) and proc_info(pid,field) work across all four slots. The leader can terminate a selected child; use PROC_EXIT for its exit status. peer_status() retains the legacy PID 1/2 convention. No dynamic arguments other than argv[0], no preemption, no wait/blocking calls or protected memory.

PROC_TICKS is sampled by the hardware timer at 64 Hz and wraps at 32768. Subtract successive samples modulo 32768 for elapsed ticks. Counts include synchronous I/O and frame waits, and are not CPU utilization. Interrupts are masked during stack swaps; keep stack locals small (ISR requires an additional six bytes). GBTop 0.2 uses the real counter and defaults to four tasks; Start switches to dispatch counts. Run test_four.py with actual SDCC and test_pyboy.py for timer and four-task regression.

## 0.5.3: blocking IPC and timer sleep

The process.h header now provides recv_wait(), waitpid(pid), sleep_ticks(ticks), and the existing proc_info(0, PROC_TICKS) reports idle time. recv_wait returns an unsigned byte as int, including 255, and blocks when no byte is pending. waitpid accepts an allocated child PID 2–4 from the leader and returns the stored exit byte (including 143 for killed child); repeated reads before slot reuse are allowed. sleep_ticks(1..255) suspends the caller until its 64 Hz countdown expires, then returns on dispatch. All calls fail outside a group. Invalid arguments return -1. A completely deadlocked group returns to the shell with status 125. send is still nonblocking and mailbox capacity is one byte. No background jobs or preemptive wakeups.

GBTop 0.3 cycles through timer ticks, dispatches and sampled active-time percentages with Start. B/W/L indicate blocked receive, child wait and timed sleep. The idle percentage uses actual HALT timer ticks. See ABI.md for counter wrap and sampling limitations. The procdemo now exercises blocking receive and child wait while retaining the same shell output. Run test_blocking.py with actual SDCC and test_pyboy.py to test the timer and monitor.

## 0.5.4: terminal attributes and process names

gb_cellcolor(row,col,palette) in gbunix.h selects a palette for an individual character cell (0–17, 0–19, 0–7). Existing gb_rowcolor sets all 20 cells in the row. Set color after gb_clear and before gb_refresh. A colored space is sufficient to render a bar segment. The same foreground ownership checks apply.

proc_namechar(pid,index) in process.h reads a byte from the actual saved launch path (38-byte zero-padded record). Stop at NUL; -1 indicates an invalid PID/index or unallocated slot. Paths remain readable after exit until reuse. The root stores its command token and a prelinked peer has the synthetic name [peer]. This is a group-local API, not system-wide enumeration. GBTop 0.4 is 4,019 bytes including its GBX header; it fits one code/data bank and defaults to active share view. Start cycles views, Left sorts by CPU/PID, Right toggles details, Up/Down selects, Select and A confirm kill, B exits. The monitor's own task is not killable.

## 0.5.5: background workers

Build an ordinary single-bank SDCC executable, import it into the save, and start it with bg /usr/bin/NAME. It receives its launch path as argv[0], no additional arguments, and the launch CWD. A worker should use yield(), sleep_ticks() or recv_wait() to return control to the scheduler. Output to the public console is suppressed in persistent background mode. The shell reserves PID 1, and up to three workers occupy PID 2–4. Use proc_info(0, PROC_PERSISTENT) to detect attachment. GBTop 0.5 attaches automatically, without starting demo children, and B detaches without killing workers. The root cannot block on recv_wait or waitpid in persistent mode; sleep_ticks and yield are supported. Shell jobs, kill PID and bgstop manage the children. No preemption, per-job terminal, background arguments or task persistence across power loss. See ABI.md for restrictions.

## 0.6.0: virtual file descriptors

Use ordinary open/read/write/close with /dev/null and /dev/zero (bound reads). Both discard writes and consume no SRAM. /proc/cpuinfo, meminfo, rominfo, schedstat, ps and numeric PID status files are generated read-only text. Multi-read results are not atomic. gb_raw_canwrite(path) reports the kernel writable-node policy. Run test_virtualfs.py with SDCC.

## 0.6.1: cartridge ROM reader

gb_rom_read(bank, offset, buffer, count) in gbunix.h reads up to 255 bytes from ROM, including across a bank boundary. The destination must be within the current 4 KiB WRAM bank. Return count or -1. Both 9-bit MBC5 registers are handled by the kernel; do not map ROM directly. The fixed-bank copy restores bank 1 and leaves SRAM/WRAM mappings unchanged. The RFS1 archive is packed in ROM but not yet mounted. Run test_rombank.py with SDCC and PyBoy.

## 0.6.2: factory ROMFS

All 41 factory GBX files are immutable /usr/bin entries. Open/read/seek/close work across ROM banks. No new ABI calls. The loader copies to WRAM. Programs run without a demo save, though applications requiring sample data need their input files. Explicit writable same-name entries shadow factory files. Run test_romfs.py with PyBoy.

## 0.6.3: writable storage v9

112 writable records; 65,520-byte ordinary file maximum; same 240-block pool and 16-bit offsets. File IDs are opaque, not stable across alpha versions. Use matching v9 saves. The offline migration command converts intact v8 ordinary files, not patch history. Existing descriptor APIs remain unchanged. Test the full pool with test_chains.py (no --quick), and migration/directory capacity with test_storage_v9.py.

## 0.6.4: inline storage and publication

New files up to 47 bytes use no data blocks. gb_publish(temp,target) in unistd.h replaces an existing writable ordinary file using the journal. Distinct files, all descriptors closed, no active group; returns 0 or -1. Validate compiler output before publication. For first build, explicitly create an empty target or use shell rename. Use v10 saves; migrate-v8 and migrate-v9 produce a new checked save. Run test_inline_publish.py with SDCC.

## 0.6.5: banked workspaces

Include memory.h for mem_info, bank_alloc, bank_free, bank_read and bank_write. A standalone single-bank app can allocate up to five banks; a cooperative group has one exclusive bank-5 lease. Allocated banks are zeroed and automatically released at the relevant lifecycle boundary. Read/write buffers must be static/app-arena D000–DFFF, not stack locals; counts at most 255 and offset+count <=4096. Check return values. See ../docs/MEMORY.md for roles and examples. Run test_resources.py with SDCC/PyBoy.

## 0.6.6: integrated self-test

ABI remains 71 entries, GBUFS v10 unchanged. The normal ROM includes hwtest, diagdisk and diagpeer; see docs/HARDWARE-TEST.md.

## 0.6.7: storage diagnostics

ABI and GBUFS v10 unchanged. Independent inline, raw SRAM mapping and full-pool diagnostics; see docs/HARDWARE-TEST.md.

## Native foreground lifecycle (0.6.5.4)

Use process.h, compile the child with the argv profile if it needs arguments, and package a standalone launcher with the existing flag-3 pack_leader helper.

    int pid = spawn_fg("/usr/bin/sdargs", "hello world");
    if (pid < 0) return 1;
    int status = waitpid(pid);

The calling task regains terminal services when the child exits. Arguments are bounded to 37 bytes, split on spaces by the SDCC startup. PROC_PARENT exposes the parent PID. See docs/ABI.md for ownership, slot reservation and persistent background semantics.

## Independent G-Shell (0.6.5.5)

The native shell source is `sdcc/gsh.c`. It is linked in one application bank and marked as a flag-3 process leader, just like other native launchers. Build with `build_sdcc_apps.py --sdcc /path/to/sdcc`; the resulting `apps/gsh` is itself a GBX package. It uses public SDCC calls only: chdir/mkdir from unistd.h, gb_console_pwd/list/reset from gbunix.h, and spawn_fg/waitpid from process.h. New calls occupy 30DB–30E7. See docs/ABI.md for return values and limits. The factory /usr/bin/gsh is shadowable by a writable file at the same path. The ROM recovery command interpreter is independent of this binary. Boot selection comes in the next slice.

## G-Shell optimization (0.6.5.5.1)

gb_console_readline(buf,title,restore_colors) at 30EA accepts a 38-byte destination and a title up to 20 cells. It returns 0–37 or -1 on EOF/error, without echoing to the console output buffer or redrawing the submitted line. Unlike getchar, it returns a whole NUL-terminated line. The foreground spawn call returns SPAWN_NOTFOUND (-2) for an unresolved path; use <0 for errors. See docs/ABI.md. Rebuild G-Shell with this kernel; do not install the new GBX on an older ABI.

## Init status and alternate shells (0.6.5.6)

gb_init_info(field) and gb_init_ready() are declared in gbunix.h. Init launches an installed GBX via /etc/init.conf without a resident task. A graphical shell can acknowledge readiness after its first usable display; interactive stdin acknowledges automatically. See docs/INIT.md for fields, configuration and recovery. Dock capability provider not connected yet.

## Console session (0.6.5.7)

gb_console_session(1) enables session scrollback and 32-command root readline history. gb_console_reset clears output alone. History is volatile. See docs/CONSOLE-SESSION.md.

## System-call ABI 6 (V11 ABI expansion)

Stable logical IDs in c_sdk/syscalls.py and the generated gbsys.h. The direct slots 3000–313B (IDs 0–105) are unchanged. New services go through the numbered gate at 313E using generated gb.lib stubs (sys_abi 107, sig_wait 108). GBX5 header byte 14 records ABI 6. All factory programs were rebuilt; each changed only in that byte. See docs/ABI-EXPANSION.md.
