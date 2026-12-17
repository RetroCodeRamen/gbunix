#include "gbunix.h"
#include "process.h"
/* Four tasks, hardware timer ticks or scheduler dispatches. */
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
static unsigned char count=1,mode=0;
static unsigned int previous[5],delta[5],share[5];
static unsigned char sampled;
static unsigned int percent(unsigned int n,unsigned int total){
    unsigned int rem=0,result=0;
    unsigned char i;
    if(!total)return 0;
    for(i=0;i<100;++i){
        rem+=n;
        if(rem>=total){rem-=total;++result;}
    }
    return result;
}
static void sample(void){
    unsigned int n,total=0;
    unsigned char i;
    for(i=0;i<=count;++i){
        n=proc_info(i,PROC_TICKS);
        delta[i]=sampled?((n-previous[i])&32767u):0;
        previous[i]=n;
        total+=delta[i];
    }
    if(total<=32767u && total){
        for(i=0;i<=count;++i)share[i]=percent(delta[i],total);
    }
    sampled=1;
}
static void row(int pid,unsigned int y,unsigned char selected){
    int st=proc_info(pid,PROC_STATE);
    unsigned int val=mode==2?share[pid]:proc_info(pid,mode?PROC_DISPATCHES:PROC_TICKS);
    unsigned int fd=proc_info(pid,PROC_FDS),mail=proc_info(pid,PROC_MAIL);
    static const char state[]="XNRSBWL";
    gb_cell(y,0,selected?'>':' ');
    gb_cell(y,1,'0'+pid);
    gb_cell(y,3,st>=0&&st<=6?state[st]:'?');
    if(mode==2){num(y,6,val,3);gb_cell(y,9,37);}else num(y,5,val,5);num(y,11,fd,1);num(y,13,mail,1);
    text(y,15,pid==1?"top":worker_name);
}
int main(int argc,char **argv){
    int key,st,used,i,live;
    unsigned char selected=2,confirm=0;
    if(argc>2){gb_puts("gbtop [PATH]");return 2;}
    if(argc==2){
        const char *p=argv[1];worker_name=p;while(*p){if(*p==47)worker_name=p+1;++p;}
    }
    for(i=2;i<=(argc==2?2:PROC_MAX);++i){
        if(spawn(argc==2?argv[1]:"/usr/bin/topworker")!=i)break;
        count=i;
    }
    if(count==1){gb_puts("Cannot spawn task.");return 2;}
    for(;;){
        sample();gb_clear();
        gb_rowcolor(0,1);gb_rowcolor(2,3);gb_rowcolor(3,7);gb_rowcolor(5,2);
        gb_rowcolor(5+selected,2);gb_rowcolor(14,1);gb_rowcolor(15,1);gb_rowcolor(16,1);gb_rowcolor(17,1);
        text(0,0,"GBTOP 0.3   SM83");
        text(1,0,mode==2?"Sampled active share":(mode?"Scheduler dispatches":"Active ticks (64Hz)"));
        text(2,0,"SRAM");used=storage_used();
        num(2,5,used,3);text(2,8,"/240 blocks");
        live=0;for(i=1;i<=count;++i)if(proc_info(i,PROC_STATE)!=0)++live;
        text(3,0,"WRAM");num(3,5,live+1,1);text(3,6,"/8 task+ctx");
        text(5,0,mode==2?"PID S   %   F M NAME":(mode?"PID S TURNS F M NAME":"PID S TICKS F M NAME"));
        for(i=1;i<=count;++i)row(i,5+i,selected==i);
        text(10,0,"Idle");num(10,5,share[0],3);text(10,8,"% B/W/L wait");
        st=proc_info(selected,PROC_STATE);
        if(st==0){gb_rowcolor(11,6);text(11,0,"Worker exit:");num(11,13,proc_info(selected,PROC_EXIT),3);}
        else if(confirm){gb_rowcolor(11,5);text(11,0,"Kill worker? A:yes");}
        else text(11,0,"X exit F fd M mail");
        text(12,0,"START tick/turn/%");
        text(14,0,"UP/DOWN select");
        text(15,0,"SELECT kill worker");
        text(16,0,"A confirm / receive");
        text(17,0,"B exit monitor");
        gb_refresh();
        key=poll_key();
        if(key&GB_B){for(i=2;i<=count;++i)if(proc_info(i,PROC_STATE)!=0)proc_kill(i);break;}
        if(key&GB_UP){selected=selected==1?count:selected-1;confirm=0;}
        if(key&GB_DOWN){selected=selected==count?1:selected+1;confirm=0;}
        if(key&GB_START){if(++mode==3)mode=0;}
        if(key&GB_SELECT){if(selected>1&&st!=0)confirm=!confirm;}
        if(key&GB_A){
            if(confirm){proc_kill(selected);confirm=0;}
            else recv();
        }
        if(sleep_ticks(12)<0)return 2;
    }
    gb_puts("Monitor closed.");
    return 0;
}
