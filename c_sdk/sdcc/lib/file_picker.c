#include "gbui.h"
#include "streams.h"
#include <unistd.h>
#include <string.h>
#define ROWS 9
typedef gfx_u8 u8;
static char folder[38],names[ROWS][13],dest[38];
static u8 starts[28],page,count,selected,manage;
static int next;
static const char *message;
static const ui_control chrome[]={
 {1,6,7,2," Home"},{1,13,7,2," Root"},
 {3,0,20,2," Name  (/ = folder)"},
 {13,7,6,2,"Refresh"},{14,0,20,0," Select a file"},
 {15,10,10,2,"  Cancel"}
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
    ui_label(17,0,20,manage?" Tools  A Click B Up":" A Click B Up",manage?2:1);
    ui_button(1,0,6,"  Up",folder[1]!=0);
    n=strlen(folder);
    if(n>20){ui_label(2,0,1,"<",UI_PANEL);ui_label(2,1,19,folder+n-19,UI_PANEL);}
    else ui_label(2,0,20,folder,UI_PANEL);
    for(n=0;n<ROWS;n++)list_row(n);
    if(!count)ui_label(4,0,20,id<0||idx==-2?" Unavailable":" (empty)",0);
    ui_button(13,0,7," < Prev",page!=0);
    ui_button(13,13,7," Next >",next>=0 && page<27);
    ui_button(15,0,10,"   Open",0);
    ui_label(16,0,20,message?message:"",0);
    message=0;
}
static void parent(void){
    u8 n=strlen(folder);
    while(n>1 && folder[n-1]!='/')n--;
    folder[n>1?n-1:1]=0;
    page=0;
}
static int join(void){
    u8 n=strlen(folder),m=strlen(names[selected]);
    /* A directory slash is a display suffix, not part of the path. */
    if(n+m+(n>1)-(names[selected][m-1]=='/')>UI_PATH_MAX)return -1;
    memcpy(dest,folder,n);
    if(n>1)dest[n++]='/';
    if(names[selected][m-1]=='/'){memcpy(dest+n,names[selected],m-1);dest[n+m-1]=0;return 1;}
    memcpy(dest+n,names[selected],m+1);
    return 0;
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
    page=starts[0]=0;message=0;manage=tools;
    if(ui_start())return -1;
    listing();
    for(;;){
        k=ui_poll();
        if(k<0){ui_end();return -1;}
        if(k&GB_POINTER_SECONDARY){parent();listing();continue;}
        if(!(k&GB_POINTER_PRIMARY))continue;
        if(gbui_close(k)||ui_hit(15,10,10,1)){ui_end();return 1;}
        action=manage&&ui_hit(17,0,7,1);
        if(ui_y==1){
            if(ui_x<6)parent();
            else {strcpy(folder,ui_x<13?"/home":"/");page=0;}
        }else if(ui_y>=4 && ui_y<4+ROWS && ui_y-4<count){
            n=selected;selected=ui_y-4;
            if(n<count)list_row(n);
            list_row(selected);
            ui_label(14,0,20,names[selected],0);
            ui_button(15,0,10,"   Open",1);
            continue;
        }else if(ui_y==13){
            if(ui_x<7){if(!page)continue;page--;}
            else if(ui_x<13)page=0;
            else {if(next<0||page==27)continue;starts[++page]=next;}
        }else if(action||(ui_hit(15,0,10,1)&&selected<count)){
            if(selected<count)kind=join();
            else {strcpy(dest,folder);kind=1;}
            if(kind<0){message=" Path too long";}
            else {
                id=gb_raw_resolve(dest);
                if(id<0)message=" Entry changed";
                else if(action){strcpy(out,dest);ui_end();return GBUI_MANAGE;}
                else {
                    /* Revalidate by name, not a potentially reused record ID. */
                    k=dir_next(id,0,names[0]);
                    if(kind && k!=-2){strcpy(folder,dest);page=0;}
                    else if(!kind && k==-2){strcpy(out,dest);ui_end();return 0;}
                    else message=" Entry changed";
                }
            }
        }else continue;
        listing();
    }
}

int gbui_browse(const char *start,char *out){return gbui_pick_core(start,out,1);}
