# TanuX PC P3d/P3e/P3f/P3i/P4b i386 C SDK

This note documents the first i386 port of the TanuX C SDK. It sits on
the P3b `int 0x80` ABI, the P3c loader, the P3a read-only ramdisk, and
the P4b RAM overlay. P3f also builds unchanged G-Shell. Overlay writes
are saved to the boot floppy at a clean shutdown ([OVERLAY.md](OVERLAY.md)).
This is not ThinkPad validation.

QEMU success is not hardware validation. No physical disk is written.

## Goal

Compile small TanuX C applications for the PC build without editing
`c_sdk/`. The SDK lives under `x86/sdk/` and supplies:

- `crt0` that saves `argc`/`argv`, calls `main`, and exits through
  `SYS_EXIT`
- syscall stubs for the P3b register ABI (`EAX` number, `EBX`/`ECX`/`EDX`
  arguments, `int 0x80`)
- a `gbunix.h`-compatible header and library for the `gb_*` calls used
  by simple apps
- a freestanding libc subset: `string.h`, `stdio` `printf`/`puts`/
  `putchar` and FILE streams, and `unistd` basics

Packed programs are architecture-tagged i386 GBX images loaded by
kernel-shell `run`.

## Layout

| Path | Role |
|---|---|
| `x86/sdk/crt0.S` | Entry, argument save, `main`, `exit` |
| `x86/sdk/lib/syscall.c` | `int 0x80` stubs |
| `x86/sdk/lib/gbunix.c` | `gb_puts`, `gb_putc`, `gb_getchar`, `gb_startup_arg`, raw file calls |
| `x86/sdk/lib/string.c` | `strlen`, `strcpy`, `strcmp`, `memcpy`, `memset`, `memcmp`, `memmove` |
| `x86/sdk/lib/stdio.c` | `putchar`, `getchar`, `print`, `puts`, `printf`, FILE `fopen`/`fread`/`fwrite`/`fgetc`/`fputc`/`fgets`/`fputs`/`fclose`/`feof`/`ferror`/`clearerr`/`fflush`, `stdin` |
| `x86/sdk/lib/unistd.c` | `open`, `close`, `read`, `write`, `_exit` |
| `x86/sdk/lib/stdlib.c` | `atoi`, `malloc`, `exit` |
| `x86/sdk/lib/ctype.c` | `isspace`, `isdigit`, `isalpha` |
| `x86/sdk/lib/gfx.c` | `gb_tiles`, `gb_tile_row`, `gb_gfx_show`, `gfx_area` |
| `x86/sdk/lib/event.c` | `gb_input_read` |
| `x86/sdk/lib/process.c` | `getpid`, `spawn`, `spawn_fg`, `waitpid`, `proc_signal` |
| `x86/sdk/include/process.h` | G-Shell process names |
| `x86/sdk/include/shell_path.h` | G-Shell PATH search shim |
| `x86/sdk/include/` | PC headers and shims |

The Makefile copies unchanged application sources into `x86/build/apps/`
and compiles those copies with `-I x86/sdk/include`. Copying is required
because GCC searches the directory of a quoted `#include` before `-I`.
Compiling `c_sdk/sdcc/echo.c` in place would pick up the SM83
`gbunix.h` jump-table header.

## Application sources

`c_sdk/sdcc/chello.c` is not present. The closest existing equivalent
is `c_sdk/examples/chello.c`. The other two sources are the SDCC
originals:

| Ramdisk name | Source |
|---|---|
| `chello` | `c_sdk/examples/chello.c` |
| `echo` | `c_sdk/sdcc/echo.c` |
| `cat` | `c_sdk/sdcc/cat.c` (also G-Shell `cat`, as `cat -v`, C-041) |

Those sources are not edited. Include-path shims supply:

- `gbunix.h` with real i386 functions instead of SM83 addresses
- `stdio.h` / `unistd.h` / `string.h` / `fcntl.h` / `stdlib.h` / `ctype.h`
- `shell_args.h`, which rebuilds GBC argument text from saved `argv`
- `streams.h`, where `stream_output_fd()` returns `-1` so `cat` writes
  through `gb_putc`

No unavoidable source change was required for these three programs.

## Calling sequence

User code uses the documented P3b gate. See [ABI-X86.md](ABI-X86.md).

| SDK call | Kernel path |
|---|---|
| `gb_puts` / `gb_putc` / `puts` / `putchar` / `printf` | `write(1, …)` |
| `gb_getchar` / `getchar` | `read(0, …)` one byte |
| `gb_raw_open` / `open` | path-accurate `open` against the live CWD |
| `gb_raw_read` / `read` | `read` |
| `gb_raw_write` / `write` | `write` (console, or overlay fd after create/openwrite) |
| `gb_raw_close` / `close` | `close` |
| `gb_raw_create` | `create` |
| `gb_raw_openwrite` | `openwrite` |
| `gb_raw_seek` / `seek` | `seek` |
| `gb_raw_end` | `end` |
| `gb_raw_truncate` / `truncate` | `truncate` |
| `gb_raw_canwrite` | `canwrite` |
| `gb_replace_if` | `replace_if` with a 20-byte argument block |
| `gb_rename` / `gb_unlink` / `gb_rmdir` / `gb_restore` / `mkdir` | overlay namespace calls |
| `gb_raw_resolve` | path-accurate `resolve` ID, or `-1` |
| `gb_startup_arg` | reconstruct name or joined `argv[1…]` from crt0 |
| `spawn_stage` | `spawn_stage`; child stays staged until `stream_bind` |
| `yield` | `yield`; returns 0 and may switch |
| `sleep_ticks` | `sleep`; 0 or `-1` after 1–255 PIT ticks. A lone sleeper resumes after it wakes |
| `stream_bind` / `stream_output_fd` | `stream_bind` / `stream_out`; a non-zero writer makes the pipe, and `-1` means refused. `stream_output_fd()` is `-1` for a pipe. File output is child fd 1 and borrowed fd 3, sharing one overlay offset |

