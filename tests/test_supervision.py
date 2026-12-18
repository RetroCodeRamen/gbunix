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
int main(void){
 int a,b,c,g;
 if(proc_info(1,PROC_GENERATION)!=1||proc_info(2,PROC_GENERATION)!=0)return 1;
 a=spawn("/usr/bin/worker");b=spawn("/usr/bin/worker");
 if(a!=2||b!=3||proc_info(a,PROC_CAN_KILL)!=1)return 2;
 g=proc_info(a,PROC_GENERATION);
 if(g!=1||proc_info(1,PROC_CAN_KILL)!=0)return 3;
 c=spawn_fg("/usr/bin/monitor","");
 if(c!=4||waitpid(c)!=42)return 4;
 if(proc_info(a,PROC_EXIT)!=143||proc_info(a,PROC_GENERATION)!=g||waitpid(a)!=143)return 5;
 c=spawn_fg("/usr/bin/short","");
 if(c!=2||proc_info(c,PROC_GENERATION)!=g+1||waitpid(c)!=7)return 6;
 if(proc_info(b,PROC_STATE)==0||proc_kill(b)||waitpid(b)!=143)return 7;
 puts("Supervision OK");return 0;
}
"""
worker=r"""
#include "process.h"
int main(void){
 int other=getpid()==2?3:2;
 if(proc_info(other,PROC_CAN_KILL)||proc_kill(other)!=-1)return 19;
 return recv_wait();
}
"""
monitor=r"""
#include "process.h"
int main(void){
 int a=2,g=proc_info(a,PROC_GENERATION);
 if(getpid()!=4||proc_info(1,PROC_CAN_KILL)||proc_info(4,PROC_CAN_KILL))return 10;
 if(proc_kill(1)!=-1||proc_kill(4)!=-1)return 11;
 if(proc_info(a,PROC_CAN_KILL)!=1||proc_kill(a)||proc_info(a,PROC_EXIT)!=143)return 12;
 if(proc_info(a,PROC_GENERATION)!=g||proc_info(a,PROC_CAN_KILL))return 13;
 if(spawn_fg("/usr/bin/short","")!=-1||waitpid(a)!=-1)return 14;
 return 42;
}
"""
with tempfile.TemporaryDirectory() as td:
 p=Path(td)/'app.c'
 def app(src,leader=False):
  p.write_text(src);b=build(p,sdcc);return pack_leader(b) if leader else b
 s=CPU().boot().sram
 for name,data in [('leader',app(root,True)),('worker',app(worker)),('monitor',app(monitor,True)),('short',app('int main(void){return 7;}'))]:
  s=import_file(s,name,data,117)
 c=CPU(s).boot();got=c.command('leader')
 assert got=='Supervision OK',got
 assert not inspect(c.sram)[2]
print('PASS: generation, root/foreground authority, denied background/self/parent, unreaped sibling protected, wait and reuse.')
