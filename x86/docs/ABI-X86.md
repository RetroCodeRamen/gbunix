# TanuX PC x86 ABI v0

This is the first public i386 system-call and executable contract for
TanuX PC. It is not the GBC jump table, not SM83 GBX, and not a frozen
1.0 ABI. Call names and the success/error split follow `docs/ABI.md`
where those operations exist. Calling sequence, widths, executable
container, and negative codes are machine-specific.

QEMU success is not ThinkPad validation.

## Gate and registers

| Item | v0 contract |
|---|---|
| Entry | `int 0x80` through a DPL 3 interrupt gate |
| Call number | `EAX` |
| Arguments | `EBX`, `ECX`, `EDX` in that order |
| Result | `EAX` |
| Errors | Negative values; success is `>= 0` |
| Other registers | Restored by the kernel `pusha`/`popa` path |
| Privilege | CPL 3 only, and only while a user context is running |

Vector `0x30` remains the armed P2c/P2f diagnostic gate. New user code
must use `int 0x80`. Diagnostic tests still use `0x30`.

The kernel validates the interrupt frame (user CS/SS, owned EIP/ESP)
before dispatch. An `int 0x80` with no running user context is fatal.
Loaded programs enter ring 3 with IF set so the PIT can preempt at a
user-mode instruction. Diagnostic two-page contexts still enter with
IF clear, matching P2c–P2f. Kernel code is not preempted. Blocking
kernel waits call `sti` while the trap runs in ring 0 so PIT and
keyboard IRQs can complete, and they yield to another runnable
process when one exists. `iret` restores the saved user flags.

## Calls

| EAX | Name | EBX | ECX | EDX | Result |
|---|---|---|---|---|---|
| 1 | `exit` | status | — | — | Does not return |
| 2 | `read` | fd | buf | count | Bytes read; 0 at EOF |
| 3 | `write` | fd | buf | count | Bytes written |
| 4 | `open` | path | — | — | fd `>= 3` |
| 5 | `close` | fd | — | — | 0 |
| 6 | `readdir` | index | namebuf | namelen | Name length; 0 past the end |
| 7 | `getpid` | — | — | — | Current PID |
| 8 | `spawn` | path | argv | foreground | Child PID |
| 9 | `wait` | pid | — | — | Child exit or fault status |
| 10 | `yield` | — | — | — | 0 |
| 11 | `proc_next` | after | — | — | Next held PID, or -1 |
| 12 | `proc_info` | pid | field | — | Field value, or -1 |
| 13 | `proc_kill_gen` | pid | generation | — | 0, or -1 |
| 14 | `console_session` | enable | — | — | 0 |
| 15 | `console_reset` | — | — | — | 0 |
| 16 | `console_readline` | buf | title | flags | Line length |
| 17 | `console_pwd` | — | — | — | 0 after printing the live CWD |
| 18 | `console_list` | path | — | — | 0 after listing that path |
| 19 | `chdir` | path | — | — | 0 for a synthesized directory |
| 20 | `mkdir` | path | — | — | 0 after creating an overlay directory |
| 21 | `unlink` | path | — | — | 0 after hiding or removing a file |
| 22 | `rmdir` | path | — | — | 0 after removing an empty overlay directory |
| 23 | `rename` | old | newname | — | 0 after a same-parent rename |
| 24 | `restore` | path | — | — | 0 after revealing packed bytes; `-EEXIST` if a factory directory's original path is occupied |
| 25 | `init_switch` | mode | path | — | `-EPERM` |
| 26 | `swap_policy` | on | — | — | Previous mode, always 0 |
| 27 | `term_clear` | — | — | — | 0 |
| 28 | `term_cell` | row | col | tile | 0, or `-EINVAL` |
| 29 | `term_refresh` | — | — | — | 0 |
| 30 | `term_key` | — | — | — | GBC button mask |
| 31 | `term_poll` | — | — | — | Rising-edge mask, 0 none |
| 32 | `term_rowcolor` | row | palette | — | 0, or `-EINVAL` |
| 33 | `term_getchar` | block | — | — | Byte, or `-1` if non-blocking and empty |
| 34 | `proc_namechar` | pid | index | — | Name byte, 0 at end, `-1` if not held |
| 35 | `proc_snap` | pid | buf | len | 0 after a 32-byte snapshot, or `-1` |
| 36 | `sleep` | ticks | — | — | 0 after 1–255 PIT ticks |
| 37 | `resolve` | path | — | — | Directory or file ID, or `-1` |
| 38 | `dir_next` | dir | start | entry | Entry ID, `-1` end, `-2` bad directory |
| 39 | `mem_info` | field | — | — | Bank role or 0 |
| 40 | `create` | path | — | — | Writable overlay fd |
| 41 | `openwrite` | path | truncate | — | Writable overlay fd |
| 42 | `seek` | fd | offset | — | 0 |
| 43 | `end` | fd | — | — | 0 after seeking to EOF |
| 44 | `truncate` | fd | — | — | 0 after emptying a writable overlay fd |
| 45 | `canwrite` | path | — | — | 1 writable file, 0 directory or read-only node, `-1` missing |
| 46 | `replace_if` | arg block | — | — | 0, `-1`, `-2`, or `-3` |
| 47 | `stream_bind` | arg block | — | — | 0 after a redirect, a pipe or both; `-EINVAL` if refused |
| 48 | `stream_out` | — | — | — | Borrowed output fd, or `-1` |
| 49 | `spawn_stage` | path | argv | foreground | Child PID; child stays staged until `stream_bind` |
| 50 | `sys_reboot` | — | — | — | Does not return on success; `-EPERM` outside the G-Shell session tree |
| 51 | `sys_poweroff` | — | — | — | Does not return on success; `-EPERM` outside the G-Shell session tree |
| 52 | `proc_signal` | pid | generation | sig | 0 or M4a `-1`..`-4`; catch/pending use pid 0 |
| 53 | `display_info` | field | — | — | Display field value, or `-EINVAL` |
| 54 | `input_info` | field | — | — | Input field value, or `-EINVAL` |
| 55 | `store_info` | field | — | — | Store field value, or `-EINVAL` |
| 56 | `console_size` | field | — | — | Console field value, or `-EINVAL` |
| 57 | `gfx_tiles` | first | count | data | 0 after loading 16-byte tiles |
| 58 | `gfx_row` | y + x·256 + count·65536 | cells | — | 0 after setting canvas cells |
| 59 | `gfx_show` | page | — | — | 0; page 1 shows the canvas, 0 the text screen |
| 60 | `input_read` | mode | event | — | 0 after writing one 10-byte input event |

