#include "display.h"
#include "io.h"
#include "kbd.h"
#include "palette.h"
#include "vga.h"

#include <stdint.h>

#define VGA_TEXT ((volatile uint16_t *)0xB8000)
#define VGA_COLS DISP_NATIVE_COLS
#define VGA_ROWS DISP_NATIVE_ROWS
/* Console colours are palette tokens (C-043), see palette.h. */
#define VGA_ATTR TX_ATTR_TEXT
#define VGA_TITLE_ATTR TX_ATTR_TITLE
#define VGA_MARK_ATTR TX_ATTR_PILL

/* VGA attribute controller and DAC ports. */
#define VGA_AC_INDEX  0x3C0u
#define VGA_AC_READ   0x3C1u
#define VGA_AC_RESET  0x3DAu
#define VGA_AC_MODE   0x10u
#define VGA_AC_BLINK  0x08u
#define VGA_AC_SHOW   0x20u
#define VGA_DAC_WRITE 0x3C8u
#define VGA_DAC_DATA  0x3C9u

/* DAC colour per VGA text index, from the token table. */
static const uint32_t vga_dac[TX_VGA_COLORS] = {
    [TX_VGA_CREAM] = TX_RGB_CREAM,
    [TX_VGA_NAVY] = TX_RGB_NAVY,
    [TX_VGA_ROW_TEAL] = TX_RGB_ROW_TEAL,
    [TX_VGA_ROW_GREEN] = TX_RGB_ROW_GREEN,
    [TX_VGA_ROW_AMBER] = TX_RGB_ROW_AMBER,
    [TX_VGA_ROW_RED] = TX_RGB_ROW_RED,
    [TX_VGA_ROW_GRAY] = TX_RGB_ROW_GRAY,
    [TX_VGA_INK] = TX_RGB_INK,
    [TX_VGA_BORDER_DARK] = TX_RGB_BORDER_DARK,
    [TX_VGA_COPPER] = TX_RGB_COPPER,
    [TX_VGA_BORDER_LIGHT] = TX_RGB_BORDER_LIGHT,
    [TX_VGA_ACCENT_PAINT] = TX_RGB_ACCENT_PAINT,
    [TX_VGA_ACCENT_TASKS] = TX_RGB_ACCENT_TASKS,
    [TX_VGA_ROW_SKY] = TX_RGB_ROW_SKY,
    [TX_VGA_SPARE_INK] = TX_RGB_INK,
    [TX_VGA_SPARE_NAVY] = TX_RGB_NAVY,
};
#define VGA_PAST_MAX (VGA_SB_LINES - VGA_ROWS)
#define past \
    ((uint16_t (*)[VGA_COLS])(uintptr_t)VGA_SB_PHYS)
#define live_save \
    ((uint16_t (*)[VGA_COLS])(uintptr_t)(VGA_SB_PHYS + \
        (uint32_t)VGA_PAST_MAX * VGA_COLS * 2u))

_Static_assert(VGA_PAST_MAX * VGA_COLS * 2u + VGA_ROWS * VGA_COLS * 2u ==
                   VGA_SB_BYTES,
               "scrollback window is not 400 lines of VGA cells");

/* The text screen, or a copy in RAM while a graphics mode is on. All
 * text output goes through vga_mem, so none is lost meanwhile. */
static uint16_t text_copy[VGA_ROWS * VGA_COLS];
static volatile uint16_t *vga_mem = VGA_TEXT;
static unsigned vga_row;
static unsigned vga_col;
static uint8_t vga_attr;
static uint8_t vga_cursor_start;
static unsigned past_head;
static unsigned past_count;
static unsigned live_saved;
static unsigned view_back;
static unsigned scroll_lock;

static uint16_t blank_cell(void)
{
    return (uint16_t)(' ' | (VGA_ATTR << 8));
}

