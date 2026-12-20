"""Actual kernel loader, logical far-call, extent accounting and reclamation."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from tests.test import CPU,sym
from c_sdk.banked_sdk import demo
from c_sdk.banked_cc import compile_banked
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
from tools.save_tool import import_file
from kernel import proctable as T
from tests.preempt_harness import IrqCPU

ROOT=Path(__file__).resolve().parents[1]
S=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
sources=[ROOT/'c_sdk/banked_examples'/n for n in ('main.c','second.c','third.c')]
source='''#include <stdio.h>
#include "process.h"
int main(void){
 int p,free=proc_info(0,PROC_SYS_FREE_BYTES);
 p=spawn_fg("/usr/bin/fardemo","");if(p<0)return 1;
 if(proc_info(p,PROC_BYTES)!=160||proc_info(0,PROC_SYS_FREE_BYTES)!=free-160)return 2;
 if(waitpid(p)||proc_info(0,PROC_SYS_FREE_BYTES)!=free)return 3;
 p=spawn_fg("/usr/bin/cbank","hello");if(p<0)return 4;
 if(proc_info(p,PROC_BYTES)!=2240||proc_info(0,PROC_SYS_FREE_BYTES)!=free-2240)return 5;
 if(waitpid(p)||proc_info(0,PROC_SYS_FREE_BYTES)!=free)return 6;
 puts("Segment OK");return 0;
}'''
with TemporaryDirectory() as td:
    p=Path(td)/'segtest.c';p.write_text(source)
    leader=pack_leader(build(p,S))
c=CPU().boot();assert c.command('write sample.txt abcde')=='Saved.'
save=c.sram
for n,d in [('segtest',leader),('fardemo',demo(True)),('cbank',compile_banked(sources,True))]:
    save=import_file(save,n,d,117)
c=CPU(save).boot();out=c.command('segtest')
scroll=bytes(c.m[0xc400:0xc680]);assert b'Segment OK' in scroll,(out,scroll)
assert c.wbank==1 and not any(c.m[T.BANK+i] for i in range(1,T.NDESC))
print('PASS: native GBX6 applications, nested calls, filesystem/workspace, accounting and reclamation')

for name,expected in [('fardemo','Bank 2\nBank 3\nBank 2 restored\nBank 1 restored'),('cbank hello','hello\nC bank 2\nC bank 3 read OK\nC bank 2 restored\nC bank 1 restored')]:
    c=CPU(bytearray(save)).boot()
    got=c.command(name)
    assert got==expected,(name,got)
    assert c.wbank==1 and not any(c.m[T.BANK+i] for i in range(1,T.NDESC))
print('PASS: direct ROM shell GBX6 launch and cleanup')

# Long secondary segment remains mapped across both voluntary yield and
# an actual timer ISR dispatch to a competing root task.
from c_sdk.app_sdk import App,FAR_CALL
from c_sdk.segmented import pack
from kernel.state import CURRENT_PID
a=App();a.emit(0x06,2);a.address(0x21,0xd000);a.address(0xcd,FAR_CALL)
a.address(0xda,'bad');a.emit(0xfe,42);a.address(0xc2,'bad');a.emit(0xaf,0xc9)
a.label('bad');a.emit(0x3e,9,0xc9)
b=App();b.address(0x21,'value');b.emit(0x36,42);b.address(0xcd,0x307b)
b.address(0x01,10000);b.label('spin');b.emit(0x0b,0x78,0xb1);b.address(0xc2,'spin')
b.emit(0x7e,0xc9);b.label('value');b.emit(0)
spinner=pack([a.finish(),b.finish()])
source='''#include <stdio.h>
#include "process.h"
int main(void){
 int p,free=proc_info(0,PROC_SYS_FREE_BYTES);volatile unsigned int i;
 p=spawn("/usr/bin/segspin");if(p<0)return 1;
 for(i=0;i<12000;i++){}
 if(waitpid(p)||proc_info(0,PROC_SYS_FREE_BYTES)!=free)return 2;
 p=spawn("/usr/bin/segspin");if(p<0||yield())return 3;
 if(proc_info(p,PROC_BANK)!=3||proc_kill(p)||waitpid(p)!=143||proc_info(0,PROC_SYS_FREE_BYTES)!=free)return 4;
 puts("Timer OK");return 0;
}'''
with TemporaryDirectory() as td:
    p=Path(td)/'segtimer.c';p.write_text(source)
    leader=pack_leader(build(p,S))
ss=CPU().boot().sram
for n,d in [('segtimer',leader),('segspin',spinner)]:ss=import_file(ss,n,d,117)
class TimerTrace(IrqCPU):
    def __init__(self,*a):
        super().__init__(*a);self.overlay_switches=0
    def step(self):
        if self.in_isr and self.pc==self.ctx and self.wbank==3 and self.m[CURRENT_PID]==2:
            self.overlay_switches+=1
        super().step()
c=TimerTrace(bytearray(ss)).boot();c.period=4999
out=c.command('segtimer');assert out=='Timer OK',out
assert c.overlay_switches>0, c.preempts
assert c.wbank==1 and not any(c.m[T.BANK+i] for i in range(1,T.NDESC))
print('PASS: actual ISR preemption in secondary physical bank; kill reclaims all segments')

# All-or-nothing admission and exact bounded member reads.
good=demo(True);huge=App();huge.emit(0xc9)
too_big=pack([huge.finish(mem_len=4096)]*5)
malformed=[good[:-1],good+b'X',good[:8]+b'\x0f\x00'+good[10:],good[:5]+b'\x01'+good[6:]]
source='''#include <stdio.h>
#include "process.h"
int main(void){
 int free=proc_info(0,PROC_SYS_FREE_BYTES),p,i,ids[7];
 if(spawn("/usr/bin/bad0")!=-1||spawn("/usr/bin/bad1")!=-1
 ||spawn("/usr/bin/bad2")!=-1||spawn("/usr/bin/bad3")!=-1)return 1;
 if(proc_info(0,PROC_SYS_FREE_BYTES)!=free||proc_next(1)!=-1)return 2;
 if(spawn("/usr/bin/huge")!=-4||proc_info(0,PROC_SYS_FREE_BYTES)!=free)return 3;
 for(i=0;i<7;i++){ids[i]=spawn("/usr/bin/short");if(ids[i]<0)return 4;}
 p=proc_info(0,PROC_SYS_FREE_BYTES);
 if(spawn("/usr/bin/fardemo")!=-3||proc_info(0,PROC_SYS_FREE_BYTES)!=p)return 5;
 for(i=0;i<7;i++)if(proc_kill(ids[i])||waitpid(ids[i])!=143)return 6;
 if(proc_info(0,PROC_SYS_FREE_BYTES)!=free)return 7;
 p=spawn("/usr/bin/fardemo");if(p<0||waitpid(p)||proc_info(0,PROC_SYS_FREE_BYTES)!=free)return 8;
 puts("Rollback OK");return 0;
}'''
with TemporaryDirectory() as td:
    p=Path(td)/'segfail.c';p.write_text(source);leader=pack_leader(build(p,S))
ss=CPU().boot().sram
for n,d in [('segfail',leader),('huge',too_big),('short',huge.finish()),*[(f'bad{i}',v) for i,v in enumerate(malformed)]]:
    ss=import_file(ss,n,d,117)
c=CPU(ss).boot();out=c.command('segfail');assert out=='Rollback OK',out
assert c.wbank==1 and not any(c.m[T.BANK+i] for i in range(1,T.NDESC))
print('PASS: malformed members, trailing bytes, memory/slot exhaustion and rollback')

ss=import_file(CPU().boot().sram,'stage',good)
ss=import_file(ss,'badstage',good[:-1])
c=CPU(ss).boot()
assert c.command('install stage /usr/bin/fardemo')=='Installed',c.text()
assert c.command('install badstage /usr/bin/fardemo')=='Invalid GBX\nExit: 0x01',c.text()
assert c.command('fardemo')=='Bank 2\nBank 3\nBank 2 restored\nBank 1 restored',c.text()
print('PASS: native installer validates and atomically publishes GBX6')
