"""Native lifecycle, identity exhaustion, timer interleavings and fault paths."""
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader, pack_group, unpack
from kernel import proctable as T
from kernel.state import (GROUP_ACTIVE, CURRENT_PID, BREAK_HOLD, NATIVE_ACTIVE,
    TERMINAL_PID, STACK_FAULT)
from tests.test import CPU, sym
from tests.proctable_view import Table
from tests.test_stack import start
from tools.save_tool import import_file, inspect

compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
header='''
#include "process.h"
#include "memory.h"
#include "gbunix.h"
#include <unistd.h>
'''
leaders={
'cycles':'''
 int i,p,g,lp=0,lg=0;
 for(i=1;i<=32;i++){
  p=spawn("/usr/bin/dirty");g=proc_info(p,PROC_GENERATION);
  if(p<2||p==lp||g<=lg||proc_info(p,PROC_MAIL)||proc_info(p,PROC_FDS))return 1;
  if(proc_kill_gen(p,g-1)!=-1||proc_kill_gen(p,g+256)!=-1)return 2;
  if(send(p,255)||yield()||proc_info(p,PROC_FDS)!=4||proc_info(p,PROC_MAIL)!=1)return 3;
  if(mem_info(8)!=p)return 3;
  if(i&1){if(proc_kill_gen(p,g))return 4;}else if(yield())return 5;
  if(proc_info(p,PROC_MAIL)||proc_info(p,PROC_FDS)||proc_info(p,PROC_BANK)||mem_info(8))return 6;
  if(proc_kill_gen(p,g)!=-1||waitpid(p)!=((i&1)?143:13))return 7;
  lp=p;lg=g;
 }
 return 0;
''',
'reserve':'''
 /* Zombies hold a descriptor but no bank: fill every descriptor with
    uncollected exits, then admission fails for descriptors, not memory. */
 int i,n=proc_info(0,PROC_SYS_CAPACITY)-1,k[16],q;
 if(n<4||n>16)return 8;
 for(i=0;i<n;i++)if((k[i]=spawn("/usr/bin/shorty"))<2||yield()||proc_info(k[i],PROC_EXIT)!=37)return 8;
 if(proc_info(0,PROC_SYS_FREE_BANKS)!=4||proc_info(0,PROC_SYS_LIVE)!=n+1)return 9;
 if(spawn("/usr/bin/shorty")!=SPAWN_NODESC||spawn_fg("/usr/bin/shorty","")!=SPAWN_NODESC)return 9;
 if(waitpid(k[2])!=37||(q=spawn("/usr/bin/shorty"))<2)return 10;
 for(i=0;i<n;i++)if(q==k[i])return 10;
 k[2]=q;
 for(i=0;i<n;i++)if(waitpid(k[i])!=37)return 11;
 return 0;
''',
'roll':'''
 /* The harness starts PIDs at 32766 and births just below the budget. */
 int a,b,c,ga;
 a=spawn("/usr/bin/sink");b=spawn("/usr/bin/sink");ga=proc_info(a,PROC_GENERATION);
 if(a!=32766||b!=32767||ga!=32509||proc_info(b,PROC_GENERATION)!=32510)return 12;
 if(proc_kill_gen(a,1)!=-1||proc_kill_gen(a,ga)||waitpid(a)!=143)return 13;
 /* PID space wraps to the lowest free identity, skipping the root. */
 c=spawn("/usr/bin/sink");
 if(c!=2||proc_info(c,PROC_GENERATION)!=32511)return 14;
 /* Generation budget exhausted: refused, never wrapped. */
 if(spawn("/usr/bin/sink")!=SPAWN_NODESC||proc_info(a,PROC_STATE)!=-1)return 14;
 if(proc_kill(b)||waitpid(b)!=143||proc_kill(c)||waitpid(c)!=143)return 14;
 return 0;
''',
'branch':'''
 if(spawn_fg("/usr/bin/leaf","")<2)return 15;
 if(yield())return 16;
 return 19;
''',
'tree':'''
 int i,p,q,leaf;
 for(i=0;i<2;i++){
  p=spawn_fg("/usr/bin/branch","");if(p<2)return 17;
  leaf=0;
  if(i){
   if(yield())return 18;
   for(q=proc_next(0);q>0;q=proc_next(q))if(proc_info(q,PROC_PARENT)==p)leaf=q;
   if(!leaf||proc_info(leaf,PROC_STATE)!=4||proc_info(leaf,PROC_FDS)!=1)return 18;
   if(proc_kill_gen(p,proc_info(p,PROC_GENERATION)))return 20;
  }
  if(waitpid(p)!=(i?143:19)||gb_rowcolor(0,1)||mem_info(8))return 21;
  /* The orphaned grandchild was terminated and its identity ended. */
  if(proc_next(1)!=-1||(leaf&&(proc_info(leaf,PROC_STATE)!=-1||waitpid(leaf)!=-1)))return 22;
 }
 if((p=spawn_fg("/usr/bin/shorty",""))<2||waitpid(p)!=37)return 23;
 return 0;
''',
'waiting':'int p=spawn_fg("/usr/bin/leaf","");if(p<2)return 24;return waitpid(p);',
'detach':'if(spawn("/usr/bin/leaf")<2||yield())return 25;return 0;',
'leaver':'if(spawn("/usr/bin/spin")<2)return 26;return 0;',
'dead':'if(spawn("/usr/bin/leaf")<2)return 27;return recv_wait();',
'race':'''
 int p,g,q;
 if((p=spawn("/usr/bin/napping"))<2||yield())return 28;
 g=proc_info(p,PROC_GENERATION);
 if(proc_kill_gen(p,g)||waitpid(p)!=143)return 29;
 if((q=spawn("/usr/bin/sink"))<2||q==p||yield()||send(q,91)||waitpid(q)!=91)return 30;
 return 0;
''',
}
workers={
'dirty':'''
 int i;
 for(i=0;i<4;i++)if(open("/home/keep",O_RDONLY)!=3+i)return 31;
 if(open("/home/keep",O_RDONLY)!=-1||bank_alloc()!=5)return 32;
 if(yield())return 33;
 return 13;
''',
'shorty':'return 37;',
'leaf':'if(bank_alloc()!=5||open("/home/keep",O_RDONLY)!=3)return 34;return recv_wait();',
'sink':'return recv_wait();',
'spin':'for(;;){}',
'napping':'return sleep_ticks(1);',
}
s=import_file(CPU().boot().sram,'keep',b'original')
with TemporaryDirectory() as td:
    f=Path(td)/'task.c'
    for name,body in {**leaders,**workers}.items():
        f.write_text(header+'int main(void){'+body+'}')
        data=build(f,compiler)
        s=import_file(s,name,pack_leader(data) if name in leaders else data,117)
    # A prelinked peer's status must also survive a dynamic spawn.
    f.write_text(header+'''
int main(void){
 int p,q;
 if(yield()||peer_status()!=37)return 40;
 if((p=spawn("/usr/bin/shorty"))<3||waitpid(2)!=37||waitpid(p)!=37)return 41;
 if((q=spawn("/usr/bin/shorty"))<2||q==p||q==2||waitpid(q)!=37)return 42;
 return 0;
}
''')
    root=unpack(build(f,compiler))
    f.write_text('int main(void){return 37;}')
    s=import_file(s,'pair',pack_group(root,unpack(build(f,compiler))),117)

