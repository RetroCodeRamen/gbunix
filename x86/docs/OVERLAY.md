# TanuX PC P4b writable RAM overlay

This note documents the P4b RAM overlay on the P3a read-only TRD1
ramdisk. It follows GBUFS overlay semantics where those semantics
fit a volatile PC store. It is not GBUFS, not a disk filesystem, and
not ThinkPad validation.

QEMU success is not hardware validation. No physical disk is written.

## Goal

Keep the packed boot image immutable and let G-Shell and the packed
TanuX applications create, write, rename, and delete files in RAM.
Writes live in PMM-owned pages. A reboot loses every overlay change.
Persistence is a later step.

## Semantics mirrored from GBUFS

Where practical, the PC overlay follows [GBUFS](../../docs/GBUFS.md)
and [overlay lifecycle](../../docs/OVERLAY-LIFECYCLE.md):

- A read-open of an untouched ramdisk file still returns the packed
  bytes. A writable open copies those bytes up into RAM.
- `gb_raw_create` opens an existing writable overlay file, copies up a
  packed file, or creates a missing file.
- Unlink of a packed file installs a whiteout. The TRD1 image is not
  rewritten. `restore` removes the whiteout or the copied-up shadow
  and reveals the packed bytes again.
- Rename accepts one replacement name in the same parent. A packed
  file is copied up at the new name and whiteouts the old name.
  Rename onto a whiteout drops that whiteout slot and moves the
  source slot onto the new name.
- `rmdir` requires an empty directory. Any held identity whose CWD is
  that directory, or a descendant of it, refuses removal. `/` and the
  `/home` anchor stay protected, matching GBC. PC `/etc` also stays in
  this slice: packed factory configs would not follow a rename without
  factory-directory bindings. `/boot` and everything below it is
  read-only: create, write, replace, unlink, `mkdir`, `rmdir` and
  rename return `-EROFS`. `canwrite` returns 0 and `gb_replace_if`
  returns `-1` there. Empty factory directories
  `/usr`, `/usr/bin`, `/usr/local`, and `/usr/local/bin` may be removed
  and restored. A same-parent directory rename keeps child paths and
  rewrites every held CWD that sits in that directory or below it.
  After a factory directory is renamed or removed, the original path
  and every child of that original path stop resolving. A later user
  directory created at the reused original name is an ordinary overlay
  directory and does not inherit the factory children.
- Factory-directory `restore` rebinds the original path only when that
  name is free. If a live file or directory now occupies the original
  path, or a rewritten child path would collide, restore returns
  `-EEXIST` and changes nothing. A whiteout at the original path is
  the hidden factory name and is cleared on a successful restore.
- `gb_replace_if` uses the GBC return codes: `0` success, `-2` no
  space, `-3` comparison conflict, `-1` other errors. New length is at
  most 224. Expected length `0xffff` requires absence, `0xfffe` allows
  either state, and `0..224` compares the current bytes. Any other
  expected length is `-1`. A failed replace leaves the previous bytes
  in place.
- `gb_raw_canwrite` returns 1 for a writable file, 0 for a directory
  or other read-only node, and `-1` when the path is missing.

Packed-file lookup uses `overlay_has_file`, which is true only for a
live overlay file. `overlay_kind` still reports packed files as files
when no overlay entry exists, so listings and `open` keep the ramdisk
path until copy-up.

User `spawn` follows that same effective path. A whiteout of
`/usr/bin/NAME` hides the program, including the retained bare-name
fallback. An overlay file at the resolved path is the
image that runs. The loader checks the i386 GBX header of those
bytes, matching the Game Boy rule that a replacement file is what
runs after a header check. Text copied over a program therefore
fails to launch. A copied-up program that still holds a valid i386
image still runs. Kernel-shell `run` stays on the packed ramdisk
view, the same retained flat view used by kernel `ls` and `cat`.

## Bounds

| Limit | Value |
|---|---|
| Overlay entries (files, directories, whiteouts) | 128 |
| Overlay file data | 1 MiB |
| Path length | 37 characters |
| Overlay name component | 11 characters |
| `gb_replace_if` payload | 224 bytes |

Hitting the entry cap or the data cap returns `-ENOSPC`. Overlay
metadata lives in kernel BSS. File bytes live in PMM pages so the
80 KiB kernel load window does not hold the 1 MiB payload.

Each overlay file occupies whole 4 KiB pages. Many small files can
reach `ENOSPC` from the 256-page pool or from PMM pressure before the
1 MiB byte counter fills. A write that cannot grow the file returns
the committed prefix and advances that descriptor by the same count,
so the next write continues after those bytes. Overlay `write`
commits in 64-byte kernel chunks, so a call that meets the bound
can stop up to 63 bytes early even when a few bytes remain.

