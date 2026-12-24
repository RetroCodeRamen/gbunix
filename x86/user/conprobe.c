/* PC-only console probe. Packed as /usr/bin/conprobe.
 * Prints the shared gb_console_size values (C-039), then echoes the
 * codes that shared gb_key_char returns (C-042) until Enter.
 * Exit 0 after Enter, 2 if no key arrives in time. */

#include "gbunix.h"
#include "process.h"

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
