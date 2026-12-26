#include "gbui.h"
#include "streams.h"
#include <unistd.h>
#include <string.h>
#define ROWS 9
typedef gfx_u8 u8;
static char folder[UI_PATH_MAX+1],names[ROWS][GB_NAME_MAX+2],dest[UI_PATH_MAX+1];
static u8 starts[UI_PICKER_PAGES],page,count,selected,manage;
static int next;
/* The status line and the bottom bar are the last two rows of the content
 * area (C-051; 16 and 17 on the Game Boy). The list above them is still a
 * fixed 20-column layout from row 0. */
#define BAR ((u8)(gfx_area(GFX_AREA_ROWS)-1))
#define COLS ((u8)gfx_area(GFX_AREA_COLS))
/* One-shot status line, shown once by the next listing. Every path that
 * sets it redraws (clearing it) before returning, so it is 0 on entry
 * unless the caller set it (gbui.h). */
const char *gbui_status;
static const char open_label[]="   Open";
static const ui_control chrome[]={
 {1,6,7,UI_PANEL," Home"},{1,13,7,UI_PANEL," Root"},
 {3,0,20,UI_PANEL," Name  (/ = folder)"},
 {13,7,6,UI_PANEL,"Refresh"},{14,0,20,UI_NORMAL," Select a file"},
 {15,10,10,UI_PANEL,"  Cancel"}
};
static void list_row(u8 n){
    ui_label(n+4,0,20,n<count?names[n]:"",selected==n?UI_ACTIVE:UI_NORMAL);
}
static void listing(void){
    int id=gb_raw_resolve(folder),idx=starts[page];
    u8 n;
    count=0;selected=255;next=-1;
    if(id>=0){
        while(count<ROWS){
            idx=dir_next(id,idx,names[count]);
            if(idx<0)break;
            idx++;count++;
        }
        if(count==ROWS)next=dir_next(id,idx,dest);
    }
    gbui_window(" Files");
    UI_DRAW(chrome);
    ui_label(BAR,0,COLS,manage?" Tools  A Click B Up":" A Click B Up",UI_ACTIVE+manage); /* manage 0/1: ACTIVE or PANEL */
    ui_button(1,0,6,"  Up",folder[1]!=0);
    n=strlen(folder);
    if(n>20){ui_label(2,0,1,"<",UI_PANEL);ui_label(2,1,19,folder+n-19,UI_PANEL);}
    else ui_label(2,0,20,folder,UI_PANEL);
    for(n=0;n<ROWS;n++)list_row(n);
    if(!count)ui_label(4,0,20,id<0||idx==-2?" Unavailable":" (empty)",UI_NORMAL);
    ui_button(13,0,7," < Prev",page!=0);
    ui_button(13,13,7," Next >",next>=0 && page<UI_PICKER_PAGES-1);
    ui_button(15,0,10,open_label,0);
    ui_label(BAR-1,0,COLS,gbui_status?gbui_status:"",UI_NORMAL);
    gbui_status=0;
}
static void parent(void){
    u8 n=strlen(folder);
    while(n>1 && folder[n-1]!='/')n--;
    folder[n>1?n-1:1]=0;
    page=0;
}
static int join(void){
    const char *s=names[selected];
    u8 n=strlen(folder),m=strlen(s),dir=s[m-1]=='/';
    /* A directory slash is a display suffix, not part of the path: copy
     * the m name bytes, then terminate over the slash (dir) or after it.
     * The highest index written is n+(n>1)+m-dir <= UI_PATH_MAX. */
    if(n+m+(n>1)-dir>UI_PATH_MAX)return -1;
    memcpy(dest,folder,n);
    if(n>1)dest[n++]='/';
    memcpy(dest+n,s,m);
    dest[n+m-dir]=0;
    return dir;
}
int gbui_pick_core(const char *start,char *out,u8 tools){
    int k,id,kind;
    u8 n,action;
    if(start){
        if(start[0]!='/' || strlen(start)>UI_PATH_MAX)return -1;
        strcpy(folder,start);
        n=strlen(folder);
        while(n>1 && folder[n-1]=='/')folder[--n]=0;
    }else if(!tools||!folder[0])return -1;
    page=starts[0]=0;manage=tools;
    if(ui_start())return -1;
    listing();
    for(;;){
        k=ui_poll();
        if(k<0){ui_end();return -1;}
        if(k&GB_POINTER_SECONDARY){parent();listing();continue;}
        if(!(k&GB_POINTER_PRIMARY))continue;
        if(gbui_close(k)||ui_hit(15,10,10,1)){ui_end();return 1;}
        action=manage&&ui_hit(BAR,0,7,1);
        if(ui_y==1){
            if(ui_x<6)parent();
            else {strcpy(folder,ui_x<13?"/home":"/");page=0;}
        }else if(ui_y>=4 && ui_y<4+ROWS && ui_y-4<count){
            n=selected;selected=ui_y-4;
            if(n<count)list_row(n);
            list_row(selected);
            ui_label(14,0,20,names[selected],UI_NORMAL);
            ui_button(15,0,10,open_label,1);
            continue;
        }else if(ui_y==13){
            if(ui_x<7){if(!page)continue;page--;}
            else if(ui_x<13)page=0;
            else {if(next<0||page==UI_PICKER_PAGES-1)continue;starts[++page]=next;}
        }else if(action||(ui_hit(15,0,10,1)&&selected<count)){
            if(selected<count)kind=join();
            else {strcpy(dest,folder);kind=1;}
            if(kind<0){gbui_status=" Path too long";}
            else {
                id=gb_raw_resolve(dest);
                if(id<0)gbui_status=" Entry changed";
                else if(action){k=GBUI_MANAGE;break;}
                else {
                    /* Revalidate by name, not a potentially reused record ID. */
                    k=dir_next(id,0,names[0]);
                    if(kind && k!=-2){strcpy(folder,dest);page=0;}
                    else if(!kind && k==-2){k=0;break;}
                    else gbui_status=" Entry changed";
                }
            }
        }else continue;
        listing();
    }
    /* The two selections share one exit (no other break in the loop). */
    strcpy(out,dest);ui_end();return k;
}

int gbui_browse(const char *start,char *out){return gbui_pick_core(start,out,1);}
