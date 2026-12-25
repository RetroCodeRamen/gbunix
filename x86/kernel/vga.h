#ifndef GBUX_VGA_H
#define GBUX_VGA_H

#include <stdint.h>

void vga_init(void);
void vga_clear(void);
/* If the cursor row reads exactly KEEP then RUB up to the cursor, erase
 * RUB and return 1. Otherwise change nothing and return 0. */
int vga_rub(const char *keep, const char *rub);
void vga_putc(char c);
void vga_puts(const char *s);
uint16_t vga_cell(unsigned row, unsigned col);
void vga_copy_row(unsigned row, char *out, unsigned cap);
void vga_put_cell(unsigned row, unsigned col, char ch, uint8_t attr);
void vga_fill(uint8_t attr);
void vga_set_row_attr(unsigned row, uint8_t attr);

/*
 * 400-line VGA scrollback: 375 saved rows plus a 25-row live snapshot.
 * Cell storage is 64,000 bytes in conventional RAM at 0x90000, after the
 * ramdisk window, so kernel BSS and stack stay below 0x40000.
 */
#define VGA_SB_PHYS  0x00090000u
#define VGA_SB_BYTES 64000u
/* Lines the text console keeps, live screen included (C-032k). */
#define VGA_SB_LINES 400u

/* Text-console scrollback. Locked while the GBC-cell screen owns VGA. */
void vga_scroll_lock(int on);
void vga_scroll_service(void);
void vga_scroll_live(void);
void vga_scroll_by(int lines);

/* Call hide before a graphics mode is set and show after text mode is
 * back. In between, text output collects in RAM. */
void vga_text_hide(void);
void vga_text_show(void);

#endif
