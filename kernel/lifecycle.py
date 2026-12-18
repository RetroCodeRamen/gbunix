# Explicit parent links and foreground terminal ownership.
from kernel.state import PARENT_PID, TERMINAL_PID, FG_PENDING, PROC_UNREAPED
from kernel.processes import SLOTS
def build_lifecycle(g):
 globals().update(g)
 label('lifecycle_exit');emit(0xf5,0x47)
 get(TERMINAL_PID);emit(0xb8);jnz('lifecycle_orphans')
 emit(0x78,0x3d,0x5f,0x16,0);hl(PARENT_PID);emit(0x19,0x7e,0xb7);jnz('lifecycle_owner_set');ld(1)
 label('lifecycle_owner_set');put(TERMINAL_PID);call('stdin_reset')
 label('lifecycle_orphans');emit(0xf1,0xf5,0x47)
 for i in range(1,4):
  get(PARENT_PID+i);emit(0xb8);jnz('orphan_skip_'+str(i))
  get(SLOTS[0][0]);emit(0xb7);jz('orphan_none_'+str(i));ld(1)
  label('orphan_none_'+str(i));put(PARENT_PID+i);get(FG_PENDING);emit(0xe6,255^(1<<i));put(FG_PENDING);get(PROC_UNREAPED);emit(0xe6,255^(1<<i));put(PROC_UNREAPED)
  label('orphan_skip_'+str(i))
 emit(0xf1);ret()
def build_lifecycle_detach(g):
 globals().update(g)
 # The persistent ROM shell is not the attached native program.
 label('lifecycle_detach_root');ld(1);put(TERMINAL_PID);call('stdin_reset')
 for i in range(1,4):
  get(PARENT_PID+i);cp(1);jnz('detach_skip_'+str(i));zero();put(PARENT_PID+i);get(FG_PENDING);emit(0xe6,255^(1<<i));put(FG_PENDING)
  label('detach_skip_'+str(i))
 ret()
