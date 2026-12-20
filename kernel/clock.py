"""64 Hz hardware timer sampling of the active cooperative task.
Counts are active wall-clock ticks, including synchronous I/O, modulo 32768.
"""
from kernel.state import BREAK_HOLD, GROUP_ACTIVE, CURRENT_PID, NATIVE_ACTIVE
from kernel.state import IDLE
from kernel.proctable import NDESC, STATE, SLEEP, TICK, S_SLEEP, S_READY
K=SLEEP-STATE
assert 0<K and STATE//256==(SLEEP+NDESC-1)//256 and TICK//256==(TICK+2*NDESC-1)//256
def build_clock(g):
 globals().update(g)
 label('clock_start');emit(0xf3);zero();put(BREAK_HOLD);ldhput(7);ldhput(0x0f);ld(192);ldhput(6);ldhput(5);ld(4);ldhput(0xff);ldhput(7);ret()
 label('clock_stop');emit(0xf3);zero();ldhput(7);ldhput(0xff);ldhput(0x0f);ret()

def build_clock_irq(g):
 globals().update(g)
 label('clock_irq');emit(0xf5,0xe5);jp('stack_irq_check');label('stack_irq_ok');jp('break_sample')
 # AF and HL only (the 6-byte IRQ stack allowance). Bounded by the generated
 # descriptor storage NDESC, independent of how many processes are live.
 label('clock_account');get(GROUP_ACTIVE);emit(0xb7);jz('clock_return');hl(STATE)
 label('clock_sleep_loop');emit(0x7e);cp(S_SLEEP);jnz('clock_sleep_next')
 emit(0x7d,0xc6,K,0x6f,0x35);jnz('clock_still');emit(0x7d,0xd6,K,0x6f,0x36,S_READY);jp('clock_sleep_next')
 label('clock_still');emit(0x7d,0xd6,K,0x6f)
 label('clock_sleep_next');emit(0x2c,0x7d);cp((STATE+NDESC)&255);jnz('clock_sleep_loop')
 get(CURRENT_PID);emit(0xb7);jz('clock_idle');cp(NDESC+1);jnc('clock_return')
 emit(0x3d,0x87,0xc6,TICK&255,0x6f,0x26,TICK>>8)
 label('clock_tick');emit(0x34);jnz('clock_return');emit(0x23,0x34,0x7e,0xe6,127,0x77);jp('clock_return')
 label('clock_idle');hl(IDLE);jp('clock_tick')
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
