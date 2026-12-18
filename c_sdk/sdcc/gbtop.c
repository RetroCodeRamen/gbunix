#include "gbunix.h"
#include "process.h"
#include "memory.h"
/* Native monitor: foreground child or standalone group leader. No demo tasks. */
static unsigned int previous[5],delta[5],generation[5],confirmed;
static unsigned char share[5];
static unsigned char live[5],sampled,mode=2,selected=1,sort,confirm,self;
static int result=-3;
static char input[38];
static unsigned char order[4]={1,2,3,4};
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
static void getname(unsigned char pid){
    unsigned char i,j=0;int c;
    for(i=0;i<38;++i){
        c=proc_namechar(pid,i);if(c<=0)break;
        if(c==47)j=0;else if(j<11)names[pid][j++]=c;
    }
    names[pid][j]=0;
}
static void sample(void){
    unsigned int n,total=0,gen;
    unsigned char i,j,k,active;
    for(i=0;i<=PROC_MAX;++i){
        active=i?proc_info(i,PROC_STATE):1;
        n=active?proc_info(i,PROC_TICKS):0;gen=i?proc_info(i,PROC_GENERATION):0;
        delta[i]=sampled && active && live[i] && gen==generation[i]?((n-previous[i])&32767u):0;
        if(i){
            if(!active)names[i][0]=0;
            else if(!sampled || !live[i] || gen!=generation[i])getname(i);
        }
        previous[i]=n;generation[i]=gen;live[i]=active;
        if(total<=32767u)total=delta[i]>32767u-total?32768u:total+delta[i];
    }
    for(i=0;i<=PROC_MAX;++i)share[i]=total<=32767u?percent(delta[i],total):0;
    sampled=1;
    for(i=0;i<PROC_MAX;++i)order[i]=i+1;
    if(sort)for(i=0;i<PROC_MAX;++i)for(j=i+1;j<PROC_MAX;++j)
        if(share[order[j]]>share[order[i]]){k=order[i];order[i]=order[j];order[j]=k;}
}
static void row(unsigned char pid,unsigned char y){
    unsigned char st=live[pid];
    static const char state[]="XNRSBWL";
    if(pid==selected)gb_rowcolor(y,2);
    gb_cell(y,0,pid==selected?'>':' ');gb_cell(y,1,'0'+pid);
    if(st<=0){text(y,3,"-  --  free");return;}
    gb_cell(y,3,'0'+proc_info(pid,PROC_PARENT));
    gb_cell(y,5,st<=6?state[st]:'?');
    if(mode==2){num(y,7,share[pid],3);gb_cell(y,10,37);}
    else num(y,6,proc_info(pid,mode?PROC_DISPATCHES:PROC_TICKS),5);
    text(y,12,names[pid]);
}
static unsigned char owner(unsigned char bank){
    int role=mem_info(bank);
    if(role==MEM_TASK || role==MEM_SHELL)return bank;
    if(role==MEM_WORKSPACE)return mem_info(bank==5?MEM_BANK5_OWNER:bank+8);
    return 0;
}
static unsigned char can_control(unsigned char pid){
    if(pid==1)return self!=1 && gb_init_switch(INIT_CAN_RESTART,0)==0;
    return proc_info(pid,PROC_CAN_KILL)==1;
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
static void showpath(unsigned char pid){
    unsigned char i;int c;
    for(i=0;i<37;++i){
        c=proc_namechar(pid,i);if(c<=0)break;
        gb_cell(i<20?11:12,i<20?i:i-20,c);
    }
}
int main(void){
    int key,i,j,free,leases,st;
    selected=self=getpid();
    if(selected<1 || selected>PROC_MAX)return 2;
    for(;;){
        sample();gb_clear();
        gb_rowcolor(0,1);gb_rowcolor(5,2);
        text(0,0,"GBTOP  LIVE TASKS");
        text(1,0,"Idle");num(1,5,share[0],3);gb_cell(1,8,37);
        text(1,11,sort?"CPU sort":"PID sort");
        free=0;leases=0;
        for(i=0;i<8;++i){st=mem_info(i);if(st==MEM_FREE)++free;if(st==MEM_WORKSPACE)++leases;}
        text(2,0,"Free KB:");num(2,8,free*4,2);text(2,11,"WS:");num(2,14,leases*4,2);
        text(3,0,"Banks 01234567");
        text(4,0,"Owner ");
        for(i=0;i<8;++i){j=owner(i);gb_cell(4,6+i,j?'0'+j:(mem_info(i)==MEM_FREE?'-':'R'));}
        text(5,0,mode==2?" ID P S   % NAME":(mode?" ID P S TURN NAME":" ID P S TICK NAME"));
        for(i=0;i<PROC_MAX;++i)row(order[i],6+i);
        st=proc_info(selected,PROC_STATE);
        if(st>0){
            text(10,0,names[selected]);showpath(selected);
        }else if(proc_namechar(selected,0)>0){
            text(10,0,"Exited status:");num(10,15,proc_info(selected,PROC_EXIT),3);
        }else text(10,0,"No active task");
        if(confirm==1 && (!can_control(selected)||confirmed!=generation[selected]))confirm=2;
        if(confirm==2)text(13,0,"Target changed");
        else if(confirm){gb_rowcolor(13,5);text(13,0,selected==1?"Restart? Ends jobs A":"Kill PID? A confirms");}
        else if(result>=0){text(13,0,"Run exit:");num(13,10,result,3);}
        else if(result==-2)text(13,0,"Path not found");
        else if(result==-1)text(13,0,"Launch/wait failed");
        else text(13,0,"P parent R reserved");
        text(14,0,can_control(selected)?(selected==1?"SELECT restart":"SELECT kill"):"N/R/S/B/W/L states");
        text(15,0,"UP/DOWN select");
        text(16,0,"LEFT sort START mode");
        text(17,0,"A run path B return");
        gb_refresh();key=poll_key();
        if(key&GB_B)break;
        for(j=0;j<PROC_MAX && order[j]!=selected;++j){}
        if(key&GB_UP){selected=order[j?j-1:PROC_MAX-1];confirm=0;}
        if(key&GB_DOWN){selected=order[j+1<PROC_MAX?j+1:0];confirm=0;}
        if(key&GB_LEFT){sort=!sort;confirm=0;}
        if(key&GB_START){if(++mode==3)mode=0;}
        if((key&GB_SELECT) && can_control(selected)){confirm=confirm==1?0:1;confirmed=generation[selected];}
        if((key&GB_A) && !(key&(GB_UP|GB_DOWN|GB_LEFT|GB_SELECT))){
            if(confirm){if(confirm==1 && (selected==1?gb_init_switch(INIT_RESTART,0):proc_kill_gen(selected,confirmed))<0){confirm=2;continue;}confirm=0;}
            else launch();
        }
        if(sleep_ticks(12)<0)return 2;
    }
    gb_puts("Monitor closed.");return 0;
}
