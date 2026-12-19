"""Process inspection, foreground ownership, peer termination and pad polling."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, NATIVE_ACTIVE, PARENT_PID, FG_PENDING, PROC_GENERATION
from kernel.processes import SLOTS,NAMES,fds,IDLE,BG
def build_monitor(g):
 globals().update(g)
 # int proc_info(pid, field); actual table state, not estimated CPU utilization.
 label('sd_info'); hl(2); emit(0x39,0x2a,0x47,0x2a,0xb7); jnz('sd_fail')
 emit(0x2a,0x4f,0x7e,0xb7); jnz('sd_fail')
 get(GROUP_ACTIVE); emit(0xb7); jz('sd_fail'); emit(0x78);emit(0xb7);jz('info_idle');cp(5);jnc('sd_fail');emit(0x79);cp(8);jz('info_generation');emit(0x78)
 # B=PID 1..4, C=field. A 16-byte table per slot replaces duplicated branches.
 cp(1);jc('sd_fail');emit(0x79);cp(9);jz('info_permission');cp(8);jnc('sd_fail');cp(6);jz('sd_fail')
 call('info_ptr');emit(0x79,0xb7);jz('info_state');cp(1);jz('info_count');cp(2);jz('info_fds');cp(4);jz('info_exit');cp(5);jz('info_ticks')
 emit(0x7e,0xb7);jp('sd_result')
 label('info_idle');emit(0x79);cp(6);jz('info_background');cp(5);jnz('sd_fail');hl(IDLE);jp('info_ticks')
 label('info_background');get(BG);emit(0xb7);jp('sd_result')
 label('info_ptr');emit(0x78,0x3d,0xcb,0x37,0x5f,0x79,0x87,0x83,0x5f,0x16,0);hl('info_table');emit(0x19,0x2a,0x66,0x6f);ret()
 label('info_table')
 for i,(state,sp,ex,mail,full,ctr,tick) in enumerate(SLOTS):
  for ptr in (state,ctr,fds(i),full,ex,tick,0,PARENT_PID+i):word(ptr)
 label('info_state');emit(0x7e,0xb7);jz('sd_result');get(CURRENT_PID);emit(0xb8);jz('info_running')
 emit(0x7e);cp(1);jz('sd_result');cp(2);jz('info_saved');cp(3);jz('info_recv');cp(10);jnc('info_recv');cp(8);jz('info_sleep');ld(5);emit(0xb7);jp('sd_result')
 label('info_running');ld(2);jp('sd_result')
 label('info_saved');ld(3);jp('sd_result')
 label('info_recv');ld(4);jp('sd_result')
 label('info_sleep');ld(6);jp('sd_result')
 label('info_ticks');emit(0xf3,0x2a,0x5f,0x56);zero();emit(0xfb);ret()
 label('info_count');emit(0x2a,0x5f,0x56);zero();ret()
 # Read raw state while preserving the previously selected field pointer.
 label('info_rawstate');emit(0xe5,0x0e,0);call('info_ptr');emit(0x7e,0xe1,0xb7);ret()
 label('info_exit');call('info_rawstate');jnz('sd_fail');emit(0x7e,0xb7);jp('sd_result')
 label('info_fds');call('info_rawstate');jz('info_zero');emit(0x4f);get(CURRENT_PID);emit(0xb8);jz('info_livefds')
 emit(0x79);cp(1);jz('info_zero');ld(6);ldhput(0x70);call('info_countfds');emit(0x47);get(CURRENT_PID);ldhput(0x70);emit(0x78,0xb7);jp('sd_result')
 label('info_livefds');hl(FDS);call('info_countfds');emit(0xb7);jp('sd_result')
 label('info_zero');zero();jp('sd_result')
 label('info_countfds');emit(0x06,4,0x0e,0);de(4)
 label('info_fdloop');emit(0x7e,0xb7);jz('info_fdnext');emit(0x0c)
 label('info_fdnext');emit(0x19,0x05);jnz('info_fdloop');emit(0x79);ret()
 label('info_permission');emit(0x78);call('kill_check');jc('info_zero');ld(1);jp('sd_result')
 # A=target PID; shared live validation for permission query and kill.
 label('kill_check');cp(2);jc('kill_denied');cp(5);jnc('kill_denied');emit(0x47,0x0e,0);call('info_ptr');emit(0x7e,0xb7);jz('kill_denied');emit(0x78);jp('kill_policy')
 # Shared query and enforcement: root/parent, or foreground child of root targeting a sibling background job.
 # Compare both generation bytes without a scheduling point.
 label('sd_kill_gen');hl(2);emit(0x39,0x2a,0x47,0x2a,0xb7);jnz('sd_fail')
 emit(0x78,0x3d);cp(4);jnc('sd_fail')
 emit(0x3c,0xe5);call('generation_ptr');emit(0xd1,0x1a,0xbe);jnz('sd_fail')
 emit(0x13,0x23,0x1a,0xbe);jnz('sd_fail');jp('kill_validate')
 label('sd_kill');hl(2);emit(0x39,0x2a,0x47,0x7e,0xb7);jnz('sd_fail')
 label('kill_validate');get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail')
 emit(0x78,0xc5);call('kill_check');emit(0xc1);jc('sd_fail')
 emit(0xf3);ld(143);call('stop_child');de(0);emit(0xfb);ret()
 # B target, A status. Shared with attached deadlock recovery.
 label('stop_child');emit(0xf5,0x0e,4);call('info_ptr');emit(0xf1,0x77,0x78);jp('lifecycle_exit')
 # Count actual allocation-map entries, with SRAM bank zero restored.
 label('sd_storage');get(NATIVE_ACTIVE);emit(0xb7);jz('sd_fail');call('pool_count');jp('sd_result')
 # At most one frame wait; never waits for a button. Rising edges only.
 label('sd_poll');call('terminal_owner');jc('sd_fail')
 label('poll_owner'); call('stdin_frame'); call('input_sample'); emit(0x78,0xb7); jp('sd_result')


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
 label('info_generation');emit(0x78);call('generation_ptr');emit(0x2a,0x5f,0x56);ret()

def build_counts(g):
 globals().update(g)
 # Shared diagnostics: bank zero, A=count, carry clear. No scheduling.
 label('service_pool_count');zero();put(0x4000);hl(MAP);get(CAPEND);emit(0x3d,0x47,0x0e,0);jz('pool_count_done')
 label('pool_count_loop');emit(0x2a,0xb7);jz('pool_count_next');emit(0x0c)
 label('pool_count_next');emit(0x05);jnz('pool_count_loop')
 label('pool_count_done');emit(0x79,0xb7);ret()
 label('service_record_count');hl(REC);de(64);emit(0x06,N,0x0e,0)
 label('record_count_loop');emit(0x7e,0xb7);jz('record_count_next');emit(0x0c)
 label('record_count_next');emit(0x19,0x05);jnz('record_count_loop');emit(0x79,0xb7);ret()