static void vga_update_cursor(void)
{
    uint16_t pos;

    if (vga_mem != VGA_TEXT) /* these registers serve graphics now */
        return;
    if (view_back != 0u || scroll_lock) {
        outb(0x3D4, 0x0A);
        outb(0x3D5, 0x20);
        return;
    }
    outb(0x3D4, 0x0A);
    outb(0x3D5, vga_cursor_start);
    pos = (uint16_t)(vga_row * VGA_COLS + vga_col);
    outb(0x3D4, 0x0F);
    outb(0x3D5, (uint8_t)(pos & 0xFF));
    outb(0x3D4, 0x0E);
    outb(0x3D5, (uint8_t)(pos >> 8));
}

static void save_live(void)
{
    unsigned r;
    unsigned c;

    for (r = 0; r < VGA_ROWS; r++) {
        for (c = 0; c < VGA_COLS; c++)
            live_save[r][c] = vga_mem[r * VGA_COLS + c];
    }
    live_saved = 1;
}

static void restore_live(void)
{
    unsigned r;
    unsigned c;

    if (!live_saved)
        return;
    for (r = 0; r < VGA_ROWS; r++) {
        for (c = 0; c < VGA_COLS; c++)
            vga_mem[r * VGA_COLS + c] = live_save[r][c];
    }
    live_saved = 0;
}

static uint16_t hist_cell(unsigned line, unsigned col)
{
    if (line < past_count) {
        unsigned idx = (past_head + VGA_PAST_MAX - past_count + line) % VGA_PAST_MAX;
        return past[idx][col];
    }
    line -= past_count;
    if (line < VGA_ROWS)
        return live_save[line][col];
    return blank_cell();
}

static unsigned hist_lines(void)
{
    return past_count + VGA_ROWS;
}

static unsigned max_view_back(void)
{
    if (past_count == 0)
        return 0;
    return past_count;
}

static void paint_marker(void)
{
    static const char mark[] = "SCROLL";
    unsigned i;
    unsigned col = VGA_COLS - 6u;

    if (view_back == 0)
        return;
    for (i = 0; i < 6u; i++)
        vga_mem[(VGA_ROWS - 1u) * VGA_COLS + col + i] =
            (uint16_t)((uint8_t)mark[i] | (VGA_MARK_ATTR << 8));
}

static void paint_back(void)
{
    unsigned r;
    unsigned c;
    unsigned total = hist_lines();
    unsigned bottom;
    unsigned top;

    if (view_back > max_view_back())
        view_back = max_view_back();
    if (view_back == 0) {
        restore_live();
        vga_update_cursor();
        return;
    }
    if (!live_saved)
        save_live();
    bottom = total - 1u - view_back;
    top = bottom + 1u - VGA_ROWS;
    for (r = 0; r < VGA_ROWS; r++) {
        for (c = 0; c < VGA_COLS; c++)
            vga_mem[r * VGA_COLS + c] = hist_cell(top + r, c);
    }
    paint_marker();
    vga_update_cursor();
}

static void push_past_row(unsigned row)
{
    unsigned c;

    for (c = 0; c < VGA_COLS; c++)
        past[past_head][c] = vga_mem[row * VGA_COLS + c];
    past_head = (past_head + 1u) % VGA_PAST_MAX;
    if (past_count < VGA_PAST_MAX)
        past_count++;
}

static void vga_scroll(void)
{
    unsigned i;

    push_past_row(0);
    for (i = 0; i < (VGA_ROWS - 1) * VGA_COLS; i++)
        vga_mem[i] = vga_mem[i + VGA_COLS];
    for (i = 0; i < VGA_COLS; i++)
        vga_mem[(VGA_ROWS - 1) * VGA_COLS + i] = blank_cell();
    vga_row = VGA_ROWS - 1;
}

static void past_reset(void)
{
    past_head = 0;
    past_count = 0;
    live_saved = 0;
    view_back = 0;
}

static void ac_write(uint8_t index, uint8_t value)
{
    (void)inb(VGA_AC_RESET); /* flip-flop to index state */
    outb(VGA_AC_INDEX, index);
    outb(VGA_AC_INDEX, value);
}

static uint8_t ac_read(uint8_t index)
{
    (void)inb(VGA_AC_RESET);
    outb(VGA_AC_INDEX, index);
    return inb(VGA_AC_READ);
}

