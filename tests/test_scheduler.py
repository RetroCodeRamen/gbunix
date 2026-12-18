"""Native lifecycle, identity exhaustion, timer interleavings and fault paths."""
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader, pack_group, unpack
from kernel.processes import SLOTS, SLEEP, fds
from kernel.state import (GROUP_ACTIVE, CURRENT_PID, BREAK_HOLD, NATIVE_ACTIVE,
    PARENT_PID, TERMINAL_PID, FG_PENDING, PROC_UNREAPED, PROC_GENERATION,
    STACK_FAULT, WORKSPACE_OWNER, WORKSPACE_EXTRA)
from tests.test import CPU, sym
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
 int i,p,g;
 for(i=1;i<=32;i++){
  p=spawn("/usr/bin/dirty");g=proc_info(p,PROC_GENERATION);
  if(p!=2||g!=i||proc_info(2,PROC_MAIL)||proc_info(2,PROC_FDS))return 1;
  if(proc_kill_gen(p,g-1)!=-1||proc_kill_gen(p,g+256)!=-1)return 2;
  if(send(2,255)||yield()||proc_info(2,PROC_FDS)!=4||proc_info(2,PROC_MAIL)!=1)return 3;
  if(i&1){if(proc_kill_gen(p,g))return 4;}else if(yield())return 5;
  if(proc_info(2,PROC_MAIL)||proc_info(2,PROC_FDS)||mem_info(8))return 6;
  if(proc_kill_gen(p,g)!=-1||waitpid(p)!=((i&1)?143:13))return 7;
 }
 return 0;
''',
'reserve':'''
 int i;
 for(i=2;i<=4;i++)if(spawn("/usr/bin/shorty")!=i||yield())return 8;
 if(spawn("/usr/bin/shorty")!=-1||spawn_fg("/usr/bin/shorty","")!=-1)return 9;
 if(waitpid(3)!=37||spawn("/usr/bin/shorty")!=3)return 10;
 for(i=2;i<=4;i++)if(waitpid(i)!=37)return 11;
 return 0;
''',
'roll':'''
 int p=spawn("/usr/bin/sink");
 if(p!=2||proc_info(2,PROC_GENERATION)!=32767||proc_kill_gen(2,1)!=-1)return 12;
 if(proc_kill_gen(2,32767)||waitpid(2)!=143||spawn("/usr/bin/sink")!=3)return 13;
 if(proc_info(2,PROC_GENERATION)!=32767||proc_info(3,PROC_GENERATION)!=1)return 14;
 return 0;
''',
'branch':'''
 if(spawn_fg("/usr/bin/leaf","")!=3)return 15;
 if(yield())return 16;
 return 19;
''',
'tree':'''
 int i,p;
 for(i=0;i<2;i++){
  p=spawn_fg("/usr/bin/branch","");if(p!=2)return 17;
  if(i){
   if(yield()||proc_info(3,PROC_STATE)!=4||proc_info(3,PROC_FDS)!=1)return 18;
   if(proc_kill_gen(p,2))return 20;
  }
  if(waitpid(p)!=(i?143:19)||gb_rowcolor(0,1)||mem_info(8))return 21;
  if(proc_info(3,PROC_STATE)||proc_info(3,PROC_PARENT)||waitpid(3)!=-1)return 22;
 }
 if(spawn_fg("/usr/bin/shorty","")!=2||waitpid(2)!=37)return 23;
 return 0;
