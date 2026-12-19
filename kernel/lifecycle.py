"""Resident non-recursive cleanup. Enter with interrupts masked."""
from kernel.state import PARENT_PID, TERMINAL_PID, FG_PENDING, PROC_UNREAPED, CURRENT_PID
from kernel.processes import SLOTS, SLEEP, fds

def build_lifecycle(g):
 globals().update(g)
 # A = exiting PID, status already recorded. Every exit invalidates
 # saved handles, even if the last live FD table was already closed.
 label('lifecycle_exit');emit(0xf5);call('release_slot')
 # Restart only after removing a parent link. At most three removals,
 # independent of allocation order. No recursion on the native stack.
 label('orphan_scan')
 for i in range(1,4):
  skip='orphan_skip_'+str(i)
  get(PARENT_PID+i);emit(0xb7);jz(skip);call('slot_state');jnz(skip)
  zero();put(PARENT_PID+i)
  for mask in (FG_PENDING,PROC_UNREAPED):
   hl(mask);emit(0x7e,0xe6,255^(1<<i),0x77)
  if i==1:
   # The legacy prelinked peer has an independent lifetime.
   get(0xc6a5);emit(0xe6,2);jz(skip)
  get(SLOTS[i][0]);emit(0xb7);jz(skip)
  ld(143);put(SLOTS[i][2]);ld(i+1);call('release_slot');jp('orphan_scan')
  label(skip)
 # The original parent is the nearest surviving terminal owner even
 # when a grandchild was holding it. Leave unrelated owners alone.
 get(TERMINAL_PID);call('slot_state');emit(0xc1);jnz('lifecycle_done')
 emit(0x78,0x3d,0x5f,0x16,0);hl(PARENT_PID);emit(0x19,0x7e,0xb7);jnz('owner_set');ld(1)
 label('owner_set');put(TERMINAL_PID);call('gfx_console');jp('stdin_reset')
 label('lifecycle_done');ret()

 # A PID -> Z if vacant. Never index past the resident slot table.
 label('slot_state');emit(0x3d);cp(4);jnc('scheduler_fault')
 emit(0x3c,0x47,0x0e,0);call('info_ptr');emit(0x7e);cp(9);jz('scheduler_fault');cp(12);jnc('scheduler_fault');emit(0xb7);ret()

 label('release_slot');call('stream_release');call('workspace_release');emit(0xf5)
 for i,(state,sp,ex,mail,full,ctr,tick) in enumerate(SLOTS):
  if i<3:cp(i+1);jnz('release_next_'+str(i))
  zero()
  for a in (state,mail,full,SLEEP+i,sp+1):put(a)
  hl(fds(i));jp('release_fds')
  label('release_next_'+str(i))
 label('release_fds');ld(6);ldhput(0x70);emit(0x06,16);call('patchcloseloop')
 get(CURRENT_PID);ldhput(0x70);emit(0xf1);jp('wake_waiters')

 # Leave parentless persistent jobs untouched. The ROM shell reclaims
 # PID 1 after disposing of everything owned by the attachment.
 label('lifecycle_detach_root');emit(0xf3);ld(1);call('lifecycle_exit')
 ld(2);put(SLOTS[0][0]);ld(1);call('launch_generation');emit(0xfb);ret()
