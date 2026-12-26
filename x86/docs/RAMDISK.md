# TanuX PC P3a read-only ramdisk

This note documents the P3a ramdisk used to list and print a few factory
files from the kernel shell. It is a read-only packed image on the BIOS
floppy. It is not GBUFS, not a writable filesystem, and not a claim that
G-Shell already runs on the PC build.

QEMU success is not ThinkPad validation. No physical disk is written.

## Image placement

The 1.44 MiB floppy layout is:

| LBA | Contents |
|---|---|
| 0 | stage1, exactly 512 bytes |
| 1–8 | stage2, at most 8 sectors, loaded at `0x00008000` |
| 9–184 | kernel load window, at most 176 sectors (88 KiB) at `0x00010000` |
| 185 | ramdisk image, loaded by stage2 at `0x00040000` |
| 828–835 | splash stage, after the maximum ramdisk extent |
| 836–883 | splash artwork payload, at most 24 KiB |

The ramdisk LBA is fixed after the full 176-sector kernel window, even
when the kernel binary is smaller. `x86/tools/mkramdisk.py` packs every
regular file in `x86/rootfs/` into `x86/build/ramdisk.img`. The Makefile
writes that image at LBA 185 and rejects a ramdisk larger than 320 KiB.

Stage1 now loads only stage2. Stage2 uses BIOS INT 13h, one sector at a
time, to load the kernel window and then the ramdisk. The kernel load
window grew from 64 sectors so later P3 work can fit a public syscall
path and loader without another boot-layout break. Stage2 may grow to at
most 8 sectors.

## On-disk / in-memory format

All fields are little-endian. The host tool and `kernel/ramdisk.h` share
this layout.

Header, 32 bytes:

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | magic `TRD1` (`0x31445254`) |
| 4 | 2 | version `1` |
| 6 | 2 | file count, at most 80 |
| 8 | 4 | directory offset, always 32 |
| 12 | 4 | `image_bytes`, unpadded payload size |
| 16 | 4 | flags, currently 0 |
| 20 | 12 | reserved, currently 0 |

Directory entries follow immediately, 32 bytes each:

| Offset | Size | Field |
|---|---|---|
| 0 | 16 | name, NUL-padded, at most 15 characters |
| 16 | 4 | payload offset from the start of the image |
| 20 | 4 | payload length in bytes |
| 24 | 4 | CRC32 of the payload (IEEE, same as Python `zlib.crc32`) |
| 28 | 4 | reserved, currently 0 |

File payloads follow the directory in sorted name order. The host tool
pads the written image to a 512-byte sector. Stage2 reads `image_bytes`
from the first sector and loads only the sectors needed for that size.
The conventional copy is capped at 320 KiB and must stay inside
`0x00040000`–`0x0008FFFF`.

Stage2 also writes a boot-info block at `0x00005400`:

| Offset | Field |
|---|---|
| 0 | magic `RDK1` (`0x314B4452`) |
| 4 | conventional physical address `0x00040000` |
| 8 | loaded `image_bytes`, or 0 on failure |
| 12 | status: 0 loaded, 1 unavailable |
| 16 | ramdisk LBA 185 |

## Kernel handling

After the retained P2c–P2f diagnostics, the kernel:

1. Maps the conventional ramdisk window as supervisor identity pages.
   Those pages are below 1 MiB and are not PMM-owned.
2. Checks the boot-info block, magic, version, directory bounds, name
   rules, non-overlapping payloads, and per-file CRC32.
3. Allocates PMM pages above 1 MiB, copies the validated image into those
   pages, and rechecks CRC32 on the high copy.
4. Serves `ls` and `cat` from the high copy.

On bad magic, bad CRC, a missing boot-info block, or a failed stage2
load, the kernel prints a clear `ramdisk:` message, prints
`ramdisk: disabled`, leaves the free-page count unchanged, and still
enters the interactive shell. `ls` and `cat` then report that the
ramdisk is unavailable.

The kernel frees only PMM pages it allocated for the high copy. It does
not free conventional memory, boot structures, or pages it does not own.
A failed copy releases the pages allocated for that attempt.

`ls` prints each name and size. `cat NAME` prints at most 1024 bytes and
replaces non-printable bytes other than tab and newline with `.`.
`help` lists every kernel-shell command:
`commands: help echo clear mem uptime version ls cat run gsh reboot shutdown`.

Shipped files:

- `x86/rootfs/README.TXT`
- `x86/rootfs/motd.txt` (includes `Type pg /MANUAL.TXT for the manual.`
  and `hwtest tests this PC.`; exactly 128 bytes, which is all the boot
  syscall demo prints, so a longer motd is cut off at boot)
- `x86/rootfs/MANUAL.TXT` (80-column packed PC user manual; no test text)
- `x86/tests/fixtures/pgwrap.txt`, packed as `pgwrap.txt` and seen at
  `/usr/bin/pgwrap.txt`: test-only pager wrap fixture (one line longer
  than 80 columns)

## Checks

`make -C x86 test` includes `x86/tests/ramdisk.sh`. That focused QEMU
test boots the normal image, requires `ls` names and `cat` contents,
checks `free_after + pages == free_before`, then boots a deliberately
corrupted copy built only under `x86/build/` and requires CRC rejection
plus shell continuity.

