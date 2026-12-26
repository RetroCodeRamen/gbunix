# GBUI — native desktop toolkit, alpha 1 (GB/UNIX 0.7.4)

A small GTK-inspired programming contract, not a GTK port. The owner
chose a single full-screen application window, consistent title bars and
menus, and smaller modal dialogs on the 160 x 144 LCD. Desk remains the
native panel/application launcher. It is not a multitasking window
compositor. One foreground terminal owner draws at a time; background
native processes remain cooperative. No kernel framebuffer, toolkit
dispatcher, new syscall or fixed WRAM is introduced.

Graphical contract (C-043, owner, 2026-12-23): GBUI follows the
[TanuX GUI guide](contract/GUI-GUIDE.md) and the owner mockups in
[contract/gui/](contract/gui/). Apps take their content area from Desk,
work full screen at 160 x 144 and in a tile or window, and use palette
tokens rather than raw colours. Where today's GBUI differs, see the
2026-12-23 C-043 audit in
[NOTES-GBC-TO-X86.md](contract/NOTES-GBC-TO-X86.md). Fixed so far:

- Palette tokens. `gfx.h` defines `GFX_PAL_*`, `UI_NORMAL`/`UI_ACTIVE`/
  `UI_PANEL` are defined over them, and GBUI, Desk, Paint and the Files
  helpers pass tokens instead of palette numbers
  ([GRAPHICS.md](GRAPHICS.md#palette-tokens-c-043)).
- Geometry. GBUI computes its rows and columns from `gfx_area`
  ([GRAPHICS.md](GRAPHICS.md#content-area-c-051)), so they follow a larger
  content area on another platform. The area is at least 20 x 18 cells. The
  numbers below are for 20 x 18.

Open: the title row from `gbui_window`. The guide has no inner title bar in
Game Boy mode, but it assumes that Desk's bars stay around the app, which
they do not today. The row stays until the owner decides (contract OQ-14).
Apps must use `gbui_window` and `gbui_close` for it, never draw or test row 0
themselves, and start their content on row 1. A platform with window frames
can then replace those two functions without changing an app.

![Demonstration](screenshots/0.7.4/guidemo.png)
![File tools](screenshots/0.7.4/file-tools-modal.png)

## Development

Include c_sdk/sdcc/gbui.h. Build the independent example with a real
SM83 SDCC toolchain:

    python -m c_sdk.sdcc_build c_sdk/sdcc/guidemo.c guidemo.gbx --sdcc /path/to/sdcc

The build adapter links only the referenced archive modules at D000;
separately compiled code, initialized data and zero static storage must
fit a 4 KiB application bank. A native GBX is not a stand-alone ROM.
Install a compatible GBX into the editable GBUFS namespace or run a
factory application from G-Shell. Source/API compatibility is alpha-only.

The factory guidemo demonstrates the same API as independent third-party
C programs: a menu bar with a disabled item, a modal message and editable
text. See the actual built [example](../c_sdk/sdcc/guidemo.c). The separate
file picker is available to any native program through ui.h without
depending on Desk.

## API contract

- ui_start(): initialize hardware pointer and show the foreground canvas.
  ui_poll() samples the unified input contract and cooperatively yields,
  returning edges, not held buttons. ui_x/ui_y are visible hotspot tile
  coordinates. ui_end() restores text mode. Terminal ownership belongs
  to the existing kernel lifecycle, not a toolkit-global manager.
- gbui_window(title): paint the standard row-0 title (columns 0..13)
  and Close (14..19). Caller must be the active canvas owner and paint
  all content. gbui_close(event) resolves the Close click; B is the
  application's Back/Cancel policy. Closing a desktop app returns to
  its caller, not directly to G-Shell. Desk exits only through System.
- gbui_item: row, col, width, nonzero action ID, enabled, text. Rectangles
  are one tile high; gbui_menu validates and draws clipped/padded labels.
  gbui_action resolves enabled, in-bounds items on a primary-click
  event only; 0 means none. Disabled items cannot invoke their actions.
  IDs are app-owned; no hidden callbacks or dynamic allocation.
- gbui_dialog(title,message,accept,cancel): centred 18 x 7 tile overlay
  (rows 5..11, columns 1..18), title and message clipped. Supply NULL for
  single-button notice. Only modal buttons or B end it; clicks outside
  cannot propagate to underlying controls. 0 accept, 1 cancel, -1 input
  or render failure. Caller must redraw covered content; no saved VRAM
  buffer. ui_notice is a compact standalone one-button equivalent; it
  draws a full window, so OK, B and its title-bar Close all dismiss it.
- gbui_prompt(title,out,max): switches to the existing text-console
  keyboard, so the native joypad keyboard and future external producer
  share the same event contract. Destination must have max+1 bytes;
  1..37 supported. 0 accept, 1 cancel/input EOF, -1 invalid bound or
  oversized input; unchanged destination on cancellation/error. Restart
  and redraw graphics after return. This text-entry modal temporarily
  uses the complete text screen; it is not an in-canvas keyboard.
- ui_label/ui_button/ui_draw/ui_hit: bounded existing controls; use
  gbui_action for menu enablement. ui_pick(start,out) is read-only,
  preserves caller CWD and returns an absolute path (38-byte buffer).
  gbui_browse(start,out) is the Files variant: 2 selects Tools with the
  current resolved item or current folder, 0 selects a file, 1 close,
  -1 error. Pass an absolute start initially; NULL resumes the last
  displayed directory within that process. Cancel/error leave out
  unchanged. The picker is not reentrant; do not invoke two concurrent
  sessions in a process or depend on a saved canvas after another session.
  gbui_status (const char *): optional one-shot status line on the last row
  but one (16) for the next browser/picker listing, cleared by that listing; no modal or
  acknowledgement. Files sets " Saved" after an edit that changed the
  file; the picker's own "Path too long" / "Entry changed" use the same row.
- gbui_text_area (gbui_text, lib/gbui_text.c, 0.7.5 for Notes): a
  multi-line in-canvas text area over the caller's buffer (buf, len,
  max <= 254), screen rows row..row+rows-1, the full width of the area (20
  columns), normal palette.
  Printable ASCII and LF only; a line wraps at that width and LF ends a
  line (taking one blank cell). pos 0..len is the cursor, drawn in
  reverse video; gbui_text_draw scrolls top to keep it visible, then
  blanks and repaints the rows. gbui_text_key applies one D-pad press
  (Left/Right one character, Up/Down one screen line at the nearest
  column; returns 1 if pos moved). gbui_text_insert / gbui_text_backspace
  return 0 after a change, -1 when full / at pos 0. None of them redraws.
  One area per process (static state is far smaller in SDCC than
  pointer access); the caller owns the buffer, file I/O and saving.
- gbui_keys (gbui_picker, lib/gbui_picker.c): an on-screen character
  picker, three centred rows of 20 keys at row..row+2, panel palette. Page 0:
  letters, space, . , ? ! ' - and Enter; page 1: digits and every other
  printable symbol, space and Enter (Enter returns LF and is drawn with
  graphics tile GBUI_ENTER_TILE 252, which the draw uploads). sel is the
  selected key (active palette; reversed too when focus is set).
  gbui_picker_key: Select toggles the page, the D-pad moves sel (no wrap),
  A returns the key's character, anything else 0. The app decides focus
  (Notes: A in the text enters the picker, B leaves it).
- gbui_text_type (lib/gbui_type.c, keyboard first, contract C-042 and
  C-022): applies one gb_key_char() result to gbui_text_area. Printable
  ASCII 32-126 is inserted at pos, GB_KEY_ENTER (13) inserts LF,
  GB_KEY_BACKSPACE (8) deletes the character before pos. Returns 0 after a
  change, -1 otherwise (full, at pos 0, or any other value); no redraw.
  Read gb_key_char() right after gb_key(); when it returns a character,
  give it to gbui_text_type and ignore that press's buttons, otherwise
  use the picker and pad as before. On the Game Boy gb_key_char() is the
  constant -1 until the keyboard dock, so the branch compiles away and
  this file is not linked.
- gbui_prompt and the keyboard (C-042b): the prompt's keyboard path is
  the console readline. It takes typed characters first, with the
  on-screen keyboard as the fallback (PC: the console keyboard readline;
  Game Boy: the joypad translator, and later the dock producer in the
  kernel). gbui_prompt has no key loop of its own, so no press is taken
  before the prompt opens and the 1..37 limit, B+Start cancel and history
  stay in one place.
- gfx.h remains available for artwork/games requiring their own
  foreground canvas; Paint uses the pad for individual pixel editing.
  Raw native programs can continue using kernel graphics/input directly.

Menus and modal layout are explicit tile rectangles, not a dynamic
layout engine. Scrolling lists/picker are bounded; checkboxes, radio
controls, more flexible layout/theme and a configurable association
registry are follow-on toolkit work.

## Notes (graphical text editor)

/usr/bin/notes (sdcc/notes.c) is a full-screen GBUI window: title (file
name, `*` while modified) and Close on row 0, gbui_text_area on rows
1-13, hint/status on row 14, gbui_keys on rows 15-17. It keeps edit's
file rules (200 bytes, printable ASCII + LF, no folders, /rom or devices)
and durable save: gb_replace_if against the bytes last loaded or saved,
so a concurrent change makes the save fail rather than overwrite. Save as
creates a new file only (expected GB_ABSENT). Notes drives the pad with
gb_key, not the pointer; the pointer File menu (Save, Save as, Revert,
Close) and the "Discard changes?" dialog live in the notesmenu helper,
spawned in the foreground over the still-drawn window, because the
pointer toolkit, menu and dialog do not fit beside the editor in one
4 KiB arena (notes loads 4,047 bytes). notesmenu's argument is the mode
('m' menu, 'c' Close) plus '1' when there are unsaved changes; its exit
status is the action (1 Save, 2 Save as, 3 Revert, 4 Close, 0 none); it
asks before Revert/Close with changes. Notes redraws the whole window
after it returns. Exit status matches edit for callers: 0 closed with
nothing unsaved, 2 refused or input failed, 3 closed discarding changes.
Desk Apps > Notes and Files preview (Notes button, fileview status 14)
launch it; edit is unchanged as the G-Shell text editor.

## Files workflow and durability

From Desk choose Places -> Home, or G-Shell 'files /home'. Open selects
a directory or previews a file; Tools (bottom left) acts on the selected
item or on the displayed folder when nothing is selected. File tools
offers New file/New folder/New picture on writable directories; Rename
(same parent), Delete (empty directories only) and Copy (files)
according to the path/type. New picture (row 15) creates a blank
68-byte GBP1 icon ("GBP1" + 64 bytes of 0xFF, the blank Paint starts
from) under the typed name, so it previews as a GBP1 icon with the
Paint button. The Folder/File type label is on row 16.
Text uses the on-screen keyboard; Start submits, B+Start cancels.
Delete is explicitly confirmed; outside clicks are ignored. Folder
creation uses native mkdir; empty files and new pictures use
compare-and-replace with GB_ABSENT, so an existing name is refused
(Failed / Operation refused). A new picture is not inline (more than
47 bytes) and needs one free data block; with none free it fails and
creates no entry.
The file helper re-resolves the named entry and checks its current
identity/type before destructive use, but record IDs are not permanent
generation handles. The kernel still makes all final namespace checks.
Root, home anchor, virtual roots and /rom retain existing protections.
Copy from a readable ROM original is permitted; mutation of /rom is not.

Filecopy prompts for a new absolute destination (37 bytes max, 11-byte
basename), refuses existing targets and any collision with .gbcopy in
the destination parent. It stages a new ordinary file at that name,
checks every read/write, closes both descriptors and publishes by a
journaled same-parent rename. It yields between bounded 128-byte
chunks; the source is a trusted native read stream, not a locked
snapshot. A failed live copy attempts removal of its own stage. Reset
or a refused cleanup can leave .gbcopy, never a partially published
destination. Remove abandoned stages deliberately after inspecting them.
Copy is no overwrite and no automatic deletion; cross-directory move
is not atomic in the current kernel and is not offered in this slice.

Content associations are explicit and bounded: valid-looking GBX
header offers Run (loader validates full executable); writable textual
prefix offers Edit (editor validates full text); writable 68-byte GBP1
icon offers Paint (Paint validates full image and conditionally saves
at that exact path). Binary/virtual/read-only targets disable edit
actions. The standalone Paint command defaults to /home/paint.gfx
but accepts an absolute artwork path. No dynamic associations yet:
File tools › New picture only writes a blank GBP1 icon, which then
matches the fixed GBP1 rule above. It does not register a file type,
an extension or a handler (the name need not end in .gfx).

Files runs as a group leader and reaps fileview/fileops before spawning
editor/Paint/copier/selected app. G-Shell -> Desk -> Files -> helper
still fits four cooperative slots. Native helper statuses 10 Edit,
11 Run, 12 Copy, 13 Paint, 14 Notes are interpreted by Files; the helper
has exited before the action runs. Notes itself runs notesmenu for its
File menu, so G-Shell -> Desk -> Files -> Notes -> notesmenu is five
nested programs (within NDESC 9; that path's memory fit has no PyBoy
test yet). All are ordinary overlayable factory GBX files.

The former rmdir guard rejected all nested live tasks even when none
used the target directory. It now checks active/monitor CWD plus each
other live, initialized saved CWD in bank 6. Unstarted peers are refused;
mapping and interrupt allowance are restored on both paths. Existing
mutation_guard now correctly checks the redirected-output endpoint instead of the unrelated console output position; it rejects background, stream routing, nonforeground
and open descriptors. Empty-directory checks, A8 redo and root/virtual
restrictions are unchanged. This is a narrowly justified kernel fix,
not another kernel-space consolidation phase.

The new catalog reaches the former flag/probe collision at BFFF. Overlay indices 127 onward now spill into BDD6..BDFE (since 0.7.5 notesmenu at index 129 uses BDD8, since C-054 the pager pg at index 130 uses BDD9, and since C-055 reboot and shutdown use BDDA and BDDB, shutdown at index 132 being the last factory entry; the spill rule itself is unchanged); BDFF and BFFF remain reserved for boot and diagnostic probes at byte 511 of data banks. Every probe write boundary is checked on fully allocated SRAM with a live spill flag. **No VFS ID remains before the root sentinel** (measured in the C-055 step): 112 ordinary records + 64 ROM nodes + 69 factory files = TOTAL 245, and the 9 `/rom` view aliases end at `VIEW_TOTAL` = 254, the largest value `kernel/build.py` accepts below ROOT (255). The spill bytes are not the limit (35 of BDD6..BDFE are still free). A 70th factory program needs a namespace change first (for example 16-bit VFS IDs or fewer view aliases), which is a kernel decision and possibly a GBUFS-layout one.

Physical handheld acceptance is still required. See the
[engineering results](GBUI-RESULTS-0.7.4.md).
