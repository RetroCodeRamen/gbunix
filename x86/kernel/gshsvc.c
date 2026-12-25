#include "canvas.h"
#include "cpu.h"
#include "gshsvc.h"
#include "kbd.h"
#include "ns.h"
#include "power.h"
#include "ramdisk.h"
#include "serial.h"
#include "sched.h"
#include "syscall.h"
#include "term.h"
#include "user_ctx.h"
#include "vga.h"

#include <stdint.h>

static int session_on;

#define HIST_MAX 32u
static char hist[HIST_MAX][CONSOLE_LINE_MAX + 1u];
static unsigned hist_n;
static unsigned hist_len[HIST_MAX];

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

int gsh_console_session(uint32_t enable)
{
    session_on = enable ? 1 : 0;
    if (session_on)
        hist_n = 0;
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
    both_puts(user_cwd());
    return 0;
}

const char *gsh_cwd(void)
{
    return user_cwd();
}

int gsh_chdir(const char *path)
{
    char canon[NS_PATH_MAX];
    int rc;
    int kind;

    if (path == 0 || path[0] == 0)
        return -SYS_EINVAL;
    rc = ns_canon(user_cwd(), path, canon);
    if (rc != 0)
        return -rc;
    kind = ns_kind(canon);
    if (kind == NS_FILE)
        return -SYS_ENOENT;
    if (kind != NS_DIR)
        return -SYS_ENOENT;
    if (user_cwd_set(canon) != 0)
        return -SYS_ENOENT;
    return 0;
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

static void list_one(const char *name, uint32_t size, int is_dir, void *ctx)
{
    (void)ctx;
    both_puts(name);
    if (is_dir) {
        /* GBC console_list prints '/' after a directory name. */
        both_puts("/");
    } else {
        both_puts(" ");
        both_putu32(size);
    }
    both_puts("\n");
}

int gsh_console_list(const char *path)
{
    char canon[NS_PATH_MAX];
    const char *want;
    int rc;

    if (!ramdisk_ready())
        return -SYS_ENOENT;
    want = (path == 0 || path[0] == 0) ? "." : path;
    rc = ns_canon(user_cwd(), want, canon);
    if (rc != 0)
        return -rc;
    rc = ns_list(canon, list_one, 0);
    if (rc != 0)
        return -rc;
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

/* On the PC console the GBC title is an inline prompt. Drop a leading
 * "G-Shell" word and the spaces after it so the C-052 title
 * "G-Shell  /home" becomes "/home> ". An empty remainder prints "> ". */
static const char *prompt_remainder(const char *title)
{
    const char *p = title;

    if (p == 0)
        return "";
    if (p[0] == 'G' && p[1] == '-' && p[2] == 'S' && p[3] == 'h' &&
        p[4] == 'e' && p[5] == 'l' && p[6] == 'l' &&
        (p[7] == 0 || p[7] == ' ')) {
        p += 7;
        while (*p == ' ')
            p++;
    }
    return p;
}

static void hist_push(const char *line, unsigned len)
{
    unsigned i;
    unsigned slot;

    if (len == 0)
        return;
    if (hist_n < HIST_MAX) {
        slot = hist_n++;
    } else {
        for (i = 1; i < HIST_MAX; i++) {
            unsigned j;
            for (j = 0; j <= hist_len[i]; j++)
                hist[i - 1u][j] = hist[i][j];
            hist_len[i - 1u] = hist_len[i];
        }
        slot = HIST_MAX - 1u;
    }
    for (i = 0; i < len; i++)
        hist[slot][i] = line[i];
    hist[slot][len] = 0;
    hist_len[slot] = len;
}

static void redraw_line(char *line, unsigned *len, const char *next, unsigned nlen)
{
    unsigned i;

    while (*len > 0) {
        both_putc('\b');
        (*len)--;
    }
    for (i = 0; i < nlen; i++) {
        line[i] = next[i];
        both_putc(next[i]);
    }
    line[nlen] = 0;
    *len = nlen;
}

/* End a submitted line. G-Shell prints "> LINE" itself after each nonempty
 * line, because the Game Boy prompt leaves the screen. Take "> LINE" off
 * the screen again, so its reprint completes "/home> LINE" in the same
 * place and the command shows once (C-011b). When a job has printed into
 * the line, start a new line instead. The serial log cannot erase and
 * keeps both. */
static void end_line(const char *rest, int gsh, const char *line, unsigned len)
{
    char typed[CONSOLE_LINE_MAX + 3u];
    unsigned i;

    typed[0] = '>';
    typed[1] = ' ';
    for (i = 0; i <= len; i++)
        typed[i + 2u] = line[i];
    if (!gsh || len == 0 || !vga_rub(rest, typed))
        vga_putc('\n');
    serial_putc('\n');
}

int gsh_console_readline(uint32_t buf, uint32_t title, uint32_t flags)
{
    char prompt[CONSOLE_TITLE_MAX + 1u];
    char line[CONSOLE_LINE_MAX + 1u];
    char draft[CONSOLE_LINE_MAX + 1u];
    const char *rest;
    unsigned len = 0;
    unsigned i;
    unsigned hist_at;
    int browsing = 0;

    (void)flags;
    (void)session_on;
    if (!user_ctx_owned_range(buf, CONSOLE_LINE_MAX + 1u))
        return -SYS_EFAULT;
    if (copy_user_cstr(title, prompt, sizeof prompt) != 0)
        return -SYS_EFAULT;
    /* A full-screen program asks for a line: go back to the plain console,
     * with its cursor and text keys. The program draws again afterwards. */
    canvas_release(user_ident_pid());
    term_leave();
    rest = prompt_remainder(prompt);
    if (rest[0]) {
        both_puts(rest);
        both_puts("> ");
    } else {
        both_puts("> ");
    }

    hist_at = hist_n;
    draft[0] = 0;

    for (;;) {
        int ch;
        int pad;

        cpu_sti();
        power_poll();
        (void)kbd_sigint_take();
        vga_scroll_service();
        pad = kbd_pad_pressed();
        {
            int held = kbd_pad_held() | pad;

            /* GBC B+Up/Down scrolls output one row. Esc or Backspace is B. */
            if ((held & KBD_GB_B) && (pad & KBD_GB_UP)) {
                vga_scroll_by(-1);
                continue;
            }
            if ((held & KBD_GB_B) && (pad & KBD_GB_DOWN)) {
                vga_scroll_by(1);
                continue;
            }
        }
        if (pad & (KBD_GB_UP | KBD_GB_DOWN | KBD_GB_SELECT | KBD_GB_B |
                   KBD_GB_LEFT | KBD_GB_RIGHT | KBD_GB_A | KBD_GB_START))
            vga_scroll_live();
        /* Select+Up/Down is history, matching GBC. Alt held with an
         * arrow is Select. Up/Down alone also recall history at the
         * prompt (owner C-012). */
        if (pad & KBD_GB_UP) {
            if (hist_n > 0) {
                if (!browsing) {
                    for (i = 0; i < len; i++)
                        draft[i] = line[i];
                    draft[len] = 0;
                    hist_at = hist_n;
                    browsing = 1;
                }
                if (hist_at > 0) {
                    hist_at--;
                    redraw_line(line, &len, hist[hist_at], hist_len[hist_at]);
                }
            }
            continue;
        }
        if (pad & KBD_GB_DOWN) {
            if (browsing) {
                if (hist_at + 1u < hist_n) {
                    hist_at++;
                    redraw_line(line, &len, hist[hist_at], hist_len[hist_at]);
                } else {
                    unsigned dlen = 0;
                    while (draft[dlen])
                        dlen++;
                    redraw_line(line, &len, draft, dlen);
                    browsing = 0;
                    hist_at = hist_n;
                }
            }
            continue;
        }
        ch = kbd_getchar();
        if (ch < 0) {
            sched_cooperate();
            continue;
        }
        vga_scroll_live();
        cpu_cli();

        if (ch == 0x04) {
            /* Ctrl+D = B+Start: end of input, destination unchanged. */
            return -SYS_EINVAL;
        }
        if (ch == '\n') {
            line[len] = 0;
            end_line(rest, rest != prompt, line, len);
            hist_push(line, len);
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
            browsing = 0;
            continue;
        }
        if (ch < 32 || ch > 126)
            continue;
        if (len >= CONSOLE_LINE_MAX)
            continue;
        line[len++] = (char)ch;
        both_putc((char)ch);
        browsing = 0;
    }
}
