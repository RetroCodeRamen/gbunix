#include "gbui.h"
int gbui_dialog(const char *title,const char *message,const char *accept,const char *cancel){
    int k;
    gfx_u8 row;
    if(ui_label(5,1,18,title,UI_ACTIVE))return -1;
    for(row=6;row<=11;row++)if(ui_label(row,1,18,row==7?message:"",UI_NORMAL))return -1;
    if(cancel){
        if(ui_button(10,2,8,accept,1)||ui_button(10,10,8,cancel,1))return -1;
    }else if(ui_button(10,6,8,accept,1))return -1;
    for(;;){
        k=ui_poll();
        if(k<0)return -1;
        if(k&GB_POINTER_SECONDARY)return cancel?1:0;
        if(k&GB_POINTER_PRIMARY){
            if(cancel){
                if(ui_hit(10,2,8,1))return 0;
                if(ui_hit(10,10,8,1))return 1;
            }else if(ui_hit(10,6,8,1))return 0;
        }
    }
}
