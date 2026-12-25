#include "gbui.h"
#include "gbunix.h"

int ui_start(void)
{
    gb_clear();
    return 0;
}

void ui_end(void)
{
    gb_clear();
}

int ui_label(gfx_u8 row, gfx_u8 col, gfx_u8 width, const char *text,
             gfx_u8 palette)
{
    unsigned i;

    (void)palette;
    if (text == 0)
        text = "";
    for (i = 0; i < width; i++) {
        unsigned char ch = (unsigned char)text[i];

        if (ch == 0)
            ch = ' ';
        if (ch < 32 || ch > 126)
            ch = '.';
        if (gb_cell(row, (unsigned)col + i, ch) != 0)
            return -1;
        if (text[i] == 0) {
            while (++i < width) {
                if (gb_cell(row, (unsigned)col + i, ' ') != 0)
                    return -1;
            }
            break;
        }
    }
    return 0;
}

int gbui_window(const char *title)
{
    unsigned i;
    const char *s = title ? title : "";

    gb_clear();
    for (i = 0; i < 20u; i++) {
        unsigned char ch = (unsigned char)s[i];

        if (ch == 0)
            ch = ' ';
        gb_cell(0, i, ch | GB_REVERSE);
        if (s[i] == 0)
            s = "";
    }
    gb_refresh();
    return 0;
}

int gbui_prompt(const char *title, char *out, gfx_u8 max)
{
    /* GBUI.md: max 1..GB_LINE_MAX, out has max+1 bytes, -1 on bad bound
     * or oversized input, destination unchanged on cancel/error. The
     * kernel readline writes up to GB_LINE_MAX+1 bytes, so read into a
     * private buffer and copy only an accepted line. */
    char line[GB_LINE_MAX + 1];
    int n;
    int i;

    if (out == 0 || max == 0 || max > GB_LINE_MAX)
        return GBUI_ERROR;
    n = gb_console_readline(line, title ? title : ">", 0);
    if (n < 0)
        return GBUI_CANCEL;
    if (n > (int)max)
        return GBUI_ERROR;
    for (i = 0; i < n; i++)
        out[i] = line[i];
    out[n] = 0;
    return GBUI_OK;
}

/* Same results as c_sdk/sdcc/lib/gbui_text.c. Build that file instead
 * once the PC has gb_tile_row for its drawing half. */
gbui_text gbui_text_area;

int gbui_text_insert(char ch)
{
    gbui_text *t = &gbui_text_area;
    unsigned i;

    if (t->len >= t->max)
        return -1;
    for (i = t->len; i != t->pos; i--)
        t->buf[i] = t->buf[i - 1u];
    t->buf[i] = ch;
    t->pos++;
    t->len++;
    return 0;
}

int gbui_text_backspace(void)
{
    gbui_text *t = &gbui_text_area;
    unsigned i;

    if (t->pos == 0)
        return -1;
    t->pos--;
    t->len--;
    for (i = t->pos; i != t->len; i++)
        t->buf[i] = t->buf[i + 1u];
    return 0;
}

int gbui_dialog(const char *title, const char *message, const char *accept,
                const char *cancel)
{
    int key;

    (void)accept;
    gbui_window(title);
    ui_label(4, 0, 20, message ? message : "", 0);
    ui_label(8, 0, 20, cancel ? "Enter OK Esc no" : "Enter OK", 0);
    gb_refresh();
    for (;;) {
        key = gb_key();
        if (key < 0)
            return GBUI_ERROR;
        if (key & GB_B)
            return cancel ? GBUI_CANCEL : GBUI_OK;
        if (key & GB_A)
            return GBUI_OK;
    }
}
