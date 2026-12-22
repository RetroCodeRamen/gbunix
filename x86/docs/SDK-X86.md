# TanuX PC P3d/P3e/P3f i386 C SDK

This note documents the first i386 port of the TanuX C SDK. It sits on
the P3b `int 0x80` ABI, the P3c loader, and the P3a read-only ramdisk.
P3f also builds unchanged G-Shell. It is not a writable filesystem
and not ThinkPad validation.

QEMU success is not hardware validation. No physical disk is written.

## Goal

Compile small TanuX C applications for the PC build without editing
`c_sdk/`. The SDK lives under `x86/sdk/` and supplies:

- `crt0` that saves `argc`/`argv`, calls `main`, and exits through
  `SYS_EXIT`
- syscall stubs for the P3b register ABI (`EAX` number, `EBX`/`ECX`/`EDX`
  arguments, `int 0x80`)
- a `gbunix.h`-compatible header and library for the `gb_*` calls used
  by simple apps
- a freestanding libc subset: `string.h`, `stdio` `printf`/`puts`/
  `putchar`, and `unistd` basics

Packed programs are architecture-tagged i386 GBX images loaded by
kernel-shell `run`.

## Layout

| Path | Role |
|---|---|
| `x86/sdk/crt0.S` | Entry, argument save, `main`, `exit` |
| `x86/sdk/lib/syscall.c` | `int 0x80` stubs |
| `x86/sdk/lib/gbunix.c` | `gb_puts`, `gb_putc`, `gb_getchar`, `gb_startup_arg`, raw file calls |
| `x86/sdk/lib/string.c` | `strlen`, `strcpy`, `strcmp`, `memcpy`, `memset`, `memcmp`, `memmove` |
| `x86/sdk/lib/stdio.c` | `putchar`, `getchar`, `print`, `puts`, `printf` |
| `x86/sdk/lib/unistd.c` | `open`, `close`, `read`, `write`, `_exit` |
| `x86/sdk/lib/process.c` | `getpid`, `spawn`, `spawn_fg`, `waitpid` |
| `x86/sdk/include/process.h` | G-Shell process names |
| `x86/sdk/include/shell_path.h` | G-Shell PATH search shim |
| `x86/sdk/include/` | PC headers and shims |

The Makefile copies unchanged application sources into `x86/build/apps/`
and compiles those copies with `-I x86/sdk/include`. Copying is required
because GCC searches the directory of a quoted `#include` before `-I`.
Compiling `c_sdk/sdcc/echo.c` in place would pick up the SM83
`gbunix.h` jump-table header.

## Application sources

`c_sdk/sdcc/chello.c` is not present. The closest existing equivalent
is `c_sdk/examples/chello.c`. The other two sources are the SDCC
originals:

| Ramdisk name | Source |
|---|---|
| `chello` | `c_sdk/examples/chello.c` |
| `echo` | `c_sdk/sdcc/echo.c` |
| `cat` | `c_sdk/sdcc/cat.c` |

Those sources are not edited. Include-path shims supply:

- `gbunix.h` with real i386 functions instead of SM83 addresses
- `stdio.h` / `unistd.h` / `string.h` / `fcntl.h`
- `shell_args.h`, which rebuilds GBC argument text from saved `argv`
- `streams.h`, where `stream_output_fd()` returns `-1` so `cat` writes
  through `gb_putc`

No unavoidable source change was required for these three programs.

## Calling sequence

User code uses the documented P3b gate. See [ABI-X86.md](ABI-X86.md).

| SDK call | Kernel path |
|---|---|
| `gb_puts` / `gb_putc` / `puts` / `putchar` / `printf` | `write(1, …)` |
| `gb_getchar` / `getchar` | `read(0, …)` one byte |
| `gb_raw_open` / `open` | path-accurate `open` against the live CWD |
| `gb_raw_read` / `read` | `read` |
| `gb_raw_write` / `write` | `write` (console only; ramdisk writes stay `-EROFS`) |
| `gb_raw_close` / `close` | `close` |
| `gb_raw_resolve` | path-accurate existence check via `open`/`close`, or `-1` |
| `gb_startup_arg` | reconstruct name or joined `argv[1…]` from crt0 |

GBC C calls collapse failure to `-1`. This SDK does the same at the
`gb_*` and unistd boundary. The kernel still returns specific negative
codes internally.

`gb_raw_open` returns the kernel descriptor (`>= 3`). GBC raw
descriptors are `0–3`; the unchanged `cat.c` only passes the returned
handle back to `gb_raw_read` and `gb_raw_close`, so the PC numbering
works for that program.

`gb_raw_resolve("/dev/zero")` returns `-1` because that name is not on
the ramdisk. `cat` therefore does not treat a missing `/dev/zero` as a
reason to skip a real file.

## Startup and arguments

The P3c loader places `argc` and `argv` on the user stack. SDK `crt0`
stores those values in `gb_saved_argc` / `gb_saved_argv`, then calls
`main(argc, argv)`.

`echo.c` and `cat.c` ignore `main` arguments and call `shell_args()`.
The shim asks `gb_startup_arg(GB_START_ARGS, …)`, which joins
`argv[1…]` with spaces and truncates to 37 characters, matching the
documented GBC startup cap. `run echo a b c` therefore prints `a b c`.

## Build and pack

`make -C x86` builds the SDK objects, compiles the three apps, wraps
each flat payload with `x86/tools/packgbx.py`, and packs `chello`,
`echo`, and `cat` into the ramdisk with the retained `hello`/`fault`
programs and reject fixtures. Eleven ramdisk names stay inside the
16-file cap. Payload plus BSS must still fit in 64 KiB.

The kernel shell remains the fallback. Launch is:

```
run chello
run echo a b c
run cat motd.txt
```

## Checks

`make -C x86 test` includes `x86/tests/sdkapps.sh`. That focused QEMU
test boots the floppy image, runs the three commands above, requires
exact console output, and requires free pages to return to the pre-run
baseline after each program.

Expected exact output:

- `chello`: `Hello from C!` plus newline
- `echo a b c`: `a b c` plus newline
- `cat motd.txt`: the three `motd.txt` lines, including the trailing
  newline

`version` reports `TanuX PC P3h`. P3e also packs `spawn`, `nest`, and
`orphan` for `make -C x86 spawn-test`. `spawn_fg` rejects overlong argument
text instead of truncating it. See [PROCESS.md](PROCESS.md).

P3f copies unchanged `c_sdk/sdcc/gsh.c`, compiles it against the SDK
shims, and packs ramdisk name `gsh`. The shims now provide every
`gbunix.h`, `process.h`, `unistd.h`, `stdio.h`, and `shell_path.h` call
that source uses. Write operations return failure after the kernel
prints a read-only filesystem message. See [GSH.md](GSH.md). No
unavoidable `gsh.c` source change was required.

## Limitations

- Four-slot process table, wait-driven child run, no preemptive
  scheduler. Table-full spawn maps to `-1`. P3f launches G-Shell on
  this table.
- Files stay read-only; at most 16 packed names; P3h paths follow the
  synthesized namespace and live CWD
- `open` accepts `O_RDONLY` only; there is no `seek`, create, or write
  to files
- `printf` supports `%`, `%c`, `%s`, `%d`, `%u`, and `%x` only
- No `malloc`, no full hosted libc, no GBC stream bind/spawn, no GUI
- Argument text reconstructed for `shell_args` is capped at 37 bytes
- Public stdin remains the kernel line-buffered keyboard path
- SM83 GBX binaries still do not run natively
- QEMU is not ThinkPad validation
