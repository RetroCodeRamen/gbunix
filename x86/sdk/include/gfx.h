#ifndef GBUNIX_X86_GFX_H
#define GBUNIX_X86_GFX_H
#include "gbunix.h"

/*
 * PC counterpart of c_sdk/sdcc/gfx.h: same names, values and meaning
 * (docs/GRAPHICS.md). make -C x86 abi-test compares the constants.
 * gb_pointer is absent: shared programs use mouse.h and gb_input_read.
 */
typedef unsigned char gfx_u8;
typedef struct { gfx_u8 tile, attr; } gfx_cell;

#define GFX_TILE 8
#define GFX_FLIP_X 32
#define GFX_FLIP_Y 64
#define GFX_TEXT 0
#define GFX_CANVAS 1

/* C-051 content area: pixels (W, H) or 8x8 cells (COLS, ROWS); origin is
 * cell (0,0). The whole 160x144 canvas until the PC has tiles or windows.
 * Any other selector gives the rows, as the shared macro does. */
unsigned int gfx_area(unsigned int what);
#define GFX_AREA_W 0
#define GFX_AREA_H 1
#define GFX_AREA_COLS 2
#define GFX_AREA_ROWS 3

/* C-050 palette tokens. Canvas colours are CV_RGB_* in
 * x86/kernel/palette.h; gb_rowcolor uses the same numbers on text. */
#define GFX_PAL_CREAM 0
#define GFX_PAL_NAVY 1
#define GFX_PAL_MOUNTAIN 2
#define GFX_PAL_ACCENT_PAINT 4
#define GFX_PAL_ACCENT_TASKS 5
#define GFX_PAL_ACCENT_NOTES GFX_PAL_MOUNTAIN
#define GFX_PAL_COPPER GFX_PAL_ACCENT_TASKS

/* All return 0, or -1 on error. */
int gb_tiles(unsigned int first, unsigned int count, const void *data);
int gb_tile_row(unsigned int y, unsigned int x, unsigned int count,
                const gfx_cell *cells);
int gb_gfx_show(unsigned int page);

/* Built from the unchanged c_sdk/sdcc/lib/gfx_ui.c and gfx_bitmap.c. */
int gfx_load(gfx_u8 first, unsigned count, const gfx_u8 *data);
int ui_fill(gfx_u8 y, gfx_u8 x, gfx_u8 width, gfx_u8 height, gfx_u8 tile, gfx_u8 attr);
int ui_text(gfx_u8 y, gfx_u8 x, const char *s, gfx_u8 attr);
int ui_icon(gfx_u8 y, gfx_u8 x, const gfx_u8 *ids, gfx_u8 palette);
gfx_u8 gfx_get(const gfx_u8 *data, gfx_u8 x, gfx_u8 y);
void gfx_pixel(gfx_u8 *data, gfx_u8 x, gfx_u8 y, gfx_u8 color);
#endif
