#include "gbui.h"
/* Compact standalone acknowledgement: simpler than the two-button modal
 * so cramped applications need not link the complete dialog renderer.
 * OK, B and the title-bar Close it draws all dismiss it. */
int ui_notice(const char *title,const char *message){
    int k;
    gfx_u8 row;
    if(ui_start())return -1;
    gbui_window(title);
    for(row=1;row<18;row++)ui_label(row,0,20,"",UI_NORMAL);
    ui_label(5,1,18," Notice",UI_ACTIVE);
    ui_label(7,1,18,message,UI_NORMAL);
    ui_button(10,6,8,"   OK",1);
    do{k=ui_poll();}while(k>=0&&!(k&GB_POINTER_SECONDARY)&&!gbui_close(k)&&
       !((k&GB_POINTER_PRIMARY)&&ui_hit(10,6,8,1)));
    ui_end();return k<0?-1:0;
}
