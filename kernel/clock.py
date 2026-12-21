"""64 Hz hardware timer: accounting, emergency break and (M2d) preemption.
Counts are active wall-clock ticks, including synchronous I/O, modulo 32768.

Preemption contract (docs/M2D-PREEMPTION.md). The ISR is fixed ROM and is
never reentered (IME stays off until its RETI or until the scheduler's own
RETI resumes a task). A tick may only dispatch when it interrupted an
application instruction, proven from state the kernel owns:

* a group is active and CURRENT_PID names descriptor d < NDESC in state NEW
  or READY (the only states a running task can have);
* the interrupted PC is in D000-DFFF and inside d's executable extent
  XBASE..XLAST. Kernel code never runs there with SVBK equal to a task bank:
  it is fixed ROM, mapped ROM, or bank-7 hook code (SVBK 7, never a task
  bank). The only kernel call into application code, sys_farcall, is refused
  while a group is active and no group can start inside it;
* SVBK equals BANK[d] (1..5), VBK is 0 and ROM bank 1 is mapped at 4000
  (BANK1_SIGNATURE is unique among all ROM banks, checked at build time).
  The kernel restores all three at every return to application code;
* SP still leaves GUARD+IRQ bytes after the four-byte BC/DE extension.

Only then are BC and DE pushed, completing the unified frame
[PC][AF][HL][BC][DE], and the ISR jumps to context_save, the cooperative
save path. Otherwise it records PREEMPT and returns. Only a real timer
interrupt retries the due request; software never raises timer IF.
"""
from kernel.state import BREAK_HOLD, GROUP_ACTIVE, CURRENT_PID, NATIVE_ACTIVE
from kernel.state import IDLE, SWITCH_TICKS, TERMINAL_PID
from kernel.proctable import (NDESC, STATE, SLEEP, TICK, BANK, XBASE, XLAST, QLEFT, PREEMPT, ISCR,
    S_SLEEP, S_READY)
from kernel import proctable as T
from kernel.stack import GUARD, IRQ, QUANTUM
K=SLEEP-STATE
assert 0<K and STATE//256==(SLEEP+NDESC-1)//256 and TICK//256==(TICK+2*NDESC-1)//256
assert 1<=STATE%256 and STATE%256+NDESC<=256
assert max(T.POOL_BANKS)==5 and T.ROOT_BANK==1  # task banks are exactly 1..5
def build_clock(g):
 globals().update(g)
 label('clock_start');emit(0xf3);zero();put(BREAK_HOLD);ldhput(7);ldhput(0x0f);ld(192);ldhput(6);ldhput(5);ld(4);ldhput(0xff);ldhput(7);ret()
 label('clock_stop');emit(0xf3);zero();ldhput(7);ldhput(0xff);ldhput(0x0f);ret()