Starting directory and root listing (C-009c, C-006b; no new call or
SDK change): G-Shell starts with CWD `/home`, so a relative name in a
G-Shell child (`gb_raw_open("motd.txt")`) resolves under `/home` as on
the Game Boy. `gb_console_list("/")` and `dir_next` at `/` list only
the folders, the three factory text files and overlay files at `/`;
packed programs appear only in `gb_console_list("/usr/bin")`. Kernel
`run` children still start at `/`.

GBC C calls collapse failure to `-1`. This SDK does the same at the
`gb_*` and unistd boundary. The kernel still returns specific negative
codes internally.

`gb_raw_open` returns the kernel descriptor (`>= 3`). GBC raw
descriptors are `0–3`; the unchanged `cat.c` only passes the returned
handle back to `gb_raw_read` and `gb_raw_close`, so the PC numbering
works for that program.

`gb_raw_resolve` now returns the GBC directory or file ID. Directories
such as `/`, `/usr/bin` and `/etc` succeed. Packed
`/etc/input.conf`, `/etc/screen.conf`, `/etc/store.conf` and
`/boot/version` resolve as files.
`gb_raw_resolve("/dev/zero")`
returns `-1` because that name is not on the ramdisk. `cat` therefore
does not treat a missing `/dev/zero` as a reason to skip a real file.

## Startup and arguments

The P3c loader places `argc` and `argv` on the user stack. SDK `crt0`
stores those values in `gb_saved_argc` / `gb_saved_argv`, then calls
`main(argc, argv)`.

`echo.c` and `cat.c` ignore `main` arguments and call `shell_args()`.
The shim asks `gb_startup_arg(GB_START_ARGS, …)`, which joins
`argv[1…]` with spaces and truncates to 37 characters, matching the
documented GBC startup cap. `run echo a b c` therefore prints `a b c`.

## Build and pack

`make -C x86` builds the SDK objects, compiles the three apps, wraps
each flat payload with `x86/tools/packgbx.py`, and packs `chello`,
`echo`, and `cat` into the ramdisk with the retained `hello`/`fault`
programs and reject fixtures. Eleven ramdisk names stay inside the
16-file cap. Payload plus BSS must still fit in 64 KiB.

The kernel shell remains the fallback. Launch is:

```
run chello
run echo a b c
run cat motd.txt
```

## Checks

`make -C x86 test` includes `x86/tests/sdkapps.sh`. That focused QEMU
test boots the floppy image, runs the three commands above, requires
exact console output, and requires free pages to return to the pre-run
baseline after each program.

Expected exact output:

- `chello`: `Hello from C!` plus newline
- `echo a b c`: `a b c` plus newline
- `cat motd.txt`: the packed `motd.txt` lines, including the trailing
  newline

`version` reports `TanuX PC P3h`. P3e also packs `spawn`, `nest`, and
`orphan` for `make -C x86 spawn-test`. `spawn_fg` rejects overlong argument
text instead of truncating it. `spawn` and `spawn_fg` return
`SPAWN_NODESC` (-3) when the process table is full (C-004b, C-016c).
See [PROCESS.md](PROCESS.md).

P3f copies unchanged `c_sdk/sdcc/gsh.c`, compiles it against the SDK
shims, and packs ramdisk name `gsh`. The shims now provide every
`gbunix.h`, `process.h`, `unistd.h`, `stdio.h`, and `shell_path.h` call
that source uses. Overlay names are at most 11 characters. P4b makes `rm`, `rename`, `mkdir`, `rmdir`, and
`restore` operate on the RAM overlay. See [GSH.md](GSH.md) and
[OVERLAY.md](OVERLAY.md). No unavoidable `gsh.c` source change was
required.

## P3i text and tile applications

Unchanged `c_sdk/sdcc` sources compile with the same copy-and-shim
rule. Packed names:

| Ramdisk name | Source | Notes |
|---|---|---|
| `gbtop` | `c_sdk/sdcc/gbtop.c` | Needs tile console, `poll_key`, process snapshot fields |
| `ls` | `c_sdk/sdcc/ls.c` | `gb_raw_resolve` plus `dir_next`; columns at `gb_console_size` (80), `-l` or a redirect one per line (C-053); G-Shell `ls` runs it; packed names keep packed IDs after copy-up |
| `pwd` | `c_sdk/sdcc/pwd.c` | Parent walk through `dir_next(-1, …)` |
| `sort` | `c_sdk/sdcc/sort.c` | File argument; stdin remains line-buffered |
| `args` | `c_sdk/sdcc/args.c` | Uses crt0 `argc`/`argv`; factory Game Boy name is `sdargs` |
| `sdhello` | `c_sdk/sdcc/hello.c` | Packed as `sdhello` because `hello` remains the P3c loader example |
| `termdemo` | `c_sdk/sdcc/termdemo.c` | Uses the `curses.h` shim |
| `formattest` | `c_sdk/sdcc/formattest.c` | Needs `snprintf` and `%X` |
| `topworker` | `c_sdk/sdcc/gbtop_worker.c` | Endless `send`/`sleep` loop, a job for `gbtop` to show; the PC has no mailbox yet, so `send` fails and the program ignores that |

