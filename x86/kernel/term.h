#ifndef TANUX_TERM_H
#define TANUX_TERM_H

#include "display.h"

#include <stdint.h>

/*
 * P3i Game Boy canvas-mode 20x18 terminal mapped onto the 80x25 VGA
 * text console. GBC cell (row, col) occupies VGA row `row` and
 * columns `col*2` and `col*2+1`. Those 20x18 sizes come from
 * display.h canvas-mode constants (C-039). See x86/docs/SDK-X86.md.
 */

#define TERM_GB_ROWS DISP_CANVAS_ROWS
#define TERM_GB_COLS DISP_CANVAS_COLS

int term_clear(void);
int term_cell(uint32_t row, uint32_t col, uint32_t tile);
int term_refresh(void);
int term_rowcolor(uint32_t row, uint32_t palette);
int term_key(void);
int term_poll(void);
int term_getchar(uint32_t block);
void term_leave(void);
int term_active(void);
/* Full-screen key rules while the graphics canvas shows. */
void term_canvas_keys(int on);
/* Buttons pressed since the last sample, and those held now. A tap that
 * already ended counts as held once. */
void term_sample(int *held, int *pressed);

#endif
