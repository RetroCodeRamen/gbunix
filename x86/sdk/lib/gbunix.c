#include "gbunix.h"
#include "gfx.h"
#include "tanux_sys.h"
#include "unistd.h"

int gb_raw_open(const char *path);
int gb_raw_close(int fd);
int gb_raw_read(int fd, void *buf, unsigned int count);
int gb_raw_write(int fd, const void *buf, unsigned int count);
int gb_raw_resolve(const char *path);

int gb_saved_argc;
char **gb_saved_argv;

static unsigned slen(const char *s)
{
    unsigned n = 0;

    if (s == 0)
        return 0;
    while (s[n])
        n++;
    return n;
}

void gb_puts(const char *s)
{
    unsigned n;

    if (s == 0)
        return;
    n = slen(s);
    if (n == 0)
        return;
    (void)tanux_syscall3(TANUX_SYS_WRITE, 1, (int)(unsigned long)s, (int)n);
}

void gb_putc(unsigned int c)
{
    char ch = (char)c;

    (void)tanux_syscall3(TANUX_SYS_WRITE, 1, (int)(unsigned long)&ch, 1);
}

int gb_getchar(void)
{
    unsigned char ch;
    int n;

    n = tanux_syscall3(TANUX_SYS_READ, 0, (int)(unsigned long)&ch, 1);
    if (n <= 0)
        return -1;
    return (int)ch;
}

int gb_getchar_nb(void)
{
    return tanux_syscall3(TANUX_SYS_TERM_GETCHAR, 0, 0, 0);
}

int gb_getchar_raw(void)
{
    return tanux_syscall3(TANUX_SYS_TERM_GETCHAR, 1, 0, 0);
}

void gb_clear(void)
{
    (void)tanux_syscall3(TANUX_SYS_TERM_CLEAR, 0, 0, 0);
}

int gb_cell(unsigned int row, unsigned int col, unsigned int tile)
{
    int rc = tanux_syscall3(TANUX_SYS_TERM_CELL, (int)row, (int)col, (int)tile);

    return rc < 0 ? -1 : 0;
}

void gb_refresh(void)
{
    (void)tanux_syscall3(TANUX_SYS_TERM_REFRESH, 0, 0, 0);
}

int gb_key(void)
{
    return tanux_syscall3(TANUX_SYS_TERM_KEY, 0, 0, 0);
}

int gb_rowcolor(unsigned int row, unsigned int palette)
{
    int rc = tanux_syscall3(TANUX_SYS_TERM_ROWCOLOR, (int)row, (int)palette, 0);

    return rc < 0 ? -1 : 0;
}

int gb_cellcolor(unsigned int row, unsigned int col, unsigned int palette)
{
    (void)col;
    return gb_rowcolor(row, palette);
}

int gb_startup_arg(unsigned int which, char *buf)
{
    unsigned n = 0;
    int i;

    if (buf == 0)
        return -1;
    if (which == GB_START_NAME) {
        const char *s = "";

        if (gb_saved_argv && gb_saved_argv[0])
            s = gb_saved_argv[0];
        while (s[n] && n < GB_START_MAX) {
            buf[n] = s[n];
            n++;
        }
        buf[n] = 0;
        return (int)n;
    }
    if (which != GB_START_ARGS)
        return -1;
    if (gb_saved_argv) {
        for (i = 1; i < gb_saved_argc; i++) {
            const char *s = gb_saved_argv[i];

            if (i > 1 && n < GB_START_MAX)
                buf[n++] = ' ';
            while (s && *s && n < GB_START_MAX)
                buf[n++] = *s++;
        }
    }
    buf[n] = 0;
    return (int)n;
}

int gb_raw_open(const char *path)
{
    int rc;

    if (path == 0)
        return -1;
    rc = tanux_syscall3(TANUX_SYS_OPEN, (int)(unsigned long)path, 0, 0);
    return rc < 0 ? -1 : rc;
}

int gb_raw_create(const char *path)
{
    int rc;

    if (path == 0)
        return -1;
    rc = tanux_syscall3(TANUX_SYS_CREATE, (int)(unsigned long)path, 0, 0);
    return rc < 0 ? -1 : rc;
}

int gb_raw_openwrite(const char *path, unsigned int truncate)
{
    int rc;

    if (path == 0)
        return -1;
    rc = tanux_syscall3(TANUX_SYS_OPENWRITE, (int)(unsigned long)path,
                        (int)truncate, 0);
    return rc < 0 ? -1 : rc;
}

int gb_raw_close(int fd)
{
    int rc = tanux_syscall3(TANUX_SYS_CLOSE, fd, 0, 0);

    return rc < 0 ? -1 : 0;
}

int gb_raw_read(int fd, void *buf, unsigned int count)
{
    int rc;

    if (count == 0)
        return 0;
    if (buf == 0)
        return -1;
    rc = tanux_syscall3(TANUX_SYS_READ, fd, (int)(unsigned long)buf, (int)count);
    return rc < 0 ? -1 : rc;
}

int gb_raw_write(int fd, const void *buf, unsigned int count)
{
    int rc;

    if (count == 0)
        return 0;
    if (buf == 0)
        return -1;
    rc = tanux_syscall3(TANUX_SYS_WRITE, fd, (int)(unsigned long)buf, (int)count);
    return rc < 0 ? -1 : rc;
}

