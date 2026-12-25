#include "gfx.h"
#include "tanux_sys.h"

unsigned int gfx_area(unsigned int what)
{
    switch (what) {
    case GFX_AREA_W:
        return 160u;
    case GFX_AREA_H:
        return 144u;
    case GFX_AREA_COLS:
        return 20u;
    default:
        return 18u;
    }
}

int gb_tiles(unsigned int first, unsigned int count, const void *data)
{
    return tanux_syscall3(TANUX_SYS_GFX_TILES, (int)first, (int)count,
                          (int)(unsigned long)data) < 0 ? -1 : 0;
}

/* Three small arguments share one register; the kernel checks the ranges. */
int gb_tile_row(unsigned int y, unsigned int x, unsigned int count,
                const gfx_cell *cells)
{
    if (y > 255u || x > 255u || count > 255u)
        return -1;
    return tanux_syscall3(TANUX_SYS_GFX_ROW, (int)(y | x << 8 | count << 16),
                          (int)(unsigned long)cells, 0) < 0 ? -1 : 0;
}

int gb_gfx_show(unsigned int page)
{
    return tanux_syscall3(TANUX_SYS_GFX_SHOW, (int)page, 0, 0) < 0 ? -1 : 0;
}