Next free PC number is 61. `proc_signal` follows `docs/M4A-SIGNALS.md`
at the C boundary: probe 0, SIGINT 2, SIGKILL 9, SIGTERM 15, catch
`0x40`, pending `0x41`. Kernel results are the GBC `SIG_*` codes, not
errno. `proc_kill_gen` stays forced termination with status 143. A
default signal action ends the target with 128+n. Catching records a
pending bit; a second identical caught signal escalates. The kernel
never calls a handler and a pending signal does not wake a blocked
call.

`open` is a read-only descriptor. It resolves a path against the live
CWD or as an absolute path in the synthesized namespace, including
overlay files. `motd.txt` opens from `/`, `/motd.txt` always opens
unless a whiteout hides it, `motd.txt` from `/home` fails, and
`/usr/bin/chello` opens while `/usr/local/bin/chello` does not.
Missing names return `-ENOENT`. `chdir` accepts `/`, `.`, `..`, the
synthesized directories, and overlay directories. A missing path, a
file used as a directory, and a path longer than 37 characters fail
and leave CWD unchanged.

Starting CWD (C-009c, no new call): the kernel sets G-Shell's CWD to
`/home` when it launches the session shell at boot or from kernel-shell
`gsh`, as on the Game Boy. The kernel shell, PID 1 and kernel-shell
`run` children keep `/`; a spawned child copies its parent's CWD.
`console_list` (18) and `dir_next` (38) of `/` return only `home/`,
`usr/`, `etc/`, the factory files `MANUAL.TXT`, `README.TXT` and
`motd.txt`, and overlay children of `/`. Packed programs and fixtures
are listed only under `/usr/bin` (C-006b), matching GBC
`console_list` over GBUFS. Earlier PC builds also printed every
packed program from `console_list("/")`; that retained-test
behaviour is gone.

`create` follows GBC `gb_raw_create`: open an existing overlay file,
copy up a packed file, or create a missing file. `openwrite` follows
GBC `sys_create_mode`: it copies up, optionally truncates, and creates
a missing ordinary file. Writable `open` in the SDK calls `openwrite`.
`open` of a packed file that has no overlay shadow still uses the
ramdisk index; only `overlay_has_file` selects overlay bytes.
`rmdir` and `rename` protect `/` and `/home`. Other empty factory
directories may be removed or renamed; a directory rename rewrites
held CWDs under that path. `replace_if` compares, then installs a new
page chain, so a failed replace keeps the old contents. Writes land
in PMM-owned RAM; a clean shutdown or reboot saves them to the floppy.
See [OVERLAY.md](OVERLAY.md).

`proc_info` returns GBC-shaped fields for any held PID: state `0`
exited, `2` running, `3` ready, `4` blocked on a pipe or still staged,
`5` waiting, `6` sleeping; parent;
generation; exit status; `PROC_CAN_KILL` for a live target the caller
may signal; and `PROC_SIGNALS`. `proc_info(0,field)` returns system
values: idle ticks, capacity 4, held count, table epoch, and a
capped free-byte sample.
Unchanged G-Shell enumerates jobs by walking every held PID with
`proc_next` and then reading `PROC_PARENT`. `proc_namechar` reads the
packed launch basename. `proc_snap` copies pid, parent, GBC-shaped
state (the same codes as `PROC_STATE`),
generation and a 16-byte name into a 32-byte user buffer.
`proc_kill_gen` still accepts the caller's own live child with a
matching generation, a sibling job of a PID-1 child, or any user
process when the caller is itself a direct child of kernel PID 1
(G-Shell, or a program started with kernel-shell `run`).
`proc_kill_gen` ends the target with status 143. `PROC_SIGNALS`
(field 16) returns the live catch and pending byte, or 0 once the
process has exited. If detach or cleanup fails inside a default
signal action, `proc_signal` returns `SIG_DENIED`; GBC has no
matching internal-failure result.

`read(0, buf, count)` is a blocking, line-buffered keyboard read. The
kernel echoes printable input, stops at newline, and includes the
newline in the returned bytes. `read` on a ramdisk fd copies from the
current offset and advances it. `read` on fd 1 or 2 returns `-EBADF`.

