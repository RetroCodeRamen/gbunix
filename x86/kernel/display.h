#ifndef TANUX_DISPLAY_H
#define TANUX_DISPLAY_H

#include <stdint.h>

/*
 * Per-platform display state (C-021, C-039). The live PC console is
 * VGA text at DISP_NATIVE_COLS x DISP_NATIVE_ROWS. 160x144 and the
 * 20x18 cell grid belong only to Game Boy canvas mode. Scale 2 or 3
 * comes from /etc/screen.conf. The graphics resolution belongs to the
 * driver (gfxdrv.h).
 */

#define DISP_NATIVE_COLS 80u
#define DISP_NATIVE_ROWS 25u
#define DISP_CANVAS_W    160u
#define DISP_CANVAS_H    144u
#define DISP_CANVAS_COLS 20u
#define DISP_CANVAS_ROWS 18u

#define DISP_FIELD_COLS      0u
#define DISP_FIELD_ROWS      1u
#define DISP_FIELD_CANVAS_W  2u
#define DISP_FIELD_CANVAS_H  3u
#define DISP_FIELD_SCALE     4u
#define DISP_FIELD_CELL_COLS 5u
#define DISP_FIELD_CELL_ROWS 6u

/* Live text console geometry for shared gb_console_size (C-041 cat).
 * Field numbers match GB_CONSOLE_COLS / ROWS / KEPT. */
#define CON_FIELD_COLS 0u
#define CON_FIELD_ROWS 1u
#define CON_FIELD_KEPT 2u

void display_init(void);
void display_reload(void);
unsigned display_scale(void);
int display_info(uint32_t field);
int console_size(uint32_t field);

#endif
