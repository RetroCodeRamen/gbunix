#include "cpu.h"
#include "gshsvc.h"
#include "kbd.h"
#include "ramdisk.h"
#include "serial.h"
#include "syscall.h"
#include "user_ctx.h"
#include "vga.h"

#include <stdint.h>

static int session_on;
static char cwd[2] = "/";

static void both_putc(char c)
{
    if (c == '\b') {
        vga_putc('\b');
        serial_putc('\b');
        serial_putc(' ');
        serial_putc('\b');
        return;
    }
    vga_putc(c);
    serial_putc(c);
}

static void both_puts(const char *s)
{
    while (*s)
        both_putc(*s++);
}

static void both_putu32(uint32_t value)
{
    char tmp[11];
    char out[11];
    unsigned n = 0;
    unsigned i;

    if (value == 0) {
        both_puts("0");
        return;
    }
    while (value != 0) {
        tmp[n++] = (char)('0' + (value % 10u));
        value /= 10u;
    }
    for (i = 0; i < n; i++)
        out[i] = tmp[n - 1u - i];
    out[n] = 0;
    both_puts(out);
}

static int names_eq(const char *a, const char *b)
{
    while (*a && *b) {
        if (*a != *b)
            return 0;
        a++;
        b++;
    }
    return *a == 0 && *b == 0;
}

static const char *basename_of(const char *path)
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

int gsh_console_session(uint32_t enable)
{
    session_on = enable ? 1 : 0;
    return 0;
}

int gsh_console_reset(void)
{
    vga_clear();
    serial_puts("\n");
    return 0;
}

int gsh_console_pwd(void)
{
    both_puts(cwd);
    return 0;
}

const char *gsh_cwd(void)
{
    return cwd;
}

int gsh_chdir(const char *path)
{
    if (path == 0 || path[0] == 0)
        return -SYS_EINVAL;
    if (names_eq(path, "/") || names_eq(path, ".") || names_eq(path, cwd)) {
        cwd[0] = '/';
        cwd[1] = 0;
        return 0;
    }
    return -SYS_ENOENT;
}

int gsh_fs_rofs(const char *op)
{
    both_puts("fs: read-only filesystem");
    if (op && op[0]) {
        both_puts(" (");
        both_puts(op);
        both_puts(")");
    }
    both_puts("\n");
    return -SYS_EROFS;
}

int gsh_console_list(const char *path)
{
    uint32_t i;
    uint32_t n;
    char name[16];
    uint32_t size;
    const char *want;
    int listed = 0;

    if (!ramdisk_ready())
        return -SYS_ENOENT;
    if (path == 0 || path[0] == 0 || names_eq(path, ".") || names_eq(path, "/"))
        want = 0;
    else
        want = basename_of(path);

    n = ramdisk_file_count();
    for (i = 0; i < n; i++) {
        if (ramdisk_stat(i, name, sizeof name, &size) != 0)
            continue;
        if (want && want[0] && !names_eq(name, want))
            continue;
        both_puts(name);
        both_puts(" ");
        both_putu32(size);
        both_puts("\n");
        listed = 1;
    }
    if (want && want[0] && !listed)
        return -SYS_ENOENT;
    return 0;
}

static int copy_user_cstr(uint32_t uptr, char *out, unsigned cap)
{
    unsigned i;

    if (out == 0 || cap == 0)
        return SYS_EFAULT;
    if (uptr == 0) {
        out[0] = 0;
        return 0;
    }
    for (i = 0; i < cap; i++) {
        uint8_t ch;

        if (uptr + i < uptr)
            return SYS_EFAULT;
        if (!user_ctx_owned_range(uptr + i, 1u))
            return SYS_EFAULT;
        if (user_ctx_copy_from_user(uptr + i, &ch, 1u) != 0)
            return SYS_EFAULT;
        out[i] = (char)ch;
        if (ch == 0)
            return 0;
    }
    out[cap - 1u] = 0;
    return 0;
}

int gsh_console_readline(uint32_t buf, uint32_t title, uint32_t flags)
{
    char prompt[CONSOLE_TITLE_MAX + 1u];
    char line[CONSOLE_LINE_MAX + 1u];
    unsigned len = 0;
    unsigned i;

    (void)flags;
    (void)session_on;
    if (!user_ctx_owned_range(buf, CONSOLE_LINE_MAX + 1u))
        return -SYS_EFAULT;
    if (copy_user_cstr(title, prompt, sizeof prompt) != 0)
        return -SYS_EFAULT;
    if (prompt[0]) {
        both_puts(prompt);
        both_puts("> ");
    } else {
        both_puts("G-Shell> ");
    }

    for (;;) {
        int ch;

        cpu_sti();
        ch = kbd_getchar();
        if (ch < 0) {
            cpu_hlt();
            continue;
        }
        cpu_cli();

        if (ch == '\n') {
            both_putc('\n');
            line[len] = 0;
            for (i = 0; i <= len; i++) {
                uint8_t b = (uint8_t)line[i];
                if (user_ctx_copy_to_user(buf + i, &b, 1u) != 0)
                    return -SYS_EFAULT;
            }
            return (int)len;
        }
        if (ch == '\b') {
            if (len > 0) {
                len--;
                both_putc('\b');
            }
            continue;
        }
        if (ch < 32 || ch > 126)
            continue;
        if (len >= CONSOLE_LINE_MAX)
            continue;
        line[len++] = (char)ch;
        both_putc((char)ch);
    }
}
