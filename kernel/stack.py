"""SM83 shared-stack checks. Fault entries never return on a suspect stack."""
from kernel.state import (INIT_SWITCH, INIT_READY, INIT_REASON, STACK_PROBE, STACK_LOW, STACK_FAULT, STACK_PARENT,
    CURRENT_PID, GROUP_ACTIVE, BACKGROUND_ACTIVE, FOREGROUND_ATTACHED,
    NATIVE_ACTIVE, CONSOLE_SESSION, TERMINAL_PID, RECOVERY_ACTIVE)
from kernel import proctable as T

BASE = 0xcf00
GUARD = 4
IRQ = 6                   # hardware PC, AF and HL (every timer tick)
REGS = 8                  # AF, HL, BC, DE above the return PC of a saved context
# M2d unified context frame, cooperative or preempted, from the top:
# [PC][AF][HL][BC][DE]. A timer tick pushes PC, AF and HL (IRQ); preemption
# then adds BC and DE (PREEMPT bytes in all), only after checking that the
# saved SP stays at or above GUARD+IRQ.
PREEMPT = IRQ + 4
QUANTUM = 2               # ticks per dispatch before preemption is due
PAINT = 0xa5

def build_stack_fixed(g):
 globals().update(g)
 # Entered by jump before the first CALL. A zero byte count means 256.
 label('stack_paint');zero();put(STACK_FAULT);ld(255);put(STACK_LOW)
 hl(BASE);emit(0x06,0);ld(PAINT)
 label('stack_fill');emit(0x22,0x05);jnz('stack_fill');jp('boot_stack_ready')

 # No extra stack use or mapped-ROM references on the interrupt path.
 label('stack_irq_check');hl(0);emit(0x39,0x7c);cp(0xcf);jnz('stack_irq_bad')
 emit(0x7d);cp(GUARD);jc('stack_irq_bad');cp(257-IRQ);jnc('stack_irq_bad')
 for i in range(GUARD):
  get(BASE+i);cp(PAINT);jnz('stack_irq_bad')
 get(STACK_LOW);emit(0xbd);jc('stack_irq_ok');emit(0x7d);put(STACK_LOW);jp('stack_irq_ok')

 # A timer fault can interrupt a mapper transaction or filesystem update.
 # Discard the interrupted PC. Only touch mapper registers, WRAM and display.
 label('stack_irq_bad');ld(2);jp('stack_reset')
 label('stack_fault');ld(1)
 label('stack_reset');emit(0xf3);op16(0x31,0xd000);put(STACK_FAULT)
 zero();ldhput(7);ldhput(0xff);ldhput(0x0f);ldhput(0x4f);put(0x4000);put(0x3000)
 ld(1);put(0x2000);ldhput(0x70);jp('stack_abort')

 # Only called with a bounded stack or tail-entered at a verified yield.
 label('stack_guard')
 for i in range(GUARD):
  get(BASE+i);cp(PAINT);jnz('stack_fault')
 zero();ret()

def build_stack_resident(g):
 globals().update(g)
 # Validate the original group return pointer even on a fresh dispatch.
 # A persistent background session starts children at exactly D000.
 label('stack_parent');get(BACKGROUND_ACTIVE);emit(0xb7);jnz('stack_bg_parent')
 get(0xc683);cp(0xcf);jnz('stack_fault');get(0xc682);cp(32);jc('stack_fault')
 cp(255);jnc('stack_fault');emit(0x6f,0x26,0xcf);get(STACK_PARENT);emit(0xbd);jnz('stack_fault')
 de('native_return');emit(0x2a,0xbb);jnz('stack_fault');emit(0x7e,0xba);jnz('stack_fault');emit(0x2b);ret()
 label('stack_bg_parent');get(0xc683);cp(0xd0);jnz('stack_fault');get(0xc682);emit(0xb7);jnz('stack_fault');hl(0xd000);ret()

 # Paint catches writes between samples. Never scan beyond the low sample.
 label('stack_query');cp(14);jz('stack_peak');cp(15);jnz('sd_fail')
 hl(0);emit(0x39,0x7c);cp(0xcf);jnz('sd_fail');emit(0x7d,0xd6,GUARD+IRQ)
 jnc('sd_result');zero();jp('sd_result')
 label('stack_peak');hl(BASE+GUARD)
 label('stack_scan');get(STACK_LOW);emit(0xbd);jc('stack_sample_depth');jz('stack_depth')
 emit(0x7e);cp(PAINT);jnz('stack_depth');emit(0x23);jp('stack_scan')
 label('stack_depth');emit(0x7d)
 label('stack_sample_depth');emit(0x2f,0x3c,0xb7);jp('sd_result')

 label('stack_abort');call('gfx_console');zero();put(INIT_SWITCH);put(INIT_READY);ld(8);put(INIT_REASON);ld(1);put(SAFE);call('color_clear');call('color_render')
 get(STACK_FAULT);cp(2);jz('stack_fatal')
 # At cooperative boundaries no kernel transaction is in progress. Abandon
 # the whole group, including all saved handles, and restart the ROM prompt.
 call('group_clear');zero()
 for a in (GROUP_ACTIVE,CURRENT_PID,BACKGROUND_ACTIVE,FOREGROUND_ATTACHED,
           NATIVE_ACTIVE,RECOVERY_ACTIVE,0xcb6c,CONSOLE_SESSION,TERMINAL_PID,
           SCRIPT,LEN,CMD):
  put(a)
 for i in range(GUARD):
  ld(PAINT);put(BASE+i)
 call('bank_reset');call('stdin_reset');call('patchclose')
 ld(4);put(CWD);copy('banner',SCREEN);copy('rule',SCREEN+20)
 copy('controls1',SCREEN+320);copy('controls2',SCREEN+340)
 call('clearout');get(STACK_FAULT);cp(3);jz('break_message');cp(4);jz('scheduler_message')
 printstr('stack_msg');jp('refresh')
 label('break_message');ld(0xf0);put(PREV);printstr('break_msg');jp('refresh')
 label('scheduler_message');printstr('scheduler_msg');jp('refresh')
 string('break_msg','User break\\nSafe mode')
 string('scheduler_msg','Scheduler fault\\nSafe mode')
 label('stack_fatal');copy('stack_irq_msg',SCREEN);call('render')
 label('stack_halt');emit(0x76);jp('stack_halt')
 string('stack_msg','Stack fault\nSafe mode')
 string('stack_irq_msg','Stack fault! RESET')
