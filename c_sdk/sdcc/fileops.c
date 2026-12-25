/* A foreground helper at the fourth task slot. Return 12 to delegate
 * a copy after this helper has been reaped. Never launch a fifth task. */
#include "gbui.h"
#include "shell_args.h"
#include "streams.h"
#include <unistd.h>
#include <string.h>
typedef gfx_u8 u8;
static char path[GB_PATH_MAX+1],name[GB_NAME_MAX+1],dest[GB_PATH_MAX+1],entry[GB_NAME_MAX+2];
static gbui_item actions[]={
 {5,2,16,1,1,"   New file"},
 {7,2,16,2,1,"   New folder"},
 {9,2,16,3,1,"    Rename"},
 {11,2,16,4,1,"    Delete"},
 {13,2,16,5,1,"     Copy"},
 {15,2,16,6,1,"  New picture"}
};
/* New picture: the blank GBP1 icon Paint starts from (tone 3 everywhere).
 * 68 bytes; the string's NUL terminator is never written. */
static const char blank[]="GBP1"
 "\377\377\377\377\377\377\377\377\377\377\377\377\377\377\377\377"
 "\377\377\377\377\377\377\377\377\377\377\377\377\377\377\377\377"
 "\377\377\377\377\377\377\377\377\377\377\377\377\377\377\377\377"
 "\377\377\377\377\377\377\377\377\377\377\377\377\377\377\377\377";
static u8 directory;
static int original_id;
static int draw(void){
    int id=gb_raw_resolve(path);
    u8 n,w,immutable;
    if(id<0||id!=original_id)return -1;
    directory=dir_next(id,0,entry)!=-2;
    immutable=path[1]=='r'&&path[2]=='o'&&path[3]=='m'&&(!path[4]||path[4]=='/');
    w=!immutable&&(directory||gb_raw_canwrite(path)==1)&&id!=gb_raw_resolve("/dev/null")&&id!=gb_raw_resolve("/dev/zero");
    actions[0].enabled=actions[1].enabled=actions[5].enabled=w&&directory;
    actions[2].enabled=actions[3].enabled=w&&path[1];
    actions[4].enabled=!directory&&id!=gb_raw_resolve("/dev/null")&&id!=gb_raw_resolve("/dev/zero");
    if(gbui_window(" File tools"))return -1;
    for(n=1;n<18;n++)ui_label(n,0,20,"",UI_NORMAL);
    ui_label(1,0,20," File actions",UI_PANEL);
    n=strlen(path);ui_label(3,0,20,path+(n>20?n-20:0),UI_PANEL);
    ui_label(16,0,20,directory?" Folder":" File",UI_NORMAL);
    ui_label(17,0,20," A Click B Back",UI_ACTIVE);
    return gbui_menu(actions,6);
}
static u8 valid_name(void){
    u8 n=0,c;
    if(!name[0]||!strcmp(name,".")||!strcmp(name,".."))return 0;
    while((c=name[n++]))if(c<33||c>126||c=='/')return 0;
    return 1;
}
/* Bytes written by action 1 (New file: empty) and 6 (New picture), by a>>2. */
static const u8 sizes[2]={0,sizeof blank-1};
static int create(u8 a){
    u8 n=strlen(path);
    if(n+strlen(name)+(n>1)>GB_PATH_MAX)return -1;
    strcpy(dest,path);if(n>1)dest[n++]='/';strcpy(dest+n,name);
    if(gb_raw_resolve(dest)>=0)return -1;
    if(a==2)return mkdir(dest);
    return gb_replace_if(dest,blank,sizes[a>>2],0,GB_ABSENT);
}
int main(void){
    const char *arg=shell_args();
    int k,r;
    u8 a;
    if(*arg!='/'||strlen(arg)>GB_PATH_MAX)return 2;
    strcpy(path,arg);original_id=gb_raw_resolve(path);
    if(ui_start()||draw())return 2;
    for(;;){
        k=ui_poll();
        if(k<0){ui_end();return 2;}
        if(gbui_close(k)||(k&GB_POINTER_SECONDARY)){ui_end();return 0;}
        a=gbui_action(actions,6,k);
        if(!a)continue;
        if(a==5){ui_end();return 12;}
        if(a==4){
            k=gbui_dialog(" Delete",directory?" Remove empty dir?":" Remove this file?"," Delete"," Cancel");
            if(k<0){ui_end();return 2;}
            if(k){draw();continue;}
            r=-1;
            if(gb_raw_resolve(path)==original_id && (dir_next(original_id,0,entry)!=-2)==directory)
                r=directory?gb_rmdir(path):gb_unlink(path);
        }else{
            k=gbui_prompt(a==3?"Rename: new name":"Name (" GBUI_STR(GB_NAME_MAX) " max)",name,GB_NAME_MAX);
            /* Clear the prompt from the text console before the GUI returns,
             * so no stale "Name (11 max)" stays in the text map. */
            gb_clear();gb_refresh();
            if(ui_start()||draw())return 2;
            if(k==1)continue;
            r=-1;
            if(!k&&valid_name()&&gb_raw_resolve(path)==original_id)r=a==3?gb_rename(path,name):create(a);
        }
        k=gbui_dialog(r?" Failed":" Done",r?" Operation refused":" Saved","   OK",0);
        if(k<0){ui_end();return 2;}
        if(!r){ui_end();return 0;}
        if(draw()){ui_end();return 2;}
    }
}
