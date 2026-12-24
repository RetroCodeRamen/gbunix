/* Independently compiled example of the standard desktop window contract. */
#include "gbui.h"
static char value[12]="Game Boy";
static const gbui_item menu[]={
 {1,0,7,1,1," Edit"},
 {1,7,7,2,1," About"},
 {1,14,6,3,0," Print"}
};
static int draw(void){
    unsigned char n;
    if(gbui_window(" GBUI Demo"))return -1;
    for(n=2;n<18;n++)ui_label(n,0,20,"",UI_NORMAL);
    ui_label(4,1,18," Native application",UI_ACTIVE);
    ui_label(7,1,18,value,UI_NORMAL);
    ui_label(17,0,20," A Click B Close",UI_ACTIVE);
    return gbui_menu(menu,3);
}
int main(void){
    int k;
    if(ui_start()||draw())return 2;
    for(;;){
        k=ui_poll();if(k<0){ui_end();return 2;}
        if(gbui_close(k)||(k&GB_POINTER_SECONDARY))break;
        switch(gbui_action(menu,3,k)){
            case 1:gbui_prompt("Your name (11 max)",value,11);
                   if(ui_start()||draw())return 2;break;
            case 2:gbui_dialog(" GBUI"," Toolkit example","   OK",0);draw();break;
        }
    }
    ui_end();return 0;
}
