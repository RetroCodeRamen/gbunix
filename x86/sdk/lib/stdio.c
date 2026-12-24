#include "stdio.h"
#include "unistd.h"
#include "fcntl.h"

#include <stdarg.h>

/* PC open allocates fds 3–7. SDCC stream.c keeps four FILE slots for
 * fds 3–6. The extra slot matches the PC descriptor range. */
static FILE files[5];
FILE gb_stdin = { 0, 1, 0 }, gb_stdout = { 1, 1, 0 }, gb_stderr = { 2, 1, 0 };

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

FILE *fopen(const char *path, const char *mode)
{
    int flags, fd;
    unsigned char plus = 0, bin = 0;
    FILE *f;

    if (path == 0 || mode == 0 || *mode == 0)
        return 0;
    if (*mode == 'r')
        flags = O_RDONLY;
    else if (*mode == 'w')
        flags = O_WRONLY | O_CREAT | O_TRUNC;
    else if (*mode == 'a')
        flags = O_WRONLY | O_CREAT | O_APPEND;
    else
        return 0;
    ++mode;
    while (*mode) {
        if (*mode == '+' && !plus)
            plus = 1;
        else if (*mode == 'b' && !bin)
            bin = 1;
        else
            return 0;
        ++mode;
    }
    (void)bin;
    if (plus)
        flags = (flags & ~3) | O_RDWR;
    fd = open(path, flags);
    if (fd < 3 || fd > 7)
        return 0;
    f = &files[fd - 3];
    f->fd = (unsigned char)fd;
    f->active = 1;
    f->status = 0;
    return f;
}

int fclose(FILE *f)
{
    if (!f || !f->active || f->fd < 3)
        return EOF;
    if (close(f->fd) < 0) {
        f->status |= 2;
        return EOF;
    }
    f->active = 0;
    return 0;
}

int feof(FILE *f)
{
    return f && f->active && (f->status & 1);
}

int ferror(FILE *f)
{
    return !f || !f->active || (f->status & 2);
}

void clearerr(FILE *f)
{
    if (f && f->active)
        f->status = 0;
}

int fflush(FILE *f)
{
    return (!f || f->active) ? 0 : EOF;
}

int fgetc(FILE *f)
{
    unsigned char c;
    int n;

    if (!f || !f->active)
        return EOF;
    if (f->status & 1)
        return EOF;
    n = read(f->fd, &c, 1);
    if (n == 1)
        return c;
    f->status |= (n < 0 ? 2 : 1);
    return EOF;
}

int fputc(int c, FILE *f)
{
    unsigned char b = (unsigned char)c;

    if (!f || !f->active)
        return EOF;
    if (write(f->fd, &b, 1) == 1)
        return b;
    f->status |= 2;
    return EOF;
}

char *fgets(char *s, int n, FILE *f)
{
    char *p = s;
    int c;

    if (n <= 0 || !f || !f->active)
        return 0;
    while (--n > 0) {
        c = fgetc(f);
        if (c == EOF)
            break;
        *p++ = (char)c;
        if (c == 10)
            break;
    }
    if (p == s && feof(f))
        return 0;
    if (p == s && ferror(f))
        return 0;
    *p = 0;
    return s;
}

int fputs(const char *s, FILE *f)
{
    if (s == 0)
        return EOF;
    while (*s) {
        if (fputc((unsigned char)*s++, f) == EOF)
            return EOF;
    }
    return 0;
}

unsigned int fread(void *buf, unsigned int size, unsigned int count, FILE *f)
{
    unsigned char *p = buf;
    unsigned int done = 0;
    int n;
    unsigned int left, chunk;

    if (!size || !count || !f || !f->active || feof(f))
        return 0;
    while (done < count) {
        left = size;
        while (left) {
            chunk = left > 32767u ? 32767u : left;
            n = read(f->fd, p, chunk);
            if (n < 0) {
                f->status |= 2;
                return done;
            }
            if (!n) {
                f->status |= 1;
                return done;
            }
            p += n;
            left -= (unsigned int)n;
            if ((unsigned int)n < chunk && f->fd != 0) {
                f->status |= 1;
                return done;
            }
        }
        ++done;
    }
    return done;
}

unsigned int fwrite(const void *buf, unsigned int size, unsigned int count,
                    FILE *f)
{
    const unsigned char *p = buf;
    unsigned int done = 0, left, chunk;
    int n;

    if (!size || !count || !f || !f->active)
        return 0;
    while (done < count) {
        left = size;
        while (left) {
            chunk = left > 32767u ? 32767u : left;
            n = write(f->fd, p, chunk);
            if (n < 0 || (unsigned int)n != chunk) {
                f->status |= 2;
                return done;
            }
            p += n;
            left -= chunk;
        }
        ++done;
    }
    return done;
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
