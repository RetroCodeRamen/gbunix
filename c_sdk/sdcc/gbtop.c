#include "gbunix.h"
#include "gfx.h"        /* C-050 palette tokens only */
#include "process.h"
#include "memory.h"
/* Native monitor over every held process identity: running, ready, blocked,
 * sleeping and uncollected (zombie). Identities come from the proc_next PID
 * cursor; only the visible rows are sampled and named, so the working set is
 * fixed by the screen, not by the size of the process table. */
#define ROWS 4
struct slotview{int pid,gen;unsigned int prev;unsigned char share,live;char name[6];};  /* 5 visible columns */
static struct slotview v[ROWS];
static unsigned int idle_prev,sum_prev,epoch;
static unsigned char idle_share,sampled,mode=2,confirm;
static int sel,top,confirmed,result=-99;
static unsigned char rootmonitor; /* -99: nothing run yet (spawn errors are -1..-4) */
static char input[GB_LINE_MAX+1];
/* Narrow cell coordinates locally; the ABI bridge widens them once. */
static void cell(unsigned char y,unsigned char x,unsigned char c){gb_cell(y,x,c);}
static void text(unsigned char y,unsigned char x,const char *s){
    /* All strings are screen-width literals or the bounded 5-byte row name.
       A newline continues at column 0 of the next row (one call per block). */
    unsigned char c;
    while(c=*s++)if(c==10){++y;x=0;}else cell(y,x++,c);
}
static void num(unsigned char y,unsigned char x,unsigned int n,unsigned char width){
    static const unsigned int divs[]={10000,1000,100,10,1};
    const unsigned int *p=divs;unsigned char d,skip=5-width;
    do {
        d='0';while(n>=*p){n-=*p;++d;}
        if(skip)--skip;else cell(y,x++,d);
    }while(++p!=divs+5);
}
/* Exact floor(100*n/total), no 32-bit multiply or divide. Seven binary
 * steps; each intermediate remainder is below 2*total <= 65534. */
static unsigned char percent(unsigned int n,unsigned int total){
    unsigned int rem=0;unsigned char result=0,mask;
    if(!total || n>total)return 0;
    for(mask=64;mask;mask>>=1){
        rem+=rem;result+=result;
        if(rem>=total){rem-=total;++result;}
        if(mask&100){
            rem+=n;
            if(rem>=total){rem-=total;++result;}
        }
    }
    return result;
}
/* Largest held PID below x, or -1. */
static int prev(int x){
    int p=0,q=-1;
    while((p=proc_next(p))>0 && p<x)q=p;
    return q;
}
static void getname(struct slotview *r){
    unsigned char i,j=0;int c;
    for(i=0;i<GB_PATH_MAX+1;++i){
        c=proc_namechar(r->pid,i);if(c<=0)break;
        if(c==47)j=0;else if(j<5)r->name[j++]=c;
    }
    r->name[j]=0;
}
/* Keep the cursor on a held identity and inside the visible page. */
static void layout(void){
    int p,g;unsigned char k;struct slotview *r;
    if(proc_info(sel,PROC_STATE)<0){p=proc_next(sel);sel=p>0?p:prev(sel);}
    if(sel<top)top=sel;
    /* sel is held and >= top, so advancing top always terminates. */
    for(;;){
        for(p=top-1,k=ROWS;k;--k)if((p=proc_next(p))==sel)goto shown;
        top=proc_next(top);
    }
shown:
    p=proc_next(top-1);
    for(r=v;r<v+ROWS;++r){
        if(p<0)p=0;
        g=p?proc_info(p,PROC_GENERATION):0;
        if(p!=r->pid || g!=r->gen){
            r->pid=p;r->gen=g;r->live=0;
            if(p)getname(r);
        }
        if(p)p=proc_next(p);
    }
}
/* The interval total is the change in idle, observed switch ticks, plus every held process's
 * ticks. Any spawn, exit or reap changes the table epoch and that interval
 * is not used, so no per-process history is needed off screen. */
