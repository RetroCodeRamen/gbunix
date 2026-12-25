#ifndef TANUX_GFXDRV_H
#define TANUX_GFXDRV_H

#include <stdint.h>

/*
 * One pixel surface with 16 colours. canvas.c draws through this and
 * knows no display hardware, so a chip-specific driver can replace the
 * generic VGA one (x86/docs/DRIVERS.md).
 */
#define GFX_COLORS 16u

struct gfx_driver {
    const char *name;
    unsigned width;
    unsigned height;
    /* Leave text mode and load GFX_COLORS 0xRRGGBB colours. The screen
     * stays dark until show(). The text picture and font must survive. */
    void (*enter)(const uint32_t *rgb);
    void (*show)(void);
    /* Return to the text mode that enter() left. */
    void (*leave)(void);
    void (*fill)(unsigned color);
    /* Draw 8x8 pixels (64 colour numbers, row by row), each scale x scale
     * screen pixels, at x, y. x is a multiple of 8 and scale is 1 to 4. */
    void (*cell)(unsigned x, unsigned y, const uint8_t *px, unsigned scale);
};

/* Generic tier: any VGA, 640x480 in mode 12h. */
extern const struct gfx_driver gfx_vga12;

#endif
