# TanuX PC x86 ABI v0

This is the first public i386 system-call and executable contract for
TanuX PC. It is not the GBC jump table, not SM83 GBX, and not a frozen
1.0 ABI. Call names and the success/error split follow `docs/ABI.md`
where those operations exist. Calling sequence, widths, executable
container, and negative codes are machine-specific.

QEMU success is not ThinkPad validation.

## Gate and registers

| Item | v0 contract |
|---|---|
| Entry | `int 0x80` through a DPL 3 interrupt gate |
| Call number | `EAX` |
| Arguments | `EBX`, `ECX`, `EDX` in that order |
| Result | `EAX` |
| Errors | Negative values; success is `>= 0` |
| Other registers | Restored by the kernel `pusha`/`popa` path |
| Privilege | CPL 3 only, and only while a user context is running |

Vector `0x30` remains the armed P2c/P2f diagnostic gate. New user code
must use `int 0x80`. Diagnostic tests still use `0x30`.

The kernel validates the interrupt frame (user CS/SS, owned EIP/ESP)
before dispatch. An `int 0x80` with no running user context is fatal.
This slice still enters ring 3 with IF clear, matching P2c–P2f.

## Calls

| EAX | Name | EBX | ECX | EDX | Result |
|---|---|---|---|---|---|
| 1 | `exit` | status | — | — | Does not return |
| 2 | `read` | fd | buf | count | Bytes read; 0 at EOF |
| 3 | `write` | fd | buf | count | Bytes written |
| 4 | `open` | path | — | — | fd `>= 3` |
| 5 | `close` | fd | — | — | 0 |
| 6 | `readdir` | index | namebuf | namelen | Name length; 0 past the end |
| 7 | `getpid` | — | — | — | Current PID |
| 8 | `spawn` | path | argv | — | Child PID |
| 9 | `wait` | pid | — | — | Child exit or fault status |
| 10 | `yield` | — | — | — | 0 |
| 11 | `proc_next` | after | — | — | Next held PID, or -1 |
| 12 | `proc_info` | pid | field | — | Field value, or -1 |
| 13 | `proc_kill_gen` | pid | generation | — | 0, or -1 |
| 14 | `console_session` | enable | — | — | 0 |
| 15 | `console_reset` | — | — | — | 0 |
| 16 | `console_readline` | buf | title | flags | Line length |
| 17 | `console_pwd` | — | — | — | 0 after printing the live CWD |
| 18 | `console_list` | path | — | — | 0 after listing that path |
| 19 | `chdir` | path | — | — | 0 for a synthesized directory |
| 20 | `mkdir` | path | — | — | `-EROFS` |
| 21 | `unlink` | path | — | — | `-EROFS` |
| 22 | `rmdir` | path | — | — | `-EROFS` |
| 23 | `rename` | old | new | — | `-EROFS` |
| 24 | `restore` | path | — | — | `-EROFS` |
| 25 | `init_switch` | mode | path | — | `-EPERM` |
| 26 | `swap_policy` | on | — | — | Previous mode, always 0 |

`open` is read-only. It resolves a path against the live CWD or as an
absolute path in the synthesized namespace. `motd.txt` opens from
`/`, `/motd.txt` always opens, `motd.txt` from `/home` fails, and
`/usr/bin/chello` opens while `/usr/local/bin/chello` does not.
There is no create flag and no writable open. Missing names return
`-ENOENT`. `chdir` accepts `/`, `.`, `..`, and the synthesized
directories. A missing path, a file used as a directory, and a path
longer than 37 characters fail and leave CWD unchanged.

`proc_info` currently returns parent, generation, and status for any
held PID. Unchanged G-Shell enumerates jobs by walking every held PID
with `proc_next` and then reading `PROC_PARENT`. `proc_kill_gen` still
accepts only the caller's own live child with a matching generation.
A killed child reports status 255.

`read(0, buf, count)` is a blocking, line-buffered keyboard read. The
kernel echoes printable input, stops at newline, and includes the
newline in the returned bytes. `read` on a ramdisk fd copies from the
current offset and advances it. `read` on fd 1 or 2 returns `-EBADF`.

`write(1, buf, count)` and `write(2, buf, count)` emit the user bytes
on VGA and COM1. `write` on a ramdisk fd returns `-EROFS`. `write` on
fd 0 returns `-EBADF`.

`readdir` copies the directory name at `index` into `namebuf`,
NUL-terminates it, and returns the name length. `namelen` must be at
least name length plus one. This is the listing call for the packed
ramdisk; it is not GBC `dir_next`.

Unknown call numbers return `-ENOSYS`.

## Errors

| Name | Value | Typical cause |
|---|---|---|
| `EPERM` | 1 | Call with no live identity |
| `ENOENT` | 2 | Missing ramdisk name; ramdisk unavailable |
| `EBADF` | 9 | Closed, out-of-range, or wrong-direction fd |
| `ECHILD` | 10 | `wait` of a PID that is not a direct child |
| `EAGAIN` | 11 | Process table full |
| `ENOMEM` | 12 | No free page for a spawn image |
| `EFAULT` | 14 | Bad user pointer or length |
| `EINVAL` | 22 | Empty path, extra `spawn` argv entries, or `readdir` buffer too small |
| `EMFILE` | 24 | No free descriptor slot |
| `EROFS` | 30 | Write to a read-only ramdisk fd |
| `ENAMETOOLONG` | 36 | Path longer than the call's limit without NUL |
| `ENOSYS` | 38 | Unknown call number |

