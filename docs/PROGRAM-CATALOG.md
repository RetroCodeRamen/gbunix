# Factory program catalog — v0.6.5.9

All 55 GBX files are mounted read-only under /usr/bin; writable shadows take precedence. Sizes include the 8-byte GBX header. The catalog is derived from the actual tracked binaries; no separate installation is needed. Multi-bank images and prelinked pairs require standalone recovery (stop background mode first). Single-bank flag 3 can attach as foreground in an existing group; ordinary background spawn accepts flags 0/1 only. Internal diagnostic helpers are not standalone user commands. See [manual](USER-MANUAL.md) and [ABI](ABI.md).

| Name | Purpose | GBX bytes | Code banks | Header mode |
|---|---|---:|---:|---|
| allocdemo | Standalone bump allocator demonstration | 40 | 1 | Normal |
| args | Argument demo (experimental host C) | 13 | 1 | Normal |
| bankdemo | Banked workspace demo | 98 | 1 | Normal |
| basename | Path basename | 1,525 | 1 | Normal |
| bigdemo | Large banked image demonstration | 635 | 1 | Normal |
| capture | Console-to-file capture | 2,727 | 1 | Normal |
| cbank | Multi-bank C demonstration | 9,448 | 3 | Normal |
| cblock | Block I/O demonstration | 2,791 | 1 | Normal |
| cfile | File I/O demonstration | 2,526 | 1 | Normal |
| chello | Hello world, host C subset | 703 | 1 | Normal |
| cmp | Binary comparison | 3,396 | 1 | Normal |
| diagdisk | Internal diagnostic orchestration | 1,779 | 1 | Compact |
| diagfs | Internal filesystem diagnostic | 371 | 1 | Compact |
| diagpeer | Internal IPC diagnostic peer | 123 | 1 | Compact |
| diagsram | Internal mapper diagnostic | 431 | 1 | Compact |
| dirname | Path directory component | 1,198 | 1 | Normal |
| edit | Text editor | 3,838 | 1 | Compact |
| false | Return failure | 543 | 1 | Normal |
| fardemo | Far-call demonstration | 8,217 | 3 | Normal |
| filedemo | Native file example | 82 | 1 | Normal |
| fmtdemo | Formatting example | 3,132 | 1 | Normal |
| gbtop | Task manager and launcher | 4,016 | 1 | Group leader |
| grep | Literal text search | 2,752 | 1 | Normal |
| gsh | Independent G-Shell | 2,931 | 1 | Group leader |
| head | First N lines | 3,338 | 1 | Normal |
| hello | Native hello world | 32 | 1 | Normal |
| hwtest | Integrated hardware self-test | 3,931 | 1 | Group leader |
| procdemo | Prelinked cooperative IPC demonstration | 4,285 | 2 | Prelinked pair |
| readline | Interactive input example | 1,121 | 1 | Normal |
| sdargs | SDCC arguments example | 712 | 1 | Compact |
| sdcmp | SDCC binary comparison | 2,254 | 1 | Compact |
| sdcp | Copy file to new destination | 1,956 | 1 | Compact |
| sddata | Initialized data example | 106 | 1 | Compact |
| sdfmt | SDCC formatting example | 1,184 | 1 | Compact |
| sdhello | SDCC hello world | 108 | 1 | Compact |
| sdstream | SDCC streams example | 3,020 | 1 | Compact |
| sduniq | SDCC adjacent-line utility | 2,424 | 1 | Compact |
| sdwc | SDCC word count | 2,211 | 1 | Compact |
| storcheck | Storage trace | 3,404 | 1 | Group leader |
| streamdemo | C streams example | 3,775 | 1 | Normal |
| strings | Printable text runs | 2,466 | 1 | Normal |
| sum | Rotating checksum | 3,080 | 1 | Compact |
| tail | Last N lines | 3,874 | 1 | Normal |
| termdemo | Full-screen terminal example | 834 | 1 | Compact |
| topworker | Cooperative test worker | 1,272 | 1 | Compact |
| tracepool | Internal full-pool diagnostic helper | 1,759 | 1 | Compact |
| true | Return success | 540 | 1 | Normal |
| uniq | Adjacent-line utility | 4,045 | 1 | Normal |
| cat | Binary stream copy | 481 | 1 | Compact |
| echo | Write arguments and newline | 133 | 1 | Compact |
| pwd | Stream current directory | 354 | 1 | Compact |
| ls | Stream visible directory entries | 226 | 1 | Compact |
| sh | G-Shell script and pipeline runner | 2,535 | 1 | Group leader |
| sort | Bytewise text line sort | 758 | 1 | Compact |
| wc | Line, word and byte count | 3,144 | 1 | Normal |
