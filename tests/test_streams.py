"""Native scripts, overlapping pipeline execution, EOF and resource cleanup."""
from kernel.streams import WR,RD,IN,OUT,COUNT,CAP,READ_WAIT,WRITE_WAIT
from kernel import proctable as T
from kernel.state import CURRENT_PID,TERMINAL_PID
from tests.proctable_view import Table
from tools.benchmark_maintenance import Bench
from tests.test import CPU,sym
from tools.save_tool import inspect,import_file
class Trace(Bench):
    def __init__(self,s):
        self.peak=0;self.events=[];self.exits=[]
        super().__init__(s)
    def write(self,a,v):
        if a==COUNT:
            assert v<=CAP
            self.peak=max(self.peak,v)
        if T.STATE<=a<T.STATE+T.NDESC and v in (READ_WAIT,WRITE_WAIT):
            assert self.m[WR] and self.m[RD]
            self.events.append(v)
        if T.EXIT<=a<T.EXIT+T.NDESC and v:self.exits.append(v)
        super().write(a,v)
def files(c):
    f,_,errors=inspect(c.sram)
    assert not errors,errors
    return {name:data for name,parent,data in f.values()}
def check(c,cmd):
    assert len(cmd)<=37
    sp=c.sp
    result=c.submit(cmd)
    assert c.sp==sp and (c.rombank,c.wbank,c.bank)==(1,1,0)
    assert c.m[TERMINAL_PID]==c.m[CURRENT_PID]==1
    assert not any(c.m[x] for x in (WR,RD,IN,OUT))
    t=Table(c);assert t.descriptors()==[0] and not any(t.bank_owners().values())
    assert not any(c.m[0xc090:0xc0a0:4])
    print(cmd,result['instructions'],result['peak_stack_bytes'],flush=True)
    return c.text()
s=CPU().boot().sram
binary=bytes(range(256))+b'\0\xff'*9
rows=b'apple pie\npear\n'*15
for name,data in [('raw',binary),('fruit',rows),('names.txt',b'peach\npear\npear\napple\npeach'),('empty',b''),('keep',b'safe'),
                  ('go',b'# example\r\necho begin > log\r\ncat fruit|grep pear >>log\nwc < log'),
                  ('stop',b'false\necho oops >keep\n'),('bad',b'x'*38+b'\n'),
                  ('badnul',b'echo x\0>keep'),('again',b'echo gone >again\n')]:
    s=import_file(s,name,data)
c=Trace(s);c.until(sym['stdin_poll'])
check(c,'cat raw | cat > copy')
assert c.peak==64 and WRITE_WAIT in c.events and READ_WAIT in c.events,c.events
assert files(c)['copy']==binary
check(c,'cat < raw | wc > result')
assert files(c)['result'].endswith(b' 274\n'),files(c)['result']
check(c,'cat <raw > direct')
assert files(c)['direct']==binary
check(c,'sort names.txt | uniq > unique.txt')
assert files(c)['unique.txt']==b'apple\npeach\npear\n'
check(c,'cat empty|cat > copy')
assert files(c)['copy']==b''
check(c,'cat fruit | head -1 > first')
assert 141 in c.exits and files(c)['first']==b'apple pie\n'
assert check(c,'sh go').endswith('16 16 81'),c.text()
assert files(c)['log']==b'begin\n'+b'pear\n'*15
check(c,'echo one>small')
check(c,'echo two >> small')
assert files(c)['small']==b'one\ntwo\n'
check(c,'ls / > root')
assert b'home/\n' in files(c)['root'] and b'usr/\n' in files(c)['root']
check(c,'pwd > wd')
assert files(c)['wd']==b'/home\n'
for cmd in ('cat keep >keep','cat ./keep >>keep','cat <keep >./keep',
            'missing > keep','cat missing | missing >keep','echo hi||wc >keep',
            'echo a >keep >oops','cat |','echo a >','wc < /dev/zero',
            'sh go >keep','sh stop','sh bad','sh badnul','sh again','cat raw | wc | cat'):
    check(c,cmd)
    assert not check(c,'status').endswith('\n0'),cmd
    assert files(c)['keep']==b'safe' and files(c)['again']==b'echo gone >again\n'
assert check(c,'echo ok|wc').endswith('1 1 3')
# No bank left for the reader: three background jobs leave one free bank,
# the writer takes it. Reap the unstarted producer without truncation.
# Force fixed images only for the physical exhaustion scenario. Packed
# images are allowed to share the last bank, so that is not exhaustion.
from pathlib import Path
from c_sdk import gbx
for name in ('topworker','echo','cat'):
    fixed=gbx.pack(gbx.load(Path('apps',name).read_bytes()),kind=1)
    c.sram[:]=import_file(c.sram,name,fixed,117)
for n in range(3):c.submit('topworker &')
t=Table(c);jobs=[d for d in t.descriptors() if d]
assert len(jobs)==3 and len(t.free_banks())==1
c.submit('echo lost | cat >keep')
assert files(c)['keep']==b'safe' and c.m[TERMINAL_PID]==1
assert [d for d in t.descriptors() if d]==jobs and all(t.state(d) for d in jobs) and len(t.free_banks())==1
assert not any(c.m[x] for x in (WR,RD,IN,OUT))
print('PASS: ring wrap and backpressure, early close, binary, scripts, safe errors, bank exhaustion')

# Independently linked leader and an unstarted reader. On each pass reuse
# exactly the same two slots and cancel a peer while the other end is asleep.
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
with TemporaryDirectory() as td:
    f=Path(td)/'streamtest.c'
    f.write_text('''
#include "process.h"
#include "streams.h"
#include <unistd.h>
int main(void){
 int a,b,pa,pb;
 a=spawn_stage("/usr/bin/cat","raw",0);
 b=spawn_stage("/usr/bin/topworker","",1);
 if(a<2 || b<2 || a==b)return 10;
 yield();
 if(proc_info(a,PROC_DISPATCHES)||proc_info(b,PROC_DISPATCHES)||waitpid(a)!=-1)return 16;
 if(stream_bind(b,b,-1,-1)!=-1||stream_bind(a,b,3,-1)!=-1||
    stream_bind(a,b,256,-1)!=-1||stream_bind(a,b,-1,-1)||
    stream_bind(a,b,-1,-1)!=-1||stream_bind(a,32000,-1,-1)!=-1)return 11;
 yield();
 if(proc_info(a,PROC_STATE)!=4||proc_kill(b)||waitpid(b)!=143||
    waitpid(a)!=141)return 12;
 pa=a;pb=b;
 a=spawn_stage("/usr/bin/topworker","",0);
 b=spawn_stage("/usr/bin/cat","",1);
 if(a<2||b<2||a==pa||a==pb||b==pa||b==pb||stream_bind(a,b,-1,-1))return 13;
 yield();
 if(proc_info(b,PROC_STATE)!=4||proc_kill(a)||waitpid(a)!=143||
    waitpid(b))return 14;
 a=spawn_stage("/usr/bin/true","",0);
 b=spawn_stage("/usr/bin/true","",1);
 if(a<2||b<2||stream_bind(a,b,-1,-1)||waitpid(b)||waitpid(a))return 15;
 return 0;
}
''')
    image=pack_leader(build(f,sys.argv[1] if len(sys.argv)>1 else 'sdcc'))
    t=CPU(import_file(s,'streamjob',image,117)).boot()
    result=t.command('streamjob')
    assert not result,result
    assert not any(t.m[x] for x in (WR,RD,IN,OUT))
print('PASS: independent leader, invalid/duplicate binds, blocked peer kills, EOF, broken pipe, fresh PIDs on descriptor reuse')
