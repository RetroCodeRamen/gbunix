# Fixed limits in the shared sources

Contract: C-044 (owner), C-056 (names and rules). Audit of `c_sdk/sdcc`,
2026-12-24, by reading the sources. Line numbers are as of that step.
Updated 2026-12-25: every file uses the names, except for the rows marked
**Open**.

A shared program must take a limit the user can notice from a call or from a
constant in the SDK header. A `#define` adds no bytes, and a constant with the
same value gives the compiler the same program. The rows marked **Done** were
rebuilt and compared: the SHA-256 of all 69 programs in
`dist/ROM-MANIFEST.json` is unchanged. Each later conversion must be compared
too.

## Constants

| Name | Header | Game Boy value | State | Meaning |
|---|---|---:|---|---|
| `GB_START_MAX` | `gbunix.h` | 37 | in use | Longest launch argument text; buffer is +1 |
| `GB_PATH_MAX` | `gbunix.h` | `GB_START_MAX` | in use | Longest absolute path; buffer is +1 |
| `UI_PATH_MAX` | `ui.h` | `GB_PATH_MAX` | alias, in use | Older name, used by the file picker |
| `GBUI_PREVIEW_MAX` | `gbui.h` | 160 | in use | File bytes the Files preview reads and shows |
| `GB_REPLACE_MAX` | `unistd.h` | 224 | in use | Largest durable replace |
| `GB_LINE_MAX` | `gbunix.h` | 37 | in use | Longest `readline` or script line; buffer is +1 |
| `GB_NAME_MAX` | `gbunix.h` | 11 | in use | Longest file name; a name buffer is +1, a directory entry buffer +2 (`/` and NUL) |
| `GB_ARG_MAX` | `gbunix.h` | 20 | in use | Most `argv` entries, program name included |
| `GB_TEXT_MAX` | `gbunix.h` | 200 | in use | Largest file `edit` and Notes open |
| `GB_TEXT_LINE_MAX` | `gblimits.h`, included by `gbunix.h` and, for host-C programs, by `c_sdk/include/unistd.h` | 128 | in use | Longest line in `grep`, `uniq` and `sort` |
| `SORT_BYTES_MAX`, `SORT_LINES_MAX` | `gbunix.h` | 1536, 96 | in use | Most text `sort` holds |
| `LS_MAX` | `gbunix.h` | 128 | in use | Most names `ls` puts in columns |
| `GB_COPY_MAX` | `gbunix.h` | 65520 | defined, not used yet: the PC header needs it first | Most bytes `filecopy` copies |
| `PG_STDIN_MAX` | `gbunix.h` | 2048 | in use; `-DPG_STDIN_MAX=n` also sets it | Most piped or typed text `pg` holds |
| `UI_PICKER_PAGES` | `ui.h` | 28 | in use | Most pages in the file picker (9 rows each) |
| `GB_COPY_MAX` | `gbunix.h` | 65520 | only the PC header defines it; `filecopy.c` still has the number | Largest file `filecopy` copies |

Rules an edition must keep when it chooses other values:

- `GB_START_MAX`, `GB_PATH_MAX` and `GB_LINE_MAX` are **equal**. `sh.c` copies
  its argument text into its line buffer, and `shell_path` copies a typed
  command into a path buffer, both without a length check.
- They are at most 254. Shared code counts these strings in 8 bits, and
  `gbui_prompt` takes an 8-bit maximum.
- A buffer that receives launch text directly from `gb_startup_arg` is
  `GB_START_MAX+1`, even when the text is a path.
- `GB_NAME_MAX` is a plain number, because it goes into a label, and at most
  `GB_PATH_MAX` minus 15: `shell_path` puts `/usr/local/bin/` before a name.
- `UI_PICKER_PAGES` is at most 255.
- `GBUI_PREVIEW_MAX` is 69 to 255, a plain number. `fileview.c` refuses to
  compile outside that range.
- `GB_TEXT_MAX` is at most 219: `edit` has 220 text cells and needs one for the
  cursor. A new `edit` layout could allow 224 (`GB_REPLACE_MAX`), because
  `edit` and Notes save with one `gb_replace_if`.
