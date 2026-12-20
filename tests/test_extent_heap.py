"""Pinned child heap: actual SM83 allocation, ownership and lifecycle."""
from tests.test import CPU
from kernel import proctable as T
from kernel.state import GROUP_ACTIVE,CURRENT_PID,NATIVE_ACTIVE
from c_sdk.app_sdk import App,ALLOC
from tools.save_tool import import_file
from tests.preempt_harness import IrqCPU
from pathlib import Path
from tempfile import TemporaryDirectory
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
import sys

c=CPU().boot()
def extent(d,bank,lo,hi,flags=T.F_USED|T.F_DYN|T.F_HEAP):
    c.m[T.BANK+d]=bank;c.m[T.XBASE+d]=lo;c.m[T.XLAST+d]=hi
    c.m[T.STATE+d]=T.S_READY;c.m[T.FLAGS+d]=flags
extent(0,1,0,255,T.F_USED);extent(1,2,10,19);extent(2,2,25,30)
c.m[GROUP_ACTIVE]=1;c.m[CURRENT_PID]=2;c.m[NATIVE_ACTIVE]=1;c.wbank=2
c.wram[2][:]=bytes([0x9b])*4096

def allocate(n,expect):
    before=bytes(c.wram[2]);last=c.m[T.XLAST+1]
    c.setpair(0,n);c.runfunc('sys_alloc')
    assert c.pair(2)==(expect or 0) and bool(c.c)==(expect is None),(hex(c.pair(2)),c.c,expect,n)
    if expect is None:
        assert bytes(c.wram[2])==before and c.m[T.XLAST+1]==last
    else:
        granules=(n+15)//16; start=expect-0xd000;end=start+granules*16
        assert c.m[T.XLAST+1]==last+granules
        assert c.wram[2][start:end]==bytes(granules*16)
        assert c.wram[2][:start]==before[:start] and c.wram[2][end:]==before[end:]

allocate(0,None);allocate(81,None);allocate(17,0xd140);allocate(48,0xd160);allocate(1,None)
c.m[T.BANK+2]=0;c.m[T.STATE+2]=0
allocate(1,0xd190);allocate(65535,None);allocate(4095,None)
c.m[T.FLAGS+1]&=~T.F_HEAP;allocate(16,None);c.m[T.FLAGS+1]|=T.F_HEAP
c.m[T.LEASES]=T.LEASE|2;allocate(16,None);c.m[T.LEASES]=0
c.wbank=3;allocate(16,None);c.wbank=2
c.m[T.XLAST+1]=254;allocate(16,0xdff0);allocate(1,None)
print('PASS: actual heap rounds, clears, checks contiguous capacity, mode, mapping, leases, overflow and bank end; no failure writes')

# Independently built child that allocates during its first dispatch and
# survives a context switch. C leader observes actual allocation growth and
# cleanup; compact image attempts allocation and must fail unchanged.
def worker(kind, expect):
    a=App();a.address(0x01,33);a.address(0xcd,ALLOC)
    if expect:
        a.address(0xda,'bad');a.emit(0x7e,0xb7);a.address(0xc2,'bad');a.emit(0x36,0xa7);a.address(0xcd,0x307b);a.emit(0x7e,0xfe,0xa7);a.address(0xc2,'bad')
    else:
        a.address(0xd2,'bad')
    a.emit(0xaf,0xc9);a.label('bad');a.emit(0x3e,9,0xc9)
    return a.finish(kind=kind)
heap=worker(0,True);compact=worker(1,False)
source='''#include <stdio.h>
#include "process.h"
int main(void){
 int p,n,free;
 free=proc_info(0,PROC_SYS_FREE_BYTES);p=spawn("/usr/bin/hworker");if(p<0)return 1;
 n=proc_info(p,PROC_BYTES);if(n<=0)return 2;
 if(yield()||proc_info(p,PROC_BYTES)!=n+48||proc_info(0,PROC_SYS_FREE_BYTES)!=free-n-48)return 3;
 if(waitpid(p)||proc_info(0,PROC_SYS_FREE_BYTES)!=free)return 4;
 p=spawn("/usr/bin/hworker");if(p<0||yield()||proc_kill(p)||waitpid(p)!=143||proc_info(0,PROC_SYS_FREE_BYTES)!=free)return 7;
 p=spawn("/usr/bin/hcompact");if(p<0||waitpid(p)||proc_info(0,PROC_SYS_FREE_BYTES)!=free)return 5;
 p=spawn_fg("/usr/bin/allocdemo", "");if(p<0||waitpid(p)||proc_info(0,PROC_SYS_FREE_BYTES)!=free)return 6;
 puts("Heap OK");return 0;
}'''
with TemporaryDirectory() as td:
    p=Path(td)/'heaptest.c';p.write_text(source)
    leader=pack_leader(build(p,sys.argv[1] if len(sys.argv)>1 else 'sdcc'))
save=CPU().boot().sram
for n,b in [('heaptest',leader),('hworker',heap),('hcompact',compact)]:save=import_file(save,n,b,117)
c=CPU(save).boot();out=c.command('heaptest');assert out in ('A\nHeap OK','AHeap OK'),out
assert c.wbank==1 and not any(c.m[T.BANK+i] for i in range(1,T.NDESC))
print('PASS: native ordinary child allocates during first dispatch, preserves heap across yield, compact refusal and exit reclamation')

a=App();a.address(0x01,33);a.address(0xcd,ALLOC);a.address(0xda,'bad')
a.emit(0x36,0x95);a.address(0x01,0x600);a.label('spin')
a.emit(0x0b,0x78,0xb1);a.address(0xc2,'spin')
a.emit(0x7e,0xfe,0x95);a.address(0xc2,'bad');a.emit(0xaf,0xc9)
a.label('bad');a.emit(0x3e,9,0xc9)
source="""#include <stdio.h>
#include "process.h"
int main(void){
 int p,free=proc_info(0,PROC_SYS_FREE_BYTES);volatile unsigned int i;
 p=spawn("/usr/bin/hspin");if(p<0)return 1;
 for(i=0;i<3000;i++){}
 if(waitpid(p)||proc_info(0,PROC_SYS_FREE_BYTES)!=free)return 2;
 puts("Timer heap OK");return 0;
}"""
with TemporaryDirectory() as td:
    p=Path(td)/'htimer.c';p.write_text(source)
    leader=pack_leader(build(p,sys.argv[1] if len(sys.argv)>1 else 'sdcc'))
save=CPU().boot().sram
for n,b in [('htimer',leader),('hspin',a.finish())]:save=import_file(save,n,b,117)
c=IrqCPU(save).boot();c.period=4999
out=c.command('htimer');assert out=='Timer heap OK',out
assert c.preempts and not any(c.m[T.BANK+i] for i in range(1,T.NDESC))
print('PASS: growing child extent survives real timer ISR preemption without leaks')
