#ifndef GBUNIX_X86_UI_H
#define GBUNIX_X86_UI_H
#include "gfx.h"
#include "input.h"

/*
 * PC counterpart of c_sdk/sdcc/ui.h: same names, values and meaning
 * (docs/GBUI.md). The functions are the unchanged c_sdk/sdcc/lib sources.
 *
 * Every position here is a canvas cell or pixel, never a screen pixel, so
 * a program does not depend on the scale.
 */
#define UI_NORMAL GFX_PAL_CREAM
#define UI_ACTIVE GFX_PAL_NAVY
#define UI_PANEL GFX_PAL_MOUNTAIN
#define UI_DISABLED GFX_PAL_CREAM

/* Older name of GB_PATH_MAX (C-056). */
#define UI_PATH_MAX GB_PATH_MAX
/* Most file picker pages, 9 names each. */
#define UI_PICKER_PAGES 28

/* One-row controls. The text is padded or cut to width. */
int ui_label(gfx_u8 row, gfx_u8 col, gfx_u8 width, const char *text,
             gfx_u8 palette);
int ui_button(gfx_u8 row, gfx_u8 col, gfx_u8 width, const char *text,
              gfx_u8 enabled);
typedef struct { gfx_u8 row, col, width, palette; const char *text; } ui_control;
int ui_draw(const ui_control *controls, gfx_u8 count);
#define UI_DRAW(table) ui_draw(table, sizeof(table) / sizeof(table[0]))

/* Cell under the pointer, set by ui_poll. */
extern gfx_u8 ui_x, ui_y;
/* Show the canvas with the pointer in its centre. 0, or -1 on error. */
int ui_start(void);
/* Next frame: newly pressed GB_POINTER_* buttons, or -1. */
int ui_poll(void);
gfx_u8 ui_hit(gfx_u8 row, gfx_u8 col, gfx_u8 width, gfx_u8 height);
/* Back to the text screen. */
void ui_end(void);
int ui_notice(const char *title, const char *message);
/* File picker, opened in the absolute folder START (at most UI_PATH_MAX
 * bytes). 0 with the chosen file in OUT (UI_PATH_MAX+1 bytes), 1 cancel, -1
 * error; OUT is left alone on cancel or error. Ends on the text screen. */
int ui_pick(const char *start, char *out);

#endif
