# TanuX PC command-line parity notes

The Game Boy edition is the reference. This file records which factory
command-line programs this PC image packs, and why a Game Boy program
is skipped. QEMU is not ThinkPad validation.

## Packed this slice

These names compile from unchanged `c_sdk/` sources through `x86/sdk/`
shims. The Makefile list is `CSDK_CLI`. `CSDK_CLI` objects compile
with `CSDK_CLI_CFLAGS`, which adds `-Wno-error=sign-compare` so
unchanged mixed `int`/`unsigned` compares stay visible warnings,
`-Wno-error=unused-parameter` so unchanged `true.c` and `false.c`
`main(int argc, char *argv[])` stay visible warnings, and
`-Wno-error=misleading-indentation` so unchanged `strings.c`
`if(n==4) putchar(10); close(fd); return 0;` stays a visible
warning. SDK `exit` and `_exit` are `noreturn`, so unchanged
`false.c` can end `main` in `exit(1)` with no `return`. Adding a
later portable command-line program to the Makefile is a list
change plus its source path. Retained exact `ls -l /usr/bin` checks and the
scrollback name-row expectations still need the new packed names in
the same step.

| Name | Source |
|---|---|
| `grep` | `c_sdk/ports/grep.c` |
| `head` | `c_sdk/ports/head.c` |
| `tail` | `c_sdk/ports/tail.c` |
| `wc` | `c_sdk/ports/wc.c` |
| `uniq` | `c_sdk/ports/uniq.c` |
| `cmp` | `c_sdk/ports/cmp.c` |
| `sum` | `c_sdk/sdcc/ports/sum.c` |
| `strings` | `c_sdk/ports/strings.c` |
| `basename` | `c_sdk/ports/basename.c` |
| `dirname` | `c_sdk/ports/dirname.c` |
| `true` | `c_sdk/ports/true.c` |
| `false` | `c_sdk/ports/false.c` |
| `sdwc` | `c_sdk/ports/wc.c` |
| `sdcmp` | `c_sdk/ports/cmp.c` |
| `sduniq` | `c_sdk/ports/uniq.c` |
| `sdargs` | `c_sdk/sdcc/args.c` |
| `sdcp` | `c_sdk/sdcc/copy.c` |
| `sdfmt` | `c_sdk/sdcc/formattest.c` |
| `sddata` | `c_sdk/sdcc/initialized.c` |
| `fmtdemo` | `c_sdk/examples/fmtdemo.c` |
| `readline` | `c_sdk/examples/readline.c` |
| `sdstream` | `c_sdk/sdcc/streamtest.c` |
| `streamdemo` | `c_sdk/examples/streamdemo.c` |

`sdwc`, `sdcmp` and `sduniq` are the Game Boy SDCC twins of `wc`,
`cmp` and `uniq`. Unchanged `wc.c` still prints `wc FILE` when the
argument count is wrong, and unchanged `cmp.c` still prints
`cmp FILE FILE`. `sdargs` is the Game Boy factory name for
`c_sdk/sdcc/args.c`. Unchanged G-Shell resolves that factory
name, so `sdargs alpha beta` prints argc `3`, then argv[0]
`/usr/bin/sdargs`, `alpha` and `beta`. Packed `args` still
ships the same source until a later C-007b rename slice.
`sdcp` is the Game Boy factory name for `c_sdk/sdcc/copy.c`,
the same source already packed as `copy`. `sdfmt` is the Game
Boy factory name for `c_sdk/sdcc/formattest.c`, the same
source already packed as `formattest`. `sddata` is unchanged
`c_sdk/sdcc/initialized.c` and prints `Z`. `fmtdemo` prints
`Value:-3276` then `65535 beef BEEF % !`. `sdstream` prints
`SDCC stream OK`. `streamdemo` prints `FILE I/O OK`.
`readline` prints `Enter text:` and then `You typed:` plus the
typed line, or `EOF` when input ends.

## Hardware skips

These Game Boy programs need cartridge mapper, SRAM, SD, or diagnostic
hardware that this PC image does not have.

| Name | Reason |
|---|---|
| `bankdemo` | Banked workspace demo; PC has no Game Boy mapper banks |
| `bigdemo` | Large banked image demonstration |
| `cbank` | Multi-bank C demonstration |
| `fardemo` | Far-call demonstration across banks |
| `diagdisk` | Internal SD/disk diagnostic |
| `diagfs` | Internal filesystem diagnostic used by hardware tests |
| `diagpeer` | Internal IPC diagnostic peer |
| `diagsram` | Internal mapper/SRAM diagnostic |
| `tracepool` | Internal full-pool diagnostic helper |
| `hwtest` | Integrated Game Boy hardware self-test. The PC packs its own `hwtest` from `x86/user/hwtest.c` (C-100) |
| `storcheck` | Storage trace on Game Boy SRAM/SD |

