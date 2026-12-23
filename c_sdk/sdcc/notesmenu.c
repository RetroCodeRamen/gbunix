/* Notes helper: the File menu and the "Discard changes?" dialog, drawn
 * over the Notes window that is still on the canvas (Notes redraws it on
 * return). Argument: mode 'm' (menu) or 'c' (Close), then '1' if the text
 * has unsaved changes. Exit status: 1 Save, 2 Save as, 3 Revert, 4 Close,
 * 0 nothing (menu dismissed with B or Start, or a discard cancelled).
 * Revert and Close ask first when there are changes. */
#include "gbui.h"
#include "shell_args.h"
typedef gfx_u8 u8;
/* Rows 1-4 over the text area. The title-bar Close also means Close. */
static const gbui_item items[]={
 {1,0,10,1,1," Save"},{2,0,10,2,1," Save as"},{3,0,10,3,1," Revert"},{4,0,10,4,1," Close"}
};
int main(void){
    const char *arg=shell_args();
    int k;
    u8 a=4;
    if(ui_start())return 0;
    if(arg[0]!='c'){
        a=0;
        if(!gbui_menu(items,4))for(;;){
            k=ui_poll();
            if(k<0||(k&(GB_POINTER_SECONDARY|GB_POINTER_MENU)))break;
            if(gbui_close(k)){a=4;break;}
            if((a=gbui_action(items,4,k)))break;
        }
    }
    if(a>2&&arg[1]=='1'&&
       gbui_dialog(a==3?" Revert":" Close"," Discard changes?"," Discard"," Cancel"))a=0;
    ui_end();
    return a;
}
