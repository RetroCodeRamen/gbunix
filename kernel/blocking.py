"""Blocking receive, parent waitpid, timer sleep; kernel entry is not preemptible.
Wait reason (STATE) and wait target (WAIT) are separate descriptor fields."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID
from kernel import proctable as T
from kernel.proctable import NDESC, STATE, SLEEP, WAIT, PARENTS, FLAGS, EXIT, F_OWNED, F_FG, S_READY, S_RECV, S_WAIT, S_SLEEP
def build_blocking(g):
 globals().update(g)
 def at(b):T.at(emit,b)
 def desc():get(CURRENT_PID);emit(0x3d)
 # Wake every parent waiting on A = descriptor+1. Bounded by NDESC.
 label('wake_waiters');emit(0x47,0x0e,0)
 label('wake_loop');emit(0x79);at(STATE);emit(0x7e);cp(S_WAIT);jnz('wake_next')
 emit(0x79);at(WAIT);emit(0x7e,0xb8);jnz('wake_next');emit(0x36,0,0x79);at(STATE);emit(0x36,S_READY)
 label('wake_next');emit(0x0c,0x79);cp(NDESC);jc('wake_loop');ret()
 # V11 M3b: recv_wait, sleep_ticks and waitpid (after reaping) are safe
 # syscall boundaries for the automatic restore pass (kernel/swap.py).
 # Inside the retry loops, so a task woken by swap_idle_wake reaches one.
 label('sd_recv_wait');get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail');call('bg_root_guard');jc('sd_fail')
 label('recv_wait_retry');call('swap_boundary');call('proc_recv');jnc('sd_result')
 desc();at(STATE);emit(0x36,S_RECV);call('yield_save');jc('sd_fail');jp('recv_wait_retry')
 # Wait only for a child descriptor belonging to the caller, by PID. The
 # child cannot be reused while its exit is owned, so the edge is stable.
 label('sd_waitpid');get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail')
 hl(2);emit(0x39,0x5e,0x23,0x56);call('pid_lookup');jc('sd_fail');emit(0xb7);jz('sd_fail');emit(0x4f)
 at(PARENTS);get(CURRENT_PID);emit(0xbe);jnz('sd_fail')
 label('wait_check');call('swap_boundary');emit(0x79);at(STATE);emit(0x7e,0xb7);jz('wait_exit');cp(T.S_STAGED);jz('sd_fail')
 desc();at(WAIT);emit(0x79,0x3c,0x77);desc();at(STATE);emit(0x36,S_WAIT);call('yield_save');jp('wait_check')
 # Reaping ends the identity: the descriptor is freed, its PID can no
 # longer be named, enumerated, killed or waited for again.
 label('wait_exit');emit(0x79);at(FLAGS);emit(0x36,0)
 hl(T.EPOCH);emit(0x34);jnz('wait_epoch');emit(0x23,0x34)
 label('wait_epoch');emit(0x79);at(EXIT);emit(0x7e,0xb7);jp('sd_result')
 label('sd_sleep');get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail');call('swap_boundary');hl(2);emit(0x39,0x2a,0x47,0x7e,0xb7);jnz('sd_fail');emit(0x78,0xb7);jz('sd_fail')
 emit(0xf3);desc();at(SLEEP);emit(0x70);desc();at(STATE);emit(0x36,S_SLEEP);call('yield_save');jp('sd_result')
