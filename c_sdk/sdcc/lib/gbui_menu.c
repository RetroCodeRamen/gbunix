#include "gbui.h"
#define COLS ((gfx_u8)gfx_area(GFX_AREA_COLS))
#define ROWS ((gfx_u8)gfx_area(GFX_AREA_ROWS))
int gbui_menu(const gbui_item *items,gfx_u8 count){
    while(count--){
        if(!items->id || ui_button(items->row,items->col,items->width,items->text,items->enabled))return -1;
        items++;
    }
    return 0;
}
gfx_u8 gbui_action(const gbui_item *items,gfx_u8 count,int event){
    if(event<0||!(event&GB_POINTER_PRIMARY))return 0;
    while(count--){
        if(items->id&&items->enabled&&items->row<ROWS&&items->col<COLS&&items->width&&items->width<=COLS-items->col &&
           ui_hit(items->row,items->col,items->width,1))return items->id;
        items++;
    }
    return 0;
}
