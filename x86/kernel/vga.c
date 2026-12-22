#include "io.h"
#include "vga.h"

#define VGA_BASE ((volatile uint16_t *)0xB8000)
#define VGA_COLS 80
#define VGA_ROWS 25
#define VGA_ATTR 0x07
#define VGA_TITLE_ATTR 0x0F

static unsigned vga_row;
static unsigned vga_col;
static uint8_t vga_attr;

static void vga_update_cursor(void)
{
    uint16_t pos = (uint16_t)(vga_row * VGA_COLS + vga_col);
    outb(0x3D4, 0x0F);
    outb(0x3D5, (uint8_t)(pos & 0xFF));
    outb(0x3D4, 0x0E);
    outb(0x3D5, (uint8_t)(pos >> 8));
}

static void vga_scroll(void)
{
    unsigned i;
    for (i = 0; i < (VGA_ROWS - 1) * VGA_COLS; i++)
        VGA_BASE[i] = VGA_BASE[i + VGA_COLS];
    for (i = 0; i < VGA_COLS; i++)
        VGA_BASE[(VGA_ROWS - 1) * VGA_COLS + i] = (uint16_t)(' ' | (VGA_ATTR << 8));
    vga_row = VGA_ROWS - 1;
}

void vga_init(void)
{
    vga_attr = VGA_ATTR;
    vga_clear();
}

void vga_clear(void)
{
    unsigned i;
    vga_row = 0;
    vga_col = 0;
    for (i = 0; i < VGA_ROWS * VGA_COLS; i++)
        VGA_BASE[i] = (uint16_t)(' ' | (VGA_ATTR << 8));
    vga_update_cursor();
}

void vga_putc(char c)
{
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
        VGA_BASE[vga_row * VGA_COLS + vga_col] =
            (uint16_t)(' ' | (vga_attr << 8));
    } else if (c == '\t') {
        vga_col = (vga_col + 8u) & ~7u;
    } else {
        VGA_BASE[vga_row * VGA_COLS + vga_col] =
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
    return VGA_BASE[row * VGA_COLS + col];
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

void vga_put_cell(unsigned row, unsigned col, char ch, uint8_t attr)
{
    if (row >= VGA_ROWS || col >= VGA_COLS)
        return;
    VGA_BASE[row * VGA_COLS + col] = (uint16_t)((uint8_t)ch | ((uint16_t)attr << 8));
}

void vga_fill(uint8_t attr)
{
    unsigned i;

    vga_row = 0;
    vga_col = 0;
    for (i = 0; i < VGA_ROWS * VGA_COLS; i++)
        VGA_BASE[i] = (uint16_t)(' ' | ((uint16_t)attr << 8));
    vga_update_cursor();
}

void vga_set_row_attr(unsigned row, uint8_t attr)
{
    unsigned col;

    if (row >= VGA_ROWS)
        return;
    for (col = 0; col < VGA_COLS; col++) {
        uint16_t cell = VGA_BASE[row * VGA_COLS + col];
        VGA_BASE[row * VGA_COLS + col] =
            (uint16_t)((cell & 0xFFu) | ((uint16_t)attr << 8));
    }
}