int gb_raw_seek(int fd, unsigned int offset)
{
    int rc = tanux_syscall3(TANUX_SYS_SEEK, fd, (int)offset, 0);

    return rc < 0 ? -1 : 0;
}

int gb_raw_end(int fd)
{
    int rc = tanux_syscall3(TANUX_SYS_END, fd, 0, 0);

    return rc < 0 ? -1 : 0;
}

int gb_raw_truncate(int fd)
{
    int rc = tanux_syscall3(TANUX_SYS_TRUNCATE, fd, 0, 0);

    return rc < 0 ? -1 : 0;
}

int gb_raw_canwrite(const char *path)
{
    if (path == 0)
        return -1;
    return tanux_syscall3(TANUX_SYS_CANWRITE, (int)(unsigned long)path, 0, 0);
}

int gb_replace_if(const char *path, const void *data, unsigned int len,
                  const void *expected, unsigned int expected_len)
{
    unsigned int blob[5];

    blob[0] = (unsigned int)(unsigned long)path;
    blob[1] = (unsigned int)(unsigned long)data;
    blob[2] = len;
    blob[3] = (unsigned int)(unsigned long)expected;
    blob[4] = expected_len;
    return tanux_syscall3(TANUX_SYS_REPLACE, (int)(unsigned long)blob, 0, 0);
}

int gb_raw_resolve(const char *path)
{
    int rc;

    if (path == 0 || path[0] == 0)
        return -1;
    rc = tanux_syscall3(TANUX_SYS_RESOLVE, (int)(unsigned long)path, 0, 0);
    return rc < 0 ? -1 : rc;
}

int gb_console_session(unsigned int enable)
{
    int rc = tanux_syscall3(TANUX_SYS_CON_SESSION, (int)enable, 0, 0);

    return rc < 0 ? -1 : 0;
}

unsigned int gb_console_size(unsigned int what)
{
    int rc;

    /* Unknown fields give the kept rows, as the Game Boy macro does. */
    if (what > GB_CONSOLE_KEPT)
        what = GB_CONSOLE_KEPT;
    rc = tanux_syscall3(TANUX_SYS_CONSOLE_SIZE, (int)what, 0, 0);
    return rc < 0 ? 0u : (unsigned int)rc;
}

/* Typed characters come from the kernel keyboard queue (term_getchar,
 * non-blocking). Enter arrives as LF and maps to GB_KEY_ENTER. Tab and
 * control bytes type nothing (C-042b). The Ctrl+D byte ends the read, so
 * its B+Start press is handled before anything typed after it. */
int gb_key_char(void)
{
    int ch;

    for (;;) {
        ch = tanux_syscall3(TANUX_SYS_TERM_GETCHAR, 0, 0, 0);
        if (ch < 0 || ch == 4 || ch == '\t')
            return GB_KEY_NONE;
        if (ch == '\n' || ch == '\r')
            return GB_KEY_ENTER;
        if (ch == '\b' || ch == 127)
            return GB_KEY_BACKSPACE;
        if (ch >= 32 && ch <= 126)
            return ch;
    }
}

int gb_console_reset(void)
{
    int rc = tanux_syscall3(TANUX_SYS_CON_RESET, 0, 0, 0);

    return rc < 0 ? -1 : 0;
}

int gb_console_pwd(void)
{
    int rc = tanux_syscall3(TANUX_SYS_CON_PWD, 0, 0, 0);

    return rc < 0 ? -1 : 0;
}

int gb_console_list(const char *path)
{
    int rc;

    if (path == 0)
        return -1;
    rc = tanux_syscall3(TANUX_SYS_CON_LIST, (int)(unsigned long)path, 0, 0);
    return rc < 0 ? -1 : 0;
}

int gb_console_readline(char *buf, const char *title, unsigned int flags)
{
    int rc;

    if (buf == 0)
        return -1;
    rc = tanux_syscall3(TANUX_SYS_CON_READLINE, (int)(unsigned long)buf,
                        (int)(unsigned long)title, (int)flags);
    return rc;
}

int dir_next(int dir, int start, char *entry)
{
    if (entry == 0)
        return -1;
    return tanux_syscall3(TANUX_SYS_DIR_NEXT, dir, start,
                          (int)(unsigned long)entry);
}

int stream_bind(int writer, int foreground, int input, int output)
{
    int blob[4];

    blob[0] = writer;
    blob[1] = foreground;
    blob[2] = input;
    blob[3] = output;
    return tanux_syscall3(TANUX_SYS_STREAM_BIND, (int)(unsigned long)blob, 0, 0) < 0
               ? -1
               : 0;
}

int stream_output_fd(void)
{
    return tanux_syscall3(TANUX_SYS_STREAM_OUT, 0, 0, 0);
}

int gb_init_switch(unsigned int mode, const char *path)
{
    int rc = tanux_syscall3(TANUX_SYS_INIT_SWITCH, (int)mode,
                            (int)(unsigned long)path, 0);

    return rc < 0 ? -1 : rc;
}

/* C-051 content area (provisional, gfx.h). The PC runs shared apps only
 * in Game Boy canvas mode, so the area is the full 20 x 18 cell screen
 * at row 0, column 0 (x86/kernel/display.h DISP_CANVAS_COLS / ROWS). */
unsigned int gfx_area(unsigned int what)
{
    switch (what) {
    case GFX_AREA_W:
        return 20u;
    case GFX_AREA_H:
        return 18u;
    default:
        return 0u;
    }
}