Rename of a packed name reserves the extra whiteout entry before it
moves or copies up the file. A directory rename refuses a child path
that would exceed 37 characters.

If a descriptor still holds a deleted file, that slot stays allocated
until the last close. The name is gone from listings. Unlink of a
copied-up packed file with an open descriptor keeps the old pages on
the orphaned slot and writes the whiteout into a free entry.

## Namespace

The P3h synthesized directories remain. Overlay children appear in
`ls`, `resolve`, and `dir_next`. Overlay file IDs start at 112, after
packed IDs `32+index` through the 80-name ramdisk cap. After copy-up,
`resolve` of that packed path returns the overlay ID.

`dir_next` keeps the packed ID `32+index` for a packed name even
after that file is copied up, because the unchanged `ls.c` and
`file_picker.c` loops start the next call at the last ID plus one.
Overlay listing then omits those packed paths so each name appears
once. Overlay-only children still use IDs from 112. Overlay IDs stay
below 255. The 13-byte `dir_next` buffer holds the name; the ID is
the returned int. Overlay names stay at most 11 characters so that
13-byte buffer can hold the name, or the name plus `/`. Packed TRD1
names may still be 15 characters; every current packed name fits in 11.

G-Shell `ls` runs `/usr/bin/ls` over `dir_next` (C-053). It prints names
in columns without sizes. Packed programs appear only under `/usr/bin`,
and a whiteout hides one. `wc FILE` shows the size of a copied-up file.

Kernel-shell `ls` and `cat` stay a flat packed-file view of the
immutable image. They do not show overlay files or whiteouts.

## Packed applications

Unchanged sources, compiled with `x86/sdk` shims:

| Ramdisk name | Source |
|---|---|
| `edit` | `c_sdk/sdcc/edit.c` |
| `copy` | `c_sdk/sdcc/copy.c` |
| `filecopy` | `c_sdk/sdcc/filecopy.c` |
| `sh` | `c_sdk/sdcc/sh.c` |
| `ovfill` | `x86/user/ovfill.c` (PC test helper) |

`c_sdk/` is not edited. `edit` inserts typed characters, and Enter
inserts a newline (C-042b). Esc maps to GBC B and deletes. A lone Ctrl tap is Start and saves.
Ctrl+D is B+Start and cancels.

## Checks

`make -C x86 test` includes `x86/tests/writefs.sh`. That focused QEMU
test boots the floppy and drives G-Shell through create, append,
read-back, rename, delete, mkdir/rmdir, ramdisk whiteout and restore,
ENOSPC at the entry bound and at the data bound, `copy`, `filecopy`,
an `sh` script that writes a file, and `edit` of an existing copy of
`/motd.txt`. After copying up a packed factory file and a packed
`/usr/bin` program, packed `ls -l /` and `ls -l /usr/bin` must still
print the exact name lists, including a later overlay-only root file.
`ovfill` must create exactly 128 overlay entries before
the next create fails, and `ovfill bytes` must write exactly 1 MiB
before the next write fails. After a packed program is replaced or
deleted, launching it must fail. After copy-up of a packed program,
that program must still launch. `ovfill raw` checks seek, end,
truncate, `gb_replace_if` mismatch (`-3`) and no-space (`-2`). That
no-space fill consumes the remaining overlay bytes, because `/zz`
still occupies part of the 1 MiB cap at that point in `writefs.sh`.
The
edit check requires the exact saved bytes. A directory rename must
keep a live CWD on the new path. Empty `/usr/local/bin` must hide
after `rmdir` and return after `restore`. Restoring a renamed
factory directory whose original path was reused must fail and
leave both the reused path and the renamed children unchanged.
After `rename /usr/local loc`, `/usr/local` and `/usr/local/bin`
must miss, `/usr/loc` must still list `bin/`, and a new `/usr/local`
must not list a ghost `bin/`. After deleting the test
files, `ovfill clean` confirms those paths are gone and that 128
entries can be created again, then the test leaves G-Shell, runs
`version`, and requires free pages to return to the pre-G-Shell
baseline.

`version` may report `TanuX PC P3h`. Independent coordinator
measurement is still required before RESULTS.md may record P4b PASS.

## Limitations

- Overlay data is RAM-only and is lost on reboot
- No GBUFS format, no disk persistence, no `/rom` view
- Pipes are not implemented; `stream_bind` rejects a non-zero writer
  and `sh` prints `sh: command failed`. File redirects of one staged
  child still work
- One mapped user image at a time
- QEMU is not ThinkPad validation
