"""Process inspection, foreground ownership, peer termination and pad polling."""
def build_monitor(g):
 globals().update(g)
 # int proc_info(pid, field); actual table state, not estimated CPU utilization.
 label('sd_info'); hl(2); emit(0x39,0x2a,0x47,0x2a,0xb7); jnz('sd_fail')
 emit(0x2a,0x4f,0x7e,0xb7); jnz('sd_fail')
 get(0xc680); emit(0xb7); jz('sd_fail'); emit(0x78); cp(1); jz('info_one'); cp(2); jnz('sd_fail')
 jp('info_two')
 for pid,state,ctr,full,exit,fd in [(1,0xc685,0xc692,0xc68f,0xc68b,0xd200),(2,0xc686,0xc694,0xc690,0xc68c,0xd210)]:
  pre='info_'+('one' if pid==1 else 'two')
  label(pre); emit(0x79); cp(0); jz(pre+'_state'); cp(1); jz(pre+'_count'); cp(2); jz(pre+'_fds'); cp(3); jz(pre+'_mail'); cp(4); jz(pre+'_exit'); jp('sd_fail')
  label(pre+'_state'); get(state); emit(0xb7); jz('sd_result'); get(0xc681); cp(pid); jz(pre+'_running'); get(state); cp(1); jz('sd_result'); ld(3); jp('sd_result')
  label(pre+'_running'); ld(2); jp('sd_result')
  label(pre+'_count'); get(ctr); emit(0x5f); get(ctr+1); emit(0x57); zero(); ret()
  label(pre+'_mail'); get(full); emit(0xb7); jp('sd_result')
  label(pre+'_exit'); get(state); emit(0xb7); jnz('sd_fail'); get(exit); emit(0xb7); jp('sd_result')
  label(pre+'_fds'); get(state); emit(0xb7); jz('sd_result'); get(0xc681); cp(pid); jz('info_livefds'); get(state); cp(1); jz('info_zero')
  ld(6); ldhput(0x70); hl(fd); call('info_countfds'); emit(0x47); get(0xc681); ldhput(0x70); emit(0x78,0xb7); jp('sd_result')
 label('info_livefds'); hl(FDS); call('info_countfds'); emit(0xb7); jp('sd_result')
 label('info_zero'); zero(); jp('sd_result')
 label('info_countfds'); emit(0x06,4,0x0e,0); de(4)
 label('info_fdloop'); emit(0x7e,0xb7); jz('info_fdnext'); emit(0x0c)
 label('info_fdnext'); emit(0x19,0x05); jnz('info_fdloop'); emit(0x79); ret()
 # Only the foreground group leader may terminate the other task.
 label('sd_kill'); hl(2); emit(0x39,0x2a); cp(2); jnz('sd_fail'); emit(0x7e,0xb7); jnz('sd_fail')
 get(0xc680); emit(0xb7); jz('sd_fail'); get(0xc681); cp(1); jnz('sd_fail'); get(0xc686); emit(0xb7); jz('sd_fail')
 zero(); put(0xc686); put(0xc690); ld(143); put(0xc68c)
 ld(6); ldhput(0x70); hl(0xd210); emit(0x06,16)
 label('kill_fds'); zero(); emit(0x22,0x05); jnz('kill_fds')
 ld(1); ldhput(0x70); zero(); jp('sd_result')
 # Count actual allocation-map entries, with SRAM bank zero restored.
 label('sd_storage'); get(0xcb69); emit(0xb7); jz('sd_fail'); zero(); put(0x4000); hl(MAP); emit(0x06,240,0x0e,0)
 label('storage_count'); emit(0x2a,0xb7); jz('storage_next'); emit(0x0c)
 label('storage_next'); emit(0x05); jnz('storage_count'); emit(0x79,0xb7); jp('sd_result')
 # At most one frame wait; never waits for a button. Rising edges only.
 label('sd_poll'); get(0xcb69); emit(0xb7); jz('sd_fail'); get(0xc680); emit(0xb7); jz('poll_owner'); get(0xc681); cp(1); jnz('sd_fail')
 label('poll_owner'); call('stdin_frame'); call('joy'); emit(0x47); get(0xc696); emit(0x2f,0xa0,0x4f,0x78); put(0xc696); emit(0x79,0xb7); jp('sd_result')
