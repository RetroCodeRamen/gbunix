# TanuX PC P4b writable RAM overlay

This note documents the P4b RAM overlay on the P3a read-only TRD1
ramdisk. It follows GBUFS overlay semantics where those semantics
fit a volatile PC store. It is not GBUFS, not a disk filesystem, and
not ThinkPad validation.

QEMU success is not hardware validation. No physical disk is written.

## Goal

Keep the packed boot image immutable and let G-Shell and the packed
TanuX applications create, write, rename, and delete files in RAM.
Writes live in PMM-owned pages. A clean shutdown saves them to the boot
floppy and the next start loads them; a power cut loses the changes since
the last save.

## Saving to the floppy

Fast mode of contract C-036: `x86/kernel/save.c` over the floppy driver
`x86/kernel/fdc.c`. The save area is cylinders 25 to 79 of the boot floppy,
after all boot sectors. The kernel writes nowhere else.

| LBA | Contents |
|---|---|
| 900 | Dirty flag: `TXSF`, then 1 while files differ from the saved copy |
| 901–935 | Unused |
| 936–1907 | Saved copy 0: one header sector, then at most 497,152 bytes |
| 1908–2879 | Saved copy 1, the same |

The header holds `TXSV`, version 1, a sequence number, the entry count, the
byte count and CRC-32 of the data, the names of renamed factory directories,
and a CRC-32 of itself. The data is one 44-byte record per overlay entry
(size, kind, path), each followed by the bytes of the file. Files, folders,
whiteouts and copied-up factory files are all saved, `/etc` included. A
deleted file that a program still has open is not. The format may change in
any release (C-028).

**Start.** `save_init` reads both headers and the flag. It checks the whole
newest copy before it touches the overlay, then loads it. If that copy is
damaged or unreadable it takes the other one and says so. If the data of the
only copy cannot be read, nothing is saved in that session, because the copy
may be readable next time. A set or unreadable flag gives the warning about an
unclean stop. QEMU returns zeros for a sector it cannot read, so the tests
cover damaged copies but not read errors.

The kernel's own syscall check runs before this, and the first G-Shell always
comes from the packed image. So no saved file, not even a removed
`/usr/bin/gsh`, can stop the machine from starting.

**First change.** The first system call that changes a file sets the dirty flag
on the floppy. That takes about a second or two on a real drive, once per
session. A session without changes writes nothing.

**Shutdown.** The hook writes the copy that is *not* the good one, reads every
track back and compares it, and writes the header last. Until the header is
whole, the old copy counts, so a power cut or an error at any point leaves a
good copy. Then the flag is cleared.

**The right disk.** Before each write session the boot sector and both headers
must be the ones seen at the start. Another floppy is never written, with one
exception: a second floppy made from the same image, with no files saved on
it, cannot be told apart.

**Errors.** The save prints `store: not saved: ` and the reason, then
`store: the last saved copy is kept`. The shutdown stops and everything keeps
running, so the user can put the disk right, or delete files, and try again.

| Reason | Kernel error |
|---|---|
| `the floppy is full; delete some files` | `-ENOSPC` |
| `the floppy is write-protected` | `-EROFS` |
| `there is no floppy in the drive` | `-EIO` |
| `this is not the floppy TanuX started from` | `-EIO` |
| `the floppy could not be read or written` | `-EIO` |
| `the saved files could not be read at the start` | `-EIO` |

In the last case nothing is saved in that session, because a save would
replace files that the user never saw. RAM can hold 1 MiB of files but one
saved copy only 485 KiB, so "full" shows at the save, not at the write.

The two track buffers are at `0x00040000` and `0x00044000`, in the ramdisk
load window, which is free once the ramdisk is copied.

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

`x86/tests/persist.sh` (`persist-test`) tests the saving on copies of the
image: shutdown, `reboot` and Ctrl+Alt+Del; a power cut; a write error in the
middle of a save; a write-protected, missing, exchanged and full floppy; a
damaged copy; and that the system area never changes. The other tests run
QEMU through `build/qemu-snapshot`, which throws disk writes away, so they all
start from the image as built. Started by hand without make, a test script
writes to `build/gbunix.img`.

`version` may report `TanuX PC P3h`. Independent coordinator
measurement is still required before RESULTS.md may record P4b PASS.

## Limitations

- Changes since the last clean shutdown are lost when the power goes; live
  mode and `sync` come in 0.8
- No GBUFS format, no `/rom` view
- The floppy driver knows one drive: A, 1.44 MB. It has run in QEMU only
- Pipes are not implemented; `stream_bind` rejects a non-zero writer
  and `sh` prints `sh: command failed`. File redirects of one staged
  child still work
- One mapped user image at a time
- QEMU is not ThinkPad validation