`allocdemo` is a native bump-allocator demo, not a portable C source in
this tree.

## Not packed in this slice

The TRD1 ramdisk now holds at most 80 names and 320 KiB. This image
packed 60 files after this slice (56 before, plus four command-line
programs). The remaining portable factory command-line names stay
unpacked until a later slice.

| Name | Source | Why it waits |
|---|---|---|
| `capture` | `c_sdk/ports/capture.c` | Factory Game Boy `capture` is a host-C build. `c_sdk/include/fcntl.h` defines `O_CREAT` as 1, and `c_sdk/runtime.c` `open` treats flag 1 as create. Unchanged `capture.c` calls `open(FILE, O_CREAT)`. PC shims follow SDCC `c_sdk/sdcc/fcntl.h`, where `O_CREAT` is 4, and reject a create open that is not writable. Portable source change needed: `fd=open(argv[1],O_WRONLY\|O_CREAT);`. This slice does not edit `c_sdk/` |
| `cfile` | `c_sdk/examples/cfile.c` | Unchanged source calls `open("/home/cfile.bin",O_CREAT)`, then `truncate`, `write`, `seek` and `read`. Factory Game Boy `cfile` is a host-C build, so `O_CREAT` is 1. The source compiles against PC shims, but that open is not writable under SDCC `O_CREAT` 4. After the write it reads the file back, so the portable change is `fd=open("/home/cfile.bin",O_RDWR\|O_CREAT);`. Host-C `c_sdk/include/fcntl.h` has no `O_RDWR`, and `c_sdk/runtime.c` `open` accepts only flags 0 or 1, so the Game Boy builder must keep the factory host-C build working. PC `seek`, `truncate` and (since 2026-12-24) `malloc` exist, so only the open flag is missing. `abi-test` compiles and links the unchanged source. This slice does not edit `c_sdk/` |
| `cblock` | `c_sdk/examples/cblock.c` | Unchanged source calls `open("/home/cblock",O_CREAT)`, then writes, seeks and reads the file back. Same host-C versus SDCC flag mismatch as `cfile`. Portable change needed: `f=open("/home/cblock",O_RDWR\|O_CREAT);`, with the same host-C header constraint. It also needs an unsigned `char` (it compares `b[i]` with `i&255`); the PC Makefile compiles `cblock.o` with `-funsigned-char`, so no source change is needed for that. `abi-test` compiles and links the unchanged source. This slice does not edit `c_sdk/` |
| `install` | `c_sdk/sdcc/install.c` | Needs GBC `gb_publish` |
| `recovery` | `c_sdk/sdcc/recovery.c` | Native recovery; later system slice |
| `topworker` | `c_sdk/sdcc/gbtop_worker.c` | Later jobs slice |

Checked again on 2026-12-24: `cfile.c`, `cblock.c`, `capture.c`, host-C
`fcntl.h` and `runtime.c` are unchanged, so the three programs still
wait. Once the sources change, move `cfile` and `cblock` from
`CSDK_WAIT` to `CSDK_CLI` in `x86/Makefile`.

## Graphical programs

| Name | Source | On the PC | In Desk |
|---|---|---|---|
| `guidemo` | `c_sdk/sdcc/guidemo.c` | Packed 2026-12-25 | Not in a menu, as on the Game Boy |
| `desk` | `c_sdk/sdcc/desk.c` | Packed 2026-12-25 | |
| `gbtop` | `c_sdk/sdcc/gbtop.c` | Packed; text screen | Tasks, Task Manager: work |
| `paint` | `c_sdk/sdcc/paint.c` | Packed 2026-12-25 | Paint: works, with `Picture saved` and `Picture not saved` |
| `notes`, `notesmenu` | `c_sdk/sdcc/` | Packed 2026-12-25 | Notes: works, with `Notes saved` and `Notes not saved` |
| `files` | `c_sdk/sdcc/files.c` | Packed 2026-12-25 | Home, Programs: work. Processes: Files opens and shows `Unavailable`, because the PC has no `/proc` yet |
| `fileview`, `fileops` | `c_sdk/sdcc/` | Packed 2026-12-25. **Pending:** Run in the preview, which needs a `fileview.c` change | Started by Files |

Desk names its programs in the shared source. All of them are packed now, so
no menu item is pending. The `fileview.c` change is described in
`docs/contract/NOTES-X86-TO-GBC.md`. The table of every `c_sdk/sdcc/`
application is in [../README.md](../README.md).
