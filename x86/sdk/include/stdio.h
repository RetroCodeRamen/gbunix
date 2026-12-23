#ifndef GB_X86_STDIO_H
#define GB_X86_STDIO_H

#include "gbunix.h"

#define EOF (-1)

int putchar(int c);
int getchar(void);
int print(const char *s);
int puts(const char *s);
int print_uint(unsigned int n);
int printf(const char *fmt, ...);
int snprintf(char *buf, unsigned int size, const char *fmt, ...);

#endif
