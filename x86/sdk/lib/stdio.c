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

struct emit {
    char *buf;
    unsigned int size;
    unsigned int used;
    int to_console;
};

static void emit_ch(struct emit *e, char c)
{
    if (e->to_console)
        putchar((unsigned char)c);
    else if (e->buf && e->size && e->used + 1u < e->size)
        e->buf[e->used] = c;
    e->used++;
}

static int emit_uint_to(struct emit *e, unsigned int v, unsigned int base,
                       int upper)
{
    char tmp[11];
    unsigned n = 0;
    int out = 0;

    if (v == 0) {
        emit_ch(e, '0');
        return 1;
    }
    while (v != 0 && n < sizeof tmp) {
        unsigned d = v % base;
        tmp[n++] = (char)(d < 10u ? '0' + d
                                  : (upper ? 'A' : 'a') + (d - 10u));
        v /= base;
    }
    while (n > 0) {
        emit_ch(e, tmp[--n]);
        out++;
    }
    return out;
}

static int emit_str_to(struct emit *e, const char *s)
{
    int n = 0;

    if (s == 0)
        s = "";
    while (*s) {
        emit_ch(e, *s++);
        n++;
    }
    return n;
}

static int format_to(struct emit *e, const char *fmt, va_list ap)
{
    int n = 0;

    if (fmt == 0)
        return -1;
    while (*fmt) {
        if (*fmt != '%') {
            emit_ch(e, *fmt++);
            n++;
            continue;
        }
        fmt++;
        if (*fmt == 0)
            break;
        if (*fmt == '%') {
            emit_ch(e, '%');
            n++;
        } else if (*fmt == 'c') {
            emit_ch(e, (char)(unsigned char)va_arg(ap, int));
            n++;
        } else if (*fmt == 's') {
            n += emit_str_to(e, va_arg(ap, const char *));
        } else if (*fmt == 'd') {
            int v = va_arg(ap, int);

            if (v < 0) {
                emit_ch(e, '-');
                n++;
                n += emit_uint_to(e, (unsigned int)(-(v + 1)) + 1u, 10u, 0);
            } else {
                n += emit_uint_to(e, (unsigned int)v, 10u, 0);
            }
        } else if (*fmt == 'u') {
            n += emit_uint_to(e, va_arg(ap, unsigned int), 10u, 0);
        } else if (*fmt == 'x') {
            n += emit_uint_to(e, va_arg(ap, unsigned int), 16u, 0);
        } else if (*fmt == 'X') {
            n += emit_uint_to(e, va_arg(ap, unsigned int), 16u, 1);
        } else {
            emit_ch(e, '%');
            emit_ch(e, *fmt);
            n += 2;
        }
        fmt++;
    }
    return n;
}

int printf(const char *fmt, ...)
{
    va_list ap;
    struct emit e;
    int n;

    e.buf = 0;
    e.size = 0;
    e.used = 0;
    e.to_console = 1;
    va_start(ap, fmt);
    n = format_to(&e, fmt, ap);
    va_end(ap);
    return n;
}

int snprintf(char *buf, unsigned int size, const char *fmt, ...)
{
    va_list ap;
    struct emit e;
    int n;

    e.buf = buf;
    e.size = size;
    e.used = 0;
    e.to_console = 0;
    va_start(ap, fmt);
    n = format_to(&e, fmt, ap);
    va_end(ap);
    if (buf && size)
        buf[(e.used < size) ? e.used : size - 1u] = 0;
    return n;
}