A parent that
exits or faults cancels its live children at once. Packed PC-only
`sched` is the focused scheduler probe. `make -C x86 test` includes
`x86/tests/sched.sh`.

Unchanged `gbtop.c` uses `PROC_SUSPEND` and `PROC_RESUME` from the
GBC `process.h`. The PC shim defines those names; `proc_swap` for
those operations still returns `-1` because this kernel has no SRAM
backing. The same source trips GCC `-Wparentheses` and
`-Wsign-compare`. Those two warnings are silenced only for the
`gbtop` object. Copied shared apps keep `-Wparentheses` visible
and add `-Wno-error=parentheses` so unchanged `gsh.c`
`while(c=*s++)` does not fail `-Werror`. `c_sdk/` is not edited. Shim helpers in `streams.h`
and `curses.h` are `static inline` so unused subset members do not
fail `-Werror` in `ls`, `pwd`, or `termdemo`.

SDK mappings that mirror GBC C semantics:

| SDK call | Kernel path | C result |
|---|---|---|
| `gb_clear` / `gb_cell` / `gb_refresh` / `gb_rowcolor` / `gb_cellcolor` | `term_*` | 0 or `-1` |
| `gb_key` | `term_key` | blocking button mask; 0 for a typed key with no button (letters, Space), so call `gb_key_char` next (C-042b) |
| `poll_key` | `term_poll` | rising-edge mask or 0 |
| `gb_getchar` | line-buffered `read(0)` | byte or `-1` |
| `gb_getchar_nb` | `term_getchar` with block 0 | byte or `-1` |
| `gb_getchar_raw` | `term_getchar` with block 1 | blocking raw byte or `-1` |
| `gb_console_size(what)` | `console_size` (56) | `GB_CONSOLE_COLS` 80, `GB_CONSOLE_ROWS` 25, `GB_CONSOLE_KEPT` 400; an unknown field gives the `GB_CONSOLE_KEPT` value, as on the Game Boy |
| `gb_key_char` | `term_getchar` with block 0 | typed character, `GB_KEY_ENTER` 13, `GB_KEY_BACKSPACE` 8, or `GB_KEY_NONE` -1; never waits |
| `gb_raw_resolve` | `resolve` | directory/file ID or `-1` |
| `dir_next` | `dir_next` | ID, `-1`, or `-2` |
| `proc_namechar` / `proc_snap` | name and 32-byte snapshot | GBC-style |
| `gb_tiles` / `gb_tile_row` / `gb_gfx_show` | `gfx_tiles` 57 / `gfx_row` 58 / `gfx_show` 59 | 0 or `-1` |
| `gb_input_read` | `input_read` 60 | 0 or `-1` |
| `sleep_ticks` | `sleep` | 0 or `-1` |
| `proc_signal` | `proc_signal` | 0 or M4a `-1`..`-4`; catch/pending use pid 0 |
| `send` / `recv` / `recv_wait` / `peer_status` | not built yet | `-1` |
| `mem_info` | `mem_info` | bank 0 is kernel; other banks free |
| `gb_init_switch` | still `-EPERM` | `-1` |

PC keys map to GBC buttons as: arrows = D-pad, Enter = A,
Esc = B, a lone Ctrl tap = Start, a lone Alt tap = Select.
Backspace deletes in text entry and otherwise also acts as B.
At a text prompt Esc does not submit and does not delete.
Holding Esc or Backspace and tapping Ctrl is B+Start.
Tab and Space are ordinary keys; Space types a space. Ctrl+D is
B+Start in one `gb_key` result and ends text entry. Ctrl+C is
SIGINT only and is not delivered yet, so the session stays alive.
At the G-Shell prompt, Up/Down recall history. Alt
held with Up/Down is Select+Up/Down history. Esc or Backspace held
with Up/Down is B+Up/Down and scrolls output. Shift+PageUp/PageDown
scroll half a VGA screen; Shift+Up/Down scroll one line. Those
Shift keys set no button bit. No new SDK call was added for this
mapping. The 20×18 GBC cell area
occupies VGA rows 0–17, with each GBC cell spanning two VGA columns.
Entering or leaving that tile map clears VGA scrollback state and
hides the hardware cursor while the tile map is on. While the tile
map is off, `term_key`, `term_poll`, and `term_getchar` apply
Shift-scroll on the VGA console. At a text prompt, Backspace deletes
on release or the first auto-repeat. No new SDK call was added for
scrollback.

Shared console calls from the Game Boy chain (C-041, C-042) are in
the `gbunix.h` shim with the Game Boy prototypes and values:
`unsigned int gb_console_size(unsigned int what)` with
`GB_CONSOLE_COLS` 0, `GB_CONSOLE_ROWS` 1, `GB_CONSOLE_KEPT` 2, and
`int gb_key_char(void)` with `GB_KEY_NONE` -1, `GB_KEY_ENTER` 13,
`GB_KEY_BACKSPACE` 8. Shared G-Shell uses `gb_console_size` for its
whole-file `cat`; the PC returns the live VGA text console (80
columns, 25 rows, 400 kept lines). `gb_key_char` never waits. It
returns printable ASCII as typed and maps the queued LF from Enter to
13 and Backspace to 8. Tab and Ctrl+D return `GB_KEY_NONE`; other
control bytes are skipped. A letter, digit, sign, Space or Tab pressed
while Ctrl or Alt is held, and not part of a chord, queues nothing.
Enter pressed while Ctrl or Alt is held gives `GB_A` from `gb_key()` and
no character (C-042c), so a text program can still use its on-screen
picker. A program that takes text calls `gb_key()`
and then `gb_key_char()`: when a character comes back it ignores the
buttons of that press. Shared `edit` works this way. Packed PC-only `/usr/bin/conprobe` prints the three
sizes, `bad 400` for an unknown field and a fixed `gbui_text_type`
run, then `key N` for each typed key until Enter
(`make -C x86 console-test`).

