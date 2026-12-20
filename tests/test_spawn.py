"""Dynamic single-bank spawn, process inspection, descriptor cleanup, color."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from tests.test import CPU
from tests.proctable_view import Table
from tools.save_tool import import_file,inspect
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
P=Path(__file__).resolve().parent.parent
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
root=r'''
#include <stdio.h>
#include <unistd.h>
#include "process.h"
#include "gbunix.h"
int main(void){
 int n,fd,i,pid,prev=0;
 const char *name="/usr/bin/child";
 /* No child exists yet: no PID other than the root may resolve. */
 if(getpid()!=1||proc_info(1,PROC_STATE)!=2||proc_info(2,PROC_STATE)!=-1||proc_next(1)!=-1)return 1;
 if(spawn("missing")!=-1||spawn("invalid")!=-1||spawn("short")!=-1||spawn("extra")!=-1)return 2;
 if(proc_next(1)!=-1||proc_info(1,PROC_FDS)!=0)return 3;
 if(gb_rowcolor(18,1)!=-1||gb_rowcolor(0,8)!=-1||gb_rowcolor(256,0)!=-1)return 4;
 if(gb_rowcolor(0,1)!=0)return 5;
 if(gb_cellcolor(0,0,3)||gb_cellcolor(17,19,7)||gb_cellcolor(0,1,5))return 16;
 if(gb_cellcolor(18,0,0)!=-1||gb_cellcolor(0,20,0)!=-1||gb_cellcolor(0,0,8)!=-1||gb_cellcolor(256,0,0)!=-1)return 17;
 gb_refresh();
 if(proc_namechar(1,0)!='l'||proc_namechar(1,6)!=0||proc_namechar(2,0)!=-1||proc_namechar(1,38)!=-1)return 18;
 fd=open("sample",O_RDONLY);if(fd!=3)return 6;
 for(n=0;n<2;n++){
   pid=spawn("/usr/bin/child");
   if(pid<2||pid==prev||proc_next(1)!=pid||proc_info(pid,PROC_STATE)!=1||spawn("missing")!=-1)return 7;
   for(i=0;i<15;++i)if(proc_namechar(pid,i)!=name[i])return 19;
   if(proc_namechar(pid,37)!=0)return 20;
   if(proc_info(pid,PROC_DISPATCHES)!=0||proc_info(pid,PROC_FDS)!=0)return 8;
   if(yield()||proc_info(pid,PROC_STATE)!=3||proc_info(pid,PROC_DISPATCHES)!=1)return 9;
   if(proc_info(pid,PROC_FDS)!=1||proc_info(pid,PROC_MAIL)!=0||proc_info(1,PROC_FDS)!=1)return 10;
   if(recv()!=77||proc_info(1,PROC_MAIL)!=0)return 11;
   if(n==0){
      if(yield()||peer_status()!=9||proc_info(pid,PROC_STATE)!=0)return 12;
   } else {
      if(proc_kill(pid)||peer_status()!=143||proc_kill(pid)!=-1)return 13;
   }
   if(proc_info(pid,PROC_FDS)!=0||proc_info(pid,PROC_MAIL)!=0||proc_info(pid,PROC_BANK)!=0)return 14;
   /* Reaping ends the identity. */
   if(waitpid(pid)!=(n?143:9)||proc_info(pid,PROC_STATE)!=-1||waitpid(pid)!=-1)return 21;
   prev=pid;
 }
 if(close(fd)||proc_info(1,PROC_FDS)!=0)return 15;
 puts("Spawn + inspect OK");return 0;
}
'''
child=r'''
#include <unistd.h>
#include <string.h>
#include "process.h"
#include "gbunix.h"
int main(int argc,char **argv){
 int fd;char line[38];
 if(gb_console_readline(line,"blocked",0)!=-1)return 4;
 if(argc!=1||strcmp(argv[0],"/usr/bin/child")||argv[1])return 1;
 if(getpid()<2||gb_cellcolor(0,0,2)!=-1||proc_namechar(getpid(),0)!=47||gb_rowcolor(0,2)!=-1||proc_kill(getpid())!=-1||spawn("/usr/bin/child")!=-1)return 2;
 fd=open("sample",O_RDONLY);if(fd!=3)return 3;
 if(send(1,77)||yield())return 4;
 return 9;
}
'''
with TemporaryDirectory() as td:
 p=Path(td)/'root.c';q=Path(td)/'child.c';p.write_text(root);q.write_text(child)
 leader=pack_leader(build(p,compiler));peer=build(q,compiler,True)
s=CPU().boot().sram
for n,b,parent in [('leader',leader,117),('child',peer,117),('sample',b'ABC',4),('invalid',b'NO FILE!',4),('short',peer[:-1],4),('extra',peer+b'X',4)]:
 s=import_file(s,n,b,parent)
from tests.test import sym
class ColorCPU(CPU):
    captured=False
    def step(self):
        if self.pc==sym['color_render'] and Table(self).group_active() and Table(self).current()==0:
            self.captured=True
            assert self.m[0xca00]==0x53 and self.m[0xca00+179]==0x70
        super().step()
c=ColorCPU(s).boot()
assert c.command('leader')=='Spawn + inspect OK',c.text()
assert c.captured
assert c.sp==0xd000 and c.wbank==1 and c.vbank==0 and not Table(c).group_active()
assert not any(c.vram1[0x1800:0x1a40])
assert not any(c.m[0xc090:0xc0a0])
assert not inspect(c.sram)[2]
assert c.command('echo shell OK')=='shell OK'
print('PASS: dynamic child argv, malformed/short/extra image rejection, repeated spawn with fresh PIDs, reaping ends identity, mailbox/descriptor inspection, permission checks, natural exit and kill, palette validation, per-cell permissions, actual launch names and restoration.')
