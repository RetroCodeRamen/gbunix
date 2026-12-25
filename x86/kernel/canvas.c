#include "canvas.h"
#include "display.h"
#include "font8.h" /* generated from kernel/font.py */
#include "gfxdrv.h"
#include "palette.h"
#include "syscall.h"
#include "term.h"
#include "user_ctx.h"
#include "vga.h"

#include <stdint.h>

#define TILE_BYTES 16u
#define TILES_MAX  8u /* per call, as on the Game Boy */

#define ATTR_PALETTE 0x07u
#define ATTR_TILE    0x08u /* graphics tile; clear means font */
#define ATTR_FLIP_X  0x20u
#define ATTR_FLIP_Y  0x40u
#define ATTR_MASK    0x6Fu

struct cell {
    uint8_t tile;
    uint8_t attr;
};

static const uint32_t colors[GFX_COLORS] = {
    [CV_CREAM] = TX_RGB_CREAM,
    [CV_BORDER_LIGHT] = TX_RGB_BORDER_LIGHT,
    [CV_BORDER_DARK] = TX_RGB_BORDER_DARK,
    [CV_INK] = TX_RGB_INK,
    [CV_NAVY] = TX_RGB_NAVY,
    [CV_SLATE] = CV_RGB_SLATE,
    [CV_GRAY] = CV_RGB_GRAY,
    [CV_TEAL] = TX_RGB_ROW_TEAL,
    [CV_LAKE] = CV_RGB_LAKE,
    [CV_MIST] = CV_RGB_MIST,
    [CV_AMBER] = TX_RGB_ROW_AMBER,
    [CV_GOLD] = CV_RGB_GOLD,
    [CV_PEACH] = CV_RGB_PEACH,
    [CV_RED] = TX_RGB_ROW_RED,
    [CV_CLAY] = CV_RGB_CLAY,
    [CV_ROSE] = CV_RGB_ROSE,
};

static const uint8_t palettes[8][4] = CV_PALETTES;

/* These two stay from one program to the next, as in Game Boy VRAM. */
static uint8_t tiles[256][TILE_BYTES];
static struct cell map[DISP_CANVAS_ROWS][DISP_CANVAS_COLS];

static const struct gfx_driver *const drv = &gfx_vga12;
static int active;
static uint32_t owner;
static unsigned scale;
static unsigned left;
static unsigned top;

static void draw_cell(unsigned row, unsigned col)
{
    const struct cell *c = &map[row][col];
    const uint8_t *pal = palettes[c->attr & ATTR_PALETTE];
    uint8_t px[64];
    unsigned y;
    unsigned x;

    for (y = 0; y < 8u; y++) {
        unsigned line = c->attr & ATTR_FLIP_Y ? 7u - y : y;
        unsigned lo;
        unsigned hi;

        if (c->attr & ATTR_TILE) {
            lo = tiles[c->tile][line * 2u];
            hi = tiles[c->tile][line * 2u + 1u];
        } else {
            lo = font8[(c->tile & 127u) * 8u + line];
            if (c->tile & 128u) /* reverse video */
                lo ^= 0xFFu;
            hi = lo;
        }
        for (x = 0; x < 8u; x++) {
            unsigned bit = c->attr & ATTR_FLIP_X ? x : 7u - x;

            px[y * 8u + x] = pal[((lo >> bit) & 1u) | (((hi >> bit) & 1u) << 1)];
        }
    }
    drv->cell(left + col * 8u * scale, top + row * 8u * scale, px, scale);
}

static int need_ident(void)
{
    if (!user_ctx_running() || !user_ident_held())
        return -SYS_EPERM;
    /* While one program shows the canvas, no other may draw on it. */
    if (active && owner != user_ident_pid())
        return -SYS_EPERM;
    return 0;
}

int canvas_tiles(uint32_t first, uint32_t count, uint32_t data)
{
    uint8_t buf[TILES_MAX * TILE_BYTES];
    unsigned row;
    unsigned col;
    unsigned i;
    int rc = need_ident();

    if (rc != 0)
        return rc;
    if (count == 0 || count > TILES_MAX || first > 256u - count)
        return -SYS_EINVAL;
    if (user_ctx_copy_from_user(data, buf, count * TILE_BYTES) != 0)
        return -SYS_EFAULT;
    for (i = 0; i < count * TILE_BYTES; i++)
        tiles[first + i / TILE_BYTES][i % TILE_BYTES] = buf[i];
    if (!active)
        return 0;
    /* Cells that already use these tiles change at once. */
    for (row = 0; row < DISP_CANVAS_ROWS; row++) {
        for (col = 0; col < DISP_CANVAS_COLS; col++) {
            if ((map[row][col].attr & ATTR_TILE) &&
                map[row][col].tile - first < count)
                draw_cell(row, col);
        }
    }
    return 0;
}

int canvas_row(uint32_t where, uint32_t cells)
{
    struct cell buf[DISP_CANVAS_COLS];
    unsigned y = where & 0xFFu;
    unsigned x = (where >> 8) & 0xFFu;
    unsigned count = where >> 16;
    unsigned i;
    int rc = need_ident();

    if (rc != 0)
        return rc;
    if (y >= DISP_CANVAS_ROWS || count == 0 || count > DISP_CANVAS_COLS ||
        x > DISP_CANVAS_COLS - count)
        return -SYS_EINVAL;
    if (user_ctx_copy_from_user(cells, buf, count * 2u) != 0)
        return -SYS_EFAULT;
    for (i = 0; i < count; i++) {
        map[y][x + i].tile = buf[i].tile;
        map[y][x + i].attr = buf[i].attr & ATTR_MASK;
        if (active)
            draw_cell(y, x + i);
    }
    return 0;
}

int canvas_active(void)
{
    return active;
}

int canvas_show(uint32_t page)
{
    unsigned row;
    unsigned col;
    int rc = need_ident();

    if (rc != 0)
        return rc;
    if (page > 1u)
        return -SYS_EINVAL;
    if (page == 0u) {
        canvas_hide();
        return 0;
    }
    if (active)
        return 0;
    term_canvas_keys(1);
    display_reload();
    scale = display_scale();
    left = (drv->width - DISP_CANVAS_W * scale) / 2u;
    top = (drv->height - DISP_CANVAS_H * scale) / 2u;
    vga_text_hide();
    active = 1;
    owner = user_ident_pid();
    drv->enter(colors);
    drv->fill(CV_CREAM);
    for (row = 0; row < DISP_CANVAS_ROWS; row++) {
        for (col = 0; col < DISP_CANVAS_COLS; col++)
            draw_cell(row, col);
    }
    drv->show();
    return 0;
}

void canvas_hide(void)
{
    if (!active)
        return;
    active = 0;
    owner = 0;
    drv->leave();
    vga_text_show();
    term_canvas_keys(0);
}

void canvas_release(uint32_t pid)
{
    if (active && owner == pid)
        canvas_hide();
}
