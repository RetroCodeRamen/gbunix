#include "gbui.h"
int gbui_window(const char *title){
    if(ui_label(0,0,14,title,UI_ACTIVE))return -1;
    return ui_button(0,14,6," Close",1);
}
gfx_u8 gbui_close(int event){
    return event>=0 && (event&GB_POINTER_PRIMARY) && ui_hit(0,14,6,1);
}
