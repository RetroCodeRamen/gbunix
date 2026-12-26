#ifndef TANUX_CANVAS_H
#define TANUX_CANVAS_H

#include <stdint.h>

/*
 * Game Boy canvas (C-021): 160x144 pixels made of 20x18 tiles, drawn
 * larger and centred by a graphics driver. Calls 57-59 of
 * x86/docs/ABI-X86.md; semantics from docs/GRAPHICS.md.
 */
int canvas_tiles(uint32_t first, uint32_t count, uint32_t data);
int canvas_row(uint32_t where, uint32_t cells); /* y | x << 8 | count << 16 */
int canvas_show(uint32_t page);

int canvas_active(void);
int canvas_mine(void); /* the running program shows it */
/* Show the pointer (graphics tile 255) at X, Y after moving it by DX, DY
 * screen pixels. X and Y return its place, always on the canvas. */
void canvas_pointer(uint8_t *x, uint8_t *y, int dx, int dy);
/* Back to text if PID shows the canvas: it ended, waits for a child, or
 * selected the text screen. */
void canvas_release(uint32_t pid);
/* Back to text whoever shows it: shutdown and fatal errors. */
void canvas_hide(void);
/* Show the text screen over a program's canvas (1), then the canvas again
 * (0). The program notices nothing. Returns 0 when there is no canvas. */
int canvas_peek(int text);

#endif
