"""Blocking receive/wait, sleeping, idle accounting and deadlock recovery."""
from pathlib import Path
import sys,tempfile
from tests.test import CPU,sym
from tests.proctable_view import Table
from tools.save_tool import import_file,inspect
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
root=r'''
#include <stdio.h>
#include "process.h"
int main(void){
 int n,p,q;
 if(waitpid(2)!=-1 || waitpid(1)!=-1 || sleep_ticks(0)!=-1 || sleep_ticks(256)!=-1)return 1;
 if((p=spawn("/usr/bin/sleeper"))<2)return 2;
 if(recv_wait()!=255)return 3;
 if(proc_info(0,PROC_TICKS)<3)return 4;
 if(proc_info(p,PROC_STATE)!=6)return 5;
 /* The exit is collected exactly once; then the identity is gone. */
 if(waitpid(p)!=17 || waitpid(p)!=-1)return 6;
 n=proc_info(0,PROC_TICKS);
 if(sleep_ticks(3)||((proc_info(0,PROC_TICKS)-n)&32767)!=3)return 7;
 if((q=spawn("/usr/bin/receiver"))<2||q==p||yield()||proc_info(q,PROC_STATE)!=4)return 8;
 if(send(q,77)||yield()||waitpid(q)!=77)return 9;
 if((p=spawn("/usr/bin/receiver"))<2||p==q||yield()||proc_info(p,PROC_STATE)!=4)return 10;
 if(proc_kill(p)||waitpid(p)!=143)return 11;
 if((q=spawn("/usr/bin/sleeper"))<2||q==p||yield()||proc_info(q,PROC_STATE)!=6)return 12;
 /* While blocked in waitpid the parent reports whom it waits for. */
 if(proc_kill(q)||sleep_ticks(8)||waitpid(q)!=143)return 13;
 puts("Blocking IPC OK");return 0;
}
'''
sleeper=r'''
#include "process.h"
int main(void){
 if(proc_info(1,PROC_STATE)!=4&&proc_info(1,PROC_STATE)!=3)return 1;
 if(sleep_ticks(3)||send(1,255)||sleep_ticks(4))return 2;
 if(proc_info(1,PROC_STATE)!=5||proc_info(1,PROC_WAITPID)!=getpid())return 3;
 return 17;
}
'''
receiver=r'''
#include "process.h"
int main(void){int n=recv_wait();return n<0?99:n;}
'''
dead=r'''
#include "process.h"
int main(void){if(spawn("/usr/bin/receiver")<2)return 2;return recv_wait();}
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
assert c.sp==0xd000 and c.wbank==1 and not Table(c).group_active() and not Table(c).any_saved_fds()
assert c.m[0xffff]==0 and c.m[0xff07]==0
assert not inspect(c.sram)[2]
got=c.command('deadlock');assert got=='Exit: 0x7D',got
assert c.sp==0xd000 and c.wbank==1 and not Table(c).group_active() and c.m[0xffff]==0
assert c.command('echo recovered')=='recovered'
print('PASS: blocking receive, message 255, waitpid (collected once), explicit wait edge (PROC_WAITPID), timed sleep, idle tick accounting, wake on send/exit, kill sleeping/blocked tasks, fresh PIDs on descriptor reuse, deadlock abort and shell recovery.')