- `SORT_LINES_MAX` is at most 255, because `sort` counts lines in 8 bits.
  `GB_TEXT_LINE_MAX` is below `SORT_BYTES_MAX`.
- On the Game Boy, `GB_TEXT_LINE_MAX` is defined only in
  `c_sdk/sdcc/gblimits.h`. Change it there; host-C and SDCC programs both get
  it. The PC header keeps its own value (C-044).

## Limits the user can notice

"PC packs it" means the PC edition already builds the file. Such a file may use
a new name only after the PC's header defines it; otherwise the PC build breaks.

### Paths and names

| File and line | Literal | Meaning | State | PC packs it |
|---|---|---|---|---|
| `fileview.c:9` | `chosen[38]` | Path of the previewed file | **Done:** `GB_PATH_MAX` | no |
| `paint.c:7`, `:85` | `path[38]`, `>37` | Path of the picture | **Done:** `GB_PATH_MAX` | no |
| `files.c:8` | `chosen[38]` | Path picked in Files | **Done:** `GB_PATH_MAX` | no |
| `fileops.c:9`, `:55`, `:65` | `path[38]`, `dest[38]`, `>37` | Source and result path of rename, new, delete | **Done:** `GB_PATH_MAX` | no |
| `notes.c:19`, `:52` | `path[38]`, `title[38]`, `37` | Note path and the Save as prompt | **Done:** `GB_START_MAX` for `path`, which receives the launch text; `GB_PATH_MAX` for the rest | no |
| `lib/file_picker.c:7` | `folder[38]`, `dest[38]` | File picker path | **Done:** `UI_PATH_MAX`, as in its checks | no |
| `filecopy.c:8`, `:16`, `:53`, `:56` | `src`, `dst`, `stage` `[38]`, `>37`, `37` | Copy source, target and temporary name; the target loses 7 characters to `.gbcopy` | **Done:** `GB_PATH_MAX` | yes |
| `gsh.c:9` | `path[38]` | Program path, also the title text | **Done:** `GB_PATH_MAX` | yes |
| `gsh.c:205` | `>37?37` | Longest title | **Done:** `GB_PATH_MAX`, because the title is built in `path` | yes |
| `sh.c:11` | `path[2][38]` | Program path of each pipeline stage | **Done:** `GB_PATH_MAX` | yes |
| `gbtop.c:56`, `:137` | `i<38`, `i<37` | Path read and shown for a process | **Done:** `GB_PATH_MAX`. The display is two 20-cell rows, so a value above 40 also needs a layout change | yes |
| `gbtop.c:58` | `5` | Letters of the program name in the list | Layout, not a buffer; no constant | yes |
| `pwd.c:4` | `path[256]` | Longest directory `pwd` prints | **Open**, low priority: it is above every allowed `GB_PATH_MAX`, and a smaller buffer changes the program | yes |
| `shell_path.h:12` | `>11` | Longest command name | **Done:** `GB_NAME_MAX` | own copy |
| `filecopy.c:16` | `>11` | Longest target name | **Done:** `GB_NAME_MAX` | yes |
| `fileops.c:9`, `:83` | `name[12]`, `11`, `"Name (11 max)"` | New name and its prompt | **Done:** `GB_NAME_MAX`, with `GBUI_STR` for the label | no |
| `ls.c:22`, `pwd.c:4` | `entry[13]` | Directory entry | **Done:** `GB_NAME_MAX+2` | yes |
| `fileops.c:9`, `lib/file_picker.c:7` | `entry[13]`, `names[ROWS][13]` | Directory entry | **Done:** `GB_NAME_MAX+2` | no |

### Input lines and arguments

