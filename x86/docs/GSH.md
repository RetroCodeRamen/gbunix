# TanuX PC P3f G-Shell on the read-only ramdisk

This note documents the first PC launch of unchanged `c_sdk/sdcc/gsh.c`.
It sits on the P3b `int 0x80` ABI, the P3c loader, the P3d SDK, the
P3e process table, and the PIT scheduler. It is not a writable
filesystem and not ThinkPad validation.

QEMU success is not hardware validation. No physical disk is written.

## Goal

Build the unchanged G-Shell source for i386 with the `x86/sdk` shims,
pack it as ramdisk name `gsh`, and run it as PID 2 after boot
diagnostics. If `gsh` is missing, fails to load, faults, or exits, the
kernel prints why and falls back to the retained interactive kernel
shell. Kernel-shell `gsh` relaunches `/usr/bin/gsh` on that same
loader path. After fallback the kernel prints
`Type gsh to return to G-Shell, or shutdown / reboot.`

Owner approval on 2026-12-22 permits a public x86 system-call
interface, an i386 program loader, and a read-only filesystem toward
running G-Shell on the PC build.

## Boot path

After the retained P2c–P3b diagnostics:

1. The kernel prints `gsh: boot PID 2`.
2. If the ramdisk is unavailable, it prints `gsh: ramdisk unavailable`
   and `gsh: fallback to kernel shell`.
3. If the packed name `gsh` is absent, it prints `gsh: missing` and the
   same fallback line.
4. If the i386 image cannot be mapped or does not become PID 2, it
   prints `gsh: load failed` and falls back.
5. Otherwise it runs G-Shell. On `exit` it prints `gsh: exit status N`.
   On a recovered ring-3 fault it prints `gsh: faulted`. Then it prints
   `gsh: fallback to kernel shell` and enters `shell_run`.

Kernel-shell `gsh` uses that same loader path. It prints `gsh: relaunch`
instead of `gsh: boot PID 2`, and it keeps the same `gsh:` failure
messages. After that relaunched G-Shell exits, the kernel again prints
`Type gsh to return to G-Shell, or shutdown / reboot.`

PID 1 remains the kernel session. Diagnostic identities used during boot
are collected before G-Shell starts, so the first loaded program receives
PID 2.

## Console and path surface

G-Shell talks to a text console, not the GBC 20×18 tile UI.

| G-Shell call | PC behavior |
|---|---|
| `gb_console_session` | Records that a root console session is active |
| `gb_console_readline` | Prints the title as an inline prompt. A leading `G-Shell` word and the spaces after it are dropped, then the remainder is printed followed by `> `. An empty remainder prints just `> `. Reads at most 37 characters and returns the length. Up/Down recall 32 nonempty history lines and restore the unfinished draft past the newest. Alt held with Up/Down also recalls history. Esc or Backspace held with Up/Down scrolls VGA output. Space types a space. Enter submits; at a `G-Shell` title a nonempty line is then erased from the VGA row up to the directory, so that G-Shell's own `> LINE` completes the prompt in place (C-011b). Esc is B and does not submit; at this text prompt Esc also does not delete. Backspace alone deletes on release or the first auto-repeat; a later key queues that delayed delete first. `clear` keeps history. Ctrl+D cancels, returns a negative result, and G-Shell exits. Ctrl+C is SIGINT only and does not close the prompt |
| `gb_console_reset` | Clears VGA and writes a serial newline |
| `gb_console_pwd` | Prints the live CWD; G-Shell starts in `/home` (C-009c) |
| `gb_console_list` | No longer used by G-Shell: `ls` runs `/usr/bin/ls` (C-053). Still lists the live CWD or the given path. Directories print a trailing `/`, matching GBC `console_list`. `/` lists no packed programs; they appear under `/usr/bin` (C-006b) |
| `gb_raw_open` / `read` / `close` | Path-accurate read-only files against the live CWD |
| `gb_raw_resolve` | Path-accurate resolve ID; empty `/usr/local/bin/NAME` misses |
| `spawn` / `spawn_fg` / `waitpid` | Overlay-aware launch of the effective path; child inherits parent CWD |
| `chdir` | `/`, `.`, `..`, and synthesized directories |
| `rename`, `unlink`, `rmdir`, `mkdir`, `restore` | Operate on the P4b RAM overlay; packed files whiteout on unlink. Unchanged `gsh.c` has no `mv` builtin; `rename PATH NAME` is the same-directory move |
| `\|` pipeline | Forwarded to `/usr/bin/sh`, which stages both programs and joins them with `stream_bind`; see [ABI-X86.md](ABI-X86.md) |
| `gb_init_switch` | Returns failure; G-Shell then prints `Restart denied` |
| `proc_swap_policy` | Always reports automatic backing off |

The visible prompt is the current directory and `> `: `/home> `,
`/> `, `/etc> ` (C-052). Unchanged `gsh.c` passes the title
`G-Shell  ` plus that directory, at most 37 cells, and the PC readline
path drops the leading `G-Shell` label. The kernel accepts all 37
cells, so 28 directory characters show whole; `gsh.c` shows a longer
one as `...` and its last 25. `ls` and `cat` run `/usr/bin/ls` and
`/usr/bin/cat`, so `ls` prints columns at `gb_console_size` (80) and
`cat` prints the whole file (C-041, C-053). G-Shell itself still prints `G-Shell ready.` and
`help / exit` before the first readline, and `G-Shell closed.` on exit.

