#ifndef GBUNIX_UI_H
#define GBUNIX_UI_H
#include "gfx.h"
#include "input.h"
/* Bounded tile controls: row/column, zero-based. Label pads/clips to width. */
/* Control roles over the C-043 palette tokens in gfx.h. */
#define UI_NORMAL GFX_PAL_CREAM
#define UI_ACTIVE GFX_PAL_NAVY
#define UI_PANEL GFX_PAL_MOUNTAIN
#define UI_DISABLED GFX_PAL_CREAM
int ui_label(gfx_u8 row,gfx_u8 col,gfx_u8 width,const char *text,gfx_u8 palette);
int ui_button(gfx_u8 row,gfx_u8 col,gfx_u8 width,const char *text,gfx_u8 enabled);
typedef struct {gfx_u8 row,col,width,palette; const char *text;} ui_control;
int ui_draw(const ui_control *controls,gfx_u8 count);
#define UI_DRAW(table) ui_draw(table,sizeof(table)/sizeof(table[0]))
/* Coordinates are the visible hotspot's tile. */
extern gfx_u8 ui_x,ui_y;
int ui_start(void);
int ui_poll(void);
gfx_u8 ui_hit(gfx_u8 row,gfx_u8 col,gfx_u8 width,gfx_u8 height);
void ui_end(void);
int ui_notice(const char *title,const char *message);
/* Start absolute directory <=UI_PATH_MAX bytes, out holds UI_PATH_MAX+1.
 * 0 selected existing file, 1 cancel, -1 error. On cancel/error out
 * unchanged. Returns to text map; caller redraws its own UI.
 * UI_PATH_MAX is the older name of GB_PATH_MAX (C-056). */
#define UI_PATH_MAX GB_PATH_MAX
/* C-056: most pages (9 rows each) the picker opens; at most 255. */
#define UI_PICKER_PAGES 28
int ui_pick(const char *start,char *out);
#endif
