"""Blocking receive/wait, sleeping, idle accounting and deadlock recovery."""
from pathlib import Path
import sys,tempfile
from tests.test import CPU,sym
from tools.save_tool import import_file,inspect
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
root=r'''
#include <stdio.h>
#include "process.h"
int main(void){
 int n;
 if(waitpid(2)!=-1 || waitpid(1)!=-1 || sleep_ticks(0)!=-1 || sleep_ticks(256)!=-1)return 1;
 if(spawn("/usr/bin/sleeper")!=2)return 2;
 if(recv_wait()!=255)return 3;
 if(proc_info(0,PROC_TICKS)<3)return 4;
 if(proc_info(2,PROC_STATE)!=6)return 5;
 if(waitpid(2)!=17 || waitpid(2)!=17)return 6;
 n=proc_info(0,PROC_TICKS);
 if(sleep_ticks(3)||((proc_info(0,PROC_TICKS)-n)&32767)!=3)return 7;
 if(spawn("/usr/bin/receiver")!=2||yield()||proc_info(2,PROC_STATE)!=4)return 8;
 if(send(2,77)||yield()||waitpid(2)!=77)return 9;
 if(spawn("/usr/bin/receiver")!=2||yield()||proc_info(2,PROC_STATE)!=4)return 10;
 if(proc_kill(2)||waitpid(2)!=143)return 11;
 if(spawn("/usr/bin/sleeper")!=2||yield()||proc_info(2,PROC_STATE)!=6)return 12;
 if(proc_kill(2)||sleep_ticks(8)||waitpid(2)!=143)return 13;
 puts("Blocking IPC OK");return 0;
}
'''
sleeper=r'''
#include "process.h"
int main(void){
 if(proc_info(1,PROC_STATE)!=4&&proc_info(1,PROC_STATE)!=3)return 1;
 if(sleep_ticks(3)||send(1,255)||sleep_ticks(4))return 2;
 if(proc_info(1,PROC_STATE)!=5)return 3;
 return 17;
}
'''
receiver=r'''
#include "process.h"
int main(void){int n=recv_wait();return n<0?99:n;}
'''
dead=r'''
#include "process.h"
int main(void){if(spawn("/usr/bin/receiver")!=2)return 2;return recv_wait();}
'''
with tempfile.TemporaryDirectory() as td:
 def app(src,leader=False):
  f=Path(td)/'app.c';f.write_text(src)
  b=build(f,compiler)
  return pack_leader(b) if leader else b
 s=CPU().boot().sram
 for n,b in [('blocktest',app(root,True)),('sleeper',app(sleeper)),('receiver',app(receiver)),('deadlock',app(dead,True))]:
  s=import_file(s,n,b,117)
c=CPU(s).boot();got=c.command('blocktest');assert got=='Blocking IPC OK',got
assert c.sp==0xd000 and c.wbank==1 and c.m[0xc680]==0 and not any(c.m[0xc090:0xc0a0])
assert c.m[0xffff]==0 and c.m[0xff07]==0
assert not inspect(c.sram)[2]
got=c.command('deadlock');assert got=='Exit: 0x7D',got
assert c.sp==0xd000 and c.wbank==1 and not c.m[0xc680] and c.m[0xffff]==0
assert c.command('echo recovered')=='recovered'
print('PASS: blocking receive, message 255, waitpid, timed sleep, idle tick accounting, wake on send/exit, kill sleeping/blocked tasks, PID reuse, deadlock abort and shell recovery.')
