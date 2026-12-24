# TanuX GUI guide (owner, 2026-12-23)

This guide is the graphical contract for TanuX on every platform. Contract
clause C-043 makes it binding. The owner's mockups in `gui/` show the
**goal**, not a pixel specification: match their intent, structure and feel;
do not chase exact pixels, fonts or spacing.

| File | Shows |
|---|---|
| `gui/gameboy-160x144.png` | Game Boy mode (mockup) |
| `gui/compact-4x3.png` | Compact mode, 4:3 PC (mockup) |
| `gui/desktop-16x9.png` | Desktop mode, 16:9 (mockup) |
| `gui/gameboy-real-hardware-photo.jpg` | The 0.7.4 Game Boy Desk on a real Game Boy Color, already close to the goal |

## 1. Lineage

1. **Game Boy Desk is the origin.** Desktop and Compact grow out of it; the
   Game Boy is not a shrunken desktop.
2. **GNOME 2 ergonomics** for the larger modes: a top and a bottom panel,
   predictable drop-down menus, clear active-window cues.
3. **Calm and unbloated:** no ads, upsells, AI sidebars, blur, glass or heavy
   shadows.

## 2. Modes

A platform picks its mode from its display (resolution and aspect) and its
configuration in `/etc` (C-039). One OS, three presentations of the same
Desk.

| | Game Boy (160x144) | Compact (4:3, for example 640x480 or 800x600) | Desktop (16:9 and wider) |
|---|---|---|---|
| Top panel | Leaf, Apps, Places, System | Leaf, Apps, Places, System; right: Safe, clock | Leaf, Apps, Places, System; right: status, ALT-F1 Safe, clock |
| Bottom panel | Desk, running app, page/workspace counter (`2/4`) | Desk, active app pill, counter `N/4` | Desk, one button per window, workspaces `1 2 3 4` |
| Apps | Full screen between the bars; no window frame or inner title bar | The active app is tiled into the area beside the icon column; no overlap | Overlapping, movable windows |
| Window chrome | None | Cream title bar with title and close | Cream title bar with app icon, title and close; optional path/status strip; copper top edge on the active window |
| Icons | Left column; the selected icon gets the label chip and the `▲` cue | Left column with label chips | Left column with label chips |

Until a platform has a native mode, it may show the Game Boy mode scaled
(the PC's 3x canvas, C-021). That is a stopgap, not the PC's target.

## 3. Shared visual language

**Palette tokens** (names are the contract; values are the reference
rendering):

| Token | Value | Use |
|---|---|---|
| `cream` | `#F3EEDB` | Panels, title bars, window bodies |
| `ink` (forest) | `#1D3A32` | Text, outlines |
| `copper` (leaf) | `#A55B2A` | Leaf emblem, active-window top edge, status accents |
| `navy` (mountain) | `#0B3F56` | Label chips, active pills, the mountain, splash ring and wordmark |
| `border-light` / `border-dark` | `#8C8A78` / `#333E37` | Panel and window borders |
| `accent-paint` / `accent-notes` / `accent-tasks` | `#F27D16` / `#0B3F56` / `#9A3423` | App icon accents |

A platform may tune the values for its screen (for example a Game Boy Color
hardware palette that offsets the LCD's green shift) but keeps each token's
role.

**Wallpaper:** the dithered mountain-lake scene: banded sky with a dither
band, mist horizon, a snow-capped navy mountain, a plain round sun, layered
hills, water with horizontal ripples and a vertical sun reflection.

**Splash:** cream field, navy ring with the copper leaf, TanuX wordmark,
and a start prompt (`PRESS A TO START` on the Game Boy; any key on the PC).

**Focus cues:** inverted dark pills, label chips and the `▲` arrow. Never
blur or glow.

**Icons:** crisp pixel icons with a semantic accent per app; labels on
navy chips (selection-only on the Game Boy, where space is scarce).

## 4. Rules for apps and GUI code

1. Write each GUI app once against the shared libraries (`gbui.h`, `gfx.h`
   and their PC shims). Desk gives the app its content area; the app never
   assumes 160x144 outside Game Boy mode (C-039).
2. Every app must work full screen at 160x144 and in a Compact tile or a
   Desktop window. On the Game Boy an app draws no outer frame of its own.
3. Use the palette tokens, not raw colours, so each platform can render
   them.
4. Inputs follow C-012 and C-039. Every action needs a keyboard path on
   the PC and a button path on the Game Boy; the pointer is optional.
5. Shared art (icons, wallpaper, splash) has one source and per-platform
   renditions. Keep them in step: a change on one edition is noted for the
   other (contract notes files).
6. Directions not yet built (Compact tiling, Desktop windows, workspaces,
   the ALT-F1 Safe recovery overlay with GBUFS overlay/revision restore)
   are goals. Do not schedule them without an owner request (C-039,
   roadmap epics C1 to C6).