/*
 * Render the palette tokens on VGA text (C-043). Text index i selects
 * DAC entry i, blink is off so indices 8-15 work as backgrounds, and
 * DAC entries 0-15 take the token colours (6 bits per channel).
 * Stage2 left BIOS mode 03h; nothing returns to the BIOS palette later.
 */
static void vga_palette_init(void)
{
    unsigned i;
    uint8_t mode;

    for (i = 0; i < TX_VGA_COLORS; i++)
        ac_write((uint8_t)i, (uint8_t)i);
    mode = ac_read(VGA_AC_MODE);
    ac_write(VGA_AC_MODE, (uint8_t)(mode & (uint8_t)~VGA_AC_BLINK));
    (void)inb(VGA_AC_RESET);
    outb(VGA_AC_INDEX, VGA_AC_SHOW);
    outb(VGA_DAC_WRITE, 0);
    for (i = 0; i < TX_VGA_COLORS; i++) {
        uint32_t rgb = vga_dac[i];

        outb(VGA_DAC_DATA, (uint8_t)((rgb >> 18) & 0x3Fu));
        outb(VGA_DAC_DATA, (uint8_t)((rgb >> 10) & 0x3Fu));
        outb(VGA_DAC_DATA, (uint8_t)((rgb >> 2) & 0x3Fu));
    }
}

void vga_init(void)
{
    uint8_t start;
    unsigned i;
    uint16_t *cells;

    vga_palette_init();
    vga_attr = VGA_ATTR;
    scroll_lock = 0;
    /* Conventional window is not kernel BSS, so entry.S does not clear it. */
    cells = (uint16_t *)(uintptr_t)VGA_SB_PHYS;
    for (i = 0; i < VGA_SB_BYTES / 2u; i++)
        cells[i] = blank_cell();
    past_reset();
    outb(0x3D4, 0x0A);
    start = (uint8_t)(inb(0x3D5) & 0x1Fu);
    vga_cursor_start = start ? start : 0x0E;
    vga_clear();
}

void vga_clear(void)
{
    unsigned i;

    vga_row = 0;
    vga_col = 0;
    past_reset();
    for (i = 0; i < VGA_ROWS * VGA_COLS; i++)
        vga_mem[i] = blank_cell();
    vga_update_cursor();
}

void vga_putc(char c)
{
    if (!scroll_lock) {
        if (view_back != 0u)
            vga_scroll_live();
        /* New output returns to the live bottom; drop Shift keys queued
         * while a program was printing so they do not apply at the prompt.
         * kbd_scroll_take preserves IF, including early boot and cli prints. */
        (void)kbd_scroll_take();
    }

    if (c == '\n') {
        vga_col = 0;
        vga_row++;
    } else if (c == '\r') {
        vga_col = 0;
    } else if (c == '\b') {
        if (vga_col > 0) {
            vga_col--;
        } else if (vga_row > 0) {
            vga_row--;
            vga_col = VGA_COLS - 1;
        } else {
            vga_update_cursor();
            return;
        }
        vga_mem[vga_row * VGA_COLS + vga_col] =
            (uint16_t)(' ' | (vga_attr << 8));
    } else if (c == '\t') {
        vga_col = (vga_col + 8u) & ~7u;
    } else {
        vga_mem[vga_row * VGA_COLS + vga_col] =
            (uint16_t)((uint8_t)c | (vga_attr << 8));
        vga_col++;
    }

    if (vga_col >= VGA_COLS) {
        vga_col = 0;
        vga_row++;
    }
    if (vga_row >= VGA_ROWS)
        vga_scroll();
    vga_update_cursor();
}

void vga_puts(const char *s)
{
    uint8_t saved = vga_attr;
    if (vga_row == 0 && vga_col == 0)
        vga_attr = VGA_TITLE_ATTR;
    while (*s)
        vga_putc(*s++);
    vga_attr = saved;
}

uint16_t vga_cell(unsigned row, unsigned col)
{
    if (row >= VGA_ROWS || col >= VGA_COLS)
        return 0;
    return vga_mem[row * VGA_COLS + col];
}