GBC C calls usually collapse failure to `-1`. A later PC SDK may
translate these values. This kernel returns the specific negative
codes above.

## Pointer and length checks

Every user pointer and length is checked against the calling context's
owned user pages before any copy:

- Page zero and any address below 4096 are rejected.
- Kernel, VGA, boot-map, and other supervisor addresses are rejected.
- Wraparound of `ptr + len` is rejected.
- Lengths above 4096 bytes are rejected as overlong.
- Every 4 KiB page covering the range must be present, user-accessible,
  and owned by the caller.

A rejected pointer returns `-EFAULT` and does not raise a kernel fault.
A NUL-terminated path is walked one validated byte at a time.

The P2c–P3b diagnostics still own two identity-mapped pages. A loaded
i386 program owns the mapped image pages at `0x08000000` and the
16 KiB stack at `0x08010000`.

## Descriptors

The P2f per-identity table is retained and grown to 8 BSS slots:

| fd | Initial role |
|---|---|
| 0 | stdin, console read |
| 1 | stdout, console write |
| 2 | stderr, console write |
| 3–7 | closed; `open` allocates the lowest free slot |

Descriptors belong to PID 2 and the current generation. Exit or fault
closes every slot before the identity becomes a zombie. The P2f
kernel-internal diagnostic `user_fd_read` still returns EOF so retained
P2f tests keep their transcript. Public `read(0)` is the blocking
keyboard path.

## i386 executable format

The PC container is modeled on the GBC GBX header in `docs/ABI.md`:
magic, ABI byte, architecture tag, payload length, memory size, and
entry offset. It is not SM83 GBX5/GBX6 and is not relocatable in this
slice. All multi-byte fields are little-endian.

| Offset | Size | Field |
|---|---|---|
| 0 | 3 | ASCII `GBX` |
| 3 | 1 | ABI byte, `1` for this i386 container |
| 4 | 1 | Architecture: `0x53` SM83, `0x86` i386 |
| 5 | 1 | Reserved, must be 0 |
| 6 | 2 | Reserved, must be 0 |
| 8 | 4 | Payload length in bytes, 1–65536 |
| 12 | 4 | BSS size in bytes |
| 16 | 4 | Entry offset from the start of the payload |

The file is exactly 20 header bytes plus the payload. Payload plus BSS
must be at most 64 KiB. The entry offset must lie inside the payload.
The payload is a flat image linked at the fixed user base `0x08000000`.
There is no relocation table.

A file whose magic is `GBX` and whose ABI byte is `05` is treated as an
SM83 GBX image and is rejected with `loader: SM83 GBX rejected`. SM83
binaries do not run natively on i386.

`x86/tools/packgbx.py` writes this header around a host-built ELF32
payload. `x86/user/hello.c` and `x86/user/fault.c` are the packed
loader examples. P3d also packs SDK-built `chello`, `echo`, and `cat`.

## Loader and startup

The kernel shell command `run NAME [ARGS]` looks up `NAME` on the
read-only ramdisk and:

1. Validates magic, ABI, architecture, reserved bytes, payload/BSS
   sizes, file length, and entry offset.
2. Allocates PMM pages and maps them user-accessible at `0x08000000`
   for the image and at `0x08010000` for a 16 KiB stack. Identity
   mappings of those physical pages stay supervisor; the program sees
   only the fixed user virtual addresses.
3. Copies the payload, leaves BSS as zeros, and places `argc`/`argv`
   on the user stack. `argv[0]` is the ramdisk name. Remaining words
   come from the shell arguments.
4. Runs the image as the existing P2e identity, PID 2, through the
   public `int 0x80` gate.
5. On `exit` or a recovered ring-3 fault, frees every mapped page,
   closes every descriptor, collects the identity, and returns to the
   kernel shell.

The initial user stack, from `ESP` upward, is:

| Offset | Contents |
|---|---|
| 0 | `argc` |
| 4 | `argv[0]` … `argv[argc-1]`, then a NULL pointer |
| higher | NUL-terminated argument strings |

`crt0` calls `main(argc, argv)` and then `exit` with the return value.
The P3d SDK crt0 also saves `argc`/`argv` so `gb_startup_arg` can
rebuild GBC-style argument text for unchanged `echo` and `cat`
sources. See [SDK-X86.md](SDK-X86.md).

## What this ABI does not yet provide

- No `seek`, writable files, `dir_next`, or a writable overlay.
  P3h synthesizes a read-only directory view; see [NS.md](NS.md).
- No private address space per process or preemptive scheduler.
  P3e maps one loaded image at a time. P3f runs G-Shell on that
  same table and falls back to the kernel shell when G-Shell exits.
- Diagnostic demos still use the two-page identity-mapped window.
  Loaded programs share the fixed user window and switch on `wait`.
- Loaded images are linked at a fixed base; there is no relocation.
- SM83 GBX files are rejected, not interpreted.

`spawn` copies the path, resolves `/usr/bin/NAME`, an explicit
`/NAME`, a packed basename, or a CWD-relative packed name, and
returns a child PID. The child inherits the parent CWD. Overlong
paths or argv strings are rejected, not truncated.
`wait` runs a ready child to completion on that child's trap stack and
returns its status. A faulting child returns 255. See
[PROCESS.md](PROCESS.md).

See [ARCHITECTURE.md](ARCHITECTURE.md), [SDK-X86.md](SDK-X86.md),
[GSH.md](GSH.md), and the focused checks `make -C x86 loader-test`,
`make -C x86 sdkapps-test`, `make -C x86 spawn-test`, and
`make -C x86 gsh-test`.
