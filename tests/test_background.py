"""Persistent shell context, separate CWDs, bank safety, detach, kill and reset."""
from pathlib import Path
import sys,tempfile
from tests.test import CPU,sym
from tests.proctable_view import Table
from kernel import proctable as T
from kernel.state import GROUP_ACTIVE
from tools.save_tool import import_file,inspect
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
worker=r'''
#include <stdio.h>
#include <unistd.h>
#include <string.h>
#include "process.h"
int main(int argc,char **argv){
 int fd,n;char ch,first;
 if(argc!=1||strcmp(argv[0],"/usr/bin/bgtask")||argv[1])return 1;
 if(getpid()<2||proc_info(getpid(),PROC_PARENT))return 2;   /* parentless job */
 fd=open("sample",O_RDONLY);if(fd!=3)return 3;
 if(read(fd,&first,1)!=1||(first!='A'&&first!='B'))return 4;
 puts("Background output hidden");
 if(yield()||read(fd,&ch,1)!=1||ch!=first+32)return 5;
 if(sleep_ticks(2))return 6;
 n=recv_wait();close(fd);return n;
}
'''
attach=r'''
#include <stdio.h>
#include "process.h"
int main(void){
 if(getpid()!=1||proc_info(0,PROC_PERSISTENT)!=1)return 1;
 if(proc_info(2,PROC_STATE)!=4||proc_info(3,PROC_STATE)!=4)return 2;
 if(proc_info(2,PROC_FDS)!=1||proc_info(3,PROC_FDS)!=1)return 3;
 if(proc_namechar(1,0)!='a'||proc_namechar(2,0)!='/')return 4;
 if(recv_wait()!=-1||waitpid(2)!=-1)return 5;
 if(send(2,77)||yield()||proc_info(2,PROC_EXIT)!=77)return 6;
 if(proc_info(3,PROC_STATE)!=4)return 7;
 puts("Attached OK");return 0;
}
'''
with tempfile.TemporaryDirectory() as td:
 p=Path(td)/'worker.c';p.write_text(worker);w=build(p,compiler,True)
 p=Path(td)/'attach.c';p.write_text(attach);a=pack_leader(build(p,compiler))
s=CPU().boot().sram
for n,b in [('bgtask',w),('attach',a)]:s=import_file(s,n,b,117)
c=CPU(s).boot()
assert c.command('mkdir a')=='Saved.'
assert c.command('mkdir b')=='Saved.'
assert c.command('write a/sample Aa')=='Saved.'
assert c.command('write b/sample Bb')=='Saved.'
assert c.command('cd a')=='/home/a'
assert c.command('bg /usr/bin/bgtask')=='Started PID 2'
c.runfunc('bg_tick')
t=Table(c);j2=t.by_pid(2)
assert t.state(j2)==T.S_READY and t.parent(j2) is None and c.sram[4]==0xa5
assert c.command('cd ../b')=='/home/b'
assert c.command('bg /usr/bin/bgtask')=='Started PID 3'
c.runfunc('bg_tick');c.runfunc('bg_tick')
j3=t.by_pid(3);assert j3 not in (None,j2)
assert t.state(j2)==t.state(j3)==T.S_SLEEP
assert c.command('pwd')=='/home/b'
assert c.command('write local data')=='Saved.'
assert c.command('cat local')=='data'
assert c.command('rm sample')=='Run bgstop first.'
for _ in range(2):c.runfunc('clock_irq')
c.runfunc('bg_tick')
assert t.state(j2)==t.state(j3)==T.S_RECV
assert c.command('jobs')=='PID S NAME\n2 B bgtask\n3 B bgtask',c.text()
assert c.command('attach')=='Attached OK',c.text()
# The finished parentless job keeps its exit until its descriptor is reused.
assert t.state(j2)==0 and t.exit(j2)==77 and t.pid(j2)==2 and t.state(j3)==T.S_RECV and c.sram[4]==0xa5
assert c.m[0xc6d0]==1 and c.m[0xcb69]==0 and c.sp==0xd000 and c.wbank==1
# Reset while worker remains alive must enter factory mode, not resume stale WRAM.
reboot=CPU(bytearray(c.sram)).boot()
assert 'Factory mode: ON.' in reboot.text() and reboot.m[0xc6d0]==0 and reboot.sram[4]==0
assert c.command('kill 1')=='Job request failed.'
assert c.command('kill 3')=='Job terminated.'
assert c.sram[4]==0
assert c.command('bgstop')=='Background stopped.'
assert c.m[0xc6d0]==0 and c.m[GROUP_ACTIVE]==0 and c.m[0xffff]==0 and c.m[0xff07]==0
assert not t.descriptors() and not any(t.bank_owners().values())
assert c.command('jobs')=='No background mode.'
assert c.command('cat local')=='data'
assert c.command('rm sample')=='Removed.'
assert not inspect(c.sram)[2]
print('PASS: persistent background shell contexts, independent launch CWDs and file offsets, suppressed output, blocking workers, attached foreground app, exit/kill, mutation guard, reset recovery, stop and filesystem integrity.')
