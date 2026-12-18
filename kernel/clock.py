"""64 Hz hardware timer sampling of the active cooperative task.
Counts are active wall-clock ticks, including synchronous I/O, modulo 32768.
"""
from kernel.state import BREAK_HOLD, GROUP_ACTIVE, CURRENT_PID, NATIVE_ACTIVE
from kernel.processes import SLOTS,NAMES,SLEEP,IDLE
def build_clock(g):
 globals().update(g)
 label('clock_start');emit(0xf3);zero();put(BREAK_HOLD);ldhput(7);ldhput(0x0f);ld(192);ldhput(6);ldhput(5);ld(4);ldhput(0xff);ldhput(7);ret()
 label('clock_stop');emit(0xf3);zero();ldhput(7);ldhput(0xff);ldhput(0x0f);ret()

def build_clock_irq(g):
 globals().update(g)
 label('clock_irq');emit(0xf5,0xe5);jp('stack_irq_check');label('stack_irq_ok');jp('break_sample')
 label('clock_account');get(GROUP_ACTIVE);emit(0xb7);jz('clock_return');# Decrement sleeping slots independently of the running PID.
 for i,(state,*_) in enumerate(SLOTS):
  get(state);cp(8);jnz('clock_awake_'+str(i));hl(SLEEP+i);emit(0x35);jnz('clock_awake_'+str(i));ld(2);put(state)
  label('clock_awake_'+str(i))
 get(CURRENT_PID);emit(0xb7);jz('clock_idle')
 for i,n in enumerate(NAMES):cp(i+1);jz('clock_'+n)
 jp('clock_return')
 for i,n in enumerate(NAMES):
  label('clock_'+n);hl(SLOTS[i][6]);emit(0x34);jnz('clock_return');emit(0x23,0x34,0x7e,0xe6,127,0x77);jp('clock_return')
 label('clock_idle');hl(IDLE);emit(0x34);jnz('clock_return');emit(0x23,0x34,0x7e,0xe6,127,0x77)
 label('clock_return');emit(0xe1,0xf1,0xd9)

def build_break_sample(g):
 # Fixed ROM only. PC high byte is at SP+5 after saving AF and HL.
 # No CALL, mapper access that writes, extra push, or task switch.
 globals().update(g)
 label('break_sample');hl(5);emit(0x39,0x7e,0xe6,0xf0);cp(0xd0);jnz('clock_account')
 get(NATIVE_ACTIVE);emit(0xb7);jz('clock_account')
 ldhget(0x70);emit(0xe6,7);cp(7);jz('clock_account')  # kernel hook
 ld(0x10);ldhput(0);ldhget(0);ldhget(0);ldhget(0);emit(0xe6,15)
 ld(0x30);ldhput(0);jnz('break_release')
 hl(BREAK_HOLD);emit(0x34,0x7e);cp(64);jc('clock_account')
 ld(3);jp('stack_reset')  # abandon entire session on a fresh stack
 label('break_release');zero();put(BREAK_HOLD);jp('clock_account')