`write(1, buf, count)` and `write(2, buf, count)` emit the user bytes
on VGA and COM1 unless `stream_bind` redirected fd 1 to a writable
overlay file. `write` on a read-only ramdisk fd returns `-EROFS`.
`write` on a writable overlay fd copies bytes at the current offset
and extends the file. If the overlay bound stops a write after some
bytes, `write` returns that committed count and advances the
descriptor by the same amount. `write` on fd 0 returns `-EBADF` unless
stdin was redirected to a file.

On a pipe (see `stream_bind` below), `read` waits until at least one byte
is there and returns what is there, up to `count`; it returns 0 once the
writer has ended and the pipe is empty. `write` waits for room until all
bytes are in the pipe. If the reader has ended, `write` does not return:
the process ends with status 141. `read` on descriptor 0 of a first stage
without an input file returns 0 at once.

`readdir` copies the directory name at `index` into `namebuf`,
NUL-terminates it, and returns the name length. `namelen` must be at
least name length plus one. This is the listing call for the packed
ramdisk; it is not GBC `dir_next`.

`display_info` is a PC-only query (C-021, C-039). It re-reads
`/etc/screen.conf` before returning. Fields:
0 native columns (80), 1 native rows (25), 2 Game Boy canvas-mode
width (160), 3 canvas-mode height (144), 4 applied scale (2 or 3),
5 canvas-mode cell columns (20), 6 canvas-mode cell rows (18).
Unknown fields return `-EINVAL`. The 160×144 and 20×18 values are
canvas-mode geometry. The live console stays the native 80×25 VGA
text screen. Scale 2 or 3 applies to the graphics canvas the next time
a program shows it (`gfx_show`). A missing or invalid `/etc/screen.conf` applies
scale 3 and leaves a bad file on disk. The SDK wrapper
`tanux_display_info` returns the field value, or `-1` on failure.

`input_info` is a PC-only query (C-012, C-039). It re-reads
`/etc/input.conf` before returning. Fields:
0 applied set (1 = keyboard), 1 compatibility map (1 = keys still
map onto Game Boy buttons). Unknown fields return `-EINVAL`.
The PC input set is the keyboard. A missing or invalid
`/etc/input.conf` keeps `set=keyboard` and leaves a bad file on
disk. `map=buttons` is the temporary C-012 compatibility layer,
not a key in the config file. Rollback of that map is a later
slice. Shared apps still call `gb_key` and still see Game Boy
button bits. The SDK wrapper `tanux_input_info` returns the field
value, or `-1` on failure.

`store_info` is a PC-only query (C-010d, C-036c, C-039). It re-reads
`/etc/store.conf` before returning. Field 0 is the mode in that file
(1 = `fast`, 2 = `live`). Live mode is not built yet and works as `fast`.
Field 1 is 1 when files differ from the copy saved on the floppy, and 0
otherwise. Unknown fields return `-EINVAL`. A missing
or invalid `/etc/store.conf` applies `fast`, the owner default, and
leaves a bad file on disk. Saving is described in [OVERLAY.md](OVERLAY.md).
The SDK wrapper `tanux_store_info` returns the field value, or `-1`
on failure.

`console_size` backs the shared SDK call
`unsigned int gb_console_size(unsigned int what)` (Game Boy contract
C-041, G-Shell whole-file `cat`, renumbered from the builder C-039). It is a shared call, not PC-only:
the prototype and field numbers match the Game Boy `gbunix.h`.
Fields: 0 `GB_CONSOLE_COLS` (80), 1 `GB_CONSOLE_ROWS` (25),
2 `GB_CONSOLE_KEPT` (400, the VGA scrollback lines including the
live screen, C-032k). Unknown fields return `-EINVAL` from the kernel;
the SDK wrapper asks for field 2 instead, so C programs get the kept
lines, as the Game Boy macro gives. `gbui_text_type` (C-022d) is
library code and adds no call. These are the
live text-console values: console text always lands on the native
VGA text screen, also while a GBC-cell app owns the picture, so the
20×18 canvas-mode grid is never reported here. The Game Boy
reports its own 20-column console.

`gb_key_char` (Game Boy contract C-042) adds no call. The SDK reads
one byte from `term_getchar` (33) without blocking and returns it as
a typed character: printable ASCII, Enter `GB_KEY_ENTER` (13, the
queue holds LF) and Backspace `GB_KEY_BACKSPACE` (8). An empty queue,
Tab and the Ctrl+D byte return `GB_KEY_NONE` (-1); other control bytes
are skipped. While Ctrl or Alt is held, a printable key or Tab that is
not part of a chord queues no byte and sets no button bit (C-042b).
Enter queues no byte then either, but still gives A (C-042c).

`term_key` (30, `gb_key`) also ends its wait on a typed key (C-042b).
Each queued byte is reported once, in typing order, with the button
bits of its own press: Enter gives A, Ctrl+D gives B+Start, and a
letter, Space or an auto-repeat gives 0, which means no button. The
program then calls `gb_key_char`. Buttons that type nothing (Esc,
arrows, a lone Ctrl or Alt tap) are reported in order between them.
While a program owns the tile screen, Backspace queues its byte on
press together with B, so one press is one result; at a text prompt it
still waits for release. `term_poll` (31) still returns only button
edges, and a press it returned is not reported again by `term_key`.

