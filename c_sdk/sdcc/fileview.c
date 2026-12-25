/* File preview helper: 10 = edit, 11 = run, 13 = paint, 14 = notes,
 * 0 = back. No child slot needed. */
#include "gbui.h"
#include "process.h"
#include "shell_args.h"
#include <unistd.h>
#include <string.h>
typedef gfx_u8 u8;
static char chosen[GB_PATH_MAX+1],preview[GBUI_PREVIEW_MAX],line[21];
/* n==68 must mean the whole file is a GBP1 icon, and the byte counters are
 * 8-bit. Fails to compile otherwise; costs no bytes. */
typedef char fileview_preview_range[(GBUI_PREVIEW_MAX>=69&&GBUI_PREVIEW_MAX<=255)?1:-1];
static const ui_control chrome[]={
 {15,10,10,UI_PANEL,"   Back"},{16,0,20,UI_NORMAL," A Click B Back"},{17,0,20,UI_ACTIVE," Files"}
};
static int viewer(void){
    int fd,n,k,id;
    u8 i,j,v,run=0,edit=0,art=0,at=0,text;
    fd=gb_raw_open(chosen);
    n=fd<0?-1:gb_raw_read(fd,preview,GBUI_PREVIEW_MAX);
    if(fd>=0 && gb_raw_close(fd))n=-1;
    if(n>=0){
        run=n>=8 && preview[0]=='G' && preview[1]=='B' && preview[2]=='X' && ((n>=16 && preview[3]==5)||(n>=8 && (preview[3]==4||preview[3]==6)));
        id=gb_raw_resolve(chosen);
        edit=!run && gb_raw_canwrite(chosen)==1 && id!=gb_raw_resolve("/dev/null") && id!=gb_raw_resolve("/dev/zero");
        art=n==68 && !memcmp(preview,"GBP1",4) && edit;
        for(i=0;i<n;i++)if(preview[i]!=10 && ((u8)preview[i]<32 || (u8)preview[i]>126))edit=0;
    }
    if(ui_start())return -1;
    gbui_window(" File preview");
    UI_DRAW(chrome);
    i=strlen(chosen);
    if(i>20){ui_label(1,0,1,"<",UI_PANEL);ui_label(1,1,19,chosen+i-19,UI_PANEL);}
    else ui_label(1,0,20,chosen,UI_PANEL);
    ui_label(2,0,20,run?" GBX executable":art?" GBP1 icon":n<0?" Read failed":"  Preview: " GBUI_STR(GBUI_PREVIEW_MAX) " max",UI_PANEL);
    for(i=3;i<14;i++){
        j=0;
        while(n>=0 && at<n && j<20 && !run && !art){
            v=preview[at++];if(v=='\n')break;
            if(v<32||v>126){v='.';edit=0;}
            line[j++]=v;
        }
        line[j]=0;ui_label(i,0,20,line,UI_NORMAL);
    }
    /* Text files offer both editors: Notes (graphical) on row 14 above
     * Edit (text) on row 15. Other types leave row 14 blank. */
    text=edit&&!art;
    ui_label(14,0,20,"",UI_NORMAL);
    if(text)ui_button(14,0,10,"   Notes",1);
    ui_button(15,0,10,run?"    Run":art?"   Paint":"   Edit",run||art||edit);
    for(;;){
        k=ui_poll();
        if(k<0){ui_end();return -1;}
        if(k&GB_POINTER_SECONDARY)break;
        if(!(k&GB_POINTER_PRIMARY))continue;
        if(gbui_close(k)||ui_hit(15,10,10,1))break;
        if(text&&ui_hit(14,0,10,1)){ui_end();return 14;}
        if((run||art||edit)&&ui_hit(15,0,10,1)){
            ui_end();
            return run?11:art?13:10;
        }
    }
    ui_end();return 0;
}
int main(void){
    const char *arg=shell_args();
    int k;
    if(*arg!='/'||strlen(arg)>GB_PATH_MAX){gb_puts("fileview FILE\n");return 2;}
    strcpy(chosen,arg);
    k=viewer();
    return k<0?2:k;
}