`int gbui_text_type(int ch)` (C-022d) is in the PC `gbui.h` shim with
the Game Boy prototype. It applies one `gb_key_char` result to
`gbui_text_area`: printable characters insert, Enter inserts a line
feed, Backspace deletes before the cursor. It returns 0 after a change
and -1 otherwise (full, at the start, or any other value), and does not
redraw. No kernel call was added.

GBUI (`ui.h`, `gbui.h`, C-022): windows, menus, dialogs, prompts, the text
area and the character picker. `docs/GBUI.md` describes the calls. The PC
headers have the names, values and prototypes of `c_sdk/sdcc`; `abi-test`
compares the constants. The code is the unchanged `c_sdk/sdcc/lib` sources
listed in `GBUI_LIB` in `x86/Makefile`. No kernel call was added.

- `ui_start` shows the canvas with the pointer in the centre, `ui_poll`
  waits for a frame and returns the newly pressed pointer buttons, and
  `ui_end` returns to the text screen. `ui_x` and `ui_y` are the cell under
  the pointer.
- Rows, columns and hit boxes are canvas cells. A program never sees screen
  pixels or the scale. `make -C x86 gbui-test` clicks the same canvas places
  at scale 3 and 2.
- `gbui_prompt` leaves the canvas and reads the line with
  `gb_console_readline`. Call `ui_start` and draw again afterwards.
- `int ui_pick(const char *start, char *out)` is the file picker. It returns
  0 with the chosen path in `out`, 1 for cancel and -1 for an error, and ends
  on the text screen. `gbui_browse` is the same with a Tools button and may
  also return `GBUI_MANAGE` (2). `const char *gbui_status` is the status line
  of its next listing. They are the unchanged `file_picker.c` and `ui_pick.c`.
  `files` uses `gbui_browse` and `gbui_status`; `abi-test` compiles and links
  `ui_pick`, which no packed program calls.

`guidemo` (unchanged `c_sdk/sdcc/guidemo.c`) is the example; `filecopy`
uses the same dialogs.

Desk (`desk`, unchanged `c_sdk/sdcc/desk.c`, C-034) does not use GBUI. It
draws with `gfx.h`, reads the pointer with `mouse.h`, and starts programs with
`spawn_fg` and `waitpid`. It needed no new SDK or kernel call. `make -C x86
desk-test` compares its screens with the pictures in `desk_art.h`.

Graphics (`gfx.h`, C-021, C-050, C-051): the PC header has the names,
values and prototypes of `c_sdk/sdcc/gfx.h`; `abi-test` compares every
`GFX_*` constant. `docs/GRAPHICS.md` describes the calls.

- `gb_tiles`, `gb_tile_row` and `gb_gfx_show` are functions in
  `x86/sdk/lib/gfx.c`.
- `gfx_load`, `ui_fill`, `ui_text`, `ui_icon`, `gfx_get` and `gfx_pixel`
  are the unchanged `c_sdk/sdcc/lib/gfx_ui.c` and `gfx_bitmap.c`.
- `gfx_area(what)` returns 160, 144, 20 and 18 for `GFX_AREA_W`, `H`,
  `COLS` and `ROWS`, and 18 for anything else, as the shared macro does.
- `gb_pointer` is not there. No shared program uses it; they use `mouse.h`.
- A program that shows the canvas and starts another one with `spawn_fg`
  gives up the canvas at once, so the child can show it even if it runs
  before the caller reaches `waitpid`. If `spawn_fg` fails, the canvas
  stays. After `waitpid` the program redraws and shows its canvas again, as
  on the Game Boy. `spawn` leaves the canvas alone until `waitpid`.

Unchanged `c_sdk/sdcc/paint.c` is packed as `paint`. It needed no new SDK or
kernel call: it draws with `gfx.h`, waits in `gb_key` and saves with
`gb_replace_if`. It reads no mouse: `gb_key` never returns mouse buttons.
`desk-test` compares its screens pixel by pixel when Desk starts it, and
`make -C x86 paint-test` when G-Shell does, together with the `fileview`
preview of the saved picture. `make -C x86 canvas-test` does the same for the
picture of `hwtest canvas`.

Unchanged `notes.c` and `notesmenu.c` are packed as `notes` and `notesmenu`.
They use the GBUI text area, picker, menu, dialog and prompt, `gb_key_char`
and `gb_replace_if`. `notesmenu` draws over the Notes window that is still in
canvas memory. `desk-test` compares their screens too.

Unchanged `files.c`, `fileview.c` and `fileops.c` are packed as `files`,
`fileview` and `fileops`. They needed no new SDK or kernel call. `files` runs
the picker, starts the other two with `spawn_fg`, and starts the program that
their exit status names: 10 `edit`, 11 the file itself, 12 `filecopy`, 13
`paint`, 14 `notes`. `fileview` knows only Game Boy GBX headers, so it never
returns 11 for a PC program (PLATFORM-DIFFERENCES.md, "Desk"). `desk-test`
compares their screens when Desk starts Files, and `make -C x86 files-test`
when G-Shell does.