`gfx_tiles`, `gfx_row` and `gfx_show` back the shared SDK calls
`gb_tiles`, `gb_tile_row` and `gb_gfx_show` (`docs/GRAPHICS.md`, C-021).
The canvas is 20×18 cells of 8×8 pixels:

- `gfx_tiles` loads 1–8 tiles; `first` + `count` is at most 256. A tile is
  the Game Boy format: 8 rows of 2 bytes, low colour bit first, left pixel
  in bit 7. Cells on the screen that use the tile change at once.
- `gfx_row` sets 1–20 cells of one row. A cell is two bytes, tile and
  attribute. Attribute bits: 0–2 palette, 3 graphics tile (clear means the
  text font, where 128–255 are reverse video), 5 flip X, 6 flip Y. Bits 4
  and 7 are ignored.
- `gfx_show` 1 switches the screen to 640×480 graphics and draws the
  canvas at the `/etc/screen.conf` scale, centred on cream. `gfx_show` 0
  returns to the text screen, which is as it was plus any text written
  meanwhile. Each is a no-op when already done.
- Tiles and cells stay from one program to the next, as in Game Boy video
  memory, so a program draws everything it shows.
- The text screen also returns when the program that shows the canvas ends
  or is killed, starts a foreground child (`spawn`, below), calls `wait` or
  `term_refresh` (`gb_refresh`), at shutdown and on a fatal kernel error.
- While the canvas shows, keys follow the full-screen rules of
  `term_key`, and Shift scrolling is ignored.
- Errors: `-EINVAL` for a range, `-EFAULT` for a bad pointer, `-EPERM`
  while another program shows the canvas. The SDK returns `-1` for each.

`input_read` backs `gb_input_read` (`docs/INPUT.md`, C-033). It waits for
the next frame, 20 ms after the last one, and lets other programs run
meanwhile. Then it writes one event of ten bytes: source, held, pressed,
released, key, x, y, buttons, button_down, button_up.

- Mode 0 (PAD): source 1 and the C-012 button bits in `held`, `pressed`
  and `released`. The other fields are 0. A key tapped between two frames
  counts as pressed and held once.
- Mode 1 (POINTER): the caller must be showing the canvas, and x, y in the
  event must be on it. Graphics tile 255 shows there as a sprite over the
  cells: colour 0 transparent, 1 ink, 2 cream, 3 amber. `gfx_show` hides
  it. The buttons are 16 primary (A or left), 32 secondary (B or right)
  and 128 menu (Start or middle), from keys and mouse together.
- When the mouse did something since the last event, source is 3 and x, y
  is the place the mouse took the pointer to, starting from the x, y in
  the event. Otherwise source is 1 and x, y come back unchanged. Mouse
  buttons never appear in `held`, `pressed` or `released`.
- Mouse counts are screen pixels: at scale 3, three counts move one canvas
  pixel. The rest is kept for the next event. The pointer stops at the
  canvas edges.
- One event has at most one mouse button change, and x, y is its place, so
  a click is not lost or moved when a program is slow.
- What is held when `gfx_show` 1 opens the canvas counts only after a
  release.
- Mode 2 (TEXT) is not built. Errors use up no input and leave the event
  unchanged: `-EINVAL` for a mode or a place off the canvas, `-EFAULT`
  for a bad pointer, `-EPERM` in mode 1 without the canvas, or in either
  mode while another program shows it. The SDK returns `-1` for each.

`sys_reboot` and `sys_poweroff` enter the single kernel shutdown path
documented in [POWER.md](POWER.md). Both calls are PC-only (C-023).
The Game Boy edition has no matching power-off call. Success never
returns to the caller. Failure is `-EPERM` when the caller is not
G-Shell and is not a descendant of the live G-Shell PID. When the files
could not be saved, the machine keeps running and the call returns
`-ENOSPC` (floppy full), `-EROFS` (write-protected) or `-EIO`; the kernel
has printed the reason. The SDK
wrappers `tanux_reboot` and `tanux_poweroff` translate each failure
to `-1` (C-004b, C-055).

`console_readline` prints up to 37 characters of `title` as the prompt
(20 before 2026-12-24, which cut a C-052 directory after 11
characters). G-Shell's title is `G-Shell  ` plus the current directory;
the kernel drops the `G-Shell` word, so the prompt is `/home> `.
If the caller shows the canvas or owns the tile screen, the call first
returns to the plain text console: the tile screen is cleared, the cursor
shows, and keys typed before are dropped. The caller draws again
afterwards, as `gbtop` and `gbui_prompt` do. GBUI and Desk add no call.

G-Shell prints `> LINE` after each nonempty line it reads. When a
nonempty line is submitted at a `G-Shell` title, `console_readline`
erases `> LINE` from the VGA row and leaves the cursor after `/home`,
so that print completes the prompt in place and the command shows once
(C-011b). It erases only if the row holds exactly the prompt and the
line; otherwise, for example after a background job printed there, it
starts a new line and the command shows twice. Any other title, and
the serial console, always get the new line.

