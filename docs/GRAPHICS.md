# Native tile graphics in GB/UNIX 0.7.1

**Current 0.7.4:** See [GBUI and graphical file management](GBUI.md). Places now launches the independent Files picker rather than opening the historical embedded listing. Desk remains a native panel launcher and occupies 3,801 bytes; the prototype screenshots and measurements below are historical.

![Desk on the CGB LCD](screenshots/0.7.1/desk.png) ![Paint on the CGB LCD](screenshots/0.7.1/paint.png)

G-Shell remains the boot shell. Type `desk` to open the launcher or `paint` to edit a 16 × 16 icon directly. Both run from the factory filesystem with an ordinary new save. See the [manual](USER-MANUAL.md) and [measurements](DESK.md).

## Design

The 160 × 144 display fits 20 × 18 hardware tiles. A complete two-bit framebuffer would need 5,760 bytes and a different presentation strategy for 360 unique tiles. Here a program can reference 256 custom 8 × 8 patterns plus the resident character set. Repeated patterns, horizontal and vertical reflection and eight existing palettes keep the UI small. A program can update individual cells or replace the pattern shared by many cells.

| Video memory | Bank 0 | Bank 1 |
|---|---|---|
| 8000–8FFF | System font | 256 graphics patterns |
| 9800–9BFF | Console map | Console attributes |
| 9C00–9FFF | Graphics map | Graphics attributes |

Addresses are hexadecimal. Each map has a 32-cell stride. Only the visible rectangle of the second map is writable through the graphics interface. No fixed WRAM buffers or new workspace leases are required.

## Writing a program

Include [gfx.h](../c_sdk/sdcc/gfx.h). Use the standard [SDCC build](../c_sdk/README.md). The shared C routines link into standalone GBX files on demand. The kernel has no knowledge of launcher entries or icon editor files.

```c
#include "gfx.h"

int main(void) {
    if (ui_fill(0,0,20,18,' ',1)) return 1;
    if (ui_text(8,4,"Hello, tiles",1)) return 1;
    if (gb_gfx_show(GFX_CANVAS)) return 1;
    gb_key();
    return gb_gfx_show(GFX_TEXT);
}
```

Use static buffers for tiles and rows. A source on the shared stack fails address validation. The four SDCC call 0 functions take 16-bit arguments. They return -1 on error. The first three return zero on success. The pointer call returns the held button mask.

| Slot | Function | Contract |
|---|---|---|
| 310B | gb_tiles(first, count, data) | Upload 1–8 consecutive tiles. Each tile takes 16 bytes, two planes per line, low bit first, left pixel in bit 7. The last index must be at most 255. |
| 310E | gb_tile_row(y, x, count, cells) | Set 1–20 cells within one row. Zero-based y < 18, x < 20 and x + count ≤ 20. Each cell has a tile byte followed by its attribute. |
| 3111 | gb_gfx_show(page) | Select 0 for text or 1 for graphics. The LCD must be enabled. The call waits for lines 144–152 before selecting the map. This also hides the pointer. |
| 3114 | gb_pointer(x, y) | Show an 8 × 8 sprite with its upper left corner at the given pixel, then sample the held buttons. Requires an active canvas, x < 160 and y < 144. |

The kernel checks each complete transfer within D000–DFFF before writing. The attribute mask 6F keeps palette bits 0–2, bank bit 3 and flip bits 5–6. A clear bank bit selects the font. Use GFX_TILE for custom graphics. The library provides batched uploads, fills, labels, 2 × 2 icons and 16 × 16 planar pixel access. A sequence of calls is not transactional.

## Palette tokens (C-043)

Apps select colours by token, not by palette number ([GUI guide](contract/GUI-GUIDE.md) §3, rule 3). The tokens are macros in `c_sdk/sdcc/gfx.h`. Use them wherever a palette goes: `ui_label`/`ui_text`/`ui_fill`, `gfx_cell.attr` (`GFX_TILE|token` for graphics tiles), `ui_icon`, `gb_rowcolor` and `gb_cellcolor`. `ui.h`'s roles are defined over them: `UI_NORMAL` and `UI_DISABLED` are cream, `UI_ACTIVE` is navy and `UI_PANEL` is mountain. A token names a four-colour palette. Colour 0 is its field and colour 3 its text. The values belong to each platform. On the GBC they are `kernel/color.py` `PALETTES`, unchanged by this step:

| Token | GBC palette | Field, text (BGR555) | Guide value it renders | Used for |
|---|---|---|---|---|
| `GFX_PAL_CREAM` | 0 | `77FF`, `0C83`; colours 1–2 `4ED5`, `2529` | cream `#F3EEDB`, ink `#1D3A32`; border-light / border-dark | window bodies, menu titles, leaf and panel edges |
| `GFX_PAL_NAVY` | 1 | `24A3`, `7FFF` | navy `#0B3F56` (darker GBC pill rendition) | focus, active pills, Desk button, title rows, Paint canvas tones |
| `GFX_PAL_MOUNTAIN` | 2 | `3500`, `7FFF` | navy (the guide's "mountain") | wallpaper, icon labels, panel strips |
| `GFX_PAL_ACCENT_PAINT` | 4 | `0DFF`, `0806` | accent-paint `#F27D16` | Paint icon, Paint menu footer |
| `GFX_PAL_ACCENT_TASKS` | 5 | `10B2`, `7FFF` | accent-tasks `#9A3423` | Tasks icon |
| `GFX_PAL_ACCENT_NOTES` | = MOUNTAIN | | accent-notes `#0B3F56` | Notes icon |
| `GFX_PAL_COPPER` | = ACCENT_TASKS | | copper `#A55B2A` (no own GBC palette) | failure status, About X |

Each GBC field colour is nearer to its token's guide value than to any other guide token. The one exception is copper, which shares the tasks red: with accent-tasks set aside, it is nearest copper. `tests/test_palette_tokens_pyboy.py` checks this and the live Desk attributes. Palettes 3 (green), 6 (gray) and 7 (blue) have no token. Only the handheld diagnostics `hwtest` and `storcheck` use them.

## Content area (C-051)

A GUI app draws in the content area that Desk gives it ([GUI guide](contract/GUI-GUIDE.md), contract C-043). It asks for the area's size with `gfx_area(what)` in `gfx.h` instead of writing 160, 144, 20 or 18:

| `what` | Meaning | GBC value |
|---|---|---:|
| `GFX_AREA_W` | width in pixels | 160 |
| `GFX_AREA_H` | height in pixels | 144 |
| `GFX_AREA_COLS` | width in 8 × 8 cells | 20 |
| `GFX_AREA_ROWS` | height in cells | 18 |

The origin is the area's cell (0,0). On the GBC (Game Boy mode) the area is always the whole canvas. `gfx_area` is a constant expression there and costs no code. A larger screen can return a tile or window size. `mouse.h` keeps the pointer inside 0 to W−1 × 0 to H−1, and `ui_start` puts it at the centre (80, 72 on the GBC). Desk writes its hit boxes in cells (`PX(c)` = 8·c), so they follow the drawn layout. GBUI computes its title row, dialog, notice, status line, text area and character picker from `gfx_area` (C-022), and Notes its rows. Desk computes its panels, wallpaper and About card from it ([Desk](DESK.md)). `curses.h` draws on the text screen, so its `LINES` and `COLS` come from `gb_console_size` instead. Still fixed at 20 × 18: the list part of the file picker, and the content rows of `fileview`, `fileops`, `filecopy` and `guidemo`. On another platform `gfx_area` can be a function, so do not use it in an array size, a static initializer or `#if`. Tests: `tests/test_content_area_pyboy.py`; `tests/test_gbui_area_pyboy.py`, which also runs GBUI in a 30 × 24 area; and `tests/test_desk_panels_pyboy.py`, which also runs Desk in a 26 × 20 area.

## Ownership and timing

Only the active terminal owner can issue graphics calls. A foreground launch, owner exit, application return or stack recovery selects the text map. A terminal refresh does so after checking ownership. Legacy raw text blits update the text map without changing the displayed page. The shared canvas is neither private nor saved with a task. Rebuild the entire visible map and referenced patterns before showing it after an ownership change.

The four handlers run in resident bank 1. The restoration helper is fixed. A transfer never changes the cartridge mapper, calls a banked leaf service or schedules another task. Each VRAM byte write masks interrupts during its STAT check, waits for mode 0 or 1 and stores one byte. Interrupts can resume between bytes. Each transfer returns with VBK zero. The timer remains in fixed ROM. Native programs must preserve the normal OS interrupt state. No interrupt-driven scheduler or new interrupt source is involved.

Draw the first frame while the console is visible. Live edits can span scanlines and a full redraw can span multiple frames. This design does not guarantee tear-free animation. The boot shell and keyboard remain unchanged. The SM83 still relies on trusted applications. Direct hardware writes can bypass the API.

## Pointer ownership

Upload the cursor pattern to tile 255 of VRAM bank 1 before using gb_pointer. Its OBJ palette uses transparent index 0, a dark outline at 1, white at 2 and amber at 3. The kernel clears all object entries during boot with the LCD off. Only object 0 is used. The hotspot is the top-left pixel. Edges clip the sprite.

The call waits for the next frame with interrupts enabled. It briefly disables interrupts, rechecks LY for lines 144–151, writes the four object bytes and enables the sprite. A missed window retries with interrupts enabled. The kernel samples held keys and returns. [Desk](DESK.md) derives click edges and acceleration and yields between samples. An owner change or map selection hides the sprite. Programs without a pointer can still use all 256 patterns.

## Applications and storage

[Desk](../c_sdk/sdcc/desk.c) uses a generated landscape and three icons. Regenerate the header with `python -m tools.desk_art`. Each application selection runs a real foreground executable and collects its exit status. G-Shell, Desk and a launched child normally occupy three of four slots. A full group or leased workspace can prevent launch. Notes runs the graphical editor /usr/bin/notes on /home/notes.txt (0.7.5; edit stays the text editor), which runs its notesmenu helper as a fourth program for the File menu. Tasks runs GBTop.

[Paint](../c_sdk/sdcc/paint.c) uses eight swatches for solid cells and the cursor plus four pattern tiles for its live preview. Its one file, /home/paint.gfx, contains ASCII GBP1 followed by 64 bytes in top-left, top-right, bottom-left, bottom-right tile order. A missing file starts blank. A malformed file is rejected. Saving calls gb_replace_if with the originally loaded bytes or the absent sentinel. A conflict or lack of storage leaves the editor open. Start then B discards unsaved changes.

## Next checks

Use the [handheld checklist](HARDWARE-QUALIFICATION.md) on both display and storage paths. The [planned design direction](DESIGN-DIRECTION.md) introduces a shared bounded input-event layer before Dock and before extending the UI. Prioritize reusable controls, a separate file picker/browser and lightweight dialogs over general window management. The original GNOME 2-inspired Desk retains its D-pad pointer, A click and deliberate System → Exit to shell action. One foreground canvas and full-screen native applications remain the model; no general compositor, overlapping app window manager or per-process framebuffer is planned. Measure input repeat, latency, focus transitions, owner restoration, application size and frame costs.
