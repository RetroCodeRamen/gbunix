/* PC-only display report. Packed as /usr/bin/screen.
 * Prints the native text size, Game Boy canvas mode size, and the
 * scale applied from /etc/screen.conf. */

#include "stdio.h"
#include "tanux_display.h"

int main(void)
{
    int cols = tanux_display_info(TANUX_DISP_COLS);
    int rows = tanux_display_info(TANUX_DISP_ROWS);
    int canvas_w = tanux_display_info(TANUX_DISP_CANVAS_W);
    int canvas_h = tanux_display_info(TANUX_DISP_CANVAS_H);
    int cell_cols = tanux_display_info(TANUX_DISP_CELL_COLS);
    int cell_rows = tanux_display_info(TANUX_DISP_CELL_ROWS);
    int scale = tanux_display_info(TANUX_DISP_SCALE);

    if (cols < 0 || rows < 0 || canvas_w < 0 || canvas_h < 0 ||
        cell_cols < 0 || cell_rows < 0 || scale < 0) {
        puts("Display failed");
        return 2;
    }
    printf("text %dx%d\n", cols, rows);
    printf("canvas %dx%d\n", canvas_w, canvas_h);
    printf("cells %dx%d\n", cell_cols, cell_rows);
    printf("scale %d\n", scale);
    return 0;
}
