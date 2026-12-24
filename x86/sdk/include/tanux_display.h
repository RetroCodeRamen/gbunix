#ifndef TANUX_DISPLAY_SDK_H
#define TANUX_DISPLAY_SDK_H

/* PC-only display query. See x86/docs/ABI-X86.md display_info.
 * Fields: 0 native cols, 1 native rows, 2 canvas width, 3 canvas
 * height, 4 scale, 5 canvas cell cols, 6 canvas cell rows.
 * Failure returns -1 (C-004b). */

#define TANUX_DISP_COLS      0
#define TANUX_DISP_ROWS      1
#define TANUX_DISP_CANVAS_W  2
#define TANUX_DISP_CANVAS_H  3
#define TANUX_DISP_SCALE     4
#define TANUX_DISP_CELL_COLS 5
#define TANUX_DISP_CELL_ROWS 6

int tanux_display_info(int field);

#endif
