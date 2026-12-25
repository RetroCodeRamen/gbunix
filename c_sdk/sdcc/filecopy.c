/* Copy into a new path. Stage in the destination directory; an atomic
 * same-directory rename publishes the completed file. Never overwrite. */
#include "gbui.h"
#include "shell_args.h"
#include "process.h"
#include <unistd.h>
#include <string.h>
static char src[GB_PATH_MAX+1],dst[GB_PATH_MAX+1],stage[GB_PATH_MAX+1];
static unsigned char buf[128];
static const char *name;
static int prepare(void){
    unsigned char n=strlen(dst),i=n,j,c;
    if(dst[0]!='/'||gb_raw_resolve(dst)>=0||dst[n-1]=='/')return -1;
    while(i>1&&dst[i-1]!='/')i--;
    name=dst+i;
    if(!*name||strlen(name)>GB_NAME_MAX||i+7>GB_PATH_MAX||!strcmp(name,".")||!strcmp(name,".."))return -1;
    for(j=0;(c=name[j]);j++)if(c<33||c>126)return -1;
    memcpy(stage,dst,i);strcpy(stage+i,".gbcopy");
    if(!strcmp(stage,dst)||gb_raw_resolve(stage)>=0)return -1;
    return 0;
}
static int copy(void){
    int a,b,n,r=-1;
    unsigned int total=0;
    /* Recheck absence after the confirmation modal yielded. */
    if(gb_raw_resolve(dst)>=0||gb_raw_resolve(stage)>=0)return -1;
    a=gb_raw_open(src);
    if(a<0)return -1;
    b=gb_raw_create(stage);
    if(b<0){gb_raw_close(a);return -1;}
    while((n=gb_raw_read(a,buf,sizeof(buf)))>0){
        if(n>65520u-total||gb_raw_write(b,buf,n)!=n)break;
        total+=n;
        yield();
    }
    if(gb_raw_close(a))n=-1;
    if(gb_raw_close(b))n=-1;
    if(!n)r=gb_rename(stage,name);
    if(r)gb_unlink(stage);
    return r;
}
static int draw(void){
    unsigned char n;
    if(gbui_window(" Copy file"))return -1;
    for(n=1;n<18;n++)ui_label(n,0,20,"",UI_NORMAL);
    n=strlen(src);ui_label(2,0,20,src+(n>20?n-20:0),UI_PANEL);
    n=strlen(dst);ui_label(4,0,20,dst+(n>20?n-20:0),UI_PANEL);
    return 0;
}
int main(void){
    const char *arg=shell_args();
    int k,id;
    if(*arg!='/'||strlen(arg)>GB_PATH_MAX)return 2;
    strcpy(src,arg);id=gb_raw_resolve(src);
    if(id<0||id==gb_raw_resolve("/dev/null")||id==gb_raw_resolve("/dev/zero"))return 2;
    k=gbui_prompt("Copy to: /path",dst,GB_PATH_MAX);
    if(k==1)return 0;
    if(ui_start()||draw())return 2;
    if(k<0||prepare()){
        gbui_dialog(" Failed"," Invalid or exists","   OK",0);ui_end();return 0;
    }
    k=gbui_dialog(" Copy"," Create new file?"," Copy"," Cancel");
    if(k){ui_end();return k<0?2:0;}
    draw();ui_label(7,1,18," Copying...",UI_ACTIVE);
    k=copy();
    gbui_dialog(k?" Failed":" Done",k?" Copy refused":" File copied","   OK",0);
    ui_end();return 0;
}
