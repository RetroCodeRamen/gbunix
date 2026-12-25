#ifndef TANUX_PALETTE_H
#define TANUX_PALETTE_H

#include <stdint.h>

/*
 * PC rendition of the owner palette tokens (C-043,
 * docs/contract/GUI-GUIDE.md section 3). Token names are the contract;
 * the values below are the guide's reference rendering, untuned.
 *
 * This is the one PC token table. x86/kernel/vga.c programs the VGA
 * text DAC from it, x86/kernel/term.c builds Game Boy row palettes
 * from it, and x86/tools/mksplash.py parses the TX_RGB_ lines for the
 * splash palette. Keep each TX_RGB_ define on one line as
 * `#define TX_RGB_NAME 0xRRGGBBu`.
 */
#define TX_RGB_CREAM         0xF3EEDBu
#define TX_RGB_INK           0x1D3A32u
#define TX_RGB_COPPER        0xA55B2Au
#define TX_RGB_NAVY          0x0B3F56u
#define TX_RGB_BORDER_LIGHT  0x8C8A78u
#define TX_RGB_BORDER_DARK   0x333E37u
#define TX_RGB_ACCENT_PAINT  0xF27D16u
#define TX_RGB_ACCENT_NOTES  0x0B3F56u
#define TX_RGB_ACCENT_TASKS  0x9A3423u

/*
 * Game Boy row palettes 2-7 (gb_rowcolor) are not guide tokens. Their
 * background colours come from the Game Boy reference, kernel/color.py
 * PALETTES colour 0, BGR555 widened as (v << 3) | (v >> 2). Palette 0
 * renders as ink on cream and palette 1 as cream on navy.
 */
#define TX_RGB_ROW_TEAL      0x00426Bu
#define TX_RGB_ROW_GREEN     0x21C631u
#define TX_RGB_ROW_AMBER     0xFF7B18u
#define TX_RGB_ROW_RED       0x942921u
#define TX_RGB_ROW_GRAY      0xADADADu
#define TX_RGB_ROW_SKY       0x84C6FFu

/*
 * VGA text colour index per token. vga.c sets the attribute palette to
 * identity and turns blink off, so all 16 indices work as foreground
 * and background. Cream is 0 and ink is 7, so the BIOS-style attribute
 * 0x07 (also written by the real-mode power-off stub) renders ink on
 * cream. 14 and 15 repeat ink and navy so stray attributes stay legible.
 */
#define TX_VGA_CREAM         0u
#define TX_VGA_NAVY          1u
#define TX_VGA_ROW_TEAL      2u
#define TX_VGA_ROW_GREEN     3u
#define TX_VGA_ROW_AMBER     4u
#define TX_VGA_ROW_RED       5u
#define TX_VGA_ROW_GRAY      6u
#define TX_VGA_INK           7u
#define TX_VGA_BORDER_DARK   8u
#define TX_VGA_COPPER        9u
#define TX_VGA_BORDER_LIGHT  10u
#define TX_VGA_ACCENT_PAINT  11u
#define TX_VGA_ACCENT_TASKS  12u
#define TX_VGA_ROW_SKY       13u
#define TX_VGA_SPARE_INK     14u
#define TX_VGA_SPARE_NAVY    15u
#define TX_VGA_ACCENT_NOTES  TX_VGA_NAVY
#define TX_VGA_COLORS        16u

/*
 * Game Boy canvas (canvas.c): the palettes of kernel/color.py in 16
 * colours. The five palettes with a token (C-050: 0, 1, 2, 4, 5) are
 * exact, except that tokens replace cream, navy, borders, white (cream)
 * and near-black (ink). Palettes 3, 6 and 7 have no token; only handheld
 * diagnostics use them. 3 borrows the ramp of palette 2, and 6 and 7 use
 * the nearest colours.
 */
#define CV_RGB_SLATE 0x4A6363u
#define CV_RGB_GRAY  0xADADADu
#define CV_RGB_LAKE  0x00849Cu
#define CV_RGB_MIST  0x84BDBDu
#define CV_RGB_GOLD  0xFFBD31u
#define CV_RGB_PEACH 0xFF9C84u
#define CV_RGB_CLAY  0xCE6B4Au
#define CV_RGB_ROSE  0xFF9C9Cu

#define CV_CREAM        0u
#define CV_BORDER_LIGHT 1u
#define CV_BORDER_DARK  2u
#define CV_INK          3u
#define CV_NAVY         4u
#define CV_SLATE        5u
#define CV_GRAY         6u
#define CV_TEAL         7u
#define CV_LAKE         8u
#define CV_MIST         9u
#define CV_AMBER        10u
#define CV_GOLD         11u
#define CV_PEACH        12u
#define CV_RED          13u
#define CV_CLAY         14u
#define CV_ROSE         15u

#define CV_PALETTES { \
    { CV_CREAM, CV_BORDER_LIGHT, CV_BORDER_DARK, CV_INK },  /* cream */ \
    { CV_NAVY, CV_SLATE, CV_GRAY, CV_CREAM },               /* navy */ \
    { CV_TEAL, CV_LAKE, CV_MIST, CV_CREAM },                /* mountain */ \
    { CV_LAKE, CV_MIST, CV_GRAY, CV_CREAM },                /* no token */ \
    { CV_AMBER, CV_GOLD, CV_PEACH, CV_INK },                /* accent-paint */ \
    { CV_RED, CV_CLAY, CV_ROSE, CV_CREAM },                 /* accent-tasks */ \
    { CV_GRAY, CV_BORDER_LIGHT, CV_SLATE, CV_BORDER_DARK }, /* no token */ \
    { CV_MIST, CV_LAKE, CV_TEAL, CV_INK },                  /* no token */ \
}

/* VGA text attribute from two token indices. */
#define TX_ATTR(fg, bg) ((uint8_t)((((bg) & 0x0Fu) << 4) | ((fg) & 0x0Fu)))

/* Console roles (guide section 3). */
#define TX_ATTR_TEXT   TX_ATTR(TX_VGA_INK, TX_VGA_CREAM)   /* body text */
#define TX_ATTR_TITLE  TX_ATTR(TX_VGA_NAVY, TX_VGA_CREAM)  /* first boot line */
#define TX_ATTR_PILL   TX_ATTR(TX_VGA_CREAM, TX_VGA_INK)   /* inverted dark pill */

#endif
