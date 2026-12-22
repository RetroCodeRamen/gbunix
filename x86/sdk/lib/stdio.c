#include "stdio.h"

#include <stdarg.h>

int putchar(int c)
{
    gb_putc((unsigned int)(unsigned char)c);
    return (unsigned char)c;
}

int getchar(void)
{
    return gb_getchar();
}

int print(const char *s)
{
    gb_puts(s);
    return 0;
}

int puts(const char *s)
{
    gb_puts(s);
    gb_putc(10);
    return 0;
}

int print_uint(unsigned int n)
{
    return printf("%u", n);
}

static int emit_str(const char *s)
{
    int n = 0;

    if (s == 0)
        s = "";
    while (*s) {
        putchar((unsigned char)*s++);
        n++;
    }
    return n;
}

static int emit_uint(unsigned int v, unsigned int base)
{
    char tmp[11];
    unsigned n = 0;
    int out = 0;

    if (v == 0) {
        putchar('0');
        return 1;
    }
    while (v != 0 && n < sizeof tmp) {
        unsigned d = v % base;
        tmp[n++] = (char)(d < 10u ? '0' + d : 'a' + (d - 10u));
        v /= base;
    }
    while (n > 0) {
        putchar((unsigned char)tmp[--n]);
        out++;
    }
    return out;
}

int printf(const char *fmt, ...)
{
    va_list ap;
    int n = 0;

    if (fmt == 0)
        return -1;
    va_start(ap, fmt);
    while (*fmt) {
        if (*fmt != '%') {
            putchar((unsigned char)*fmt++);
            n++;
            continue;
        }
        fmt++;
        if (*fmt == 0)
            break;
        if (*fmt == '%') {
            putchar('%');
            n++;
        } else if (*fmt == 'c') {
            putchar((unsigned char)va_arg(ap, int));
            n++;
        } else if (*fmt == 's') {
            n += emit_str(va_arg(ap, const char *));
        } else if (*fmt == 'd') {
            int v = va_arg(ap, int);

            if (v < 0) {
                putchar('-');
                n++;
                n += (int)emit_uint((unsigned int)(-(v + 1)) + 1u, 10u);
            } else {
                n += (int)emit_uint((unsigned int)v, 10u);
            }
        } else if (*fmt == 'u') {
            n += (int)emit_uint(va_arg(ap, unsigned int), 10u);
        } else if (*fmt == 'x') {
            n += (int)emit_uint(va_arg(ap, unsigned int), 16u);
        } else {
            putchar('%');
            putchar((unsigned char)*fmt);
            n += 2;
        }
        fmt++;
    }
    va_end(ap);
    return n;
}