`echo` remains a G-Shell builtin. The focused test starts the packed
`echo` program with `/usr/bin/echo TEXT` so the command is a child
process. `/echo TEXT` names no file and prints `Command not found`.
`chello` is not a builtin and runs as a child.

## Build

`make -C x86` copies `c_sdk/sdcc/gsh.c` to `x86/build/apps/gsh.c` and
compiles that copy with `-I x86/sdk/include`. Copying is required so
quoted includes resolve to the i386 shims instead of the SM83 headers
beside the original source. `c_sdk/` is not edited.

The packed image uses the P3c i386 GBX container. Payload plus BSS must
still fit in 64 KiB. The packed-file cap is 80 names and 320 KiB.

## Checks

`make -C x86 test` includes `x86/tests/gsh.sh`. That focused QEMU test
boots the floppy image and uses `x86/tests/inject-keys.py` to drive:

- the G-Shell prompt, `/home> ` and then `/> ` after `cd /`
- `ls` in `/home` (`(empty)`) and `/`, in the exact column layout
  (`x86/tests/gsh_expect.py`)
- `cat motd.txt`
- `/usr/bin/echo child-echo` and `chello` as child programs
- an unknown command reporting `Command not found`
- `rm motd.txt`, which whiteouts the packed file, then `ls` that
  hides `motd.txt`, then `restore motd.txt` that reveals it again
- `exit` returning to the kernel shell
- packed `reboot` and `shutdown` are visible to `ls /usr/bin`; the
  focused power test drives those commands, Up/Down history, `clear`
  keeping history, Ctrl+C leaving the session, and Ctrl+D closing
  G-Shell. The focused scrollback test fills the screen, walks
  Shift+PageUp until the boot greeting is visible, a 12-row
  Shift+PageUp shows the earlier `ls -l /usr/bin` name `orphan`,
  Shift+PageDown and a key return to the bottom, Backspace erases
  a typed character, Up and Tab+Up recall a command by counting
  G-Shell reprints, Esc+Up looks back one line to the earlier
  `ls` name, and gbtop still draws

The boot syscall demo already writes `motd.txt` to the console, and
G-Shell readline echoes each typed command on serial. The focused test therefore
matches `cat` and child `echo` results only in the serial text after
those commands. The child must print `child-echo` as its own line, which
the typed command and the `> /usr/bin/echo child-echo` reprint do not
produce.
`inject-keys.py verify-gsh` repeats the same post-command slices on the
saved log after QEMU stops.

Retained kernel-shell tests first leave G-Shell with `exit`, then run
their original commands. `version` may report `TanuX PC P3h`.

Independent coordinator measurement is still required before RESULTS.md
may record P3f PASS.

## Limitations

- Packed ramdisk with a synthesized directory view and a RAM overlay; see [NS.md](NS.md) and [OVERLAY.md](OVERLAY.md)
- `/home` starts empty on a new floppy; overlay writes are saved only at
  a clean shutdown or reboot
- `/etc` holds packed `input.conf`, `screen.conf` and `store.conf`.
  `input` reports the keyboard set. `screen` reports the applied
  scale. `store` reports the applied floppy mode
- One mapped user window; the PIT switches among runnable children.
  `cmd &` prints `N started`, and the child can run while G-Shell
  waits for the next key. `jobs` lists those children as `running`,
  `swapped`, or `done STATUS`, with `pending` when a caught signal
  is waiting. Unchanged `gsh.c` has `kill` and no `fg` or `bg`.
  A pipeline cannot run in the background (`Foreground only`).
- `jobs` / `wait` / `kill` / `proc_kill_gen` follow the Game Boy job
  surface in this `gsh.c`. `proc_kill_gen` reports 143. SIGKILL
  reports 137. Packed PC-only `jobloop` is the focused looping
  child. The looping child prints `jobloop: live`, then
  `jobloop: tick` while it runs. The focused check is
  `make -C x86 jobs-test`: `kill PID` after `jobloop &`, wait
  status 137, then after collect two background jobs plus a
  `jobloop PID` killer so one leaked identity cannot launch, and
  the final `jobs` block matching the baseline
- Unchanged G-Shell enumerates held PIDs with `proc_next` and then
  queries `PROC_PARENT`, so `proc_info` currently answers for any held
  PID rather than only the caller's children
- The screen shows a submitted command once (C-011b). Serial cannot
  erase, so its log has the typed line and then G-Shell's `> line`. If
  a background job printed into the prompt line, the screen shows the
  command twice too. Characters past 37 are dropped
- With all five identities held, a launch prints `Process table full`,
  status 2 (C-004b, C-016c)
- Automatic swap and init restart stay denied. `restore` reveals a
  whiteout or copied-up packed path
- Five held identities; one mapped user window
- SM83 GBX binaries still do not run natively
- QEMU is not ThinkPad validation