Pointer (`input.h`, `mouse.h`, C-033): `x86/sdk/include/input.h` has the
names, values and event layout of `c_sdk/sdcc/input.h` (`abi-test` compares
the constants). `gb_input_read` is a function over call 60; ABI-X86.md has
the rules. `mouse.h` is the unchanged `c_sdk/sdcc/mouse.h`. The Makefile
copies it alone to `x86/build/shared/`, so that its includes find the PC
headers; a program that needs it gets `-I$(SHARED_INC)` and depends on
`$(SHARED_INC)/mouse.h`.

- `gb_mouse_frame()` returns the newly pressed pointer buttons, or -1. It
  keeps `gb_mouse_x` and `gb_mouse_y` in canvas pixels, whatever the scale.
- With the arrow keys, `mouse.h` moves the pointer itself: 1 pixel a
  frame, then 2, then 3, counted in `gb_mouse_held`. `gb_mouse_old` holds
  the last buttons. The mouse does not change those two.
- Load a pointer picture into tile 255 and call `gb_gfx_show(1)` first.
- Not there yet: `GB_INPUT_TEXT` returns -1, and `gb_keyboard_show` is not
  declared.

`hwtest mouse` is the example; `make -C x86 mouse-test` drives it with
injected QEMU mouse and key events.

Palette tokens (owner C-043, `docs/contract/GUI-GUIDE.md` §3) are the
`GFX_PAL_*` names. On the canvas a token selects a four-colour palette
from `CV_PALETTES` in `x86/kernel/palette.h`. `gb_rowcolor` palettes 0–7
keep their Game Boy meaning (text colour on a row background,
`kernel/color.py`) and use the same file: 0 ink on cream, 1 cream on
navy, then teal, green, amber, red, gray and sky backgrounds
(ABI-X86.md, P3i).

Limits (owner C-044, C-056). Programs use these names, never the numbers.
A text buffer is the limit plus 1.

| Name | Header | PC | Game Boy | Meaning |
|---|---|---:|---:|---|
| `GB_START_MAX` | `gbunix.h` | 37 | 37 | Launch argument text |
| `GB_PATH_MAX`, `UI_PATH_MAX` | `gbunix.h`, `ui.h` | 37 | 37 | Absolute path |
| `GB_LINE_MAX` | `gbunix.h` | 37 | 37 | `gb_console_readline` or script line |
| `GB_NAME_MAX` | `gbunix.h` | 11 | 11 | File name; a `dir_next` entry is +2 |
| `GB_ARG_MAX` | `gbunix.h` | 8 | 20 | `argv` entries, program name included |
| `GB_TEXT_MAX` | `gbunix.h` | 200 | 200 | File that `edit` and Notes open |
| `GB_TEXT_LINE_MAX` | `gbunix.h` | 128 | 128 | Line in `grep`, `uniq`, `sort` |
| `SORT_BYTES_MAX`, `SORT_LINES_MAX` | `gbunix.h` | 1536, 96 | the same | Text `sort` holds |
| `LS_MAX` | `gbunix.h` | 128 | 128 | Names `ls` puts in columns |
| `PG_STDIN_MAX` | `gbunix.h` | 4096 | 2048 | Piped or typed text `pg` holds |
| `GB_COPY_MAX` | `gbunix.h` | 65520 | 65520, still a number in `filecopy.c` | Largest file `filecopy` copies |
| `GB_REPLACE_MAX` | `unistd.h` | 224 | 224 | One `gb_replace_if` |
| `GBUI_PREVIEW_MAX` | `gbui.h` | 160 | 160 | Files preview; `GBUI_STR` makes it label text |
| `UI_PICKER_PAGES` | `ui.h` | 28 | 28 | File picker pages |

No shared program uses the names that the Game Boy headers lack yet, so
their sources still hold the numbers. `abi-test` compares the constants with
the kernel's limits; change both together. Planned values:
[PLATFORM-DIFFERENCES.md](PLATFORM-DIFFERENCES.md), "Shared limits".

PC-only power wrappers live in `tanux_power.h`: `tanux_reboot` and
`tanux_poweroff`. Packed `/usr/bin/reboot` and `/usr/bin/shutdown`
call those wrappers. A denied call returns `-1` at the C boundary
(C-004b); the kernel still reports `-EPERM`. Shared `c_sdk/` sources
do not include that header. See [POWER.md](POWER.md) and
[ABI-X86.md](ABI-X86.md).

PC-only display wrappers live in `tanux_display.h`:
`tanux_display_info`. Packed `/usr/bin/screen` prints the native
80×25 text size, the Game Boy canvas-mode 160×144 and 20×18 sizes,
and the applied scale. Shared `c_sdk/` sources do not include that
header.

PC-only input wrappers live in `tanux_input.h`:
`tanux_input_info`. Packed `/usr/bin/input` prints `set keyboard`
and `map buttons`. Shared `c_sdk/` sources do not include that
header.

PC-only store wrappers live in `tanux_store.h`:
`tanux_store_info`. `TANUX_STORE_MODE` is the mode in `/etc/store.conf`;
`TANUX_STORE_CHANGED` is 1 when files differ from the saved copy. Packed
`/usr/bin/store` prints `mode fast`. For `mode=live` it first prints
`mode live is not available yet`. Shared `c_sdk/` sources do not include that
header.

## P4b writable overlay applications

