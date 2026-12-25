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
/* Back to text if PID shows the canvas: it ended, waits for a child, or
 * selected the text screen. */
void canvas_release(uint32_t pid);
/* Back to text whoever shows it: shutdown and fatal errors. */
void canvas_hide(void);

#endif
