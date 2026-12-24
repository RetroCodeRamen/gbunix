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

/* VGA text attribute from two token indices. */
#define TX_ATTR(fg, bg) ((uint8_t)((((bg) & 0x0Fu) << 4) | ((fg) & 0x0Fu)))

/* Console roles (guide section 3). */
#define TX_ATTR_TEXT   TX_ATTR(TX_VGA_INK, TX_VGA_CREAM)   /* body text */
#define TX_ATTR_TITLE  TX_ATTR(TX_VGA_NAVY, TX_VGA_CREAM)  /* first boot line */
#define TX_ATTR_PILL   TX_ATTR(TX_VGA_CREAM, TX_VGA_INK)   /* inverted dark pill */

#endif
