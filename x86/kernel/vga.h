#ifndef GBUX_VGA_H
#define GBUX_VGA_H

#include <stdint.h>

void vga_init(void);
void vga_clear(void);
void vga_putc(char c);
void vga_puts(const char *s);
uint16_t vga_cell(unsigned row, unsigned col);
void vga_copy_row(unsigned row, char *out, unsigned cap);

#endif