static void sample(void){
    unsigned int now,sum,total,idle;int p=0,e;struct slotview *r;
    e=proc_info(0,PROC_SYS_EPOCH);
    now=proc_info(0,PROC_SYS_IDLE);idle=(now-idle_prev)&32767u;idle_prev=now;sum=now+proc_info(0,PROC_SYS_SWITCH_TICKS);
    while((p=proc_next(p))>0)sum+=proc_info(p,PROC_TICKS);
    total=(sum-sum_prev)&32767u;sum_prev=sum;
    if(!sampled || e!=epoch)total=0;
    epoch=e;sampled=1;
    idle_share=percent(idle,total);
    for(r=v;r<v+ROWS;++r)if(r->pid){
        now=proc_info(r->pid,PROC_TICKS);
        r->share=r->live?percent((now-r->prev)&32767u,total):0;
        r->prev=now;r->live=1;
    }
}
static void row(struct slotview *r,unsigned char y){
    static const char state[]="ZNRSBWLT";
    int pid=r->pid,st;unsigned char c=' ';
    if(!pid)return;
    st=proc_info(pid,PROC_STATE);
    if(pid==sel){gb_rowcolor(y,GFX_PAL_MOUNTAIN);c='>';}
    cell(y,0,c);num(y,1,pid,5);
    /* Exited: Z owes its status to a parent, X has none (parentless job). */
    cell(y,7,!st && !proc_info(pid,PROC_PARENT)?'X':(unsigned)st<=7?state[st]:'?');
    /* V11 M4b: column 8 is signal state: '!' a caught signal is pending (the
       next identical one takes the default action), 'c' it catches signals. */
    st=proc_info(pid,PROC_SIGNALS);if(st)cell(y,8,st&(SIGF_INT|SIGF_TERM)?'!':'c');
    if(mode==2){num(y,9,r->share,3);cell(y,12,37);}
    else num(y,9,proc_info(pid,mode==3?PROC_BYTES:mode?PROC_DISPATCHES:PROC_TICKS),5);
    text(y,15,r->name);
}
static unsigned char can_control(void){
    if(sel==1)return !rootmonitor && gb_init_switch(INIT_CAN_RESTART,0)==0;
    return proc_info(sel,PROC_CAN_KILL)==1;
}
static void launch(void){
    char *p=input,*arg;
    int pid;
    if(gb_console_readline(input,"Run path [args]",1)<=0)return;
    while(*p==' ')++p;
    if(!*p)return;
    arg=p;while(*arg && *arg!=' ')++arg;
    if(*arg)*arg++=0;
    while(*arg==' ')++arg;
    pid=spawn_fg(p,arg);
    result=pid<0?pid:waitpid(pid);
    sampled=0;
}
static void showpath(void){
    /* Two 20-cell rows: a GB_PATH_MAX above 40 needs a layout change. */
    unsigned char i;int c;
    for(i=0;i<GB_PATH_MAX;++i){
        c=proc_namechar(sel,i);if(c<=0)break;
        cell(i<20?11:12,i<20?i:i-20,c);
    }
}
int main(void){
    int p,j;unsigned char key,st,i,free,leases,ctl,selbank;
    sel=getpid();top=1;
    if(sel<1)return 2;
    rootmonitor=(sel==1);
    for(;;){
        layout();sample();gb_clear();
        gb_rowcolor(0,GFX_PAL_NAVY);gb_rowcolor(5,GFX_PAL_MOUNTAIN);
        text(0,0,"GBTOP  PROCESSES\nIdle");num(1,5,idle_share,3);cell(1,8,37);
        text(1,10,"Proc");num(1,15,proc_info(0,PROC_SYS_LIVE),2);cell(1,17,'/');num(1,18,proc_info(0,PROC_SYS_CAPACITY),2);
        free=proc_info(0,PROC_SYS_FREE_BYTES)>>10;leases=0;
        for(i=0;i<8;++i){st=mem_info(i);if(st==MEM_WORKSPACE)++leases;}
        text(2,0,"Free KB:");num(2,8,free,2);text(2,11,"WS:");num(2,14,leases*4,2);
        /* Owner row: '*' selected process, '+' another process, '-' free,
         * 'R' kernel/context/hook. Exact owner PIDs: mem_info(16+bank). */
        text(3,0,"Banks 01234567\nOwner ");
        selbank=proc_info(sel,PROC_BANK);
        for(i=0;i<8;++i){
            j=mem_info(MEM_BANK_OWNER+i);
            cell(4,6+i,(j==sel||i==selbank&&i)?'*':j>0?'+':mem_info(i)==MEM_FREE?'-':'R');
        }
        text(5,0,"   PID S");text(5,9,mode==2?"   %  NAME":(mode==3?"BYTES NAME":mode?" TURN NAME":" TICK NAME"));
        for(i=0;i<ROWS;++i)row(v+i,6+i);
        st=proc_info(sel,PROC_STATE);
        if(st==0){text(10,0,"Zombie exit");num(10,12,proc_info(sel,PROC_EXIT),3);}
        else{
            text(10,0,"PPID");num(10,5,proc_info(sel,PROC_PARENT),5);
            if(st==5){text(10,11,"Wait");num(10,15,proc_info(sel,PROC_WAITPID),5);}

        }
        showpath();
        ctl=can_control();
        if(confirm==1 && (!ctl||confirmed!=proc_info(sel,PROC_GENERATION)))confirm=2;
        if(confirm==2)text(13,0,"Target changed");
        else if(confirm==4)text(13,0,"Refused");
        else if(confirm){gb_rowcolor(13,GFX_PAL_COPPER);text(13,0,sel==1?"Restart? Ends jobs A":"Kill? A confirms");}
        else if(result>=0){text(13,0,"Run exit:");num(13,10,result,3);}
        else if(result==-2)text(13,0,"Path not found");
        else if(result!=-99)text(13,0,"Launch failed");
        text(14,0,ctl?(sel==1?"SELECT restart":(confirm==1?"START swap":"SELECT kill")):"ZNR SBWLT");
        text(15,0,"D-pad move\nSTART mode\nA run B back");
        gb_refresh();key=poll_key();
        if(key&GB_B)break;
        if(key&(GB_UP|GB_DOWN|GB_LEFT|GB_RIGHT)){
            confirm=0;
            for(i=key&(GB_LEFT|GB_RIGHT)?ROWS:1;i;--i){
                p=key&(GB_DOWN|GB_RIGHT)?proc_next(sel):prev(sel);
                if(p>0)sel=p;
            }
        }
        if(key&GB_START){
            if(confirm==1 && sel!=1){confirm=proc_swap(sel,confirmed,st==PROC_STATE_SUSPENDED?PROC_RESUME:PROC_SUSPEND)<0?4:0;}
            else mode=(mode+1)&3;
        }
        /* Arm with the generation seen now: A kills, START suspends/resumes. */
        if((key&GB_SELECT) && !(key&GB_START) && ctl){confirm=confirm==1?0:1;confirmed=proc_info(sel,PROC_GENERATION);}
        if((key&GB_A) && !(key&(GB_UP|GB_DOWN|GB_LEFT|GB_RIGHT|GB_SELECT|GB_START))){
            if(confirm){if(confirm==1 && (sel==1?gb_init_switch(INIT_RESTART,0):proc_kill_gen(sel,confirmed))<0){confirm=2;continue;}confirm=0;}
            else launch();
        }
        if(sleep_ticks(12)<0)return 2;
    }
    gb_puts("Monitor closed.");return 0;
}
