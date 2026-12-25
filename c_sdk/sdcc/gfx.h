#ifndef GBUNIX_GFX_H
#define GBUNIX_GFX_H
#include "gbunix.h"
typedef unsigned char gfx_u8;
typedef struct { gfx_u8 tile, attr; } gfx_cell;
#define GFX_TILE 8
#define GFX_FLIP_X 32
#define GFX_FLIP_Y 64
#define GFX_TEXT 0
#define GFX_CANVAS 1
/* C-051 content area query: unsigned int gfx_area(what). The area Desk
 * gives this app, in pixels (W, H) and 8x8 cells (COLS, ROWS); origin is
 * cell (0,0). Shared GUI code takes sizes, clamps and centres from it
 * instead of writing 160/144/20/18. On the GBC (Game Boy mode, C-043) the
 * area is always the whole 160x144 canvas, so this is a constant
 * expression that costs no bytes; a PC shim may make it a function that
 * returns its tile or window size, so do not use it in an array size, a
 * static initializer or #if. GBUI follows it (C-022). Desk's panels and some
 * apps' own rows still assume 20x18 cells (C-051 lists them). */
#define GFX_AREA_W 0
#define GFX_AREA_H 1
#define GFX_AREA_COLS 2
#define GFX_AREA_ROWS 3
#define gfx_area(what) ((what)==GFX_AREA_W?160u:(what)==GFX_AREA_H?144u:(what)==GFX_AREA_COLS?20u:18u)
/* C-043 palette tokens (docs/contract/GUI-GUIDE.md section 3). Apps pass
 * these, never raw palette numbers, as ui_label/ui_text/ui_fill palettes,
 * as gfx_cell attributes (GFX_TILE|token for graphics tiles) and as
 * gb_rowcolor/gb_cellcolor palettes. Each token names a four-colour palette:
 * colour 0 is its field, colour 3 its text. Per-platform values; the GBC
 * rendering is kernel/color.py PALETTES (docs/GRAPHICS.md, Palette tokens).
 * Navy has two GBC renditions: NAVY for chips and pills, MOUNTAIN (the
 * guide's alias for navy) for art, the wallpaper and panel strips. On the
 * GBC, copper shares the accent-tasks palette. */
#define GFX_PAL_CREAM 0        /* cream field, ink text; 1-2 border light/dark */
#define GFX_PAL_NAVY 1         /* navy field, cream text: chips, active pills */
#define GFX_PAL_MOUNTAIN 2     /* navy art ramp: wallpaper, panel strips */
#define GFX_PAL_ACCENT_PAINT 4 /* Paint icon accent; prompt footers */
#define GFX_PAL_ACCENT_TASKS 5 /* Tasks icon accent */
#define GFX_PAL_ACCENT_NOTES GFX_PAL_MOUNTAIN
#define GFX_PAL_COPPER GFX_PAL_ACCENT_TASKS /* status accents: failures */
/* SDCC call(0), owner only. Sources must reside entirely in D000-DFFF.
 * The map mixes font tiles (bank 0) and graphics tiles (bank 1).
 * Redraw all resources after transferring the terminal to another app. */
#define gb_tiles ((int (*)(unsigned,unsigned,const void *))0x310bu)
#define gb_tile_row ((int (*)(unsigned,unsigned,unsigned,const gfx_cell *))0x310eu)
#define gb_gfx_show ((int (*)(unsigned))0x3111u)
/* Draw OBJ 0 from VBK 1 tile 255, then return held buttons. */
#define gb_pointer ((int (*)(unsigned,unsigned))0x3114u)

int gfx_load(gfx_u8 first, unsigned count, const gfx_u8 *data);
int ui_fill(gfx_u8 y,gfx_u8 x,gfx_u8 width,gfx_u8 height,gfx_u8 tile,gfx_u8 attr);
int ui_text(gfx_u8 y,gfx_u8 x,const char *s,gfx_u8 attr);
int ui_icon(gfx_u8 y,gfx_u8 x,const gfx_u8 *ids,gfx_u8 palette);
/* Four 8x8 CGB tiles in row-major order form a 16x16, 64-byte bitmap. */
gfx_u8 gfx_get(const gfx_u8 *data,gfx_u8 x,gfx_u8 y);
void gfx_pixel(gfx_u8 *data,gfx_u8 x,gfx_u8 y,gfx_u8 color);
#endif