`console_readline` follows GBC cancel semantics: Ctrl+D (B+Start)
returns a negative result and leaves the destination unchanged.
Up/Down at the prompt recall session history and restore the
unfinished draft past the newest line. Alt held with Up/Down is
Select+Up/Down and also recalls history. Esc or Backspace held with
Up/Down is B+Up/Down and scrolls the VGA console one line. At a text
prompt, Backspace deletes on release or the first auto-repeat so a
held Backspace plus arrow can scroll without erasing. If another key
arrives while Backspace is still held, the delayed delete is queued
first. `clear` keeps history. Space types a space. Enter submits the
line. Esc is B and does not submit, and at a PC text prompt Esc does
not delete either. Game Boy readline B deletes the last character;
Backspace is the PC delete key in text entry. Ctrl+C does not cancel
readline. The VGA text console keeps a 400-line bounded
scrollback in conventional RAM at `0x00090000` (see
[ARCHITECTURE.md](ARCHITECTURE.md)). Console writes leave the
interrupt flag unchanged. No new `int 0x80` call was added.

Unknown call numbers return `-ENOSYS`.

## Errors

| Name | Value | Typical cause |
|---|---|---|
| `EPERM` | 1 | Call with no live identity |
| `ENOENT` | 2 | Missing ramdisk name; ramdisk unavailable |
| `EBADF` | 9 | Closed, out-of-range, or wrong-direction fd |
| `ECHILD` | 10 | `wait` of a PID that is not a direct child |
| `EAGAIN` | 11 | Process table full; the SDK returns `SPAWN_NODESC` (-3) |
| `ENOMEM` | 12 | No free page for a spawn image |
| `EFAULT` | 14 | Bad user pointer or length |
| `EIO` | 5 | Overlay copy-up could not read packed bytes |
| `EEXIST` | 17 | Create or rename onto a visible name; restore of a factory directory whose original path is occupied |
| `EBUSY` | 16 | Reuse of a whiteout slot that still has an open descriptor |
| `ENOTDIR` | 20 | `rmdir` of a file |
| `EISDIR` | 21 | Open or unlink of a directory |
| `EINVAL` | 22 | Empty path, extra `spawn` argv entries, or `readdir` buffer too small |
| `EMFILE` | 24 | No free descriptor slot |
| `ENOSPC` | 28 | Overlay entry or data bound reached |
| `EROFS` | 30 | Write or truncate of a read-only ramdisk fd; any change to `/boot` or below it |
| `ENAMETOOLONG` | 36 | Path longer than the call's limit without NUL |
| `ENOSYS` | 38 | Unknown call number |
| `ENOTEMPTY` | 39 | `rmdir` of a directory that still has children |

GBC C calls usually collapse failure to `-1`. A later PC SDK may
translate these values. This kernel returns the specific negative
codes above.

## Pointer and length checks

Every user pointer and length is checked against the calling context's
owned user pages before any copy:

- Page zero and any address below 4096 are rejected.
- Kernel, VGA, boot-map, and other supervisor addresses are rejected.
- Wraparound of `ptr + len` is rejected.
- Lengths above 4096 bytes are rejected as overlong.
- Every 4 KiB page covering the range must be present, user-accessible,
  and owned by the caller.

A rejected pointer returns `-EFAULT` and does not raise a kernel fault.
A NUL-terminated path is walked one validated byte at a time.

The P2c–P3b diagnostics still own two identity-mapped pages. A loaded
i386 program owns the mapped image pages at `0x08000000` and the
16 KiB stack at `0x08010000`.

## Descriptors

The P2f per-identity table is retained and grown to 8 BSS slots:

| fd | Initial role |
|---|---|
| 0 | stdin, console read; a file or pipe after `stream_bind` |
| 1 | stdout, console write; a file or pipe after `stream_bind` |
| 2 | stderr, console write; the pipe for the first stage of a pipeline |
| 3–7 | closed; `open` allocates the lowest free slot |

Descriptors belong to PID 2 and the current generation. Exit or fault
closes every slot before the identity becomes a zombie. The P2f
kernel-internal diagnostic `user_fd_read` still returns EOF so retained
P2f tests keep their transcript. Public `read(0)` is the blocking
keyboard path.

## i386 executable format

The PC container is modeled on the GBC GBX header in `docs/ABI.md`:
magic, ABI byte, architecture tag, payload length, memory size, and
entry offset. It is not SM83 GBX5/GBX6 and is not relocatable in this
slice. All multi-byte fields are little-endian.

| Offset | Size | Field |
|---|---|---|
| 0 | 3 | ASCII `GBX` |
| 3 | 1 | ABI byte, `1` for this i386 container |
| 4 | 1 | Architecture: `0x53` SM83, `0x86` i386 |
| 5 | 1 | Reserved, must be 0 |
| 6 | 2 | Reserved, must be 0 |
| 8 | 4 | Payload length in bytes, 1–65536 |
| 12 | 4 | BSS size in bytes |
| 16 | 4 | Entry offset from the start of the payload |

The file is exactly 20 header bytes plus the payload. Payload plus BSS
must be at most 64 KiB. The entry offset must lie inside the payload.
The payload is a flat image linked at the fixed user base `0x08000000`.
There is no relocation table.

A file whose magic is `GBX` and whose ABI byte is `05` is treated as an
SM83 GBX image and is rejected with `loader: SM83 GBX rejected`. SM83
binaries do not run natively on i386.

`x86/tools/packgbx.py` writes this header around a host-built ELF32
payload. `x86/user/hello.c` and `x86/user/fault.c` are the packed
loader examples. P3d also packs SDK-built `chello`, `echo`, and `cat`.

