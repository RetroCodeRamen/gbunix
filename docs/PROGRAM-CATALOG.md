# Factory program catalog — v0.7.4

All 69 GBX files are provided at /usr/bin through GBUFS; writable shadows take precedence. Original files remain visible at /rom/usr/bin. Sizes include the 16-byte GBX5 header and stored relocation records (these records do not occupy executable WRAM). The catalog is derived from the actual tracked binaries; no separate installation is needed. GBX6 segmented images use relocatable extents and schedule as one process; legacy fixed multi-bank images and prelinked pairs require standalone recovery. Single-bank flag 3 can attach as foreground in an existing group; ordinary background spawn accepts flags 0/1 only. Internal diagnostic helpers are not standalone user commands. See [manual](USER-MANUAL.md) and [ABI](ABI.md).

| Name | Purpose | GBX bytes | Code banks | Header mode |
|---|---|---:|---:|---|
| allocdemo | Standalone bump allocator demonstration | 52 | 1 | Normal |
| args | Argument demo (experimental host C) | 21 | 1 | Normal |
| bankdemo | Banked workspace demo | 121 | 1 | Normal |
| basename | Path basename | 1,674 | 1 | Normal |
| bigdemo | Large banked image demonstration | 644 | 1 | Normal |
| capture | Console-to-file capture | 2,921 | 1 | Normal |
| cbank | Multi-bank C demonstration | 2,527 | 3 | Segmented |
| cblock | Block I/O demonstration | 2,921 | 1 | Normal |
| cfile | File I/O demonstration | 2,662 | 1 | Normal |
| chello | Hello world, host C subset | 785 | 1 | Normal |
| cmp | Binary comparison | 3,705 | 1 | Normal |
| diagdisk | Internal diagnostic orchestration | 1,863 | 1 | Compact |
| diagfs | Internal filesystem diagnostic | 374 | 1 | Compact |
| diagpeer | Internal IPC diagnostic peer | 118 | 1 | Compact |
| diagsram | Internal mapper diagnostic | 452 | 1 | Compact |
| dirname | Path directory component | 1,303 | 1 | Normal |
| desk | Panel desktop and shared input mouse; Apps > Notes runs notes | 4,412 | 1 | Group leader |
| files | Native graphical file browser and picker; confirms changed Notes, Edit and Paint saves (Saved status line) | 4,353 | 1 | Group leader |
| fileview | Native bounded file preview and action dialog (Files helper); text files offer Notes and Edit | 2,673 | 1 | Compact |
| fileops | Native GBUI file-management helper; New picture creates a blank GBP1 icon | 4,227 | 1 | Compact |
| filecopy | Staged non-overwriting graphical copy | 3,013 | 1 | Compact |
| guidemo | Independent GBUI window/menu/modal/text example | 2,375 | 1 | Compact |
| edit | Text editor | 4,031 | 1 | Compact |
| notes | Graphical text editor (GBUI window, text area, character picker) | 4,647 | 1 | Compact |
| notesmenu | Internal Notes helper: File menu and Discard changes? dialog | 2,005 | 1 | Compact |
| false | Return failure | 602 | 1 | Normal |
| fardemo | Far-call demonstration | 211 | 3 | Segmented |
| filedemo | Native file example | 101 | 1 | Normal |
| fmtdemo | Formatting example | 3,613 | 1 | Normal |
| gbtop | Task manager and launcher | 4,571 | 1 | Group leader |
| grep | Literal text search | 2,961 | 1 | Normal |
| gsh | Independent G-Shell with user-first PATH; `cat` runs `/usr/bin/cat -v` (whole file); title shows the CWD; `ls` runs `/usr/bin/ls` (no built-in) | 4,628 | 1 | Group leader |
| head | First N lines | 3,593 | 1 | Normal |
| hello | Native hello world | 41 | 1 | Normal |
| hwtest | Integrated hardware self-test | 4,312 | 1 | Group leader |
| procdemo | Relocatable runtime IPC demonstration | 408 | 1 | Group leader |
| readline | Interactive input example | 1,208 | 1 | Normal |
| sdargs | SDCC arguments example | 608 | 1 | Compact |
| sdcmp | SDCC binary comparison | 2,271 | 1 | Compact |
| sdcp | Copy file to new destination | 1,939 | 1 | Compact |
| sddata | Initialized data example | 93 | 1 | Compact |
| sdfmt | SDCC formatting example | 1,329 | 1 | Compact |
| sdhello | SDCC hello world | 99 | 1 | Compact |
| sdstream | SDCC streams example | 3,142 | 1 | Compact |
| sduniq | SDCC adjacent-line utility | 2,425 | 1 | Compact |
| sdwc | SDCC word count | 2,202 | 1 | Compact |
| storcheck | Storage trace | 3,969 | 1 | Group leader |
| streamdemo | C streams example | 4,020 | 1 | Normal |
| strings | Printable text runs | 2,665 | 1 | Normal |
| sum | Rotating checksum | 3,090 | 1 | Compact |
| tail | Last N lines | 4,186 | 1 | Normal |
| termdemo | Full-screen terminal example | 921 | 1 | Compact |
| topworker | Explicitly launched cooperative diagnostic workload (never started by GBTop) | 1,318 | 1 | Compact |
| tracepool | Internal full-pool diagnostic helper | 1,956 | 1 | Compact |
| true | Return success | 599 | 1 | Normal |
| uniq | Adjacent-line utility | 4,388 | 1 | Normal |
| cat | Binary stream copy; `-v` shows non-printable bytes as dots | 658 | 1 | Compact |
| echo | Write arguments and newline | 117 | 1 | Compact |
| paint | Four-tone icon editor | 2,866 | 1 | Compact |
| pg | Pager: one screen at a time of files, a pipe or typed input, at the console size; D-pad and A/B to page and quit (C-054b) | 1,293 | 1 | Compact |
| pwd | Stream current directory | 375 | 1 | Compact |
| reboot | `reboot yes`: restart the session through init, as G-Shell `restart` does (C-055b) | 208 | 1 | Compact |
| shutdown | Show "It's now safe to turn off." full screen, then hold the terminal until power-off (C-055) | 195 | 1 | Compact |
| ls | Directory listing in columns at the console width; `-l` or a file redirect: one name per line | 1,023 | 1 | Compact |
| sh | G-Shell script and pipeline runner, shared PATH | 3,104 | 1 | Group leader |
| sort | Bytewise text line sort | 852 | 1 | Compact |
| wc | Line, word and byte count | 3,392 | 1 | Normal |
| install | Validate and atomically publish a staged component | 2,621 | 1 | Compact |
| recovery | Native factory repair, bounded file editing, diagnostics, reboot and full reset | 3,420 | 1 | Compact |
