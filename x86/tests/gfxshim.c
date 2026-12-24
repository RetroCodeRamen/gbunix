/* Compile-and-link check for the PC gfx.h shim (C-050 / C-051,
 * provisional). Mirrors the shared-app uses that failed at the
 * 2026-12-24 integration (c_sdk/sdcc/gbtop.c): palette tokens passed to
 * gb_rowcolor and the gfx_area content-area query. Built by
 * `make -C x86 abi-test` with the SDK flags (-Werror); never packed. */
#include "gbunix.h"
#include "gfx.h"

int main(void)
{
    unsigned int w = gfx_area(GFX_AREA_W);
    unsigned int h = gfx_area(GFX_AREA_H);

    gb_rowcolor(0, GFX_PAL_NAVY);
    gb_rowcolor(5, GFX_PAL_MOUNTAIN);
    gb_rowcolor(13, GFX_PAL_COPPER);
    if (w != 20u || h != 18u || gfx_area(GFX_AREA_X) != 0u ||
        gfx_area(GFX_AREA_Y) != 0u || gfx_area(99u) != 0u)
        return 1;
    return 0;
}
