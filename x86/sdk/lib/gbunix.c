#include "gbunix.h"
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

static const char *base_of(const char *path)
{
    const char *base = path;

    if (path == 0)
        return 0;
    while (*path) {
        if (*path == '/')
            base = path + 1;
        path++;
    }
    return base;
}

int gb_raw_resolve(const char *path)
{
    char name[16];
    unsigned i;
    const char *want;

    if (path == 0 || path[0] == 0)
        return -1;
    want = base_of(path);
    if (want == 0 || want[0] == 0)
        return -1;
    for (i = 0; i < 16u; i++) {
        int n = tanux_syscall3(TANUX_SYS_READDIR, (int)i,
                               (int)(unsigned long)name, 16);
        unsigned k;

        if (n <= 0)
            return -1;
        k = 0;
        while (want[k] && name[k] && want[k] == name[k])
            k++;
        if (want[k] == 0 && name[k] == 0)
            return (int)(i + 1u);
        k = 0;
        while (path[k] && name[k] && path[k] == name[k])
            k++;
        if (path[k] == 0 && name[k] == 0)
            return (int)(i + 1u);
    }
    return -1;
}

int gb_console_session(unsigned int enable)
{
    int rc = tanux_syscall3(TANUX_SYS_CON_SESSION, (int)enable, 0, 0);

    return rc < 0 ? -1 : 0;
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

int gb_init_switch(unsigned int mode, const char *path)
{
    int rc = tanux_syscall3(TANUX_SYS_INIT_SWITCH, (int)mode,
                            (int)(unsigned long)path, 0);

    return rc < 0 ? -1 : rc;
}
