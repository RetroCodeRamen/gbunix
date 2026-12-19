#ifndef GBUNIX_UI_H
#define GBUNIX_UI_H
#include "gfx.h"
#include "input.h"
/* Bounded tile controls: row/column, zero-based. Label pads/clips to width. */
#define UI_NORMAL 0
#define UI_ACTIVE 1
#define UI_PANEL 2
#define UI_DISABLED 0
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
/* Start absolute directory <=37 bytes, out holds 38. 0 selected existing
 * file, 1 cancel, -1 error. On cancel/error out unchanged.
 * Returns to text map; caller redraws its own UI. */
#define UI_PATH_MAX 37
int ui_pick(const char *start,char *out);
#endif
