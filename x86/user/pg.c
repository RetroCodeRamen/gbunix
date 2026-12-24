/* PC-only pager. Packed as /usr/bin/pg.
 * more and less stay reserved for a future shared pager (C-032i, OQ-4, OQ-10).
 * Portable C against TanuX gbunix.h / unistd.h so the Game Boy edition can
 * adopt the same source later. Console size is the PC native VGA
 * 80x25 text screen, not the 160x144 Game Boy canvas, until a
 * console-width call exists (C-021). */

#include "gbunix.h"
#include "unistd.h"

#define PG_COLS      80u
#define PG_TEXT_ROWS 24u
#define PG_STDIN_MAX 4096u
#define PG_HIST      32u
#define PG_RBUF      64u
#define PG_DONE      0
#define PG_QUIT      1

static int src_fd;
static int src_is_file;
static unsigned char stdin_data[PG_STDIN_MAX];
static unsigned stdin_len;
static unsigned src_pos;
static unsigned src_size;
static unsigned char rbuf[PG_RBUF];
static unsigned rpos;
static unsigned rlen;
static int pushed = -1;
static unsigned hist[PG_HIST];
static unsigned hist_n;
static int last_status;

static unsigned slen(const char *s)
{
    unsigned n = 0;

    if (s == 0)
        return 0;
    while (s[n])
        n++;
    return n;
}

static void put_uint(unsigned n)
{
    char tmp[10];
    unsigned i = 0;

    if (n == 0) {
        gb_putc('0');
        return;
    }
    while (n > 0 && i < 10u) {
        tmp[i++] = (char)('0' + (n % 10u));
        n /= 10u;
    }
    while (i > 0)
        gb_putc((unsigned char)tmp[--i]);
}

static void src_rewind(void)
{
    src_pos = 0;
    rpos = 0;
    rlen = 0;
    pushed = -1;
    if (src_is_file && src_fd >= 0)
        (void)gb_raw_seek(src_fd, 0);
}

static int src_getc(void)
{
    int n;

    if (pushed >= 0) {
        n = pushed;
        pushed = -1;
        src_pos++;
        return n;
    }
    if (!src_is_file) {
        if (src_pos >= stdin_len)
            return -1;
        return (int)stdin_data[src_pos++];
    }
    if (rpos >= rlen) {
        n = gb_raw_read(src_fd, rbuf, PG_RBUF);
        if (n <= 0)
            return -1;
        rlen = (unsigned)n;
        rpos = 0;
    }
    src_pos++;
    return (int)rbuf[rpos++];
}

static void src_ungetc(int c)
{
    if (c < 0 || src_pos == 0)
        return;
    pushed = c;
    src_pos--;
}

static unsigned measure_file(int fd)
{
    unsigned total = 0;
    int n;

    if (gb_raw_seek(fd, 0) < 0)
        return 0;
    for (;;) {
        n = gb_raw_read(fd, rbuf, PG_RBUF);
        if (n <= 0)
            break;
        total += (unsigned)n;
    }
    (void)gb_raw_seek(fd, 0);
    rpos = 0;
    rlen = 0;
    return total;
}

static int slurp_stdin(void)
{
    int c;

    stdin_len = 0;
    while ((c = gb_getchar()) >= 0) {
        if (stdin_len >= PG_STDIN_MAX)
            return -1;
        stdin_data[stdin_len++] = (unsigned char)c;
    }
    src_is_file = 0;
    src_fd = -1;
    src_size = stdin_len;
    src_rewind();
    return 0;
}

static void clear_text_screen(void)
{
    /* gb_clear enters the GBC tile map. console_reset clears VGA text
     * and homes the cursor, matching GBC gb_console_reset. */
    (void)gb_console_reset();
}

static int next_wrapped_char(int *out)
{
    int c = src_getc();

    if (c < 0)
        return -1;
    if (c == '\t')
        c = ' ';
    else if (c != '\n' && (c < 32 || c > 126))
        c = '?';
    *out = c;
    return 0;
}

/* Advance one wrapped screen row. Returns 0 at end of source. */
static int skip_row(void)
{
    unsigned col = 0;
    int c;
    int saw = 0;

    for (;;) {
        if (next_wrapped_char(&c) < 0)
            return saw ? 1 : 0;
        saw = 1;
        if (c == '\n')
            return 1;
        col++;
        if (col >= PG_COLS) {
            if (next_wrapped_char(&c) >= 0 && c != '\n')
                src_ungetc(c);
            return 1;
        }
    }
}

static int skip_rows(unsigned n)
{
    unsigned i;

    src_rewind();
    for (i = 0; i < n; i++) {
        if (!skip_row())
            return 0;
    }
    return 1;
}