## Loader and startup

The kernel shell command `run NAME [ARGS]` looks up `NAME` on the
read-only ramdisk and:

1. Validates magic, ABI, architecture, reserved bytes, payload/BSS
   sizes, file length, and entry offset.
2. Allocates PMM pages and maps them user-accessible at `0x08000000`
   for the image and at `0x08010000` for a 16 KiB stack. Identity
   mappings of those physical pages stay supervisor; the program sees
   only the fixed user virtual addresses.
3. Copies the payload, leaves BSS as zeros, and places `argc`/`argv`
   on the user stack. Kernel-shell `run` sets `argv[0]` to the
   ramdisk name. Remaining words come from the shell arguments.
   G-Shell `spawn_fg` copies the `shell_path` result into `argv[0]`,
   so a factory command such as `sdargs` prints `/usr/bin/sdargs`,
   matching Game Boy G-Shell.
4. Runs the image as the existing P2e identity, PID 2, through the
   public `int 0x80` gate.
5. On `exit` or a recovered ring-3 fault, frees every mapped page,
   closes every descriptor, collects the identity, and returns to the
   kernel shell.

The initial user stack, from `ESP` upward, is:

| Offset | Contents |
|---|---|
| 0 | `argc` |
| 4 | `argv[0]` … `argv[argc-1]`, then a NULL pointer |
| higher | NUL-terminated argument strings |

`crt0` calls `main(argc, argv)` and then `exit` with the return value.
The P3d SDK crt0 also saves `argc`/`argv` so `gb_startup_arg` can
rebuild GBC-style argument text for unchanged `echo` and `cat`
sources. See [SDK-X86.md](SDK-X86.md).

## Writable overlay calls (P4b)

`create`, `openwrite`, `seek`, `end`, `truncate`, `canwrite`,
`replace_if`, `mkdir`, `unlink`, `rmdir`, `rename`, and `restore`
implement the GBC raw and namespace calls listed in `docs/ABI.md`.
`replace_if` takes a 20-byte user block of five 32-bit words: path
pointer, data pointer, length, expected pointer, expected length.
`stream_bind` takes a 16-byte block of writer PID, foreground PID,
input fd, and output fd. Writer 0 means one stage. A non-zero writer
makes a pipe: descriptors 1 and 2 of the writer go to descriptor 0 of
the foreground child. Both must be direct children of the caller that
are still staged. The input file goes to the first stage and the output
file to the last; `-1` means none. Everything is checked before anything
changes, so a refused call (`-EINVAL`, in the GBC C wrapper `-1`) leaves
both children staged, and `sh` then kills them. On success both can run.

There is one pipe in the system, 64 bytes, as in `docs/STREAMS.md`. A
second `stream_bind` with a writer is refused until both processes of the
first have ended. Each end belongs to a process, not to a descriptor: it
closes when that process ends, for any reason, which wakes the other one.
`stream_out` returns `-1` for a pipe. A file output is
installed as child fd 1 and as borrowed fd 3, which `stream_out`
returns. Those two descriptors share one overlay offset, so a write,
seek, end, or truncate on either one moves the other. `canwrite` matches GBC: directories return 0. `replace_if`
returns `-1` for an expected length outside `0..224`, `0xffff`, and
`0xfffe`.
The kernel writes those redirects into the READY child's saved
descriptor table and leaves the parent working context loaded.

Seek is an absolute offset at or below EOF. Truncate releases overlay
pages and resets the offset. Overlay IDs start at 112, after packed
IDs `32+index` through the 80-name ramdisk cap. `dir_next` still
returns the packed ID for a packed name after copy-up. `restore` of a
factory directory rebinds the original path only when that name is
free; a reused file or directory, or a colliding child path, returns
`-EEXIST` and leaves the overlay unchanged. After a factory directory
rename, lookup of the original path fails. Overlay names are at most
11 characters. See [OVERLAY.md](OVERLAY.md).

## What this ABI does not yet provide

- Persistence of overlay writes. P4b stores them in RAM only.
- No private address space per process. One loaded image is mapped
  at the fixed user window at a time. The PIT switches that window
  among runnable identities. P3f runs G-Shell on the same table and
  falls back to the kernel shell when G-Shell exits.
- Diagnostic demos still use the two-page identity-mapped window.
- Loaded images are linked at a fixed base; there is no relocation.
- SM83 GBX files are rejected, not interpreted.

## Game Boy terminal and process snapshot (P3i)

The GBC 20×18 terminal is mapped onto the 80×25 VGA text console.
GBC cell `(row, col)` occupies VGA row `row` and columns `col*2` and
`col*2+1`. Palettes 0–7 (`term_rowcolor`) follow the Game Boy
`kernel/color.py` meaning, text colour on a row background, rendered
with the PC palette tokens in `x86/kernel/palette.h` (C-043): 0 ink on
cream, 1 cream on navy, 2 cream on teal, 3 cream on green, 4 ink on
amber, 5 cream on red, 6 border-dark on gray, 7 ink on sky. Tile bit 7
reverses the attribute. No call or argument changed; only the colours
did (`x86/docs/PLATFORM-DIFFERENCES.md`, Palette tokens on the PC).

Drawing and tile keyboard calls require a running user
context and a held identity; `syscall_dispatch` already returns
`-EPERM` without that identity, and the `term_*` handlers check the
same condition. On process exit the kernel leaves tile mode, drains
leftover keys, and clears VGA.

