#include "gbunix.h"
#include "process.h"
#include "memory.h"
/* Native 20x18 tile monitor. All statistics are measured by kernel. */
static unsigned char count=1,mode=2,sort=0,selected=2,confirm=0,detail=0;
static unsigned char order[4]={1,2,3,4};
static unsigned int previous[5],share[5],delta[5];
static unsigned char sampled,attached;
static char names[5][12];
static void text(unsigned char y,unsigned char x,const char *s){
    while(*s && x<20)gb_cell(y,x++,(unsigned char)*s++);
}
static void num(unsigned char y,unsigned char x,unsigned int n,unsigned char width){
    static const unsigned int divs[]={10000,1000,100,10,1};
    unsigned char i,d;
    for(i=0;i<5;i++){
        d=0;while(n>=divs[i]){n-=divs[i];d++;}
        if(i>=5-width)gb_cell(y,x++,'0'+d);
    }
}
static void bar(unsigned char y,unsigned char x,unsigned int pct){
    unsigned char i;
    for(i=0;i<10;i++){
        gb_cellcolor(y,x+i,pct>=5+10*i?3:6);
    }
}
static unsigned int percent(unsigned int n,unsigned int total){
    unsigned int rem=0,result=0;unsigned char i;
    if(!total)return 0;
    for(i=0;i<100;++i){rem+=n;if(rem>=total){rem-=total;++result;}}
    return result;
}
static void sample(void){
    unsigned int n,total=0;
    unsigned char i,j,k;
    for(i=0;i<=count;++i){
        n=proc_info(i,PROC_TICKS);delta[i]=sampled?((n-previous[i])&32767u):0;
        previous[i]=n;total+=delta[i];
    }
    if(total && total<=32767u)for(i=0;i<=count;++i)share[i]=percent(delta[i],total);
    sampled=1;
    for(i=0;i<count;++i)order[i]=i+1;
    if(sort)for(i=0;i<count;++i)for(j=i+1;j<count;++j)
        if(share[order[j]]>share[order[i]]){k=order[i];order[i]=order[j];order[j]=k;}
}
static void getname(unsigned char pid){
    unsigned char i,j=0;int c;
    for(i=0;i<38;++i){
        c=proc_namechar(pid,i);if(c<=0)break;
        if(c==47)j=0;else if(j<11)names[pid][j++]=c;
    }
    names[pid][j]=0;
}
static void row(unsigned char pid,unsigned char y){
    int st=proc_info(pid,PROC_STATE);
    unsigned int val=mode==2?share[pid]:proc_info(pid,mode?PROC_DISPATCHES:PROC_TICKS);
    static const char state[]="XNRSBWL";
    if(pid==selected)gb_rowcolor(y,2);
    gb_cell(y,0,pid==selected?'>':' ');gb_cell(y,1,'0'+pid);
    gb_cell(y,3,st>=0&&st<=6?state[st]:'?');
    gb_cellcolor(y,3,st==0?6:(st>=4?4:3));
    if(mode==2){num(y,6,val,3);gb_cell(y,9,37);}else num(y,5,val,5);
    num(y,11,proc_info(pid,PROC_FDS),1);num(y,13,proc_info(pid,PROC_MAIL),1);
    text(y,15,names[pid]);
}
int main(int argc,char **argv){
    int key,st,i,j,used,live;
    if(argc>2){gb_puts("gbtop [PATH]");return 2;}
    attached=proc_info(0,PROC_PERSISTENT)==1;
    if(attached)count=PROC_MAX;
    else for(i=2;i<=(argc==2?2:PROC_MAX);++i){
        if(spawn(argc==2?argv[1]:"/usr/bin/topworker")!=i)break;
        count=i;
    }
    if(count==1){gb_puts("Cannot spawn task.");return 2;}
    for(i=1;i<=count;++i)getname(i);
    for(;;){
        sample();gb_clear();
        gb_rowcolor(0,1);gb_rowcolor(5,2);
        for(i=14;i<18;++i)gb_rowcolor(i,1);
        text(0,0,"GBTOP 0.6   SM83");
        text(1,0,"CPU");num(1,4,100-share[0],3);gb_cell(1,7,37);bar(1,9,100-share[0]);
        used=storage_capacity()?percent(storage_used(),storage_capacity()):0;text(2,0,"SRM");num(2,4,used,3);gb_cell(2,7,37);bar(2,9,used);
        live=0;for(i=0;i<8;++i)if(mem_info(i)!=MEM_FREE)++live;
        text(3,0,"RAM");num(3,4,live,1);text(3,5,"/8");bar(3,9,percent(live,8));
        text(4,0,sort?"Sort: CPU":"Sort: PID");
        text(5,0,mode==2?"PID S   %   F M NAME":(mode?"PID S TURNS F M NAME":"PID S TICKS F M NAME"));
        for(i=0;i<count;++i)row(order[i],6+i);
        text(10,0,"Idle");num(10,5,share[0],3);text(10,8,"% B/W/L wait");
        st=proc_info(selected,PROC_STATE);
        if(confirm && st){gb_rowcolor(11,5);text(11,0,"Kill worker? A:yes");}
        else if(st==0){gb_rowcolor(11,6);text(11,0,"Worker exit:");num(11,13,proc_info(selected,PROC_EXIT),3);}
        else text(11,0,"X exit F fd M mail");
        if(detail){
            text(12,0,names[selected]);text(13,0,"Ticks:");num(13,6,proc_info(selected,PROC_TICKS),5);
            text(13,12,"FD:");num(13,15,proc_info(selected,PROC_FDS),1);
        }else text(12,0,"START tick/turn/%");
        text(14,0,"UP/DOWN select");
        text(15,0,"LEFT/RIGHT sort/info");
        text(16,0,"SELECT kill A yes");
        text(17,0,"B exit monitor");
        gb_refresh();key=poll_key();
        if(key&GB_B){if(!attached)for(i=2;i<=count;++i)if(proc_info(i,PROC_STATE)!=0)proc_kill(i);break;}
        for(j=0;j<count && order[j]!=selected;++j){}
        if(key&GB_UP){selected=order[j?j-1:count-1];confirm=0;}
        if(key&GB_DOWN){selected=order[j+1<count?j+1:0];confirm=0;}
        if(key&GB_LEFT){sort=!sort;confirm=0;}
        if(key&GB_RIGHT)detail=!detail;
        if(key&GB_START){if(++mode==3)mode=0;}
        if(key&GB_SELECT){if(selected>1&&proc_info(selected,PROC_STATE)!=0)confirm=!confirm;}
        if(key&GB_A){if(confirm){proc_kill(selected);confirm=0;}else recv();}
        if(sleep_ticks(12)<0)return 2;
    }
    gb_puts("Monitor closed.");return 0;
}