class Audit(CPU):
    # After every exit: a zombie keeps only its identity and status.
    zombies=0
    def step(self):
        if self.pc==sym['lifecycle_done'] and self.m[CURRENT_PID]:
            t=Table(self)
            for d in t.descriptors():
                if t.state(d)==0:
                    self.zombies+=1
                    assert t.zombie(d) or d==0,(d,t.flags(d))
                    assert not any(t.saved_fds(d)[i] for i in range(0,16,4))
                    assert not (self.m[T.MAIL+d] or self.m[T.FULL+d] or self.m[T.SLEEP+d] or self.m[T.WAIT+d])
                    assert (t.bank(d)==0 or d==0) and all(o is None or o[0]!=d for o in t.bank_owners().values())
        super().step()

def fresh():return Audit(bytearray(s)).boot()
def clean(c):
    t=Table(c)
    assert c.sp==0xd000 and (c.wbank,c.bank,c.rombank)==(1,0,1)
    assert not any(c.m[x] for x in (GROUP_ACTIVE,CURRENT_PID,NATIVE_ACTIVE,TERMINAL_PID,0xffff,0xff07))
    assert not t.descriptors() and not any(t.bank_owners().values()) and not t.any_saved_fds()
    assert not any(c.m[T.SLEEP+d] or c.m[T.PARENTS+d] or c.m[T.WAIT+d] for d in range(T.NDESC))
    assert not inspect(c.sram)[2] and c.command('cat keep')=='original'

