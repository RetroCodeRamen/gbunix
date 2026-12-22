# TanuX PC x86 ABI v0

This is the first public i386 system-call contract for TanuX PC. It is
not the GBC jump table, not GBX, and not a frozen 1.0 ABI. Call names
and the success/error split follow `docs/ABI.md` where those operations
exist. Calling sequence, widths, and negative codes are machine-specific.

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

`open` is read-only and resolves a ramdisk basename such as `motd.txt`.
There is no CWD, no create flag, and no writable open. Missing names
return `-ENOENT`.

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
| `EFAULT` | 14 | Bad user pointer or length |
| `EINVAL` | 22 | Empty path, or `readdir` buffer too small |
| `EMFILE` | 24 | No free descriptor slot |
| `EROFS` | 30 | Write to a read-only ramdisk fd |
| `ENAMETOOLONG` | 36 | Path longer than 15 characters without NUL |
| `ENOSYS` | 38 | Unknown call number |

GBC C calls usually collapse failure to `-1`. A later PC SDK may
translate these values. This kernel returns the specific negative
codes above.

## Pointer and length checks

Every user pointer and length is checked against the calling context's
owned user pages (currently the two identity-mapped code and stack
pages) before any copy:

- Page zero and any address below 4096 are rejected.
- Kernel, VGA, boot-map, and other supervisor addresses are rejected.
- Wraparound of `ptr + len` is rejected.
- Lengths above 4096 bytes are rejected as overlong.
- Every 4 KiB page covering the range must be present, user-accessible,
  and owned by the caller. The two owned pages need not be adjacent.

A rejected pointer returns `-EFAULT` and does not raise a kernel fault.
A NUL-terminated path is walked one validated byte at a time.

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

## What this ABI does not yet provide

- No i386 program loader or executable format. The boot demo writes a
  ring-3 stub into the owned code page.
- No `spawn`, `waitpid`, `seek`, writable files, or directories other
  than the packed ramdisk listing.
- No private address space, scheduler, or G-Shell launch.
- Identity-mapped two-page user window only.
- One user identity only.

See [ARCHITECTURE.md](ARCHITECTURE.md) and the focused check
`make -C x86 syscall-test`.
