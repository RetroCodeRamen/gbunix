#include "gbunix.h"
#include "process.h"
/* Fixed 20x18 cells. Counts are dispatches, NOT measured CPU time. */
static void text(unsigned int y,unsigned int x,const char *s){
    while(*s && x<20)gb_cell(y,x++,(unsigned char)*s++);
}
static void num(unsigned int y,unsigned int x,unsigned int n,unsigned char width){
    static const unsigned int divs[]={10000,1000,100,10,1};
    unsigned char i,d;
    for(i=0;i<5;i++){
        d=0;while(n>=divs[i]){n-=divs[i];d++;}
        if(i>=5-width)gb_cell(y,x++,'0'+d);
    }
}
static const char *worker_name="topworker";
static void row(int pid,unsigned int y,unsigned char selected){
    int st=proc_info(pid,PROC_STATE);
    unsigned int count=proc_info(pid,PROC_DISPATCHES);
    unsigned int fd=proc_info(pid,PROC_FDS),mail=proc_info(pid,PROC_MAIL);
    static const char state[]="XNRS";
    gb_cell(y,0,selected?'>':' ');
    gb_cell(y,1,'0'+pid);
    gb_cell(y,3,st>=0&&st<=3?state[st]:'?');
    num(y,5,count,5);
    num(y,11,fd,1);num(y,13,mail,1);
    text(y,15,pid==1?"top":worker_name);
}
int main(int argc,char **argv){
    int key,st,used;
    unsigned char selected=2,confirm=0;
    if(argc>2){gb_puts("gbtop [PATH]");return 2;}
    if(argc==2){const char *p=argv[1];worker_name=p;while(*p){if(*p==47)worker_name=p+1;++p;}}
    if(spawn(argc==2?argv[1]:"/usr/bin/topworker")!=2){gb_puts("Cannot spawn task.");return 2;}
    for(;;){
        gb_clear();
        gb_rowcolor(0,1);gb_rowcolor(2,3);gb_rowcolor(3,7);gb_rowcolor(5,2);
        gb_rowcolor(5+selected,2);gb_rowcolor(14,1);gb_rowcolor(15,1);gb_rowcolor(16,1);gb_rowcolor(17,1);
        text(0,0,"GBTOP 0.1   SM83");
        text(2,0,"SRAM");used=storage_used();
        num(2,5,used,3);text(2,8,"/240 blocks");
        text(3,0,"WRAM 3/8 task+ctx");
        text(5,0,"PID S TURNS F M NAME");
        row(1,6,selected==1);row(2,7,selected==2);
        text(9,0,"N ready R run S save");
        text(10,0,"X exited F fd M mail");
        st=proc_info(2,PROC_STATE);
        if(st==0){gb_rowcolor(11,6);text(11,0,"Worker exit:");num(11,13,proc_info(2,PROC_EXIT),3);}
        else if(confirm){gb_rowcolor(11,5);text(11,0,"Kill worker? A:yes");}
        else text(11,0,"Turns, not CPU %");
        text(14,0,"UP/DOWN select");
        text(15,0,"SELECT kill worker");
        text(16,0,"A confirm / receive");
        text(17,0,"B exit monitor");
        gb_refresh();
        key=poll_key();
        if(key&GB_B){if(st!=0)proc_kill(2);break;}
        if(key&(GB_UP|GB_DOWN)){selected=3-selected;confirm=0;}
        if(key&GB_SELECT){if(selected==2&&st!=0)confirm=!confirm;}
        if(key&GB_A){
            if(confirm){proc_kill(2);confirm=0;}
            else recv();
        }
        if(yield()<0)return 2;
    }
    gb_puts("Monitor closed.");
    return 0;
}
