"""Four dynamic tasks: round robin, private memory/FDs, IPC, kill, reuse."""
from pathlib import Path
import sys,tempfile
from tests.test import CPU,sym
from tools.save_tool import import_file,inspect
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
root=r'''
#include <stdio.h>
#include <unistd.h>
#include "process.h"
int main(void){
 int i,fd;char ch;
 if(getpid()!=1)return 1;
 for(i=2;i<=4;++i){
   if(spawn(i==3?"/usr/bin/childb":"/usr/bin/childa")!=i)return 2;
   if(send(i,40+i))return 3;
 }
 if(spawn("/usr/bin/childa")!=-1)return 4;
 fd=open("sample",O_RDONLY);if(fd!=3)return 5;
 if(read(fd,&ch,1)!=1||ch!='A'||yield())return 6;
 for(i=2;i<=4;++i){
   if(proc_info(i,PROC_STATE)!=3||proc_info(i,PROC_FDS)!=1||proc_info(i,PROC_MAIL)!=0||proc_info(i,PROC_DISPATCHES)!=1)return 7;
 }
 if(proc_kill(3)||proc_info(3,PROC_EXIT)!=143||proc_info(3,PROC_FDS)!=0)return 8;
 if(yield()||proc_info(2,PROC_EXIT)!=42||proc_info(4,PROC_EXIT)!=44)return 9;
 if(read(fd,&ch,1)!=1||ch!='B'||close(fd))return 10;
 if(waitpid(2)!=42||waitpid(3)!=143||waitpid(4)!=44)return 13;
 if(spawn("/usr/bin/childb")!=2||send(2,42)||yield()||yield())return 11;
 if(proc_info(2,PROC_EXIT)!=42)return 12;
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
 pid=getpid();
 if(argc!=1||argv[1]||((pid==3)?strcmp(argv[0],"/usr/bin/childb"):(strcmp(argv[0],"/usr/bin/childa")&&strcmp(argv[0],"/usr/bin/childb"))))return 1;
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
 leader=pack_leader(build(p,compiler));peer=build(q,compiler,True)
s=CPU().boot().sram
for n,b,par in [('leader',leader,117),('childa',peer,117),('childb',peer,117),('sample',b'ABC',4)]:
 s=import_file(s,n,b,par)
c=CPU(s).boot();got=c.command('leader');assert got=='Four tasks OK',got
assert c.sp==0xd000 and c.wbank==1 and c.m[0xc680]==0 and not any(c.m[0xc090:0xc0a0])
assert c.m[0xffff]==0 and c.m[0xff07]==0
assert not inspect(c.sram)[2]
# Isolated ISR instruction test: return PC and registers preserved, tick rollover.
c=CPU().boot();c.m[0xc680]=1;c.m[0xc681]=4;c.m[0xc6fc:0xc6fe]=b'\xff\x7f'
c.r=[0x12,0x34,0x56,0x78,0x9a,0xbc,0,0xde];c.z=1;c.c=1;regs=c.r[:]
c.runfunc('clock_irq')
assert c.r==regs and c.z and c.c and c.m[0xc6fc:0xc6fe]==b'\0\0'
c.runfunc('clock_irq');assert c.m[0xc6fc:0xc6fe]==b'\x01\0'
print('PASS: four dynamic SDCC tasks, per-task argv/FDs/stack/data/mailboxes, full-slot rejection, selective kill, PID reuse, ISR register preservation and tick rollover.')
