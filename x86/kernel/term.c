#include "canvas.h"
#include "cpu.h"
#include "display.h"
#include "kbd.h"
#include "palette.h"
#include "power.h"
#include "sched.h"
#include "syscall.h"
#include "term.h"
#include "user_ctx.h"
#include "vga.h"

#include <stdint.h>

#define GB_REVERSE 128u

static uint8_t cells[TERM_GB_ROWS][TERM_GB_COLS];
static uint8_t row_pal[TERM_GB_ROWS];
static int tile_on;
static uint8_t pad_holdoff;

/*
 * Game Boy row palettes 0-7 (gb_rowcolor) as token attributes. The
 * Game Boy font draws glyphs in colour 3 on colour 0 (kernel/color.py),
 * so each palette is a text colour on a row background, as there.
 */
static uint8_t pal_attr(uint8_t pal, int reverse)
{
    static const uint8_t map[8] = {
        TX_ATTR(TX_VGA_INK, TX_VGA_CREAM),          /* 0 default */
        TX_ATTR(TX_VGA_CREAM, TX_VGA_NAVY),         /* 1 navy/cream */
        TX_ATTR(TX_VGA_CREAM, TX_VGA_ROW_TEAL),     /* 2 teal */
        TX_ATTR(TX_VGA_CREAM, TX_VGA_ROW_GREEN),    /* 3 green */
        TX_ATTR(TX_VGA_INK, TX_VGA_ROW_AMBER),      /* 4 amber */
        TX_ATTR(TX_VGA_CREAM, TX_VGA_ROW_RED),      /* 5 red */
        TX_ATTR(TX_VGA_BORDER_DARK, TX_VGA_ROW_GRAY), /* 6 gray */
        TX_ATTR(TX_VGA_INK, TX_VGA_ROW_SKY),        /* 7 blue */
    };
    uint8_t attr = map[pal & 7u];

    if (reverse)
        attr = (uint8_t)(((attr & 0x0Fu) << 4) | ((attr >> 4) & 0x0Fu));
    return attr;
}

static void paint_cell(unsigned row, unsigned col)
{
    uint8_t tile = cells[row][col];
    uint8_t ch = (uint8_t)(tile & 0x7Fu);
    uint8_t attr = pal_attr(row_pal[row], (tile & GB_REVERSE) != 0);
    unsigned vcol = col * 2u;

    if (ch < 32u || ch > 126u)
        ch = ' ';
    vga_put_cell(row, vcol, (char)ch, attr);
    vga_put_cell(row, vcol + 1u, ' ', attr);
}

static void take_keys(void)
{
    /* Drop the Enter that launched the app so it is not a GBC A. */
    kbd_drain();
    kbd_key_mode(1);
    pad_holdoff = (uint8_t)kbd_pad_held();
}

static void give_keys(void)
{
    pad_holdoff = 0;
    kbd_key_mode(0);
    kbd_drain();
}

void term_canvas_keys(int on)
{
    if (tile_on) /* already set, and still needed afterwards */
        return;
    if (on)
        take_keys();
    else
        give_keys();
}

static void enter_tile(void)
{
    unsigned r;
    unsigned c;

    if (tile_on)
        return;
    tile_on = 1;
    display_reload();
    take_keys();
    vga_scroll_lock(1);
    vga_fill(TX_ATTR_TEXT);
    for (r = 0; r < TERM_GB_ROWS; r++) {
        row_pal[r] = 0;
        for (c = 0; c < TERM_GB_COLS; c++)
            cells[r][c] = ' ';
    }
}

int term_active(void)
{
    return tile_on;
}

void term_leave(void)
{
    /* While the canvas shows, another program ended: keep its state. */
    if (!tile_on || canvas_active())
        return;
    tile_on = 0;
    give_keys();
    vga_scroll_lock(0);
    vga_clear();
}

static int pad_fresh(int bits)
{
    uint8_t held = (uint8_t)kbd_pad_held();

    pad_holdoff = (uint8_t)(pad_holdoff & held);
    return bits & ~(int)pad_holdoff;
}