| Ramdisk name | Source | Notes |
|---|---|---|
| `edit` | `c_sdk/sdcc/edit.c` | `gb_raw_canwrite`, `gb_replace_if`, `gb_key_char`; typed text and Enter (newline) insert, lone Ctrl saves, Ctrl+D cancels |
| `copy` | `c_sdk/sdcc/copy.c` | `open` with `O_WRONLY\|O_CREAT` |
| `filecopy` | `c_sdk/sdcc/filecopy.c` | Uses GBUI dialogs and `gb_raw_create` |
| `sh` | `c_sdk/sdcc/sh.c` | Script runner; redirects and `A \| B` work |
| `ovfill` | `x86/user/ovfill.c` | PC helper for the 128-entry bound, the 1 MiB data bound, copy-up launch, and raw seek/truncate/`replace_if` checks; `ovfill disk` leaves a file too big for the floppy |
| `reboot` | `x86/user/reboot.c` | PC-only; packed so G-Shell finds `reboot` on PATH |
| `shutdown` | `x86/user/shutdown.c` | PC-only; packed so G-Shell finds `shutdown` on PATH |
| `pg` | `x86/user/pg.c` | PC-only pager; `pg FILE...` or stdin; Space/Enter/`b`/`q` |
| `screen` | `x86/user/screen.c` | PC-only display report; native 80×25, canvas-mode sizes, and `/etc/screen.conf` scale |
| `input` | `x86/user/input.c` | PC-only input report; keyboard set from `/etc/input.conf`, and the temporary button map |
| `store` | `x86/user/store.c` | PC-only store report; floppy mode from `/etc/store.conf` |
| `hwtest` | `x86/user/hwtest.c` | PC self-test (C-100); uses existing calls only. A step that adds a user-visible feature adds a check function there and a `run_auto()` line in `main` (`make -C x86 hwtest-test`) |
| `grep` | `c_sdk/ports/grep.c` | Literal search; stdin if no FILE |
| `head` | `c_sdk/ports/head.c` | First N lines; needs `atoi` |
| `tail` | `c_sdk/ports/tail.c` | Last N lines; FILE required; uses `seek` |
| `wc` | `c_sdk/ports/wc.c` | Line, word and byte count; needs `isspace` |
| `uniq` | `c_sdk/ports/uniq.c` | Adjacent duplicate lines; `-c`/`-d`/`-u` require FILE |
| `cmp` | `c_sdk/ports/cmp.c` | Byte compare; prints `Files are identical` or a difference line |
| `sum` | `c_sdk/sdcc/ports/sum.c` | Rotating checksum; writes `sum:` errors to fd 2 |
| `strings` | `c_sdk/ports/strings.c` | Printable runs of at least four bytes |
| `basename` | `c_sdk/ports/basename.c` | Last path component; optional suffix |
| `dirname` | `c_sdk/ports/dirname.c` | Directory part; `.` if none |
| `true` | `c_sdk/ports/true.c` | Returns 0; unused `argc`/`argv` |
| `false` | `c_sdk/ports/false.c` | Calls `exit(1)`; unused `argc`/`argv` |
| `sdwc` | `c_sdk/ports/wc.c` | Game Boy SDCC twin of `wc`; usage text is still `wc FILE` |
| `sdcmp` | `c_sdk/ports/cmp.c` | Game Boy SDCC twin of `cmp`; usage text is still `cmp FILE FILE` |
| `sduniq` | `c_sdk/ports/uniq.c` | Game Boy SDCC twin of `uniq`; `-c`/`-d`/`-u` require FILE |
| `sdargs` | `c_sdk/sdcc/args.c` | Prints argc, then each argument; factory Game Boy name |
| `sdcp` | `c_sdk/sdcc/copy.c` | Game Boy factory name of the same source as packed `copy`; refuses an existing DST |
| `sdfmt` | `c_sdk/sdcc/formattest.c` | Game Boy factory name of the same source as packed `formattest`; needs `snprintf` and `%X` |
| `sddata` | `c_sdk/sdcc/initialized.c` | Prints initialized `'Z'` and returns BSS `zero` |
| `fmtdemo` | `c_sdk/examples/fmtdemo.c` | Host-C format demo; needs `snprintf` and `%x` |
| `readline` | `c_sdk/examples/readline.c` | Host-C line input; needs `fgets` and `stdin` |
| `sdstream` | `c_sdk/sdcc/streamtest.c` | SDCC FILE streams; prints `SDCC stream OK` |
| `streamdemo` | `c_sdk/examples/streamdemo.c` | Host-C FILE streams; prints `FILE I/O OK` |

Copied `c_sdk` application objects compile with the same
`-Wall -Wextra -Werror` set as the SDK, plus
`-Wno-error=parentheses` so an assignment used as a loop condition
stays a visible warning. Unchanged `gsh.c` `parse_pid` uses
`while(c=*s++)`. Unchanged `filecopy.c` compares `int n` from
`gb_raw_read` with `unsigned int` `65520u-total`. SDCC accepts
that compare; PC GCC reports `-Wsign-compare`. Unchanged
`head.c`, `tail.c`, `wc.c` and `cmp.c` compare `unsigned int` loop
indexes with `int` read counts and `write` results the same
way. Unchanged `true.c` and `false.c` leave `argc` and `argv`
unused. Unchanged `strings.c` ends `main` with
`if(n==4) putchar(10); close(fd); return 0;`. PC GCC reports
`-Wmisleading-indentation` because `close(fd)` sits on the
same line after the unguarded-looking `if`. `filecopy.o` and
every `CSDK_CLI` object add `-Wno-error=sign-compare`; every
`CSDK_CLI` object also adds `-Wno-error=unused-parameter` and
`-Wno-error=misleading-indentation`, so those warnings stay
visible without failing the objects. Kernel, `x86/sdk`, and
PC-only helpers such as `ovfill` keep fatal `-Werror`, including
`-Wparentheses` and `-Wmisleading-indentation`. `c_sdk/` is not
edited. A portable Game Boy fix
for `filecopy.c` would cast the bound: `n>(int)(65520u-total)` or
`(unsigned int)n>65520u-total` after the `n>0` check. A portable
fix for `gsh.c` would write `while((c=*s++))`. A portable fix
for `head.c` would write `i<(unsigned int)got` and
`write(1,buf,i)!=(int)i`; `tail.c`, `wc.c` and `cmp.c` need the
same casts on their `int`/`unsigned` compares. A portable fix
for `true.c` and `false.c` would mark the unused parameters, for
example `(void)argc; (void)argv;`. A portable fix for
`strings.c:19` would put `close(fd); return 0;` on the next
line after `if(n==4) putchar(10);`.

