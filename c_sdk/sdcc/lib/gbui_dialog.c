#include "gbui.h"
/* 18x7 cells, centred in the content area (C-051); 5 and 1 at 20x18. */
#define ROW ((gfx_u8)((gfx_area(GFX_AREA_ROWS)-7)/2))
#define COL ((gfx_u8)((gfx_area(GFX_AREA_COLS)-18)/2))
int gbui_dialog(const char *title,const char *message,const char *accept,const char *cancel){
    int k;
    gfx_u8 row;
    if(ui_label(ROW,COL,18,title,UI_ACTIVE))return -1;
    for(row=ROW+1;row<=ROW+6;row++)if(ui_label(row,COL,18,row==ROW+2?message:"",UI_NORMAL))return -1;
    if(cancel){
        if(ui_button(ROW+5,COL+1,8,accept,1)||ui_button(ROW+5,COL+9,8,cancel,1))return -1;
    }else if(ui_button(ROW+5,COL+5,8,accept,1))return -1;
    for(;;){
        k=ui_poll();
        if(k<0)return -1;
        if(k&GB_POINTER_SECONDARY)return cancel?1:0;
        if(k&GB_POINTER_PRIMARY){
            if(cancel){
                if(ui_hit(ROW+5,COL+1,8,1))return 0;
                if(ui_hit(ROW+5,COL+9,8,1))return 1;
            }else if(ui_hit(ROW+5,COL+5,8,1))return 0;
        }
    }
}