/* Tile mode owns the screen, so Shift-scroll is discarded. A P4a text
 * wait still uses the VGA console and must apply those keys. */
static void term_take_scroll(void)
{
    if (tile_on || canvas_active())
        (void)kbd_scroll_take();
    else
        vga_scroll_service();
}

void term_sample(int *held, int *pressed)
{
    term_take_scroll();
    *pressed = pad_fresh(kbd_pad_pressed());
    *held = pad_fresh(kbd_pad_held()) | *pressed;
}

static int term_need_ident(void)
{
    if (!user_ctx_running() || !user_ident_held())
        return -SYS_EPERM;
    return 0;
}

int term_clear(void)
{
    unsigned r;
    unsigned c;

    if (term_need_ident() != 0)
        return -SYS_EPERM;
    enter_tile();
    for (r = 0; r < TERM_GB_ROWS; r++) {
        for (c = 0; c < TERM_GB_COLS; c++)
            cells[r][c] = ' ';
        row_pal[r] = 0;
    }
    vga_fill(TX_ATTR_TEXT);
    return 0;
}

int term_cell(uint32_t row, uint32_t col, uint32_t tile)
{
    if (term_need_ident() != 0)
        return -SYS_EPERM;
    if (row >= TERM_GB_ROWS || col >= TERM_GB_COLS)
        return -SYS_EINVAL;
    enter_tile();
    cells[row][col] = (uint8_t)tile;
    paint_cell((unsigned)row, (unsigned)col);
    return 0;
}

int term_refresh(void)
{
    unsigned r;
    unsigned c;

    if (term_need_ident() != 0)
        return -SYS_EPERM;
    canvas_release(user_ident_pid()); /* gb_refresh selects the text map */
    enter_tile();
    for (r = 0; r < TERM_GB_ROWS; r++) {
        for (c = 0; c < TERM_GB_COLS; c++)
            paint_cell(r, c);
    }
    return 0;
}

int term_rowcolor(uint32_t row, uint32_t palette)
{
    unsigned c;

    if (term_need_ident() != 0)
        return -SYS_EPERM;
    if (row >= TERM_GB_ROWS)
        return -SYS_EINVAL;
    enter_tile();
    row_pal[row] = (uint8_t)(palette & 7u);
    for (c = 0; c < TERM_GB_COLS; c++)
        paint_cell((unsigned)row, c);
    return 0;
}

int term_poll(void)
{
    int pressed;

    if (term_need_ident() != 0)
        return -SYS_EPERM;
    cpu_sti();
    /* GBC poll_key: rising edges only (docs/ABI.md, kernel/monitor.py).
     * Held modifiers belong on term_key / gb_key, not on poll. */
    term_take_scroll();
    pressed = pad_fresh(kbd_pad_pressed());
    if (pressed && !tile_on)
        vga_scroll_live();
    return pressed;
}

/* C-042b: a typed key also ends the wait, with its button bits or 0.
 * The program then reads the character with gb_key_char(). */
int term_key(void)
{
    int bits;
    int pressed;
    int typed;

    if (term_need_ident() != 0)
        return -SYS_EPERM;
    for (;;) {
        cpu_sti();
        power_poll();
        (void)kbd_sigint_take();
        term_take_scroll();
        /* Notice the release of a key held since enter_tile now, not at
         * its next press, or that press would be held off as well. */
        (void)pad_fresh(0);
        if (kbd_key_next(&bits, &typed)) {
            pressed = pad_fresh(bits);
            if (pressed || typed) {
                if (!tile_on)
                    vga_scroll_live();
                return pressed ? (pad_fresh(kbd_pad_held()) | pressed) : 0;
            }
            continue;
        }
        sched_cooperate();
    }
}

int term_getchar(uint32_t block)
{
    int ch;

    if (term_need_ident() != 0)
        return -SYS_EPERM;
    for (;;) {
        cpu_sti();
        power_poll();
        (void)kbd_sigint_take();
        term_take_scroll();
        ch = kbd_getchar();
        if (ch >= 0) {
            if (!tile_on)
                vga_scroll_live();
            return ch;
        }
        if (!block)
            return -1;
        sched_cooperate();
    }
}
