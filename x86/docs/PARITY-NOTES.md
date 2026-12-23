# TanuX PC command-line parity notes

The Game Boy edition is the reference. This file records which factory
command-line programs this PC image packs, and why a Game Boy program
is skipped. QEMU is not ThinkPad validation.

## Packed this slice

These names compile from unchanged `c_sdk/` sources through `x86/sdk/`
shims. The Makefile list is `CSDK_CLI`. `CSDK_CLI` objects compile
with `CSDK_CLI_CFLAGS`, which adds `-Wno-error=sign-compare` so
unchanged mixed `int`/`unsigned` compares stay visible warnings.
Adding a later portable command-line program to the Makefile is a
list change plus its source path. Retained exact `/ls /usr/bin`
checks and the scrollback name-row expectations still need the new
packed names in the same step.

| Name | Source |
|---|---|
| `grep` | `c_sdk/ports/grep.c` |
| `head` | `c_sdk/ports/head.c` |
| `tail` | `c_sdk/ports/tail.c` |
| `wc` | `c_sdk/ports/wc.c` |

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
| `hwtest` | Integrated Game Boy hardware self-test |
| `storcheck` | Storage trace on Game Boy SRAM/SD |

`allocdemo` is a native bump-allocator demo, not a portable C source in
this tree. PC `x86/user/hwtest` does not exist yet.

## Not packed in this slice

The TRD1 ramdisk holds at most 48 names. This image already packed 37
files before this slice. Four command-line programs bring the count to
41, leaving 7 slots. The remaining portable factory command-line
programs stay unpacked until a later slice raises that cap or packs
the next names that fit.

| Name | Source | Why it waits |
|---|---|---|
| `uniq` | `c_sdk/ports/uniq.c` | Later CLI slice; 7 ramdisk slots remain |
| `cmp` | `c_sdk/ports/cmp.c` | Later CLI slice |
| `sum` | `c_sdk/sdcc/ports/sum.c` | Later CLI slice |
| `strings` | `c_sdk/ports/strings.c` | Later CLI slice |
| `basename` | `c_sdk/ports/basename.c` | Later CLI slice |
| `dirname` | `c_sdk/ports/dirname.c` | Later CLI slice |
| `true` | `c_sdk/ports/true.c` | Later CLI slice; unused `argc`/`argv` need the copied-app warning rule |
| `false` | `c_sdk/ports/false.c` | Later CLI slice; needs `exit` and unused-parameter handling |
| `capture` | `c_sdk/ports/capture.c` | Later CLI slice |
| `sdwc` | `c_sdk/ports/wc.c` | Same source as packed `wc`; later twin |
| `sdcmp` | `c_sdk/ports/cmp.c` | Same source as `cmp`; later twin |
| `sduniq` | `c_sdk/ports/uniq.c` | Same source as `uniq`; later twin |
| `sdargs` | `c_sdk/sdcc/args.c` | C-007b rename from packed `args`; later |
| `sdcp` | `c_sdk/sdcc/copy.c` | Same source as packed `copy`; later twin |
| `sdfmt` | `c_sdk/sdcc/formattest.c` | C-007b rename from packed `formattest`; later |
| `sddata` | `c_sdk/sdcc/initialized.c` | Later CLI/demo slice |
| `sdstream` | `c_sdk/sdcc/streamtest.c` | Needs PC `FILE` stdio (`fopen`/`fread`/…) |
| `readline` | `c_sdk/examples/readline.c` | Needs PC `fgets` and `stdin` |
| `streamdemo` | `c_sdk/examples/streamdemo.c` | Needs PC `FILE` stdio |
| `fmtdemo` | `c_sdk/examples/fmtdemo.c` | Later demo slice |
| `cfile` | `c_sdk/examples/cfile.c` | Needs `malloc` |
| `cblock` | `c_sdk/examples/cblock.c` | Later demo slice |
| `install` | `c_sdk/sdcc/install.c` | Needs GBC `gb_publish` |
| `recovery` | `c_sdk/sdcc/recovery.c` | Native recovery; later system slice |
| `topworker` | `c_sdk/sdcc/gbtop_worker.c` | Later jobs slice |

Graphical factory programs (`desk`, `files`, `fileview`, `fileops`,
`paint`, `guidemo`) are not command-line programs. Desk packing is a
later owner slice.