Keyboard mapping, matching GBC buttons:

| PC key | GBC mask |
|---|---|
| Right / Left / Up / Down | `GB_RIGHT` 1, `GB_LEFT` 2, `GB_UP` 4, `GB_DOWN` 8 |
| Enter | `GB_A` 16. At a text prompt Enter still types newline and submits |
| Esc | `GB_B` 32. At a text prompt Esc does not submit and does not delete |
| Backspace | `GB_B` 32 in button apps. At a text prompt Backspace deletes: the delete byte is queued on release or the first auto-repeat, and before a later key if Backspace is still held |
| Lone Ctrl press and release | `GB_START` 128. Ctrl used with another key does not emit Start. Holding Esc or Backspace and then tapping Ctrl is B+Start |
| Lone Alt press and release | `GB_SELECT` 64. Alt held with an arrow is Select plus that D-pad bit. Releasing one Alt while the other Alt is still held keeps Select |
| Space | ordinary space; no button bit |
| Tab | ordinary Tab; no button bit |
| Ctrl+D | `GB_B` 32 and `GB_START` 128 in one `gb_key` result |
| Ctrl+C | SIGINT only; no button bit |
| Ctrl+Alt+Del | reboot through the kernel shutdown path; no button bit |
| Up / Down at the G-Shell prompt | history; not delivered as buttons while readline owns the keyboard |
| Alt held with Up / Down | Select+Up/Down history at the prompt |
| Esc or Backspace held with Up / Down | B+Up/Down; scrolls VGA output one line |
| Shift+PageUp / Shift+PageDown | PC scrollback half a screen; no button bit |
| Shift+Up / Shift+Down | PC scrollback one line; no button bit |
| Esc or Alt held with arrows | the matching GBC chord bits in one `gb_key` result |

`term_key` blocks until a mapped press or a typed key and returns the
held button mask (0 for a typed key with no button, C-042b), matching the GBC raw joypad sample so a held Esc or Alt plus an
arrow is one chord. A lone Ctrl or Alt tap reports Start or Select on
release. `term_poll` returns only the rising-edge mask
when a new press arrived, and 0 when none, matching GBC `poll_key`
(`docs/ABI.md`, `kernel/monitor.py`). Held keys that did not just
go down are not reported by poll. `term_getchar` is a raw keyboard
byte: `block=1` waits, `block=0` returns `-1` when empty. While the
tile map is off, those waits apply Shift-scroll on the VGA console.
Tile mode still discards Shift-scroll. Text `gb_getchar` remains the
line-buffered `read(0)` path. Ctrl+D ends that line; an empty line
is EOF. The PC SDK wrapper `gb_getchar_raw` is `term_getchar` with
`block=1` and does not echo. Packed `pg` uses that wrapper for
Space, Enter, `b` and `q`. No new `int 0x80` number was added.

`resolve` returns 255 for `/`, 1–7 for the synthesized directories
(`/home` 1, `/usr` 2, `/usr/bin` 3, `/usr/local` 4, `/usr/local/bin` 5,
`/etc` 6, `/boot` 7), and `32+index` for a packed file that has not been copied up.
`dir_next` copies a visible name
into 13 bytes, appends `/` for a directory, and follows GBC start
and parent rules: start at 0, then pass the last ID plus one. A
packed name keeps `32+index` in that walk after copy-up. Parent
walk uses `dir=-1` and `start=255` for the live CWD. Visible names
in that 13-byte buffer are at most 12 characters, or 11 plus `/`.

See [SDK-X86.md](SDK-X86.md).

`spawn` copies the path, resolves `/usr/bin/NAME`, a bare packed name,
a CWD-relative name, or an overlay program path, and returns a child
PID. A path with a slash names exactly that file, so `/echo` returns
`-ENOENT` (SDK `-2`) unless a file exists there. The effective overlay file
is the image that runs, after an i386 GBX header check. A whiteout
hides the program. The child inherits the parent CWD and is runnable
at once. `spawn_stage` leaves the child staged until `stream_bind`.
A nonzero EDX (SDK `spawn_fg`; `spawn` passes 0) makes it a foreground
child: if the caller shows the canvas, the text screen returns before the
call does, so the child can show the canvas whichever of the two runs
first. A failed spawn leaves the canvas as it is.
Overlong paths or argv strings are rejected, not truncated. Overlay
`write` commits in 64-byte chunks and returns the committed prefix.
`wait` blocks the parent until that child exits or faults, then
collects the zombie and returns its status. A faulting child returns
255. A parent that exits or faults cancels its live descendants at
once, matching `docs/ABI.md` and `docs/SCHEDULER.md`. `yield`
returns 0 and lets another runnable identity run.
`sleep` accepts 1–255 PIT ticks and returns 0 after the sleeper
wakes. If that sleeper is the only runnable identity, including a
child whose parent is waiting, it resumes on its live kernel stack
and does not reload a stale saved ESP. See [PROCESS.md](PROCESS.md).

See [ARCHITECTURE.md](ARCHITECTURE.md), [SDK-X86.md](SDK-X86.md),
[GSH.md](GSH.md), and the focused checks `make -C x86 loader-test`,
`make -C x86 sdkapps-test`, `make -C x86 spawn-test`,
`make -C x86 gsh-test`, `make -C x86 sched-test`, and
`make -C x86 jobs-test`.