def build_clock_irq(g):
 globals().update(g)
 def at(b):T.at(emit,b)
 label('clock_irq');emit(0xf5,0xe5);jp('stack_irq_check')
 label('stack_irq_ok');jp('break_sample')
 # AF and HL only (the 6-byte IRQ stack allowance). Bounded by the generated
 # descriptor storage NDESC, independent of how many processes are live.
 label('clock_account');get(GROUP_ACTIVE);emit(0xb7);jz('clock_return');hl(STATE)
 label('clock_sleep_loop');emit(0x7e);cp(S_SLEEP);jnz('clock_sleep_next')
 emit(0x7d,0xc6,K,0x6f,0x35);jnz('clock_still');emit(0x7d,0xd6,K,0x6f,0x36,S_READY);jp('clock_sleep_next')
 label('clock_still');emit(0x7d,0xd6,K,0x6f)
 label('clock_sleep_next');emit(0x2c,0x7d);cp((STATE+NDESC)&255);jnz('clock_sleep_loop')
 get(PREEMPT);cp(2);jz('clock_switch')
 get(CURRENT_PID);emit(0xb7);jz('clock_idle');cp(NDESC+1);jnc('clock_return')
 emit(0x3d,0x87,0xc6,TICK&255,0x6f,0x26,TICK>>8)
 label('clock_tick');emit(0x34);jnz('clock_return');emit(0x23,0x34,0x7e,0xe6,127,0x77);jp('clock_return')
 label('clock_idle');hl(IDLE);jp('clock_tick')
 # The tick was already pending before the incoming task resumed. Charge
 # the switch, not the new task, and preserve its entire quantum.
 label('clock_switch');zero();put(PREEMPT);hl(SWITCH_TICKS);emit(0x34);jnz('irq_out');emit(0x23,0x34,0x7e,0xe6,127,0x77);jp('irq_out')
 # Quantum: QLEFT ticks remain in the current dispatch. Still A/HL only.
 label('clock_return');get(T.INTERRUPT);emit(0xe6,15);jnz('preempt_due');hl(QLEFT);emit(0x7e,0xb7);jz('preempt_due');emit(0x35);jnz('irq_out')
 label('preempt_due');get(GROUP_ACTIVE);emit(0xb7);jz('irq_out')
 get(CURRENT_PID);emit(0x3d);cp(NDESC);jnc('irq_out')
 get(T.INTERRUPT);emit(0xe6,15);jnz('preempt_other')
 # Is another descriptor runnable (NEW or READY)? At most NDESC probes.
 hl(STATE)
 label('preempt_scan');emit(0x7e,0x3d);cp(2);jc('preempt_found')
 label('preempt_next');emit(0x2c,0x7d);cp((STATE+NDESC)&255);jnz('preempt_scan')
 # Stay due while alone: a newly woken peer is eligible on its first tick.
 zero();put(PREEMPT);jp('irq_out')
 label('preempt_found');emit(0x7d,0xd6,(STATE-1)&255);hl(CURRENT_PID);emit(0xbe);jnz('preempt_other')
 emit(0xc6,(STATE-1)&255,0x6f,0x26,STATE>>8);jp('preempt_next')
 # A dispatch is due. If this tick interrupted the kernel, retry at the
 # next real timer IRQ; every dispatch clears PREEMPT.
 label('preempt_other');ld(1);put(PREEMPT)
 # Interrupted PC: D000-DFFF, granule within the current extent.
 emit(0xf8,5,0x7e,0xe6,0xf0);cp(0xd0);jnz('irq_out')
 emit(0x3a,0x6e,0xcb,0x37,0xe6,0xf0,0x67,0x7d,0xcb,0x37,0xe6,0x0f,0xb4);put(ISCR)
 get(CURRENT_PID);emit(0x3d);at(XBASE);get(ISCR);emit(0xbe);jc('irq_out')
 get(CURRENT_PID);emit(0x3d);at(XLAST);emit(0x7e);hl(ISCR);emit(0xbe);jc('irq_out')
 # Identity, run state and mapping owned by the interrupted task.
 get(CURRENT_PID);emit(0x3d);at(STATE);emit(0x7e,0x3d);cp(2);jnc('irq_out')
 get(CURRENT_PID);emit(0x3d);at(BANK);ldhget(0x70);emit(0xe6,7,0xbe);jnz('irq_out')
 emit(0x7e,0x3d);cp(5);jnc('irq_out')
 ldhget(0x4f);emit(0xe6,1);jnz('irq_out')
 for i,v in enumerate(BANK1_SIGNATURE):get(0x4000+i);cp(v);jnz('irq_out')
 # Headroom before any further push: the saved SP will be SP-4.
 hl(0);emit(0x39,0x7d);cp(GUARD+IRQ+4);jc('irq_out')
 zero();put(PREEMPT);emit(0xc5,0xd5);jp('context_save')
 label('irq_out');emit(0xe1,0xf1,0xd9)

def build_break_sample(g):
 # Fixed ROM only. PC high byte is at SP+5 after saving AF and HL.
 # No CALL, mapper access that writes, extra push, or task switch.
 globals().update(g)
 label('break_sample');hl(5);emit(0x39,0x7e,0xe6,0xf0);cp(0xd0);jz('break_native')
 # Idle HALT has no interrupted P1 transaction. Other kernel PCs cannot
 # sample P1, because a foreground input syscall may be halfway through it.
 get(GROUP_ACTIVE);emit(0xb7);jz('clock_account');get(CURRENT_PID);emit(0xb7);jnz('clock_account');jp('break_read')
 label('break_native');get(NATIVE_ACTIVE);emit(0xb7);jz('clock_account')
 ldhget(0x70);emit(0xe6,7);cp(7);jz('clock_account')
 label('break_read');ld(0x10);ldhput(0);ldhget(0);ldhget(0);ldhget(0);emit(0xe6,15);put(ISCR)
 ld(0x30);ldhput(0);get(ISCR);cp(3);jz('interrupt_chord')
 # Release the one-shot latch without losing a previously queued target.
 hl(T.INTERRUPT);emit(0xcb,0xbe);get(ISCR);emit(0xb7);jnz('break_release')
 get(GROUP_ACTIVE);emit(0xb7);jz('break_hold');get(CURRENT_PID);emit(0xb7);jz('break_release')
 label('break_hold');hl(BREAK_HOLD);emit(0x34,0x7e);cp(64);jc('clock_account')
 ld(3);jp('stack_reset')
 label('interrupt_chord');zero();put(BREAK_HOLD);hl(T.INTERRUPT);emit(0x7e,0xcb,0x7f);jnz('clock_account')
 emit(0xcb,0xfe);get(GROUP_ACTIVE);emit(0xb7);jz('clock_account');get(TERMINAL_PID);cp(2);jc('clock_account');cp(NDESC+1);jnc('clock_account')
 emit(0xf6,128);put(T.INTERRUPT);jp('clock_account')
 label('break_release');zero();put(BREAK_HOLD);jp('clock_account')
