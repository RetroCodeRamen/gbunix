# TanuX PC P3h directories, CWD, and path semantics

This note documents the P3h read-only logical namespace over the P3a
TRD1 ramdisk. It follows GBC directory names where those names exist
on this packed image. It is not a new filesystem format, not a
writable overlay, not GBUFS, and not ThinkPad validation.

QEMU success is not hardware validation. No physical disk is written.

## Goal

Give G-Shell and the public `chdir`, `console_pwd`, `console_list`,
`open`, and `spawn` calls a bounded directory view and a per-process
current working directory, without adding syscall numbers, a disk
driver, or a writable store. Kernel-shell `ls` and `cat` stay a flat
packed-file view so retained ramdisk tests keep their transcript.

## Synthesized namespace

The packed image is unchanged. The kernel synthesizes these
read-only directories:

| Path | Contents |
|---|---|
| `/` | directories `home` and `usr`, plus factory files `README.TXT` and `motd.txt` |
| `/usr` | directories `bin` and `local` |
| `/usr/bin` | every packed program and reject fixture |
| `/usr/local` | directory `bin` |
| `/usr/local/bin` | empty |
| `/home` | empty |

Names stay at most 15 characters. There are at most 32 packed files.
There is no `/proc`, no `/dev`, and no writable overlay.

Canonical program paths are `/usr/bin/NAME`. Factory text files live
at `/README.TXT` and `/motd.txt`. `/usr/local/bin/NAME` does not
resolve.

Retained G-Shell `ls` with no argument still runs at the default CWD
`/`. That listing prints the synthesized `/` entries and also the
packed program names, so the P3f transcript still sees `motd.txt` and
`chello`. Path-accurate `open` and `gb_raw_resolve` do **not** treat
those program names as files at `/`; `chello` opens only as
`/usr/bin/chello`.

## Current working directory

Each of the four process-table slots stores a CWD of at most 38
bytes, 152 static BSS bytes total. PID 1 and the kernel shell use
`/`. A newly created identity starts at `/` unless it is a spawned
child, which copies the parent CWD. The parent CWD does not change
while the child runs. `wait` remaps the parent with that parent's own
CWD restored.

Default G-Shell CWD is `/`, so retained `ls`, `cat motd.txt`,
`chello`, and `/echo child-echo` keep working.

## Path rules

`chdir` accepts `/`, `.`, `..`, the current path, and the synthesized
directories, including relative names from the live CWD. A missing
path, a file used as a directory, and a path longer than 37
characters fail and leave CWD unchanged.

`pwd` prints the live CWD. `ls` with no argument lists the current
directory. `ls /usr/bin` lists packed program names. `ls /home`
succeeds and lists nothing. `ls` of a missing path fails.

`open` and `gb_raw_resolve` are path-accurate against the live CWD
and absolute paths:

- `motd.txt` opens from `/`
- `/motd.txt` always opens
- `motd.txt` from `/home` fails
- `/usr/local/bin/chello` does not resolve
- `/usr/bin/chello` does resolve

G-Shell PATH search therefore misses `/usr/local/bin` and then
launches from `/usr/bin`, matching GBC.

`spawn` of `/usr/bin/NAME`, an explicit `/NAME` path used by retained
`/echo`, a packed basename used by retained spawn tests, or a
CWD-relative packed name under `/usr/bin` still loads that i386
image.

`mkdir`, `unlink`, `rmdir`, `rename`, `restore`, and file writes stay
`-EROFS`.

## GBC resolve and dir_next (P3i)

Packed `ls` and `pwd` use GBC IDs over this same view:

| ID | Path |
|---|---|
| 255 | `/` |
| 1 | `/home` |
| 2 | `/usr` |
| 3 | `/usr/bin` |
| 4 | `/usr/local` |
| 5 | `/usr/local/bin` |
| `32+index` | packed file |

`dir_next` copies a visible name into 13 bytes and appends `/` for a
directory. Start at 0 and pass the last ID plus one. `dir=-1` walks
parents; `start=255` means the live CWD. Path-accurate `dir_next` at
`/` lists `home/`, `usr/`, `README.TXT`, and `motd.txt`. Packed
programs appear under `/usr/bin`. G-Shell builtin `ls` still uses
`console_list`, which also prints packed program names at `/`.

## Checks

`make -C x86 test` includes `x86/tests/dirs.sh`. That focused QEMU
test boots the floppy image and uses `x86/tests/inject-keys.py` to
drive G-Shell over serial:

- after the prompt, `pwd` prints `/` and `ls` still lists `motd.txt`
  and `chello`
- `cd /home` then `pwd` prints `/home`
- `ls /home` is empty
- `cat motd.txt` from `/home` reports `open failed`
- `cat /motd.txt` prints the packed motd
- a child `/cat motd.txt` from `/home` does not print the motd, and
  `/cat /motd.txt` does, proving CWD inheritance
- `cd /usr/bin` then `pwd` prints `/usr/bin` and `ls` lists `chello`
  and `gsh`
- `chello` still prints `Hello from C!`
- `cd /nope` fails and `pwd` stays `/usr/bin`
- `mkdir x` reports `fs: read-only filesystem`
- `exit` returns to the kernel shell
- kernel `ls` still lists packed names
- free pages return to the pre-G-Shell baseline after fallback

`version` may report `TanuX PC P3h`. Independent coordinator
measurement is still required before RESULTS.md may record P3h PASS.

## Limitations

- Synthesized read-only directories over packed TRD1 files
- No writable overlay and no GBUFS
- No `/proc` or `/dev`
- Packed names still at most 15 characters; at most 32 files
- `/` listing also prints packed program names for the retained
  G-Shell `ls` transcript; those names open only under `/usr/bin`
- Wait-driven children; no preemptive scheduler
- Four held identities; one mapped user window
- QEMU is not ThinkPad validation