''',
'waiting':'if(spawn_fg("/usr/bin/leaf","")!=3)return 24;return waitpid(3);',
'detach':'if(spawn("/usr/bin/leaf")!=3||yield())return 25;return 0;',
'leaver':'if(spawn("/usr/bin/spin")!=2)return 26;return 0;',
'dead':'if(spawn("/usr/bin/leaf")!=2)return 27;return recv_wait();',
'race':'''
 if(spawn("/usr/bin/napping")!=2||yield())return 28;
 if(proc_kill_gen(2,1)||waitpid(2)!=143)return 29;
 if(spawn("/usr/bin/sink")!=2||yield()||send(2,91)||waitpid(2)!=91)return 30;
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
 if(yield()||peer_status()!=37)return 40;
 if(spawn("/usr/bin/shorty")!=3||waitpid(2)!=37||waitpid(3)!=37)return 41;
 if(spawn("/usr/bin/shorty")!=2||waitpid(2)!=37)return 42;
 return 0;
}
''')
    root=unpack(build(f,compiler))
    f.write_text('int main(void){return 37;}')
    s=import_file(s,'pair',pack_group(root,unpack(build(f,compiler))),117)

class Audit(CPU):
    def step(self):
        if self.pc==sym['lifecycle_done'] and self.m[CURRENT_PID]:
            for i,slot in enumerate(SLOTS):
                if not self.m[slot[0]] and self.m[PROC_UNREAPED]&(1<<i):
                    off=fds(i)-0xd000
                    assert not any(self.wram[6][off:off+16])
                    assert not any(self.m[a] for a in (slot[3],slot[4],SLEEP+i))
        super().step()

def fresh():return Audit(bytearray(s)).boot()
def clean(c):
    assert c.sp==0xd000 and (c.wbank,c.bank,c.rombank)==(1,0,1)
    assert not any(c.m[x] for x in (GROUP_ACTIVE,CURRENT_PID,NATIVE_ACTIVE,
        WORKSPACE_OWNER,TERMINAL_PID,FG_PENDING,PROC_UNREAPED,0xffff,0xff07,
        *range(PARENT_PID,PARENT_PID+4),*range(WORKSPACE_EXTRA,WORKSPACE_EXTRA+3),
        *range(SLEEP,SLEEP+4),*range(0xc090,0xc0a0)))
    assert not any(c.wram[6][0x500:0x540])
    assert not inspect(c.sram)[2] and c.command('cat keep')=='original'

for name in ('reserve','tree','leaver','dead','cycles','roll','pair'):
    c=fresh();start(c,name)
    if name=='roll':
        c.until(sym['sd_spawn'])
        c.m[PROC_GENERATION+2:PROC_GENERATION+4]=b'\xfe\x7f'
    c.until(0xff80,maxsteps=15000000)
    assert c.text()==('Exit: 0x7D' if name=='dead' else ''),(name,c.text())
    clean(c);print('PASS:',name,flush=True)

c=fresh();assert c.command('bg /usr/bin/sink')=='Started PID 2'
for name,out in [('detach',''),('waiting','Exit: 0x7D')]:
    assert c.command(name)==out,(name,c.text())
    assert c.sp==0xd000 and c.m[TERMINAL_PID]==1 and c.m[SLOTS[1][0]]==3
    assert not any(c.m[a] for a in (SLOTS[2][0],FG_PENDING,PROC_UNREAPED,WORKSPACE_OWNER))
    assert not any(c.wram[6][0x520:0x530])
assert c.command('bgstop')=='Background stopped.'
clean(c)

# At each pre-DI instruction in a real kill, race the last sleep tick
# against permission checks and then reuse the same physical PID.
c=fresh();start(c,'race');c.until(sym['kill_validate'])
assert c.m[SLOTS[1][0]]==8 and c.m[SLEEP+1]==1
count=0
while c.read(c.pc)!=0xf3:
    d=deepcopy(c);pc=d.pc;d.push(pc);d.pc=0x50;d.until(pc)
    assert not d.m[SLEEP+1] and d.m[SLOTS[1][0]]==2
    d.until(0xff80);assert d.text()=='',d.text()
    count+=1;c.step();assert count<100
c.until(0xff80);clean(c);assert count>10
print('PASS: attached deadlock, detach and',count,'timer interleavings',flush=True)

# A corrupt PID used to select slot 4. A saved frame mislabelled NEW
# must never restart the image. Invalid waits and sleeps cannot hang idle.
c=fresh();start(c,'reserve');c.until(sym['proc_yield'])
for addr,value in ((CURRENT_PID,0),(CURRENT_PID,2),(CURRENT_PID,5),(SLOTS[2][0],9),
                   (SLOTS[2][0],4),(SLOTS[2][0],6),(SLOTS[2][0],8),
                   (SLEEP+1,1),(SLOTS[1][1]+1,0xcf)):
    d=deepcopy(c);d.m[addr]=value;d.until(sym['main'])
    assert d.m[STACK_FAULT]==4 and 'Scheduler fault' in d.text(),(hex(addr),value,d.text())
    clean(d)

d=fresh();start(d,'reserve');d.until(sym['proc_finish'])
assert d.m[CURRENT_PID]==2 and d.m[SLOTS[0][1]+1]==0xcf
d.m[SLOTS[0][0]]=1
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
