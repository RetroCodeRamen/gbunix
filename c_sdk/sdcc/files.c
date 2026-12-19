/* Native browser: picker -> preview -> optional explicit native app.
 * Reap preview before launching a child, even inside Desk's group. */
#include "ui.h"
#include "process.h"
#include "shell_args.h"
#include <string.h>
typedef gfx_u8 u8;
static char folder[38],chosen[38];
static void parent(void){
    u8 n=strlen(chosen);
    while(n>1 && chosen[n-1]!='/')n--;
    memcpy(folder,chosen,n);folder[n>1?n-1:1]=0;
}
static int launch(const char *path,const char *args){
    int child=spawn_fg(path,args);
    return child<0?-1:waitpid(child);
}
int main(void){
    const char *arg=shell_args();
    int k;
    strcpy(folder,"/home");
    if(*arg){if(*arg!='/'||strlen(arg)>UI_PATH_MAX){gb_puts("files [DIR]\n");return 2;}strcpy(folder,arg);}
    while((k=ui_pick(folder,chosen))==0){
        parent();
        k=launch("/usr/bin/fileview",chosen);
        if(k==10)k=launch("/usr/bin/edit",chosen);
        else if(k==11)k=launch(chosen,"");
        if(k)ui_notice(" Files"," Unable to open");
    }
    return k<0?2:0;
}
