/* Compile-and-link check for the PC gfx.h (C-050, C-051). Uses the names
 * the way shared programs do: palette tokens in gb_rowcolor, and the
 * content area for a pointer clamp and centre (c_sdk/sdcc/mouse.h,
 * lib/ui_session.c). Built by `make -C x86 abi-test` with the SDK flags
 * (-Werror); never packed. hwtest checks the returned values. */
#include "gbunix.h"
#include "gfx.h"

int main(void)
{
    unsigned char xmax = (unsigned char)(gfx_area(GFX_AREA_W) - 1u);
    unsigned char ymax = (unsigned char)(gfx_area(GFX_AREA_H) - 1u);
    unsigned char x = gfx_area(GFX_AREA_W) / 2;
    unsigned char y = gfx_area(GFX_AREA_H) / 2;

    gb_rowcolor(0, GFX_PAL_NAVY);
    gb_rowcolor(5, GFX_PAL_MOUNTAIN);
    gb_rowcolor(13, GFX_PAL_COPPER);
    return xmax != 159 || ymax != 143 || x != 80 || y != 72 ||
           gfx_area(GFX_AREA_COLS) != 20u || gfx_area(GFX_AREA_ROWS) != 18u;
}
