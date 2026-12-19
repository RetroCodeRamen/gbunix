# Desktop pivot — GB/UNIX 0.7.3

![Desk](screenshots/0.7.3/desk.png) ![Files](screenshots/0.7.3/files.png) ![Preview](screenshots/0.7.3/file-preview.png)

The original panel desktop is inspired by the GNOME 2 era, with a
20 x 18 tile screen and one native foreground canvas. G-Shell remains
the boot shell. This slice pivots from infrastructure consolidation
into graphical applications. Future kernel improvements are welcome
when measurements, bugs or feature requirements justify them.

## Using Files

From G-Shell, type `desk`; click Places and choose Home, Programs or
Processes. Alternatively run `files` (defaults to /home) or
`files /rom/usr/bin`. D-pad moves the hardware arrow; A clicks.
Select a row, then Open to enter a directory (slash suffix) or inspect
a file. Up/B, Home and Root navigate without changing the invoking
shell's CWD. Prev/Next show nine entries at a time and Refresh restarts
enumeration. Close or Cancel returns to the invoking program.

The preview displays up to 160 bytes (eleven rows; controls except
newline appear as dots); a long path label starts with <. A GBX 4
header offers Run; a writable apparently textual file offers Edit.
Picking or viewing never modifies a file. Edit invokes the ordinary
native editor, which validates the complete file and uses conditional
atomic save. It refuses binary, over-200-byte, virtual-device and
nonwritable files. Run uses the native loader, not a shell interpreter.
An invalid executable or exhausted slot produces an error notice.
Viewing an original under /rom is read-only; canonical paths retain
all overlay edit, publish, restore and factory reset functionality.
File creation, removal and rename remain available via existing tools.
After an action, the browser refreshes from the first page of the
directory. Closing Files from Desk returns to Desk, not G-Shell.
A bare desktop B press does not exit; choose System then Exit to shell.

## Native controls and picker SDK

Include [ui.h](../c_sdk/sdcc/ui.h). SDCC links only referenced archive
modules; no new syscall or fixed WRAM is required.

- ui_label: clipped and padded label; validates coordinates, width and
  palette before touching VRAM; adjacent cells unchanged.
- ui_button: enabled/disabled appearance; the application must also
  enforce enabled state at its action handler.
- ui_control/ui_draw: bounded table-based rows and buttons, stops on
  first draw failure. No allocation or overlapping windows.
- ui_start/ui_poll/ui_hit/ui_end: shared pointer, frame snapshot,
  cooperative yield, tile hit test of actual visible hotspot and canvas
  teardown. No second input history or asynchronous callback.
- ui_notice: one-button full-screen message with B dismissal.
- ui_pick: full-screen selector returning a path without opening,
  writing or executing a file.

Example independent native application:

```c
#include "ui.h"
#include "gbunix.h"
static char path[38];
int main(void) {
    int result=ui_pick("/home",path);
    if(result==0) gb_puts(path);
    return result<0?1:0;
}
```

Start is an absolute directory, at most 37 bytes. Destination capacity
is 38 bytes including NUL. A successful selection returns 0; Cancel
returns 1; invalid initial syntax or input error returns -1. On
Cancel/error the destination is unchanged. Unavailable directories
can be left with Up/Home/Root. The caller redraws its own UI after
return; there is no preserved framebuffer. Selection is by current
absolute name, re-resolved and type-checked before returning, not a
stale directory ID. Revalidate again at point of use: native code
is trusted. Paths beyond the launch-argument limit are rejected before
copying. The picker is read-only and does not change CWD.

## Independent processes

Desk no longer keeps the directory viewer inside its executable.
`files` is a native group-capable executable and owns the picker;
`fileview` is an independently linked preview/action helper (exit 0 =
back, 10 = edit, 11 = run). Files waits for and reaps the helper before
launching the chosen editor or executable. G-Shell (PID 1) -> Desk
(2) -> Files (3) -> fileview/edit/selected program (4) needs no fifth
process. A missing slot is an ordinary launch failure; no new kernel
scheduling or fixed WRAM is needed. fileview is intended as a helper;
direct invocation views and reports the action as an exit code.
Each child owns a native bank. The system loader, editor and filesystem
retain existing safety contracts. There is no general compositor.

The combined browser and preview prototype exceeded the one-bank
application limit. The split fits, keeps Desk smaller, and supplies
reusable independently linked controls. The new archive entries are
appended after install; canonical factory executable IDs are retained,
/rom synthetic IDs move with the archive count. Use fresh matching
saves during alpha.

## Validation

Native PyBoy tests exercise real joypad navigation, row selection,
click release/hold, forward/back pages, directory traversal including
/rom, disabled actions, editing and save, nested executable launch,
four-slot reuse, failure dialog, path-length rejection, return to Desk,
and deliberate menu exit. An independently compiled C client checks
clipping and invalid rectangles, selects a file and verifies the
absolute path, verifies unchanged output on cancellation, and tests
invalid-path errors. Both 32 and 128 KiB profiles run the tests.
See [measured release results](DESKTOP-RESULTS-0.7.3.md) for exact resource and timing results.
Physical handheld validation remains open.
