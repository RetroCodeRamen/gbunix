"""Cooperative two-process groups. Fixed stack is swapped at explicit yields."""
def build_processes(g):
 globals().update(g)
 # C680-C6AF is outside the terminal scrollback (C400-C67F).
 GROUP=0xc680; PID=0xc681; PARENTSP=0xc682; PARENTCWD=0xc684
 STATE1=0xc685; STATE2=0xc686; SP1=0xc687; SP2=0xc689
 EXIT1=0xc68b; EXIT2=0xc68c; MAIL1=0xc68d; MAIL2=0xc68e
 FULL1=0xc68f; FULL2=0xc690; TEMP=0xc691
 def loadsp(a):
  get(a);emit(0x6f);get(a+1);emit(0x67,0xf9)
 def savesp(a):
  hl(0);emit(0x39,0x7d);put(a);emit(0x7c);put(a+1)
 def copyloop(name,src,dst,count):
  hl(src);de(dst);emit(0x06,count);label(name);emit(0x2a,0x12,0x13,0x05);jnz(name)
 def bank6():ld(6);ldhput(0x70)
 # Enter via same call frame as the old CALL D000; normal applications jump straight there.
 label('proc_run'); get(0xcc87);cp(2);jz('proc_group');cp(3);jz('proc_group');hl(0xcc40);jp(0xd000)
 label('proc_group');savesp(PARENTSP);get(CWD);put(PARENTCWD)
 zero();put(FULL1);put(FULL2);put(EXIT1);put(EXIT2);put(0xc692);put(0xc693);put(0xc694);put(0xc695);put(0xc6a5)
 ld(1);put(0xc692)
 ld(1);put(GROUP);put(PID);put(STATE1);put(STATE2);get(0xcc87);cp(3);jnz('proc_first');zero();put(STATE2);jp('proc_first')
 # Kernel root return address stays at PARENTSP; each task starts with a synthetic RET.
 label('proc_first');loadsp(PARENTSP);get(PID);ldhput(0x70);hl('proc_finish');emit(0xe5);hl(0xcc40);jp(0xd000)
 label('proc_pid');get(GROUP);emit(0xb7);jz('proc_fail');get(PID);emit(0xb7);ret()
 label('proc_yield');get(GROUP);emit(0xb7);jz('proc_fail')
 get(PID);cp(1);jz('yield_one');get(STATE1);emit(0xb7);jz('proc_ok');jp('yield_save')
 label('yield_one');get(STATE2);emit(0xb7);jz('proc_ok')
 label('yield_save');emit(0xc5,0xd5,0xe5);hl(0);emit(0x39,0x7c);cp(0xcf);jc('yield_overflow')
 get(PID);cp(1);jz('save_one')
 savesp(SP2);ld(2);put(STATE2);bank6()
 copyloop('save_stack2',0xcf00,0xd100,0)
 copyloop('save_fds2',FDS,0xd210,16)
 get(CWD);put(0xd221);jp('switch_one')
 label('save_one');savesp(SP1);ld(2);put(STATE1);bank6()
 copyloop('save_stack1',0xcf00,0xd000,0)
 copyloop('save_fds1',FDS,0xd200,16)
 get(CWD);put(0xd220);jp('switch_two')
 label('yield_overflow');emit(0xe1,0xd1,0xc1);jp('proc_fail')
 # Never CALL or PUSH between stack copy and restoring SP.
 label('switch_one');get(50835);cp(127);jnz('dispatch_one_inc');get(50834);cp(255);jz('dispatch_one_done');label('dispatch_one_inc');hl(50834);emit(0x34);jnz('dispatch_one_done');emit(0x23,0x34);label('dispatch_one_done');ld(1);put(PID);get(STATE1);cp(1);jz('proc_new')
 bank6();copyloop('restore_stack1',0xd000,0xcf00,0)
 copyloop('restore_fds1',0xd200,FDS,16);get(0xd220);put(CWD)
 loadsp(SP1);ld(1);ldhput(0x70);jp('proc_resume')
 label('switch_two');get(50837);cp(127);jnz('dispatch_two_inc');get(50836);cp(255);jz('dispatch_two_done');label('dispatch_two_inc');hl(50836);emit(0x34);jnz('dispatch_two_done');emit(0x23,0x34);label('dispatch_two_done');ld(2);put(PID);get(STATE2);cp(1);jz('proc_new')
 bank6();copyloop('restore_stack2',0xd100,0xcf00,0)
 copyloop('restore_fds2',0xd210,FDS,16);get(0xd221);put(CWD)
 loadsp(SP2);ld(2);ldhput(0x70)
 label('proc_resume');emit(0xe1,0xd1,0xc1);zero();ret()
 label('proc_new');loadsp(PARENTSP);call('patchclose');get(PARENTCWD);put(CWD);jp('proc_first')
 # Return or explicit exit; root status is the group status. Last task returns to loader.
 label('proc_exit');put(TEMP);get(GROUP);emit(0xb7);jz('proc_fail');get(TEMP)
 label('proc_finish');put(TEMP);call('patchclose');get(PID);cp(1);jz('finish_one')
 get(TEMP);put(EXIT2);zero();put(STATE2);put(FULL2);get(STATE1);emit(0xb7);jnz('switch_one');jp('proc_done')
 label('finish_one');get(TEMP);put(EXIT1);zero();put(STATE1);put(FULL1);get(STATE2);emit(0xb7);jnz('switch_two')
 label('proc_done');zero();put(GROUP);put(PID);get(PARENTCWD);put(CWD);loadsp(PARENTSP);ld(1);ldhput(0x70);get(EXIT1);ret()
 # Single-byte mailboxes, nonblocking. Send B=other PID, A=value.
 label('proc_send');put(TEMP);get(GROUP);emit(0xb7);jz('proc_fail');get(PID);emit(0xb8);jz('proc_fail');emit(0x78);cp(1);jz('send_one');cp(2);jnz('proc_fail')
 get(STATE2);emit(0xb7);jz('proc_fail');get(FULL2);emit(0xb7);jnz('proc_fail');get(TEMP);put(MAIL2);ld(1);put(FULL2);jp('proc_ok')
 label('send_one');get(STATE1);emit(0xb7);jz('proc_fail');get(FULL1);emit(0xb7);jnz('proc_fail');get(TEMP);put(MAIL1);ld(1);put(FULL1);jp('proc_ok')
 label('proc_recv');get(GROUP);emit(0xb7);jz('proc_fail');get(PID);cp(1);jz('recv_one')
 get(FULL2);emit(0xb7);jz('proc_fail');zero();put(FULL2);get(MAIL2);emit(0xb7);ret()
 label('recv_one');get(FULL1);emit(0xb7);jz('proc_fail');zero();put(FULL1);get(MAIL1);emit(0xb7);ret()
 # Peer exit status, carry set if still running; root/child PID local to group.
 label('proc_status');get(GROUP);emit(0xb7);jz('proc_fail');get(PID);cp(1);jz('status_two')
 get(STATE1);emit(0xb7);jnz('proc_fail');get(EXIT1);emit(0xb7);ret()
 label('status_two');get(STATE2);emit(0xb7);jnz('proc_fail');get(EXIT2);emit(0xb7);ret()
 label('proc_ok');zero();ret()
 label('proc_fail');ld(255);emit(0x37);ret()
 # SDCC call(0) wrappers. Yield preserves the return frame through task switching.
 for name,target in [('sd_yield','proc_yield'),('sd_pid','proc_pid'),('sd_recv','proc_recv'),('sd_status','proc_status')]:
  label(name);call(target);jp('sd_result')
 label('sd_send');hl(2);emit(0x39,0x2a,0x47,0x2a,0xb7);jnz('sd_fail');emit(0x2a,0x57,0x7e,0xb7);jnz('sd_fail');emit(0x7a);call('proc_send');jp('sd_result')
