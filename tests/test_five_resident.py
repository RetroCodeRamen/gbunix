"""M1b acceptance in the instruction harness: five resident, independently
compiled native processes (a group leader and four distinct workers) on WRAM
banks 1..5, with no fixed process count anywhere in the programs.

Proves: distinct mutable state across many switches; executable/lease
exclusivity and lease contention when every bank is owned; descriptor reuse
with a fresh PID and rejection of the stale (PID, generation) handle; a
blocked foreground parent waiting on its own child, killed so the orphan is
terminated and its identity ends; terminal ownership restored to the leader;
and a completely clean table, bank map and descriptor state afterwards.
Every invariant below is checked through kernel.proctable, at every yield.
"""
from pathlib import Path
import sys,tempfile
from tests.test import CPU,sym
from tests.proctable_view import Table
from kernel import proctable as T
from kernel.state import GROUP_ACTIVE,CURRENT_PID,TERMINAL_PID,NATIVE_ACTIVE
from tools.save_tool import import_file,inspect
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
from c_sdk import gbx
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'

LEADER=r'''
#include <stdio.h>
#include <unistd.h>
#include "process.h"
#include "memory.h"
#include "gbunix.h"
static int w[5],g[5];
static int msg(void){int v;while((v=recv())<0)if(yield())return -9;return v;}
int main(void){
 int i,b,e,p,gc,old,oldg;
 for(i=1;i<=4;i++){
   w[i]=spawn(i==1?"/usr/bin/w1":i==2?"/usr/bin/w2":i==3?"/usr/bin/w3":"/usr/bin/w4");
   if(w[i]<2)return 1;
   g[i]=proc_info(w[i],PROC_GENERATION);
 }
 /* Five resident processes own every executable bank. */
 if(proc_info(0,PROC_SYS_LIVE)!=5||proc_info(0,PROC_SYS_FREE_BANKS)!=0)return 2;
 if(spawn("/usr/bin/w1")!=SPAWN_NOMEM)return 3;
 for(i=1;i<=4;i++)if(msg()!=1)return 4;        /* every worker: no bank to lease */
 /* Lease contention for the one bank an exit frees. */
 if(send(w[4],0)||waitpid(w[4])!=44||proc_info(0,PROC_SYS_FREE_BANKS)!=1)return 5;
 if(send(w[1],1))return 6;
 b=msg();if(b<2||b>5)return 6;
 if(mem_info(b)!=MEM_WORKSPACE||mem_info(MEM_BANK_OWNER+b)!=w[1])return 7;
 if(spawn("/usr/bin/w4")!=SPAWN_NOMEM)return 8;  /* a leased bank never runs code */
 if(send(w[2],1)||msg()!=0)return 9;              /* a second lease is refused */
 if(send(w[1],2)||msg()!=0)return 10;             /* lease returned */
 if(mem_info(b)!=MEM_FREE||mem_info(MEM_BANK_OWNER+b))return 10;
 /* Descriptor reuse under a fresh PID; the old handle is stale. */
 old=w[4];oldg=g[4];
 e=spawn("/usr/bin/w4");if(e<2||e==old)return 11;
 if(proc_info(old,PROC_STATE)!=-1||proc_kill_gen(old,oldg)!=-1||proc_kill_gen(e,oldg)!=-1)return 12;
 if(proc_info(e,PROC_BANK)!=b||proc_info(e,PROC_GENERATION)==oldg)return 13;
 if(proc_kill_gen(e,proc_info(e,PROC_GENERATION))||waitpid(e)!=143)return 14;
 if(proc_kill(w[3])||waitpid(w[3])!=143)return 15;
 /* Blocked foreground parent and its orphan; terminal ownership. */
 if(gb_rowcolor(0,1))return 16;
 p=spawn_fg("/usr/bin/par","");if(p<2)return 17;
 if(gb_rowcolor(0,1)!=-1)return 18;
 for(i=0;i<50 && proc_info(p,PROC_STATE)!=5;i++)if(yield())return 19;
 gc=proc_info(p,PROC_WAITPID);
 if(gc<2||proc_info(gc,PROC_PARENT)!=p||proc_info(gc,PROC_STATE)!=4)return 20;
 if(proc_info(0,PROC_SYS_LIVE)!=5||proc_info(0,PROC_SYS_FREE_BANKS))return 20;
 if(proc_kill(p))return 21;
 if(gb_rowcolor(0,1)||proc_info(gc,PROC_STATE)!=-1||proc_info(p,PROC_STATE)!=0||proc_info(p,PROC_BANK))return 22;
 if(waitpid(p)!=143||proc_info(0,PROC_SYS_FREE_BANKS)!=2)return 23;
 /* The surviving workers still hold their own state. */
 if(send(w[1],3)||send(w[2],3)||waitpid(w[1])!=41||waitpid(w[2])!=42)return 24;
 if(proc_next(1)!=-1||proc_info(0,PROC_SYS_LIVE)!=1)return 25;
 puts("Five resident OK");return 0;
}
'''
WORKER=r'''
#include <unistd.h>
#include "process.h"
#include "memory.h"
static unsigned int state=SEED;
static void say(int v){while(send(1,v)<0)yield();}
int main(void){
 int fd,i,cmd,b=-1;
 fd=open("/home/sample",O_RDONLY);if(fd!=3)return 1;
 for(i=0;i<8;i++){state=state*5u+K;if(yield())return 2;}
 if(state!=EXPECT1)return 3;
 b=bank_alloc();if(b>=0){bank_free(b);say(2);}else say(1);
 b=-1;
 for(;;){
  cmd=recv_wait();
  if(cmd==1){b=bank_alloc();say(b<0?0:b);}
  else if(cmd==2){if(bank_free(b))return 5;b=-1;say(0);}
  else break;
 }
 for(i=0;i<4;i++){state=state*5u+K;if(yield())return 6;}
 if(state!=EXPECT2||close(fd))return 7;
 return 40+K;
}
'''
PARENT='#include "process.h"\nint main(void){int g=spawn_fg("/usr/bin/gc","");if(g<2)return 1;waitpid(g);return 2;}\n'
GRANDCHILD='#include "process.h"\nint main(void){return recv_wait();}\n'

