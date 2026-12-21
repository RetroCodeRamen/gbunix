#ifndef GBUX_SERIAL_H
#define GBUX_SERIAL_H

#include <stdint.h>

int serial_init(void);
void serial_putc(char c);
void serial_puts(const char *s);
void serial_puthex32(uint32_t value);

#endif
