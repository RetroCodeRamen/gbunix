"""Process inspection, foreground ownership, peer termination and pad polling."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, NATIVE_ACTIVE, PARENT_PID, FG_PENDING, PROC_GENERATION
from kernel.processes import SLOTS,NAMES,fds,IDLE,BG
def build_monitor(g):
 globals().update(g)
 # int proc_info(pid, field); actual table state, not estimated CPU utilization.
 label('sd_info'); hl(2); emit(0x39,0x2a,0x47,0x2a,0xb7); jnz('sd_fail')
 emit(0x2a,0x4f,0x7e,0xb7); jnz('sd_fail')
 get(GROUP_ACTIVE); emit(0xb7); jz('sd_fail'); emit(0x78);emit(0xb7);jz('info_idle');cp(5);jnc('sd_fail');emit(0x79);cp(8);jz('info_generation');emit(0x78)
 for i,n in enumerate(NAMES):cp(i+1);jz('info_'+n)
 jp('sd_fail')
 label('info_idle');emit(0x79);cp(6);jz('info_background');cp(5);jnz('sd_fail');emit(0xf3);get(IDLE);emit(0x5f);get(IDLE+1);emit(0x57);zero();emit(0xfb);ret()
 label('info_background');get(BG);emit(0xb7);jp('sd_result')
 for i,n in enumerate(NAMES):
  pid=i+1;state,sp,exit,mail,full,ctr,tick=SLOTS[i];fd=fds(i)
  pre='info_'+n
  label(pre); emit(0x79); cp(0); jz(pre+'_state'); cp(1); jz(pre+'_count'); cp(2); jz(pre+'_fds'); cp(3); jz(pre+'_mail'); cp(4); jz(pre+'_exit'); cp(5);jz(pre+'_ticks');cp(7);jz(pre+'_parent');cp(9);jz(pre+'_can_kill');jp('sd_fail')
  label(pre+'_can_kill');
  if i:call('kill_check_'+n);jc('info_zero');ld(1);jp('sd_result')
  else:jp('info_zero')
  label(pre+'_parent');get(PARENT_PID+i);emit(0xb7);jp('sd_result')
  label(pre+'_ticks');emit(0xf3);get(tick);emit(0x5f);get(tick+1);emit(0x57);zero();emit(0xfb);ret()
  label(pre+'_state'); get(state); emit(0xb7); jz('sd_result'); get(CURRENT_PID); cp(pid); jz(pre+'_running'); get(state); cp(1); jz('sd_result'); cp(2);jz(pre+'_saved');cp(3);jz(pre+'_recv');cp(8);jz(pre+'_sleep');ld(5);emit(0xb7);jp('sd_result')
  label(pre+'_saved');ld(3);jp('sd_result')
  label(pre+'_recv');ld(4);jp('sd_result')
  label(pre+'_sleep');ld(6);jp('sd_result')
  label(pre+'_running'); ld(2); jp('sd_result')
  label(pre+'_count'); get(ctr); emit(0x5f); get(ctr+1); emit(0x57); zero(); ret()
  label(pre+'_mail'); get(full); emit(0xb7); jp('sd_result')
  label(pre+'_exit'); get(state); emit(0xb7); jnz('sd_fail'); get(exit); emit(0xb7); jp('sd_result')
  label(pre+'_fds'); get(state); emit(0xb7); jz('sd_result'); get(CURRENT_PID); cp(pid); jz('info_livefds'); get(state); cp(1); jz('info_zero')
  ld(6); ldhput(0x70); hl(fd); call('info_countfds'); emit(0x47); get(CURRENT_PID); ldhput(0x70); emit(0x78,0xb7); jp('sd_result')
 label('info_livefds'); hl(FDS); call('info_countfds'); emit(0xb7); jp('sd_result')
 label('info_zero'); zero(); jp('sd_result')
 label('info_countfds'); emit(0x06,4,0x0e,0); de(4)
 label('info_fdloop'); emit(0x7e,0xb7); jz('info_fdnext'); emit(0x0c)
 label('info_fdnext'); emit(0x19,0x05); jnz('info_fdloop'); emit(0x79); ret()
 # Shared query and enforcement: root/parent, or foreground child of root targeting a sibling background job.
 label('sd_kill'); hl(2);emit(0x39,0x2a,0x47,0x7e,0xb7);jnz('sd_fail')
 get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail');emit(0x78)
 for i,n in enumerate(NAMES[1:],1):cp(i+1);jz('kill_'+n)
 jp('sd_fail')
 for i,n in enumerate(NAMES[1:],1):
  state,sp,exit,mail,full,ctr,tick=SLOTS[i]
  label('kill_check_'+n);get(state);emit(0xb7);jz('kill_denied');ld(i+1);jp('kill_policy')
  label('kill_'+n);call('kill_check_'+n);jc('sd_fail');zero();put(state);put(full);ld(143);put(exit);ld(i+1);call('workspace_release');call('lifecycle_exit');call('wake_waiters')
  ld(6);ldhput(0x70);hl(fds(i));emit(0x06,16)
  label('kill_fds_'+n);zero();emit(0x22,0x05);jnz('kill_fds_'+n)
  get(CURRENT_PID);ldhput(0x70);zero();jp('sd_result')
 # Count actual allocation-map entries, with SRAM bank zero restored.
 label('sd_storage'); get(NATIVE_ACTIVE); emit(0xb7); jz('sd_fail'); zero(); put(0x4000); hl(MAP); get(CAPEND); emit(0x3d,0x47,0x0e,0); jz("storage_empty")
 label('storage_count'); emit(0x2a,0xb7); jz('storage_next'); emit(0x0c)
 label('storage_next'); emit(0x05); jnz('storage_count'); label('storage_empty'); emit(0x79,0xb7); jp('sd_result')
 # At most one frame wait; never waits for a button. Rising edges only.
 label('sd_poll');call('terminal_owner');jc('sd_fail')
 label('poll_owner'); call('stdin_frame'); call('joy'); emit(0x47); get(0xc696); emit(0x2f,0xa0,0x4f,0x78); put(0xc696); emit(0x79,0xb7); jp('sd_result')


def build_monitor_policy(g):
 globals().update(g)
 # A target PID 2..4, live state checked by caller. Carry means denied.
 label('kill_policy');emit(0x47);get(CURRENT_PID);emit(0xb8);jz('kill_denied');cp(1);jz('kill_allowed')
 emit(0x78,0x3d,0x5f,0x16,0);hl(PARENT_PID);emit(0x19,0x7e,0x4f);get(CURRENT_PID);emit(0xb9);jz('kill_allowed')
 emit(0x79);cp(1);jnz('kill_denied');call('terminal_owner');jc('kill_denied')
 # Only background sibling (no pending foreground wait).
 emit(0x78,0x3d,0x4f);ld(1);label('kill_mask');emit(0x87,0x0d);jnz('kill_mask');emit(0x47);get(FG_PENDING);emit(0xa0);jnz('kill_denied')
 get(CURRENT_PID);emit(0x3d,0x5f,0x16,0);hl(PARENT_PID);emit(0x19,0x7e);cp(1);jnz('kill_denied')
 label('kill_allowed');zero();ret()
 label('kill_denied');emit(0x37);ret()
 label('info_generation');emit(0x78,0x3d,0x87,0x5f,0x16,0);hl(PROC_GENERATION);emit(0x19,0x2a,0x5f,0x56);ret()