def expect(seed,k,n):
    s=seed
    for _ in range(n):s=(s*5+k)&0xffff
    return s

class Audit(CPU):
    """Check table invariants at every scheduling point."""
    peak=0;five=None;checks=0
    def step(self):
        if self.pc==sym['proc_yield'] and self.m[GROUP_ACTIVE]:
            t=Table(self);ds=t.descriptors();self.checks+=1
            pids=[t.pid(d) for d in ds]
            assert len(set(pids))==len(pids) and all(1<=p<=32767 for p in pids)
            gens=[t.gen(d) for d in ds];assert len(set(gens))==len(gens)
            owners=t.bank_owners()
            for b,o in owners.items():
                if o is None:continue
                d,lease=o
                assert t.used(d) and t.state(d),(b,o)    # only live owners
                assert (t.bank(d)==b)!=lease,(b,o)        # executable XOR lease
            for d in ds:
                if t.state(d) and d:assert owners[t.bank(d)]==(d,False)
                if not t.state(d):assert t.bank(d)==0 or d==0
            live=[d for d in ds if t.state(d)]
            if len(live)>self.peak:
                self.peak=len(live)
            if len(live)==5 and self.five is None:
                self.five=sorted(t.bank(d) for d in live)
                # Each resident image is distinct in its own bank.
                images={bytes(self.wram[t.bank(d)]) for d in live}
                assert len(images)==5
        super().step()

seeds={1:0x1234,2:0x0bad,3:0x7777,4:0x0042}
with tempfile.TemporaryDirectory() as td:
    def make(name,text,leader=False):
        p=Path(td)/(name+'.c');p.write_text(text);b=build(p,compiler)
        return pack_leader(b) if leader else gbx.pack(gbx.load(b),4096,kind=gbx.parse(b).kind,reloc=False)
    images={'five':make('five',LEADER,True),'par':make('par',PARENT),'gc':make('gc',GRANDCHILD)}
    for k,seed in seeds.items():
        src=WORKER.replace('SEED','%du'%seed).replace('EXPECT1','%du'%expect(seed,k,8)).replace('EXPECT2','%du'%expect(seed,k,12)).replace('K','%du'%k)
        images['w%d'%k]=make('w%d'%k,src)
assert len({images['w%d'%k] for k in seeds})==4  # four distinct binaries
s=CPU().boot().sram
for name,data in images.items():s=import_file(s,name,data,117)
s=import_file(s,'sample',b'ABC',4)
c=Audit(s).boot()
got=c.command('five')
assert got=='Five resident OK',(got,c.text())
assert c.five==[1,2,3,4,5] and c.peak==5 and c.checks>50,(c.five,c.peak,c.checks)
# Full cleanup after the group: table, banks, descriptors, terminal, mapping.
t=Table(c)
assert c.sp==0xd000 and c.wbank==1 and not t.group_active() and not t.descriptors()
assert not any(t.bank_owners().values()) and not t.any_saved_fds()
assert not any(c.m[x] for x in (CURRENT_PID,TERMINAL_PID,NATIVE_ACTIVE,0xffff,0xff07))
assert not inspect(c.sram)[2]
assert c.command('echo shell OK')=='shell OK'
print('PASS: five resident independently compiled processes on banks 1..5 (%d audited yields): '
      'distinct mutable state, executable XOR lease, lease contention, fresh PID on descriptor reuse, '
      'stale generation rejected, blocked parent + orphan termination, terminal restored, full cleanup.'%c.checks)