Independent coordinator measurement is still required before RESULTS.md
may record P3a PASS.

## Limitations

- Read-only packed files; no directories, paths, create, write, or unlink
- Names are at most 15 characters; at most 80 files; image at most 320 KiB
- P3b adds public `open`/`read`/`readdir` on this packed image; names
  remain basenames and files remain read-only
- P3c packs host-built `hello` and `fault` plus reject fixtures and
  loads i386 images with kernel-shell `run`
- P3d also packs SDK-built `chello`, `echo`, and `cat`
- P3e also packs `spawn`, `nest`, and `orphan` for the spawn/wait regression
- P3f also packs SDK-built `gsh` from unchanged `c_sdk/sdcc/gsh.c`
- Boot runs G-Shell when `gsh` is present; the kernel shell remains the fallback console
- P3h synthesizes a read-only directory view and per-process CWD over
  this packed image; kernel-shell `ls`/`cat` stay a flat packed-file view.
  See [NS.md](NS.md)
- P3i raises the packed-file cap from 16 to 32 and adds `gbtop`, `ls`,
  `pwd`, `sort`, `args`, `sdhello`, `termdemo`, and `formattest`
- Power control packs PC-only `reboot` and `shutdown`
- PC-only `pg` is packed from `x86/user/pg.c`
- PC-only `sched` is packed from `x86/user/sched.c`. The packed-file
  cap is 48 names so that probe can ship
- This jobs slice also packs unchanged `procdemo`, `proc_root`, and
  `proc_peer`, plus PC-only `jobloop` from `x86/user/jobloop.c`
- Portable command-line slice packs unchanged `grep`, `head`,
  `tail` and `wc` from `c_sdk/ports/` through the generic
  `CSDK_CLI` Makefile list. See [PARITY-NOTES.md](PARITY-NOTES.md)
- Later command-line slice raises the packed-file cap from 48 to
  80 names and packs unchanged `uniq`, `cmp`, `sum`, `strings`,
  `basename`, `dirname`, `true` and `false`. See
  [PARITY-NOTES.md](PARITY-NOTES.md)
- The packed image byte cap is 320 KiB so those eight programs
  still fit. Splash LBAs moved after the larger ramdisk extent.
- Later command-line slice packs unchanged `sdwc`, `sdcmp`,
  `sduniq` and `sdargs` from the same Game Boy sources as
  `wc`, `cmp`, `uniq` and `args`. See
  [PARITY-NOTES.md](PARITY-NOTES.md)
- Later command-line slice packs unchanged `sdcp`, `sdfmt`
  and `sddata` from `c_sdk/sdcc/copy.c`, `formattest.c` and
  `initialized.c`. The TRD1 cap stays 80 names and 320 KiB.
  See [PARITY-NOTES.md](PARITY-NOTES.md)
- Later command-line slice packs unchanged `fmtdemo`,
  `readline`, `sdstream` and `streamdemo`. The TRD1 cap stays
  80 names and 320 KiB. See [PARITY-NOTES.md](PARITY-NOTES.md)
- Display slice packs PC-only `screen` from `x86/user/screen.c`.
  The TRD1 cap stays 80 names and 320 KiB
- Input slice packs `/etc/input.conf` and PC-only `input` from
  `x86/user/input.c`. The TRD1 cap stays 80 names and 320 KiB
- Store slice packs PC-only `store` from `x86/user/store.c`.
  The TRD1 cap stays 80 names and 320 KiB
- Console slice packs PC-only `conprobe` from `x86/user/conprobe.c`
  (67 packed names). The TRD1 cap stays 80 names and 320 KiB
- Self-test slice packs `hwtest` from `x86/user/hwtest.c` (69 packed
  names). The TRD1 cap stays 80 names and 320 KiB
- Boot slice packs the generated text file `version`, shown as
  `/boot/version` (70 packed names). The TRD1 cap stays 80 names and
  320 KiB
- GBUI slice packs unchanged `guidemo` (71 packed names). The TRD1 cap
  stays 80 names and 320 KiB
- Desk slice packs unchanged `desk` (72 packed names). The TRD1 cap stays
  80 names and 320 KiB
- Paint slice packs unchanged `paint` (73 packed names). The TRD1 cap stays
  80 names and 320 KiB
- Notes slice packs unchanged `notes` and `notesmenu` (75 packed names). The
  TRD1 cap stays 80 names and 320 KiB
- Files slice packs unchanged `files`, `fileview` and `fileops` (78 packed
  names). The TRD1 cap stays 80 names and 320 KiB
- Pipes slice packs unchanged `topworker` (79 packed names). The TRD1 cap
  stays 80 names and 320 KiB, so one name is free
- Conventional load occupies `0x00040000` and assumes the kernel image,
  BSS, and stack stay below that address. The 400-line VGA scrollback
  ring lives at `0x00090000`, after the maximum ramdisk extent
- Floppy INT 13h only; no hard-disk driver
- QEMU is not ThinkPad validation
- Physical removable-media boot remains an owner-only test
