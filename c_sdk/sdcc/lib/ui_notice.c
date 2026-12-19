#include "ui.h"
/* Bounded one-button full-screen notice. A only works on the button. */
int ui_notice(const char *title,const char *message){
    int k;
    gfx_u8 n;
    if(ui_start())return -1;
    for(n=0;n<18;n++)ui_label(n,0,20,"",0);
    ui_label(0,0,20,title,1);
    ui_label(7,0,20,message,0);
    ui_button(10,6,8,"   OK",1);
    do {k=ui_poll();}while(k>=0 && !(k&GB_POINTER_SECONDARY) &&
                         !((k&GB_POINTER_PRIMARY)&&ui_hit(10,6,8,1)));
    ui_end();
    return k<0?-1:0;
}
