"""Four dynamic tasks on banks 2..5: round robin, private memory/FDs, IPC, kill,
bank exhaustion, PID non-reuse and descriptor reuse."""
from pathlib import Path
import sys,tempfile
from tests.test import CPU,sym
from tests.proctable_view import Table
from tools.save_tool import import_file,inspect
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
from c_sdk import gbx
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
root=r'''
#include <stdio.h>
#include <unistd.h>
#include "process.h"
int main(void){
 int i,fd,p[4],q;char ch;
 if(getpid()!=1)return 1;
 for(i=0;i<4;++i){
   p[i]=spawn(i==1?"/usr/bin/childb":"/usr/bin/childa");
   if(p[i]<2||(i&&p[i]<=p[i-1]))return 2;
   if(send(p[i],40+(p[i]&31)))return 3;
 }
 if(spawn("/usr/bin/childa")!=SPAWN_NOMEM||proc_info(0,PROC_SYS_FREE_BANKS))return 4;
 fd=open("sample",O_RDONLY);if(fd!=3)return 5;
 if(read(fd,&ch,1)!=1||ch!='A'||yield())return 6;
 for(i=0;i<4;++i){
   if(proc_info(p[i],PROC_STATE)!=3||proc_info(p[i],PROC_FDS)!=1||proc_info(p[i],PROC_MAIL)!=0||proc_info(p[i],PROC_DISPATCHES)!=1)return 7;
   if(proc_info(p[i],PROC_BANK)<2||proc_info(p[i],PROC_PARENT)!=1)return 7;
 }
 if(proc_kill(p[1])||proc_info(p[1],PROC_EXIT)!=143||proc_info(p[1],PROC_FDS)!=0||proc_info(p[1],PROC_BANK))return 8;
 if(proc_info(0,PROC_SYS_FREE_BANKS)!=1)return 8;
 if(yield())return 9;
 for(i=0;i<4;++i)if(i!=1&&proc_info(p[i],PROC_EXIT)!=40+(p[i]&31))return 9;
 if(read(fd,&ch,1)!=1||ch!='B'||close(fd))return 10;
 for(i=0;i<4;++i)if(waitpid(p[i])!=(i==1?143:40+(p[i]&31)))return 13;
 if(proc_next(0)!=1||proc_next(1)!=-1||proc_info(0,PROC_SYS_LIVE)!=1)return 14;
 q=spawn("/usr/bin/childb");
 for(i=0;i<4;++i)if(q==p[i])return 11;
 if(q<2||send(q,40+(q&31))||yield()||yield())return 11;
 if(proc_info(q,PROC_EXIT)!=40+(q&31)||waitpid(q)!=40+(q&31))return 12;
 puts("Four tasks OK");return 0;
}
'''
child=r'''
#include <unistd.h>
#include <string.h>
#include "process.h"
static unsigned char data=90;
int main(int argc,char **argv){
 int fd,pid,n;char ch;
 pid=getpid()&31;
 if(argc!=1||argv[1]||(strcmp(argv[0],"/usr/bin/childa")&&strcmp(argv[0],"/usr/bin/childb")))return 1;
 n=recv();if(n!=40+pid)return 2;
 fd=open("sample",O_RDONLY);if(fd!=3)return 3;
 if(read(fd,&ch,1)!=1||ch!='A')return 4;
 data+=pid;
 if(yield()||data!=90+pid)return 5;
 if(read(fd,&ch,1)!=1||ch!='B')return 6;
 return n;
}
'''
with tempfile.TemporaryDirectory() as td:
 p=Path(td)/'root.c';q=Path(td)/'child.c';p.write_text(root);q.write_text(child)
 leader=pack_leader(build(p,compiler));peer=gbx.pack(gbx.load(build(q,compiler,True)),kind=1)
s=CPU().boot().sram
for n,b,par in [('leader',leader,117),('childa',peer,117),('childb',peer,117),('sample',b'ABC',4)]:
 s=import_file(s,n,b,par)
c=CPU(s).boot();got=c.command('leader');assert got=='Four tasks OK',got
t=Table(c);assert c.sp==0xd000 and c.wbank==1 and not t.group_active() and not t.any_saved_fds()
assert c.m[0xffff]==0 and c.m[0xff07]==0
assert not inspect(c.sram)[2]
# Isolated ISR instruction test: return PC and registers preserved, tick
# rollover of the running descriptor's counter, wherever it lives.
c=CPU().boot();t=Table(c);t.set_group(True);d=3;t.set_current(d);t.set_ticks(d,0x7fff)
c.r=[0x12,0x34,0x56,0x78,0x9a,0xbc,0,0xde];c.z=1;c.c=1;regs=c.r[:]
c.runfunc('clock_irq')
assert c.r==regs and c.z and c.c and t.ticks(d)==0
c.runfunc('clock_irq');assert t.ticks(d)==1 and all(t.ticks(k)==0 for k in range(t.NDESC) if k!=d)
print('PASS: four dynamic SDCC tasks on banks 2..5, per-task argv/FDs/stack/data/mailboxes, bank-exhaustion rejection (-4), selective kill releasing its bank, increasing non-reused PIDs, descriptor reuse, ISR register preservation and tick rollover.')