| File and line | Literal | Meaning | State | PC packs it |
|---|---|---|---|---|
| `gsh.c:9` | `line[38]` | The G-Shell command line | **Done:** `GB_LINE_MAX` | yes |
| `sh.c:11`, `:144` | `line[38]`, `n==37` | Script line | **Done:** `GB_LINE_MAX` | yes |
| `gbtop.c:16` | `input[38]` | Run prompt | **Done:** `GB_LINE_MAX` | yes |
| `recovery.c:9` | `line[38]` | Recovery command line | **Done:** `GB_LINE_MAX` | no |
| `lib/gbui_prompt.c:7`, `:10` | `text[38]`, `>37` | Text a dialog accepts | **Done:** `GB_LINE_MAX` | yes |
| `gbunix.h:42`, `gbui.h:33` | comments | `readline` and `gbui_prompt` limits | **Done** (comments only) | own copy |
| `argv_start.h:5` | `[38]` twice | Program name and argument text | **Done:** `GB_START_MAX` | no |
| `argv_start.h:6`, `:13` | `[21]`, `n<20` | Number of arguments; 37 characters cannot reach it | **Done:** `GB_ARG_MAX` | no |
| `shell_args.h:5` | `[38]` | Argument text | **Done:** `GB_START_MAX` | own copy |

The Game Boy kernel itself writes at most 37 characters for `readline` and
`gb_start`, so raising a Game Boy value is a kernel change, not a header edit.

### Text and lists

| File and line | Literal | Meaning | State | PC packs it |
|---|---|---|---|---|
| `fileview.c:9`, `:20`, `:35` | `160`, label `160 max` | Preview size | **Done:** `GBUI_PREVIEW_MAX` | no |
| `edit.c:5` | `MAX 200` | Largest file `edit` opens | **Done:** `GB_TEXT_MAX` | yes |
| `notes.c:15` | `MAX 200` | Largest note | **Done:** `GB_TEXT_MAX` | no |
| `ports/grep.c:17`, `:29` | `[129]`, `128` | Longest line | **Done:** `GB_TEXT_LINE_MAX` | yes |
| `ports/uniq.c:15`, `:26`, `:30` | `128`, `[129]` | Longest line | **Done:** `GB_TEXT_LINE_MAX` | yes |
| `sort.c:38` | `128` | Longest line | **Done:** `GB_TEXT_LINE_MAX` | yes |
| `sort.c:6`, `:11` | `1536`, `96` | Total bytes and lines | **Done:** `SORT_BYTES_MAX`, `SORT_LINES_MAX` | yes |
| `ls.c:21` | `LS_MAX 128` | Beyond it, one name per line | **Done:** moved to the header | yes |
| `filecopy.c:32` | `65520u` | Largest file Files copies; beyond it, `Copy refused` | **Open:** `GB_COPY_MAX`, after the PC header defines it | yes |
| `pg.c:27` | `PG_STDIN_MAX 2048` | Beyond it, `Out of memory` | **Done:** moved to the header | no; it has its own `pg.c` |
| `lib/file_picker.c:8`, `:46`, `:102` | `[28]`, `27` | 28 pages; later files cannot be reached | **Done:** `UI_PICKER_PAGES` | no |
| `files.c`, `desk.c` | 255 bytes | Part of a file checked for changes | No constant needed while `GB_TEXT_MAX` is at most 254 | no |
| `desk.c` | one digit, then `+` | Task count above 9 | Layout, not a buffer; no constant | no |
| `sh.c:11` | `[2]` | Two pipeline stages | A language rule, not a size; no constant | yes |

### Not part of this rule

- **Read and copy chunks** (`cat.c`, `copy.c`, `filecopy.c`, `head`, `tail`,
  `wc`, `cmp`, `strings`, `install.c`): a chunk size changes speed, not results.
- **Screen size:** the content area and console size are queries
  (`gfx_area` C-051, `gb_console_size` C-021). GBUI itself follows
  `gfx_area`; some GBUI programs still place their own rows for 20 × 18 cells
  (C-051 lists them). That is a layout matter.
- **`guidemo.c:3`, `:25`** (`value[12]`, "11 max"): a demo's own field.
- **`recovery.c:9`, `:14`** (225-byte buffers, 560-byte `cat`): recovery is
  Game Boy only. The 225 is `GB_REPLACE_MAX+1`.
- **Open files** (`lib/io.c`, `lib/stream.c`, four slots): a developer limit.
