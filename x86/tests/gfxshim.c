/* Compile-and-link check for the PC gfx.h (C-050, C-051). Uses the names
 * the way shared programs do: palette tokens in gb_rowcolor, and the
 * content area for a pointer clamp and centre (c_sdk/sdcc/mouse.h,
 * lib/ui_session.c). Built by `make -C x86 abi-test` with the SDK flags
 * (-Werror); never packed. hwtest checks the returned values. */
#include "gbunix.h"
#include "gfx.h"
#include "gbui.h"

/* C-056: the limits work as buffer sizes and, for the preview, as label
 * text, the way c_sdk/sdcc/fileview.c uses them. */
static const char preview[] = "Preview: " GBUI_STR(GBUI_PREVIEW_MAX) " max";
_Static_assert(sizeof preview == sizeof "Preview: 160 max",
               "GBUI_PREVIEW_MAX must be a plain three-digit number");
static char path[UI_PATH_MAX + 1], line[GB_LINE_MAX + 1];

/* The shared file picker compiles and links. No packed program runs it yet. */
int (*const pickers[])(const char *, char *) = { ui_pick, gbui_browse };

int main(void)
{
    unsigned char xmax = (unsigned char)(gfx_area(GFX_AREA_W) - 1u);
    unsigned char ymax = (unsigned char)(gfx_area(GFX_AREA_H) - 1u);
    unsigned char x = gfx_area(GFX_AREA_W) / 2;
    unsigned char y = gfx_area(GFX_AREA_H) / 2;

    gb_rowcolor(0, GFX_PAL_NAVY);
    gb_rowcolor(5, GFX_PAL_MOUNTAIN);
    gb_rowcolor(13, GFX_PAL_COPPER);
    if (preview[9] == 0 || path[UI_PATH_MAX] != 0 || line[GB_LINE_MAX] != 0)
        return 2;
    gbui_status = " Saved";
    if (path[0] && pickers[path[0] & 1](path, path))
        return 3;
    return xmax != 159 || ymax != 143 || x != 80 || y != 72 ||
           gfx_area(GFX_AREA_COLS) != 20u || gfx_area(GFX_AREA_ROWS) != 18u;
}