def set16(c,a,v):c.m[a]=v&255;c.m[a+1]=v>>8
zombies=0
for name in ('reserve','tree','leaver','dead','cycles','roll','pair'):
    c=fresh();start(c,name)
    if name=='roll':
        c.until(sym['sd_spawn'])
        set16(c,T.NEXT_PID,32766);set16(c,T.BIRTH,32509)
    c.until(0xff80,maxsteps=30000000)
    assert c.text()==('Exit: 0x7D' if name=='dead' else ''),(name,c.text())
    clean(c);zombies+=c.zombies;print('PASS:',name,flush=True)
assert zombies>20

c=fresh();assert c.command('bg /usr/bin/sink')=='Started PID 2'
t=Table(c);sink=t.by_pid(2);assert sink is not None and t.parent(sink) is None
for name,out in [('detach',''),('waiting','Exit: 0x7D')]:
    assert c.command(name)==out,(name,c.text())
    assert c.sp==0xd000 and t.terminal()==0 and t.state(sink)==3 and t.pid(sink)==2
    assert t.descriptors()==[0,sink] and [b for b,o in t.bank_owners().items() if o]==[t.bank(sink)]
    assert not any(t.saved_fds(d)[i] for d in range(T.NDESC) if d!=sink for i in range(0,16,4))
assert c.command('bgstop')=='Background stopped.'
clean(c)

# At each pre-DI instruction in a real generation-checked kill, race the
# last sleep tick against permission checks, then reuse the descriptor.
c=fresh();start(c,'race');c.until(sym['sd_kill_gen'])
t=Table(c);kid=[d for d in t.descriptors() if d][0]
assert t.state(kid)==T.S_SLEEP and c.m[T.SLEEP+kid]==1
count=0
while c.read(c.pc)!=0xf3:
    d=deepcopy(c);pc=d.pc;d.push(pc);d.pc=0x50;d.until(pc)
    assert not d.m[T.SLEEP+kid] and d.m[T.STATE+kid]==T.S_READY
    d.until(0xff80);assert d.text()=='',d.text()
    count+=1;c.step();assert count<200
c.until(0xff80);clean(c);assert count>10
print('PASS: attached deadlock, detach and',count,'timer interleavings',flush=True)

# A corrupt current descriptor, an unused descriptor marked live, a wait or
# sleep edge without its target, or a NEW frame with a saved SP must fault.
c=fresh();start(c,'reserve');c.until(sym['proc_yield'])
t=Table(c);kid=[d for d in t.descriptors() if d][0];free=[d for d in range(T.NDESC) if not t.used(d)][0]
assert t.state(kid)==T.S_NEW
for addr,value in ((CURRENT_PID,0),(CURRENT_PID,kid+1),(CURRENT_PID,T.NDESC+1),(T.STATE+free,9),
                   (T.STATE+free,4),(T.STATE+free,6),(T.STATE+free,8),(T.STATE+kid,T.S_WAIT),
                   (T.SLEEP+kid,1),(T.SPL+kid,0x40)):
    d=deepcopy(c);d.m[addr]=value;d.until(sym['main'])
    assert d.m[STACK_FAULT]==4 and 'Scheduler fault' in d.text(),(hex(addr),value,d.text())
    clean(d)

d=fresh();start(d,'reserve');d.until(sym['proc_finish'])
t=Table(d);assert t.current()!=0 and d.m[T.SPL+0]!=0
d.m[T.STATE+0]=T.S_NEW
d.until(sym['main'])
assert d.m[STACK_FAULT]==4 and 'Scheduler fault' in d.text()
clean(d)

# A saved kernel PC or bank-7 hook must not arm the break, even when
# all four buttons are held and the preceding native count was 63.
for pc,bank in ((0x4020,1),(0x2300,2),(0xd001,7)):
    d=deepcopy(c);d.wbank=bank;d.buttons=0xf0;d.m[BREAK_HOLD]=63
    d.push(pc);d.pc=0x50;d.until(pc)
    assert d.m[BREAK_HOLD]==63 and not d.m[STACK_FAULT] and d.wbank==bank
print('PASS: scheduler fault recovery and IRQ exclusion')
