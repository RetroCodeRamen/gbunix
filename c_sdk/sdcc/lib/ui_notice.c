#include "gbui.h"
/* Compact standalone acknowledgement: simpler than the two-button modal
 * so cramped applications need not link the complete dialog renderer.
 * OK, B and the title-bar Close it draws all dismiss it. The text sits
 * where gbui_dialog puts it, centred in the content area (C-051). */
#define ROW ((gfx_u8)((gfx_area(GFX_AREA_ROWS)-7)/2))
#define COL ((gfx_u8)((gfx_area(GFX_AREA_COLS)-18)/2))
int ui_notice(const char *title,const char *message){
    int k;
    gfx_u8 row;
    if(ui_start())return -1;
    gbui_window(title);
    for(row=1;row<(gfx_u8)gfx_area(GFX_AREA_ROWS);row++)ui_label(row,0,(gfx_u8)gfx_area(GFX_AREA_COLS),"",UI_NORMAL);
    ui_label(ROW,COL,18," Notice",UI_ACTIVE);
    ui_label(ROW+2,COL,18,message,UI_NORMAL);
    ui_button(ROW+5,COL+5,8,"   OK",1);
    do{k=ui_poll();}while(k>=0&&!(k&GB_POINTER_SECONDARY)&&!gbui_close(k)&&
       !((k&GB_POINTER_PRIMARY)&&ui_hit(ROW+5,COL+5,8,1)));
    ui_end();return k<0?-1:0;
}