`open` follows the GBC writable-open path: `canwrite`, then
`gb_raw_openwrite`. `openwrite` creates a missing file. `O_APPEND`
re-seeks to end before every `write`. Read-only `open` stays
`O_RDONLY`.
`spawn` loads the effective overlay file at the resolved path.
Overlay `write` commits in 64-byte kernel chunks.

`make -C x86 test` includes `x86/tests/writefs.sh`. That test also
requires that one lone Ctrl tap in the unchanged editor saves without
inserting, that a typed `a` is inserted, and that Ctrl+D prints
`Cancelled.` without changing the file. `x86/tests/keys.sh` covers
typed letters, Space, Enter and Backspace in the shared editor
(C-042b), Esc deleting there, Esc leaving a typed
G-Shell line intact until Enter, lone Ctrl/Start, lone Alt/Select,
Space, Ctrl+C leaving the session running, and Ctrl+D.

GBC `gb_console_readline` titles stay unchanged in `gsh.c`. The PC
prompt drops a leading `G-Shell` word, so the visible prompt is the
current directory, such as `/home> ` (C-052). Titles may be 37
characters long; longer ones are cut. See [GSH.md](GSH.md) and [ABI-X86.md](ABI-X86.md).

`make -C x86 test` includes `x86/tests/textapps.sh`.
`make -C x86 test` also includes `x86/tests/power.sh`, which checks
Up/Down prompt history, `clear` keeping history, Ctrl+C leaving the
session, and Ctrl+D closing G-Shell.
`make -C x86 test` also includes `x86/tests/pager.sh`, which pages
packed `/MANUAL.TXT` with Space, Enter, `b` and `q`, checks wrap at
column 80 on the test-only fixture `/usr/bin/pgwrap.txt`
(`x86/tests/fixtures/pgwrap.txt`), pages two packed files, returns on
a short file and on `Unable to open`, and pages typed keyboard stdin.
It asserts the visible page from a VGA text dump.
`make -C x86 test` also includes `x86/tests/pipes.sh`: `sdstream`, whole
long files through `cat` and through a pipe, `ls | sort`, `ls | pg`,
`cat FILE | pg`, end of input, a reader that ends early, a second pipe
refused, and two `topworker` jobs in `gbtop`.
`make -C x86 test` also includes `x86/tests/manual.sh`, which runs
`pg /MANUAL.TXT`, requires the first VGA page to start with
`TanuX PC manual (pre-1.0)` and to carry no pager test text, and
requires `q` to return to G-Shell.
This jobs slice adds `proc_signal` as PC `int 0x80` call 52. Next
free PC number is 53. `send`, `recv`, `recv_wait`, and `peer_status`
are declared so unchanged `procdemo.c`, `proc_root.c`, and
`proc_peer.c` compile; those mailbox calls currently return `-1`.
Packed names `procdemo`, `proc_root`, `proc_peer`, and PC-only
`jobloop` ship on the ramdisk. `make -C x86 test` includes
`x86/tests/jobs.sh`, which starts `jobloop &`, requires the prompt
to accept `echo` while that child keeps printing `jobloop: tick`,
lists the job, SIGKILLs it through G-Shell `kill PID`, requires
`jobs` to show `done 137` and wait status 137, then after collect
starts two more background jobs and a foreground `jobloop PID`
killer so one leaked slot cannot launch, and requires the final
`jobs` block to match the pre-job baseline. No new SDK call was
added for the merged `kill` built-in.
`make -C x86 test` also includes `x86/tests/scrollback.sh`, which
fills the VGA screen, walks Shift+PageUp until the boot greeting is
visible, requires a 12-row Shift+PageUp to show the earlier
`ls -l /usr/bin` name `orphan`, returns to the live bottom on
Shift+PageDown and on a typed key, requires Backspace to erase that
key, recalls history with Up and with Tab+Up, checks Esc+Up and
Backspace+Up look back one line to the earlier `ls` name, and
checks that gbtop still draws.
`make -C x86 test` also includes `x86/tests/cli.sh`, which saves a
script with the unchanged editor, runs `sh /home/go`, and requires
`echo` with `>` to create `/home/t`, then the exact `sh /home/go`
output `alpha one`, `alpha one`, `beta two`, `2 4 19`. That
exact check is what proves `head -1` and `tail -1` honour `-N`
through SDK `atoi`. The same test then creates `/home/u`, requires
exact `uniq` / `uniq -c` output, `uniq -c` status 2, exact
`Files are identical` and `Differ at byte 1` from `cmp`, exact
`sum /home/t`, exact `strings /motd.txt` motd lines,
`basename /motd.txt`, `dirname /home/t`, and `true` / `false`
statuses 0 / 1. The same test then requires exact
`sdwc /home/t` counts `2 4 19`, exact `sduniq` / `sduniq -c`
lines, exact `sdcmp` identical and differing results, and
exact `sdargs alpha beta` output `3`, `/usr/bin/sdargs`,
`alpha`, `beta`. Unchanged G-Shell `shell_path` resolves
the factory name, so argv[0] is that path, matching Game
Boy G-Shell. The same test then requires `sdcp` usage
`sdcp SRC DST`, exact `Copied.` for `sdcp /motd.txt /home/cp`,
`Destination exists` on a second copy, `Same path` for
`sdcp /home/cp /home/cp`, exact `sdfmt` output
`C -32768 65535 BEEF % !`, and exact `sddata` output `Z`
with status 0. The same test then requires exact `fmtdemo`
output `Value:-3276` then `65535 beef BEEF % !`, exact
`sdstream` output `SDCC stream OK` after `cd /home`, exact
`streamdemo` output `FILE I/O OK`, `readline` `You typed: hello`
after a typed line, and `readline` `EOF` after Ctrl+D.
Portable command-line sources pack from the
generic `CSDK_CLI` Makefile list and compile with
`CSDK_CLI_CFLAGS`, which adds `-Wno-error=sign-compare`,
`-Wno-error=unused-parameter` and
`-Wno-error=misleading-indentation`. See
[PARITY-NOTES.md](PARITY-NOTES.md).

