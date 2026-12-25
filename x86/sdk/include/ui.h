#ifndef GBUNIX_X86_UI_H
#define GBUNIX_X86_UI_H
#include "gfx.h"

#define UI_NORMAL 0
#define UI_ACTIVE 1
#define UI_PANEL 2
#define UI_DISABLED 0

/* Older name of GB_PATH_MAX (C-056). */
#define UI_PATH_MAX GB_PATH_MAX
/* Most file picker pages, 9 names each. */
#define UI_PICKER_PAGES 28

int ui_label(gfx_u8 row, gfx_u8 col, gfx_u8 width, const char *text,
             gfx_u8 palette);
int ui_start(void);
void ui_end(void);

#endif
