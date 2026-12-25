#ifndef GBUNIX_X86_GFX_H
#define GBUNIX_X86_GFX_H
#include "gbunix.h"
typedef unsigned char gfx_u8;

/*
 * C-050 palette tokens (PROVISIONAL, x86/docs/PLATFORM-DIFFERENCES.md).
 * The Game Boy chain declares these in its gfx.h; that header is not in
 * this worktree yet, so the names come from the integration failure in
 * c_sdk/sdcc/gbtop.c and the values are the Game Boy row-palette slots
 * that gbtop.c passes to gb_rowcolor today (1 header, 2 selection,
 * 5 confirm). Each slot is drawn from the one PC token table,
 * x86/kernel/palette.h, by x86/kernel/term.c pal_attr:
 *   GFX_PAL_NAVY     1  cream on TX_VGA_NAVY
 *   GFX_PAL_MOUNTAIN 2  cream on TX_VGA_ROW_TEAL (Game Boy palette 2)
 *   GFX_PAL_COPPER   5  cream on TX_VGA_ROW_RED  (Game Boy palette 5)
 * Replace these values with the Game Boy ones at integration.
 */
#define GFX_PAL_NAVY     1
#define GFX_PAL_MOUNTAIN 2
#define GFX_PAL_COPPER   5

/*
 * C-051 content area (PROVISIONAL). The cell rectangle the app may draw
 * in, as asked for in the PC C-022d / C-033c proposal. The PC has only
 * the Game Boy canvas mode, so the area is the full 20 x 18 cell screen
 * at row 0, column 0. Unknown selectors return 0.
 */
unsigned int gfx_area(unsigned int what);
#define GFX_AREA_X 0
#define GFX_AREA_Y 1
#define GFX_AREA_W 2
#define GFX_AREA_H 3
#endif