static unsigned percent_now(void)
{
    if (src_size == 0)
        return 100u;
    if (src_pos >= src_size)
        return 100u;
    return (src_pos * 100u) / src_size;
}

static void print_status(unsigned pct, int seekable)
{
    gb_puts("-- More -- (");
    put_uint(pct);
    gb_puts("%) Space page, Enter line, ");
    if (seekable)
        gb_puts("b back, ");
    gb_puts("q quit");
}

/* Draw a window starting at wrapped row start_row. Returns 1 if more
 * source remains after the window, 0 at end of file. */
static int draw_window(unsigned start_row, int seekable)
{
    unsigned row;
    unsigned col;
    int c;
    int more;

    if (!skip_rows(start_row) && start_row != 0) {
        clear_text_screen();
        return 0;
    }
    clear_text_screen();
    for (row = 0; row < PG_TEXT_ROWS; row++) {
        col = 0;
        for (;;) {
            if (next_wrapped_char(&c) < 0) {
                if (col > 0)
                    gb_putc('\n');
                return 0;
            }
            if (c == '\n') {
                gb_putc('\n');
                break;
            }
            gb_putc((unsigned char)c);
            col++;
            if (col >= PG_COLS) {
                /* VGA already wrapped after column 80. A following
                 * source newline would otherwise open a blank row. */
                if (next_wrapped_char(&c) >= 0 && c != '\n')
                    src_ungetc(c);
                break;
            }
        }
    }
    more = 0;
    {
        unsigned save = src_pos;
        int peek;

        if (next_wrapped_char(&peek) >= 0)
            more = 1;
        src_pos = save;
        if (src_is_file)
            (void)gb_raw_seek(src_fd, save);
        rpos = rlen;
    }
    if (!more)
        return 0;
    print_status(percent_now(), seekable);
    return 1;
}

static int wait_key(void)
{
    int c = gb_getchar_raw();

    if (c < 0)
        return 'q';
    return c;
}

static int is_quit_key(int key)
{
    return key == 'q' || key == 'Q' || key == 0x04;
}

/* Page one source. more_files means a later named file still follows.
 * q always ends the whole invocation. A non-final file waits on its
 * last screen so that screen can be read before the next file opens. */
static int page_source(int seekable, int more_files)
{
    unsigned start = 0;
    int more;
    int key;

    hist_n = 0;
    for (;;) {
        more = draw_window(start, seekable);
        if (!more) {
            if (!more_files)
                return PG_DONE;
            print_status(100u, seekable);
            for (;;) {
                key = wait_key();
                if (is_quit_key(key))
                    return PG_QUIT;
                if ((key == 'b' || key == 'B') && seekable) {
                    if (hist_n > 0) {
                        start = hist[--hist_n];
                        break;
                    }
                    continue;
                }
                if (key == ' ' || key == '\n' || key == '\r')
                    return PG_DONE;
            }
            continue;
        }
        key = wait_key();
        if (is_quit_key(key))
            return PG_QUIT;
        if (key == ' ') {
            if (hist_n < PG_HIST)
                hist[hist_n++] = start;
            start += PG_TEXT_ROWS;
            continue;
        }
        if (key == '\n' || key == '\r') {
            if (hist_n < PG_HIST)
                hist[hist_n++] = start;
            start += 1u;
            continue;
        }
        if ((key == 'b' || key == 'B') && seekable) {
            if (hist_n > 0)
                start = hist[--hist_n];
            continue;
        }
    }
}

static int later_named_file(int argc, char **argv, int i)
{
    int j;

    for (j = i + 1; j < argc; j++) {
        if (argv[j] != 0 && slen(argv[j]) != 0)
            return 1;
    }
    return 0;
}

static int page_file(const char *path, int more_files)
{
    int fd = gb_raw_open(path);
    int rc;

    if (fd < 0) {
        gb_puts("Unable to open\n");
        last_status = 2;
        return -1;
    }
    src_is_file = 1;
    src_fd = fd;
    src_size = measure_file(fd);
    src_rewind();
    rc = page_source(1, more_files);
    gb_raw_close(fd);
    src_fd = -1;
    return rc;
}

int main(int argc, char **argv)
{
    int i;
    int rc;

    last_status = 0;
    if (argc <= 1) {
        if (slurp_stdin() < 0) {
            gb_puts("Out of memory\n");
            return 1;
        }
        (void)page_source(0, 0);
        gb_putc('\n');
        return last_status;
    }
    for (i = 1; i < argc; i++) {
        if (argv[i] == 0)
            continue;
        if (slen(argv[i]) == 0)
            continue;
        rc = page_file(argv[i], later_named_file(argc, argv, i));
        if (rc == PG_QUIT)
            break;
    }
    gb_putc('\n');
    return last_status;
}