`atoi` follows `c_sdk/runtime.c`: no leading-space skip, stop at
the first non-digit, `unsigned int` result. `exit` and `_exit`
are declared `__attribute__((noreturn))` in `stdlib.h` and
`unistd.h`. Both implementations call the next layer, then loop
forever, so a `main` that ends in `exit` and has no `return` is
valid. That matches Game Boy `exit` (`kexit` / `proc_exit`),
which does not return. `exit` calls `_exit`.
`isspace` matches `c_sdk/sdcc/lib/isspace.c` (space or bytes 9–13).
`strcmp` and `strlen` were already in the string shim. FILE
stdio follows `c_sdk/sdcc/lib/stream.c`: `fopen` modes `r`/`w`/`a`
with optional `b` and `+`, `fread`/`fwrite`/`fgetc`/`fputs`/
`fgets`/`fclose`/`feof`/`ferror`/`clearerr`/`fflush`, and
`stdin`. PC `open` allocates fds 3–7, so the shim keeps five
FILE slots. Host-C `FILE` is an opaque token; unchanged
`streamdemo.c` and `readline.c` treat `FILE` as a pointer.
User links add `--gc-sections` so unused SDK functions stay
out of programs that do not call them. The 320 KiB ramdisk
window ends where VGA scrollback starts at `0x00090000`.
PC-only `display_info` is `int 0x80` call 53. PC-only `input_info`
is call 54. PC-only `store_info` is call 55. Next free PC number
is 61 (56 is `console_size`, 57–59 the graphics canvas, 60
`input_read`).

`void *malloc(unsigned int n)` in `stdlib.h` follows the Game Boy
call (`c_sdk/runtime.c` `malloc`, `kalloc`, `docs/ABI.md` raw
allocation 3033):

- memory is zeroed and handed out in 16-byte steps, each block
  straight after the last one;
- 0 bytes, or more than is left, returns `NULL` and takes nothing;
- there is no `free`: all of it returns when the program exits.

The PC heap is 4,080 bytes, the most one Game Boy call can add (255
steps), so a request of 4,096 bytes or more fails on both editions.
It is BSS in `x86/sdk/lib/stdlib.c`, not a system call. It counts
towards the 64 KiB image limit, and only programs that call `malloc`
carry it. The `Memory` check of `hwtest` tests these rules.

`char` is signed in PC GCC and unsigned on the Game Boy. A shared
source that depends on it needs `-funsigned-char` for its object; the
Makefile sets this for `cblock.o`. `make -C x86 abi-test` compiles and
links unchanged `cfile.c` and `cblock.c`, which are not packed yet
([PARITY-NOTES.md](PARITY-NOTES.md)).

History counts in the tests use the G-Shell reprint line
`\n> command\n` in the serial log, so the readline echo cannot fake a
recall. The screen shows each command once (C-011b).

## Limitations

- Five-slot process table with PIT round-robin, `yield`, and `sleep`.
  Table-full spawn maps to `SPAWN_NODESC` (-3). P3f launches G-Shell on this table.
  x87 floating-point state is not saved across a process switch.
- At most 80 packed names; P3h paths follow the synthesized namespace
  and live CWD. Overlay files live in RAM until a clean shutdown saves them
- Overlay bounds are 128 entries and 1 MiB of file data
- `printf` supports `%`, `%c`, `%s`, `%d`, `%u`, `%x`, and `%X`
- `malloc` has a 4,080-byte heap and no `free`
- No full hosted libc; one two-stage pipe at a time
- FILE stdio is the SDCC stream subset, not a hosted libc
- Argument text reconstructed for `shell_args` is capped at 37 bytes
- Public text stdin remains the kernel line-buffered keyboard path
- Tile apps use the 20×18 Game Boy canvas-mode map on VGA; the live
  console stays native 80×25. QEMU is not ThinkPad validation
- SM83 GBX binaries still do not run natively
- QEMU is not ThinkPad validation
