"""Generation and authority/exit retention using actual SDCC tasks."""
from pathlib import Path
import tempfile,sys
from tests.test import CPU
from tools.save_tool import import_file,inspect
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
sdcc=sys.argv[1]
root=r"""
#include <stdio.h>
#include "process.h"
static char arg[8];
static const int pw[5]={10000,1000,100,10,1};
static void dec(int v){int i,n=0;char d;for(i=0;i<5;i++){d='0';while(v>=pw[i]){v-=pw[i];d++;}if(d!='0'||n||i==4)arg[n++]=d;}arg[n]=0;}
int main(void){
 int a,b,c,g,gb;
 if(proc_info(1,PROC_GENERATION)<1||proc_info(2,PROC_GENERATION)!=-1)return 1;
 a=spawn("/usr/bin/worker");b=spawn("/usr/bin/worker");
 if(a<2||b<2||a==b||proc_info(a,PROC_CAN_KILL)!=1)return 2;
 if(send(a,b)||send(b,a))return 2;
 g=proc_info(a,PROC_GENERATION);gb=proc_info(b,PROC_GENERATION);
 if(g<1||gb<1||g==gb||g==proc_info(1,PROC_GENERATION)||proc_info(1,PROC_CAN_KILL)!=0)return 3;
 dec(a);c=spawn_fg("/usr/bin/monitor",arg);
 if(c<2||c==a||c==b||waitpid(c)!=42)return 4;
 /* The killed sibling stays an uncollected zombie with its identity. */
 if(proc_info(a,PROC_EXIT)!=143||proc_info(a,PROC_GENERATION)!=g||proc_info(a,PROC_BANK)!=0||waitpid(a)!=143)return 5;
 /* The reused descriptor carries a new PID and a new generation. */
 c=spawn_fg("/usr/bin/short","");
 if(c<2||c==a||proc_info(c,PROC_GENERATION)==g||proc_info(c,PROC_GENERATION)==gb||waitpid(c)!=7)return 6;
 if(proc_info(b,PROC_STATE)==0||proc_kill(b)||waitpid(b)!=143)return 7;
 puts("Supervision OK");return 0;
}
"""
worker=r"""
#include "process.h"
int main(void){
 int other=recv_wait();
 if(other<2||other==getpid()||proc_info(other,PROC_CAN_KILL)||proc_kill(other)!=-1)return 19;
 return recv_wait();
}
"""
monitor=r"""
#include "process.h"
int main(int argc,char **argv){
 int a=0,me=getpid(),g,x;const char *p=argv[1];
 if(argc!=2)return 9;
 while(*p)a=a*10+(*p++-'0');
 g=proc_info(a,PROC_GENERATION);
 if(proc_info(me,PROC_PARENT)!=1||proc_info(1,PROC_CAN_KILL)||proc_info(me,PROC_CAN_KILL))return 10;
 if(proc_kill(1)!=-1||proc_kill(me)!=-1)return 11;
 if(proc_info(a,PROC_CAN_KILL)!=1||proc_kill(a)||proc_info(a,PROC_EXIT)!=143)return 12;
 if(proc_info(a,PROC_GENERATION)!=g||proc_info(a,PROC_CAN_KILL))return 13;
 /* A bank is still free, so the nested launch succeeds; the sibling is
    not this process's child and cannot be collected here. */
 if((x=spawn_fg("/usr/bin/short",""))<2||waitpid(x)!=7||waitpid(a)!=-1)return 14;
 return 42;
}
"""
with tempfile.TemporaryDirectory() as td:
 p=Path(td)/'app.c'
 def app(src,leader=False,argv=False):
  p.write_text(src);b=build(p,sdcc,argv);return pack_leader(b) if leader else b
 s=CPU().boot().sram
 for name,data in [('leader',app(root,True)),('worker',app(worker)),('monitor',app(monitor,True,True)),('short',app('int main(void){return 7;}'))]:
  s=import_file(s,name,data,117)
 c=CPU(s).boot();got=c.command('leader')
 assert got=='Supervision OK',got
 assert not inspect(c.sram)[2]
print('PASS: unique birth generations stable across zombie state and new on reuse, root/foreground authority, denied background/self/parent, unreaped sibling protected, wait and reuse.')
