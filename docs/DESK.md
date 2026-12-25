# Desk in GB/UNIX 0.7.1

**Current 0.7.4:** See [GBUI and graphical file management](GBUI.md). Places now launches the independent Files picker rather than opening the historical embedded listing. Desk remains a native panel launcher and occupies 3,801 bytes; the prototype screenshots and measurements below are historical.

**Graphical contract (C-043, owner, 2026-12-23):** the [TanuX GUI guide](contract/GUI-GUIDE.md) and the owner mockups in [contract/gui/](contract/gui/) are the goal for Desk and every GUI asset on every platform (Game Boy, Compact and Desktop modes; palette tokens; wallpaper, splash and focus cues). Known GBC differences from it are listed in [NOTES-GBC-TO-X86.md](contract/NOTES-GBC-TO-X86.md) (2026-12-23 C-043 audit); they are not fixed yet, apart from palette tokens: Desk draws with `GFX_PAL_*` tokens (icon accents, navy focus and Desk button, mountain wallpaper and labels, copper failures; [GRAPHICS.md](GRAPHICS.md#palette-tokens-c-043)). The screen looks the same.

![Desk](screenshots/0.7.1/desk.png) ![Programs](screenshots/0.7.1/places.png) ![System](screenshots/0.7.1/system.png)

Type `desk` in G-Shell. Move the arrow with the D-pad and click with A. The top panel organizes commands into Apps, Places and System. The lower panel shows Desk, a Tasks shortcut and the page counter. The panel layout takes inspiration from GNOME 2. The mountain lake, icons and arrow use original GBC patterns.

**To leave Desk, click System, release A, move to Exit to shell and click again.** B closes the current menu or window. On the bare desktop B has no effect. Holding A while moving onto Exit cannot activate the command. Start opens Apps. There is no keyboard shortcut for an ordinary exit.

- Apps and the desktop icons launch Paint, Notes and Tasks as foreground programs. Each child retains its own controls. Desk restores the desktop and pointer after the child returns.
- Places reads /home, /usr/bin and /proc. Each page lists up to nine entries. Click More to advance. Click X or press B to close. Browsing is read-only.
- System contains Task Manager, About Desk and Exit to shell. The last action returns to the launching environment. G-Shell remains the default boot environment.

## Page counter and layout (2026-12-25, C-034, C-051)

**Counter.** The guide's lower panel ends in a page counter (`2/4` in the mockup). Desk used to show the number of live processes there. It now shows `1/1`: Desk has one page, because an app replaces it on the whole screen and there are no workspaces. The counter uses the last three columns (17–19). A notice such as `Picture not saved` fills the 17 columns before it, so the counter stays visible.

**Layout.** Desk takes its size from `gfx_area`. The lower panel is the last row, the panel edges are the rows next to the two panels, and the About card is centred across the screen. The menus, the icon column and the Tasks shortcut keep their distance from the left edge. In an area larger than 20 × 18 cells the wallpaper repeats its last column and row. Rows are drawn in pieces of at most 20 cells, because a buffer cannot take its size from `gfx_area`. Apart from the counter, the Game Boy screen is unchanged.

| Desk | Before | After |
|---|---:|---:|
| GBX file, bytes | 4,412 | 4,314 |
| Arena (`mem_len` of 4,096), bytes | 4,033 | 3,933 |

`edit` (4,031) and `termdemo` (921), which use `curses.h`, keep their sizes. The ROM stays 256 KiB for both cartridge profiles. Test: `tests/test_desk_panels_pyboy.py`.

## Engineering

The [pointer API](GRAPHICS.md) uses a hardware sprite so moving the arrow leaves the wallpaper intact. A direction starts at one pixel per axis per sample, advances to two after eight held samples and to three after twenty. A direction change resets acceleration. Clicking uses the visible arrow tip. The kernel validates ownership and coordinates. Desk handles hit testing, button edges, movement and cooperative yields.

The first prototype reversed vertical motion. The corrected mapping and edge clamps are exercised by the PyBoy checks. The first linked layout exceeded the one-bank application limit. Generating icon positions directly in the wallpaper map and uploading fixed eight-tile batches kept Desk within the same bank. Desk has very little space for additional code or data. Larger file-management features should use a separate executable.

| Resource | 0.7.0 | 0.7.1 |
|---|---:|---:|
| ROM / WRAM / VRAM, KiB | 256 / 32 / 16 | 256 / 32 / 16 |
| Fixed ROM free, bytes | 1,845 | 1,796 |
| Mapped resident ROM free | 2,230 | 2,137 |
| Resident total free | 4,075 | 3,933 |
| Service bank free | 12,862 | 12,862 |
| Desk GBX bytes | 3,109 | 3,987 |
| Factory payload bytes | 116,668 | 117,546 |
| Public calls / applications | 92 / 57 | 93 / 57 |
| Adversarial stack, harness / PyBoy | 218 / 216 | 218 / 216 |

No fixed WRAM was added. The existing 256-byte stack retains a four-byte guard, six-byte interrupt allowance and 246-byte ordinary budget. The graphics benchmark sampled 57 bytes in PyBoy. Sampled depths are observations, not hard upper bounds.

## Measurements

Three PyBoy trials agreed on each frame count. Desk now uses a pointer sample as its input boundary. Paint still uses its ordinary key poll. Frames include the initial event and the next input-ready frame. Pointer travel and typing are excluded. The two shell-return measurements cover only the final button action. Opening System is a separate step.

| Action | Old instructions | New instructions | Old frames | New frames |
|---|---:|---:|---:|---:|
| Open Desk | 116,719 | 124,507 | 20 | 21 |
| One pointer step | — | 926 | — | 2 |
| Open Paint | 117,040 | 116,905 | 19 | 18 |
| Draw a pixel | 2,523 | 2,523 | 3 | 3 |
| Save and return to Desk | 62,548 | 58,184 | 14 | 13 |
| Open System | — | 40,646 | — | 8 |
| Final exit action | 14,663 | 14,514 | 5 | 5 |

An ordinary pointer step or opening System copied zero snapshot bytes. Launching Paint saved 33 bytes and returning restored 33, up from 25 each way. Desk launch and exit retained 37 bytes each way. Boot stayed at 84 frames, listing /usr/bin at a median 17 and GBTop first draw at 19. The maintenance harness reported identical instruction counts for the paired shell commands.

[Graphics timings](benchmarks/graphics-0.7.1.json) · [Previous timings](benchmarks/graphics-0.7.0.json) · [Instructions](benchmarks/maintenance-0.7.1-instructions.json) · [Frames](benchmarks/maintenance-0.7.1-frames.json) · [Stack inventory](benchmarks/stack-0.7.1-sdcc.json) · [Save trials](benchmarks/qualification-0.7.1.json)

## Validation and remaining work

All 72 modules and 13 integrated diagnostic checks passed. Both cartridge profiles exercised diagonal movement, edge limits, directory pagination, dismissal, held clicks, child launches, paint reload and deliberate exit. An additional 24 PyBoy cold-save cycles passed. The clean build matched all 57 programs, the hook, two ROMs, four saves, the hardware package and generated metadata.

Test pointer visibility, fast movement, menu clicks, application return and persistence on [physical hardware](HARDWARE-QUALIFICATION.md). The pre-graphics hardware pass did not exercise Desk. Short button presses during a long synchronous redraw may be missed. A moving pointer is clipped at the right and bottom edges. The system supports one foreground canvas and has no general window compositor.

### Planned direction

The [agreed design direction](DESIGN-DIRECTION.md) preserves the original panel-based desktop inspired by GNOME 2, the D-pad mouse and the two-step menu exit. Introduce shared input events before further controls. Prefer lightweight modal dialogs, reusable UI controls and a separate native file picker/manager and full-screen applications instead of general multiwindow compositing. The current release and measurements above are unchanged.
