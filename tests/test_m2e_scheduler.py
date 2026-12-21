"""Actual emitted ISR: fairness, real-only accounting and foreground interruption."""
import sys
from tests.preempt_harness import IrqCPU
from tests.preempt_sources import SRC, COMMON, compile_all
from tests.test_stack import start
from tests.test import sym
from tools.save_tool import import_file
from kernel import proctable as T
from kernel.state import CURRENT_PID, TERMINAL_PID, GROUP_ACTIVE, STACK_FAULT, IDLE
from kernel import state
SWITCH_TICKS=getattr(state,"SWITCH_TICKS",0xc9a8)
MEASURE_ONLY="--measure-only" in sys.argv

SRC['fairlead']=(True,COMMON+r'''
static int a,b,f,q;
int main(void){
 a=spawn("/usr/bin/spin"); b=spawn("/usr/bin/spin"); f=spawn_fg("/usr/bin/spin","");
 if(a<2||b<2||f<2)return 1;
 if(waitpid(f)!=130)return 2;
 if(proc_info(a,PROC_STATE)==0||proc_info(b,PROC_STATE)==0)return 3;
 if(proc_kill(a)||waitpid(a)!=143||proc_kill(b)||waitpid(b)!=143)return 4;
 q=spawn_fg("/usr/bin/shortnap","");if(q<2||waitpid(q)!=5)return 5;
 gb_puts("fairleadok"); return 0;
}''')
SRC['shortnap']=(False,COMMON+'int main(void){if(sleep_ticks(8))return 9;return 5;}')
SRC['longnap']=(False,COMMON+'int main(void){if(sleep_ticks(250))return 9;return 5;}')
SRC['idlelead']=(True,COMMON+r'''
int main(void){int f=spawn_fg("/usr/bin/longnap","");
 if(f<2||waitpid(f)!=130)return 1;
 gb_puts("idleleadok");return 0;
}''')
imgs=compile_all(sys.argv[1] if len(sys.argv)>1 else 'sdcc',names={'fairlead','spin','shortnap','longnap','idlelead'})
s=IrqCPU().boot().sram
for n,img in imgs.items():s=import_file(s,n,img,117)
class AccountingCPU(IrqCPU):
 def write(self,a,v):
  if a==0xff0f and v&4 and not MEASURE_ONLY:raise AssertionError("software set timer IF")
  super().write(a,v)
def machine(name,period):
 c=AccountingCPU(bytearray(s)).boot();c.period=period;start(c,name);return c
def word(c,a):return c.m[a]|c.m[a+1]<<8
def until(c,predicate,limit=6000000):
 for i in range(limit):
  if predicate():return
  c.step()
 raise AssertionError(('timeout',hex(c.pc),c.text(),c.m[STACK_FAULT]))

for period in (397,1499,4001):
 c=machine('fairlead',period)
 until(c,lambda:c.m[TERMINAL_PID]==4 and c.m[T.STATE]==T.S_WAIT and all(word(c,T.TURN+2*d)>=8 for d in (1,2,3)) and not c.in_isr and c.ime)
 # Compare the steady interval after admission, not startup skew.
 def snap():return [word(c,T.TICK+2*d) for d in (1,2,3)]+[word(c,T.TURN+2*d) for d in (1,2,3)]+[word(c,SWITCH_TICKS),word(c,IDLE),len(c.irqs)]
 before=snap()
 until(c,lambda:all(word(c,T.TURN+2*d)>=before[2+d]+30 for d in (1,2,3)) and not c.in_isr and c.ime)
 delta=[(b-a)&32767 for a,b in zip(before,snap())];counts=delta[:3];turns=delta[3:6]
 print('steady fairness period',period,'ticks',counts,'dispatches',turns,'switch IRQs',delta[6],'idle',delta[7],'total IRQs',delta[8])
 if MEASURE_ONLY:continue
 assert max(turns)-min(turns)<=1,turns
 assert min(counts)>=58 and max(counts)-min(counts)<=4,counts
 assert sum(counts)+delta[6]+delta[7]==delta[8],delta
 assert delta[6]>0 if period==397 else True
 # KEEP chord down across reaping and another terminal owner: no repeat.
 c.buttons=0xc0
 until(c,lambda:c.pc==0xff80)
 assert c.text()=='fairleadok' and c.m[STACK_FAULT]==0,(c.text(),c.m[STACK_FAULT])
 print('foreground spinner interrupted, unrelated spinners survived, held chord did not hit next foreground')

if MEASURE_ONLY:sys.exit(0)
c=machine('idlelead',1499)
until(c,lambda:c.m[CURRENT_PID]==0 and c.m[T.STATE+1]==T.S_SLEEP and c.m[TERMINAL_PID]==2)
c.buttons=0xc0
until(c,lambda:c.pc==0xff80)
assert c.text()=='idleleadok' and c.m[STACK_FAULT]==0,(c.text(),c.m[STACK_FAULT])
print('foreground sleeper interrupted while scheduler idle (status 130)')