void vga_copy_row(unsigned row, char *out, unsigned cap)
{
    unsigned i;
    unsigned n;
    if (cap == 0)
        return;
    n = VGA_COLS;
    if (n + 1 > cap)
        n = cap - 1;
    for (i = 0; i < n; i++)
        out[i] = (char)(vga_cell(row, i) & 0xFF);
    while (n > 0 && out[n - 1] == ' ')
        n--;
    out[n] = 0;
}

int vga_rub(const char *keep, const char *rub)
{
    unsigned kept = 0;
    unsigned end;
    unsigned i;

    while (keep[kept])
        kept++;
    end = kept;
    while (rub[end - kept])
        end++;
    if (vga_col != end)
        return 0;
    for (i = 0; i < end; i++) {
        char want = i < kept ? keep[i] : rub[i - kept];

        if ((uint8_t)vga_cell(vga_row, i) != (uint8_t)want)
            return 0;
    }
    for (i = kept; i < end; i++)
        vga_mem[vga_row * VGA_COLS + i] = (uint16_t)(' ' | (vga_attr << 8));
    vga_col = kept;
    vga_update_cursor();
    return 1;
}

void vga_put_cell(unsigned row, unsigned col, char ch, uint8_t attr)
{
    if (row >= VGA_ROWS || col >= VGA_COLS)
        return;
    vga_mem[row * VGA_COLS + col] = (uint16_t)((uint8_t)ch | ((uint16_t)attr << 8));
}

void vga_fill(uint8_t attr)
{
    unsigned i;

    vga_row = 0;
    vga_col = 0;
    view_back = 0;
    live_saved = 0;
    for (i = 0; i < VGA_ROWS * VGA_COLS; i++)
        vga_mem[i] = (uint16_t)(' ' | ((uint16_t)attr << 8));
    vga_update_cursor();
}

void vga_set_row_attr(unsigned row, uint8_t attr)
{
    unsigned col;

    if (row >= VGA_ROWS)
        return;
    for (col = 0; col < VGA_COLS; col++) {
        uint16_t cell = vga_mem[row * VGA_COLS + col];
        vga_mem[row * VGA_COLS + col] =
            (uint16_t)((cell & 0xFFu) | ((uint16_t)attr << 8));
    }
}

void vga_scroll_lock(int on)
{
    if (view_back != 0u)
        vga_scroll_live();
    scroll_lock = on ? 1u : 0u;
    view_back = 0;
    live_saved = 0;
    if (on)
        past_reset();
}

void vga_scroll_live(void)
{
    if (scroll_lock) {
        view_back = 0;
        live_saved = 0;
        return;
    }
    if (view_back == 0u && !live_saved)
        return;
    view_back = 0;
    restore_live();
    vga_update_cursor();
}

void vga_scroll_by(int lines)
{
    unsigned maxb;

    if (scroll_lock || lines == 0 || vga_mem != VGA_TEXT)
        return;
    maxb = max_view_back();
    if (maxb == 0)
        return;
    if (lines < 0) {
        unsigned up = (unsigned)(-lines);
        if (!live_saved)
            save_live();
        if (view_back + up > maxb)
            view_back = maxb;
        else
            view_back += up;
    } else {
        unsigned down = (unsigned)lines;
        if (down >= view_back)
            view_back = 0;
        else
            view_back -= down;
    }
    paint_back();
}

void vga_text_hide(void)
{
    unsigned i;

    if (vga_mem != VGA_TEXT)
        return;
    vga_scroll_live();
    for (i = 0; i < VGA_ROWS * VGA_COLS; i++)
        text_copy[i] = VGA_TEXT[i];
    vga_mem = text_copy;
}

void vga_text_show(void)
{
    unsigned i;

    if (vga_mem == VGA_TEXT)
        return;
    for (i = 0; i < VGA_ROWS * VGA_COLS; i++)
        VGA_TEXT[i] = text_copy[i];
    vga_mem = VGA_TEXT;
    vga_update_cursor();
}

void vga_scroll_service(void)
{
    int delta;

    delta = kbd_scroll_take();
    if (scroll_lock)
        return;
    if (delta != 0)
        vga_scroll_by(delta);
}
