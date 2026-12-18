"""Blocking receive, parent waitpid, timer sleep. No preemption."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, PARENT_PID, FG_PENDING, PROC_UNREAPED
from kernel.processes import SLOTS,NAMES,SLEEP,USED
def build_blocking(g):
 globals().update(g)
 def choose(prefix):
  get(CURRENT_PID)
  for i,n in enumerate(NAMES):cp(i+1);jz(prefix+n)
  jp('sd_fail')
 # Wake all waiters for a terminating PID (A = PID).
 label('wake_waiters');emit(0xc6,3,0x47)
 for i,(state,*_) in enumerate(SLOTS):
  get(state);emit(0xb8);jnz('wake_skip_'+str(i));ld(2);put(state)
  label('wake_skip_'+str(i))
 ret()
 label('sd_recv_wait');get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail');call('bg_root_guard');jc('sd_fail')
 label('recv_wait_retry');call('proc_recv');jnc('sd_result')
 choose('block_recv_')
 for i,n in enumerate(NAMES):
  label('block_recv_'+n);ld(3);put(SLOTS[i][0]);call('yield_save');jc('sd_fail');jp('recv_wait_retry')
 # Wait only for an allocated child belonging to the caller.
 label('sd_waitpid');get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail');
 hl(2);emit(0x39,0x2a,0x47,0x7e,0xb7);jnz('sd_fail');emit(0x78)
 for i,n in enumerate(NAMES[1:],1):
  cp(i+1);jz('wait_'+n)
 jp('sd_fail')
 for i,n in enumerate(NAMES[1:],1):
  label('wait_'+n);get(USED);emit(0xe6,1<<i);jz('sd_fail');get(PARENT_PID+i);emit(0x47);get(CURRENT_PID);emit(0xb8);jnz('sd_fail')
  label('wait_check_'+n);get(SLOTS[i][0]);emit(0xb7);jz('wait_exit_'+n)
  ld(i+4);call('wait_suspend');jp('wait_check_'+n)
  label('wait_exit_'+n);get(FG_PENDING);emit(0xe6,255^(1<<i));put(FG_PENDING);get(PROC_UNREAPED);emit(0xe6,255^(1<<i));put(PROC_UNREAPED);get(SLOTS[i][2]);emit(0xb7);jp('sd_result')
 # Save the wait edge before switching. No polling loop can consume a
 # different instance because the parent owns the slot until collection.
 label('wait_suspend');emit(0x4f);choose('wait_suspend_')
 for i,n in enumerate(NAMES):
  label('wait_suspend_'+n);emit(0x79);put(SLOTS[i][0]);jp('yield_save')
 label('sd_sleep');get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail');hl(2);emit(0x39,0x2a,0x47,0x7e,0xb7);jnz('sd_fail');emit(0x78,0xb7);jz('sd_fail')
 choose('sleep_')
 for i,n in enumerate(NAMES):
  label('sleep_'+n);emit(0xf3,0x78);put(SLEEP+i);ld(8);put(SLOTS[i][0]);call('yield_save');jp('sd_result')