## Scheduling (this slice)

Loaded programs use a PIT-driven round-robin scheduler. The quantum
is 2 PIT ticks at 100 Hz, matching the Game Boy QUANTUM of 2 ticks
(`docs/M2D-PREEMPTION.md`, `docs/M2E-SCHEDULING.md`). The PIT rate
is a PC hardware difference. The timer may switch only when the
interrupted CS is ring 3. A tick that lands in the kernel wakes
sleepers and does not switch. A `SYS_SPAWN` child is runnable at
once (C-017e); the next quantum may dispatch it before the parent
yields.

Each process-table slot keeps a 4 KiB
kernel stack and a saved kernel ESP. A slot that is already current
after an idle wake resumes in place. First entry clears EAX, ECX
and EDX before `iret` so a kernel pointer does not leak to the
program. `PROC_STATE` follows `docs/ABI.md`: 0 exited, 2 running,
3 ready, 4 blocked on a pipe or staged, 5 waiting for a child, 6
sleeping. Inside the kernel, `USER_IDENT_SLEEPING` is 5,
`USER_IDENT_WAITING` is 6 and `USER_IDENT_BLOCKED` is 7; syscall
dispatch maps those to the public codes. The x87 floating-point
registers are not saved on a process switch. The process table
holds 5 identities (4 before 2026-12-25), so that G-Shell, Desk, Files,
Notes and `notesmenu` can run at once; `proc_info(0, PROC_SYS_CAPACITY)`
returns 5. The scheduler walks
`USER_PROC_SLOTS` and can use up to 16 slots when that bound is
raised later. A parent exit or ring-3 fault cancels that parent's
live descendants before the scheduler picks another identity.
This slice adds `proc_signal` and G-Shell job control from
unchanged `gsh.c` (`jobs`, `wait`, `kill`, `COMMAND &`). Unchanged
`gsh.c` has no `fg` or `bg` built-in.
`kill PID` is SIGKILL through `proc_signal`. No new `int 0x80`
number was added for this sync. Next free PC number stays 53.

## C SDK calls used by packed command-line utilities

Unchanged Game Boy ports call existing file syscalls: `open`,
`read`, `write`, `seek`, `close`. `head` and `tail` also call SDK
`atoi`. `wc` calls SDK `isspace`. `uniq`, `cmp`, `basename` and
`dirname` call SDK `strcmp` / `strlen`. `sum` writes the Game Boy
`sum:` error text to fd 2. `false` calls SDK `exit`. Those C calls
are not new `int 0x80` numbers. `atoi` returns `unsigned int` and
follows `c_sdk/runtime.c`. `isspace` matches
`c_sdk/sdcc/lib/isspace.c`. SDK `exit` and `_exit` do not return,
matching `docs/ABI.md` `proc_exit` and the v0 `exit` row above.
`exit` calls `_exit`. `tail` needs a
seekable FILE; stdin is not accepted. `grep`, `head`, `wc` and
`uniq` read stdin when no FILE is given. `uniq -c` / `-d` / `-u`
still require FILE. Packed `sdwc`, `sduniq` and `sdcmp` are the
same unchanged sources as `wc`, `uniq` and `cmp`. Packed
`sdargs` is unchanged `c_sdk/sdcc/args.c`. Those twins use the
same C calls. Packed `sdcp` is unchanged `c_sdk/sdcc/copy.c`
and uses `open`, `read`, `write`, `close`, `strcmp` and
`gb_raw_resolve`. Packed `sdfmt` is unchanged
`c_sdk/sdcc/formattest.c` and uses existing `snprintf`,
`printf`, `strcmp` and `putchar`. Packed `sddata` is unchanged
`c_sdk/sdcc/initialized.c` and uses existing `gb_putc`.
Packed `fmtdemo` is unchanged `c_sdk/examples/fmtdemo.c` and
uses existing `snprintf`, `puts` and `printf`. Packed
`sdstream` is unchanged `c_sdk/sdcc/streamtest.c` and uses
SDK FILE calls `fopen`, `fwrite`, `fread`, `fgetc`, `fclose`,
`feof`, `ferror` and `clearerr`. Packed `streamdemo` is
unchanged `c_sdk/examples/streamdemo.c` and uses the same
FILE calls plus `memcmp`. Packed `readline` is unchanged
`c_sdk/examples/readline.c` and uses `puts`, `fgets`, `stdin`
and `print`. Those FILE calls are SDK shims over existing
`open`, `read`, `write` and `close`. They follow
`c_sdk/sdcc/lib/stream.c`. `fopen` modes are `r`/`w`/`a` with
optional `b` and `+`. A failed open or a descriptor below 3
returns a null `FILE *`. `fgets` keeps the terminating newline.
`stdin` reads the line-buffered keyboard path. No new
`int 0x80` number was added. Redirected
fd 1 is the overlay file installed by `stream_bind`. Next free
PC number is 61. See [SDK-X86.md](SDK-X86.md).

SDK `malloc` has the results of the Game Boy `sys_alloc` (3033,
`docs/ABI.md`) for an ordinary child: zeroed 16-byte steps, `NULL` for
0 bytes or when the rest is too small, no `free`. On the PC it is not
an `int 0x80` call: the heap is 4,080 bytes of the program's own BSS,
so the loader clears it and exit reclaims it.
