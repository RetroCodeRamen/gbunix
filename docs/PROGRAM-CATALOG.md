# Factory program catalog — v0.7.4

All 64 GBX files are provided at /usr/bin through GBUFS; writable shadows take precedence. Original files remain visible at /rom/usr/bin. Sizes include the 8-byte GBX header. The catalog is derived from the actual tracked binaries; no separate installation is needed. Multi-bank images and prelinked pairs require standalone recovery (stop background mode first). Single-bank flag 3 can attach as foreground in an existing group; ordinary background spawn accepts flags 0/1 only. Internal diagnostic helpers are not standalone user commands. See [manual](USER-MANUAL.md) and [ABI](ABI.md).

| Name | Purpose | GBX bytes | Code banks | Header mode |
|---|---|---:|---:|---|
| allocdemo | Standalone bump allocator demonstration | 40 | 1 | Normal |
| args | Argument demo (experimental host C) | 13 | 1 | Normal |
| bankdemo | Banked workspace demo | 98 | 1 | Normal |
| basename | Path basename | 1,477 | 1 | Normal |
| bigdemo | Large banked image demonstration | 635 | 1 | Normal |
| capture | Console-to-file capture | 2,612 | 1 | Normal |
| cbank | Multi-bank C demonstration | 9,392 | 3 | Normal |
| cblock | Block I/O demonstration | 2,688 | 1 | Normal |
| cfile | File I/O demonstration | 2,407 | 1 | Normal |
| chello | Hello world, host C subset | 686 | 1 | Normal |
| cmp | Binary comparison | 3,286 | 1 | Normal |
| diagdisk | Internal diagnostic orchestration | 1,774 | 1 | Compact |
| diagfs | Internal filesystem diagnostic | 371 | 1 | Compact |
| diagpeer | Internal IPC diagnostic peer | 123 | 1 | Compact |
| diagsram | Internal mapper diagnostic | 431 | 1 | Compact |
| dirname | Path directory component | 1,158 | 1 | Normal |
| desk | Panel desktop and shared input mouse | 3,801 | 1 | Group leader |
| files | Native graphical file browser and picker | 3,703 | 1 | Group leader |
| fileview | Native bounded file preview and action dialog (Files helper) | 2,340 | 1 | Compact |
| fileops | Native GBUI file-management helper | 3,633 | 1 | Compact |
| filecopy | Staged non-overwriting graphical copy | 2,718 | 1 | Compact |
| guidemo | Independent GBUI window/menu/modal/text example | 2,190 | 1 | Compact |
| edit | Text editor | 3,838 | 1 | Compact |
| false | Return failure | 529 | 1 | Normal |
| fardemo | Far-call demonstration | 8,217 | 3 | Normal |
| filedemo | Native file example | 82 | 1 | Normal |
| fmtdemo | Formatting example | 3,074 | 1 | Normal |
| gbtop | Task manager and launcher | 4,016 | 1 | Group leader |
| grep | Literal text search | 2,642 | 1 | Normal |
| gsh | Independent G-Shell with user-first PATH | 3,555 | 1 | Group leader |
| head | First N lines | 3,208 | 1 | Normal |
| hello | Native hello world | 32 | 1 | Normal |
| hwtest | Integrated hardware self-test | 3,963 | 1 | Group leader |
| procdemo | Prelinked cooperative IPC demonstration | 4,285 | 2 | Prelinked pair |
| readline | Interactive input example | 1,084 | 1 | Normal |
| sdargs | SDCC arguments example | 712 | 1 | Compact |
| sdcmp | SDCC binary comparison | 2,251 | 1 | Compact |
| sdcp | Copy file to new destination | 1,953 | 1 | Compact |
| sddata | Initialized data example | 106 | 1 | Compact |
| sdfmt | SDCC formatting example | 1,184 | 1 | Compact |
| sdhello | SDCC hello world | 108 | 1 | Compact |
| sdstream | SDCC streams example | 3,020 | 1 | Compact |
| sduniq | SDCC adjacent-line utility | 2,421 | 1 | Compact |
| sdwc | SDCC word count | 2,208 | 1 | Compact |
| storcheck | Storage trace | 3,404 | 1 | Group leader |
| streamdemo | C streams example | 3,621 | 1 | Normal |
| strings | Printable text runs | 2,376 | 1 | Normal |
| sum | Rotating checksum | 3,064 | 1 | Compact |
| tail | Last N lines | 3,727 | 1 | Normal |
| termdemo | Full-screen terminal example | 834 | 1 | Compact |
| topworker | Cooperative test worker | 1,269 | 1 | Compact |
| tracepool | Internal full-pool diagnostic helper | 1,724 | 1 | Compact |
| true | Return success | 526 | 1 | Normal |
| uniq | Adjacent-line utility | 3,900 | 1 | Normal |
| cat | Binary stream copy | 481 | 1 | Compact |
| echo | Write arguments and newline | 133 | 1 | Compact |
| paint | Four-tone icon editor | 2,628 | 1 | Compact |
| pwd | Stream current directory | 354 | 1 | Compact |
| ls | Stream visible directory entries | 226 | 1 | Compact |
| sh | G-Shell script and pipeline runner, shared PATH | 2,727 | 1 | Group leader |
| sort | Bytewise text line sort | 758 | 1 | Compact |
| wc | Line, word and byte count | 3,023 | 1 | Normal |
| install | Validate and atomically publish a staged component | 1,178 | 1 | Compact |
| recovery | Native factory repair, bounded file editing, diagnostics, reboot and full reset | 3,043 | 1 | Compact |
