#include "gbui.h"
/* Row 0 of the content area: the title, then Close in the last 6 columns. */
#define CLOSE ((gfx_u8)(gfx_area(GFX_AREA_COLS)-6))
int gbui_window(const char *title){
    if(ui_label(0,0,CLOSE,title,UI_ACTIVE))return -1;
    return ui_button(0,CLOSE,6," Close",1);
}
gfx_u8 gbui_close(int event){
    return event>=0 && (event&GB_POINTER_PRIMARY) && ui_hit(0,CLOSE,6,1);
}
