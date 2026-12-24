# TanuX PC P3h directories, CWD, and path semantics

This note documents the P3h logical namespace over the P3a TRD1
ramdisk, plus the P4b RAM overlay children. It follows GBC directory
names where those names exist on this packed image. It is not a new
on-disk format, not GBUFS, and not ThinkPad validation. Overlay
writes are lost on reboot.

QEMU success is not hardware validation. No physical disk is written.

## Goal

Give G-Shell and the public `chdir`, `console_pwd`, `console_list`,
`open`, and `spawn` calls a bounded directory view and a per-process
current working directory, without adding syscall numbers, a disk
driver, or a writable store. Kernel-shell `ls` and `cat` stay a flat
packed-file view so retained ramdisk tests keep their transcript.

## Synthesized namespace

The kernel synthesizes these directories over the packed TRD1
image. Overlay rename and rmdir may hide or rename an empty
factory directory except `/`, `/home` and `/etc`:

| Path | Contents |
|---|---|
| `/` | directories `home`, `usr` and `etc`, plus factory files `MANUAL.TXT`, `README.TXT` and `motd.txt` |
| `/etc` | factory files `input.conf` (`set=keyboard`), `screen.conf` (`scale=3`) and `store.conf` (`mode=fast`) |
| `/usr` | directories `bin` and `local` |
| `/usr/bin` | every packed program and reject fixture |
| `/usr/local` | directory `bin` |
| `/usr/local/bin` | empty |
| `/home` | empty |

Packed TRD1 names stay at most 15 characters. Overlay create and
rename names stay at most 11 characters so `dir_next` can fill the
13-byte GBC entry. There are at most 80 packed files and 320 KiB.
There is no `/proc` and no `/dev`. Overlay children also appear in listings.
A renamed factory directory keeps its children at the new path; the
original path stops resolving.

Canonical program paths are `/usr/bin/NAME`. Factory text files live
at `/README.TXT`, `/motd.txt`, and `/MANUAL.TXT`. `/usr/local/bin/NAME` does not
resolve.

Retained G-Shell `ls` with no argument still runs at the default CWD
`/`. That listing prints the synthesized `/` entries and also the
packed program names, so the P3f transcript still sees `motd.txt` and
`chello`. Whiteout and copy-up of those programs are checked at
`/usr/bin/NAME`, so `rm /usr/bin/echo` hides `echo` from `ls /` and
a copy-up of `/usr/bin/cat` prints the overlay size. Path-accurate
`open` and `gb_raw_resolve` do **not** treat those program names as
files at `/`; `chello` opens only as `/usr/bin/chello`.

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
- `/usr/local/bin/chello` does not resolve until an overlay file
  exists there
- `/usr/bin/chello` does resolve

G-Shell PATH search misses an empty `/usr/local/bin` and then
launches from `/usr/bin`, matching GBC. An overlay file in
`/usr/local/bin` wins that search. `spawn` then loads that overlay
image and checks its i386 GBX header.

`spawn` of `/usr/bin/NAME`, an explicit `/NAME` path used by retained
`/echo`, a packed basename used by retained spawn tests, or a
CWD-relative name under `/usr/bin` loads the effective file at
`/usr/bin/NAME`. A whiteout hides that program.

`mkdir`, `unlink`, `rmdir`, `rename`, `restore`, and overlay file
writes succeed against the P4b RAM overlay. Packed bytes stay
immutable; unlink of a packed file is a whiteout. See
[OVERLAY.md](OVERLAY.md).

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
| 6 | `/etc` |
| `32+index` | packed file |
| 112 + slot | overlay entry |

G-Shell `ls` also appends `/` after a directory name. `dir_next` copies a visible name into 13 bytes and appends `/` for a
directory. Start at 0 and pass the last ID plus one. `dir=-1` walks
parents; `start=255` means the live CWD. Path-accurate `dir_next` at
`/` lists `home/`, `usr/`, `etc/`, `MANUAL.TXT`, `README.TXT`, and `motd.txt`. Packed
programs appear under `/usr/bin`. Packed `/ls /etc` lists `input.conf`,
`screen.conf` and `store.conf`. A packed name keeps its packed ID
after copy-up, so that last-ID-plus-one walk still sees every later
packed entry. G-Shell builtin `ls` still uses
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
- `mkdir x` creates `/usr/bin/x`, `ls` shows `x/`, and `rmdir x`
  removes it
- `exit` returns to the kernel shell
- kernel `ls` still lists packed names
- free pages return to the pre-G-Shell baseline after fallback

`version` may report `TanuX PC P3h`. Independent coordinator
measurement is still required before RESULTS.md may record P3h PASS.

## Limitations

- Synthesized directories over packed TRD1 files
- P4b overlay is RAM-only; no GBUFS and no persistence
- No `/proc`, `/dev`, `/boot` or `/lib`
- This image reads `/etc/input.conf` and keeps the keyboard set.
  This image reads `/etc/screen.conf` and applies scale 2 or 3.
  This image reads `/etc/store.conf` and applies `fast` or `live`
- `/etc` stays protected in this slice so packed factory configs are not
  lost by a rename that has no factory-directory binding
- Packed names still at most 15 characters; overlay names at most 11; at most 80 packed files
- `/` listing also prints packed program names for the retained
  G-Shell `ls` transcript; those names open only under `/usr/bin`
- PIT round-robin among loaded programs; one mapped user window
- Four held identities; one mapped user window
- QEMU is not ThinkPad validation
