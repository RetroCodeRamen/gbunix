/* PC-only console probe. Packed as /usr/bin/conprobe.
 * Prints the shared gb_console_size values (C-041), one fixed
 * gbui_text_type run (C-022d), then echoes the codes that shared
 * gb_key_char returns (C-042) until Enter.
 * Exit 0 after Enter, 2 if no key arrives in time. */

#include "gbui.h"
#include "gbunix.h"
#include "process.h"

/* Same keys and 4-byte area as the Game Boy tests/test_key_char.py:
 * '.' for a change, 'r' for a refused key, then the text with LF as '|'. */
static void put_text_type(void)
{
    static const int seq[] = {
        'h', 'i', GB_KEY_BACKSPACE, GB_KEY_ENTER, 9, 127, 31, 'x', 'y', 'z'
    };
    static char buf[8];
    unsigned i;

    gbui_text_area.buf = buf;
    gbui_text_area.max = 4;
    gb_puts("text ");
    for (i = 0; i < sizeof seq / sizeof seq[0]; i++)
        gb_putc(gbui_text_type(seq[i]) ? 'r' : '.');
    gbui_text_area.pos = 0;
    gb_putc(gbui_text_type(GB_KEY_BACKSPACE) ? 'r' : '.');
    gb_putc(' ');
    for (i = 0; i < gbui_text_area.len; i++)
        gb_putc(buf[i] == '\n' ? '|' : (unsigned char)buf[i]);
    gb_putc('\n');
}

static void put_line(const char *label, unsigned int value)
{
    char buf[12];
    unsigned n = sizeof buf;

    buf[--n] = 0;
    do {
        buf[--n] = (char)('0' + value % 10u);
        value /= 10u;
    } while (value && n > 0);
    gb_puts(label);
    gb_puts(buf + n);
    gb_putc('\n');
}

int main(void)
{
    unsigned waits = 0;
    int ch;

    put_line("cols ", gb_console_size(GB_CONSOLE_COLS));
    put_line("rows ", gb_console_size(GB_CONSOLE_ROWS));
    put_line("kept ", gb_console_size(GB_CONSOLE_KEPT));
    put_line("bad ", gb_console_size(99));
    put_text_type();
    gb_puts("keys\n");
    for (;;) {
        ch = gb_key_char();
        if (ch == GB_KEY_NONE) {
            if (++waits > 3000u) {
                gb_puts("no key\n");
                return 2;
            }
            (void)sleep_ticks(2);
            continue;
        }
        waits = 0;
        put_line("key ", (unsigned int)ch);
        if (ch == GB_KEY_ENTER)
            return 0;
    }
}
