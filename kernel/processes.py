"""Four-slot cooperative task scheduler. Context switching is synchronous."""
from kernel.state import STACK_PROBE, STACK_LOW, STACK_PARENT, GROUP_ACTIVE, CURRENT_PID, BACKGROUND_ACTIVE, FOREGROUND_ATTACHED, WORKSPACE_OWNER, PARENT_PID, TERMINAL_PID, LAUNCH_ARGS, FG_PENDING, PROC_GENERATION, PROC_UNREAPED
# Preserve first two metadata slots used by older diagnostics.
SLOTS=[
 (0xc685,0xc687,0xc68b,0xc68d,0xc68f,0xc692,0xc6f6),
 (0xc686,0xc689,0xc68c,0xc68e,0xc690,0xc694,0xc6f8),
 (0xc6e2,0xc6e3,0xc6e5,0xc6e6,0xc6e7,0xc6e8,0xc6fa),
 (0xc6ec,0xc6ed,0xc6ef,0xc6f0,0xc6f1,0xc6f2,0xc6fc)]
NAMES=['one','two','three','four']
SLEEP=0xc9a0; IDLE=0xc9a4; USED=0xc9a6; BG=BACKGROUND_ACTIVE; FG=FOREGROUND_ATTACHED
def stk(i):return 0xd000+256*i
def fds(i):return 0xd500+16*i
def cwd(i):return 0xd540+i
def path(i):return 0xd550+38*i
def args(i):return 0xd600+38*i
def build_processes(g):
 globals().update(g)
 from kernel.stack import GUARD, IRQ, REGS
 GROUP=GROUP_ACTIVE; PID=CURRENT_PID; PARENTSP=0xc682; PARENTCWD=0xc684; TEMP=0xc691
 def loadsp(a):
  get(a);emit(0x6f);get(a+1);emit(0x67,0xf9)
 def savesp(a):
  hl(0);emit(0x39,0x7d);put(a);emit(0x7c);put(a+1)
 def copyloop(name,src,dst,count):
  hl(src);de(dst);emit(0x06,count);label(name);emit(0x2a,0x12,0x13,0x05);jnz(name)
 def preflight(minimum,allow_top=False):
  # LD (a16),SP does not consume any stack or clobber BC, DE or HL.
  op16(0x08,STACK_PROBE);get(STACK_PROBE+1);cp(0xcf)
  if allow_top:
   jz('finish_low');cp(0xd0);jnz('stack_fault');get(STACK_PROBE)
   emit(0xb7);jnz('stack_fault');jp('finish_checked');label('finish_low')
  else:jnz('stack_fault')
  get(STACK_PROBE);cp(minimum);jc('stack_fault')
  if not allow_top:cp(255);jnc('stack_fault')
 def fold(name):
  # Copy [SP,D000), rotating the running XOR into C after each byte.
  # Both pointers end exactly one page above their starting pages.
  emit(0x2f,0x3c,0x47,0x0e,0)
  label(name);emit(0x2a,0x12,0xa9,0x07,0x4f,0x13,0x05);jnz(name)
 def bank6():ld(6);ldhput(0x70)
 def choose(prefix):
  get(PID)
  for i,n in enumerate(NAMES[:-1]):cp(i+1);jz(prefix+n)
  jp(prefix+NAMES[-1])
 def nextslot(i,prefix,none):
  for j in range(1,4):
   k=(i+j)%4;get(SLOTS[k][0]);emit(0x3d);cp(2);jc(prefix+NAMES[k])
  jp(none)
 label('proc_run');get(BG);emit(0xb7);jnz('bg_foreground');get(0xcc87);cp(2);jz('proc_group');cp(3);jz('proc_group');hl(0xcc40);jp(0xd000)
 label('proc_group');savesp(PARENTSP);get(PARENTSP);put(STACK_PARENT);get(CWD);put(PARENTCWD);call('proc_init');jp('proc_group_start')
 label('proc_init');zero();call('workspace_reset');put(0xc6a5);put(0xc6eb)
 for a in range(SLEEP,USED+1):put(a)
 for a in range(PARENT_PID,FG_PENDING+1):put(a)
 for a in range(PROC_GENERATION,PROC_UNREAPED+1):put(a)
 for state,sp,ex,mail,full,ctr,tick in SLOTS:
  for a in (state,ex,full,ctr,ctr+1,tick,tick+1):put(a)
 ld(1);put(PROC_GENERATION);put(TERMINAL_PID);put(GROUP);put(PID);put(SLOTS[0][0]);put(SLOTS[0][5]);put(USED);ret()
 label('proc_group_start');get(0xcc87);cp(3);jz('proc_start_clock');ld(1);put(PROC_GENERATION+2);put(SLOTS[1][0]);put(PARENT_PID+1);ld(3);put(USED)
 label('proc_start_clock');bank6();hl(path(0));emit(0x06,38);label('root_name_zero');zero();emit(0x22,0x05);jnz('root_name_zero');hl(CMD);de(path(0));call('copyz')
 hl(path(1));emit(0x06,38);label('peer_name_zero');zero();emit(0x22,0x05);jnz('peer_name_zero');hl('proc_peer_name');de(path(1));call('copyz');ld(1);ldhput(0x70);call('clock_start')
 label('proc_first');call('stack_parent');emit(0xf9);get(PID);ldhput(0x70);hl('proc_finish');emit(0xe5);get(0xc6eb);emit(0xb7);jz('proc_original_args');hl(LAUNCH_ARGS);jp('proc_enter');label('proc_original_args');hl(0xcc40);label('proc_enter');emit(0xfb);jp(0xd000)
 label('proc_pid');get(GROUP);emit(0xb7);jz('proc_fail');get(PID);emit(0xb7);ret()
 label('proc_yield');get(GROUP);emit(0xb7);jz('proc_fail');choose('yield_')
 for i,n in enumerate(NAMES):
  label('yield_'+n);nextslot(i,'yield_to_','yield_alone')
 label('yield_alone');preflight(GUARD+IRQ);jp('stack_guard')
 # No runnable peer means no switch; otherwise recompute after saving.
 for n in NAMES:label('yield_to_'+n)
 label('yield_save');emit(0xf3);preflight(GUARD+IRQ+REGS)
 call('stack_guard');emit(0xc5,0xd5,0xe5);hl(0);emit(0x39)
 get(STACK_LOW);emit(0xbd);jc('yield_sampled');emit(0x7d);put(STACK_LOW)
 label('yield_sampled')
 choose('save_')
 for i,n in enumerate(NAMES):
  state,sp,ex,mail,full,ctr,tick=SLOTS[i]
  label('save_'+n);savesp(sp);get(state);cp(3);jnc('save_state_'+n);ld(2);put(state);label('save_state_'+n);bank6()
  get(sp);de(stk(i));call('stack_save');copyloop('save_fds_'+n,FDS,fds(i),16)
  get(CWD);put(cwd(i));jp('schedule_after')
 # The first two bytes of each reserved bank-6 page are never live.
 # Store the low SP mirror and check byte there, outside the copy range.
 label('stack_save');emit(0x12,0x5f,0x6f,0x26,0xcf)
 fold('save_stack_loop');emit(0x15,0x1c,0x79,0x12);ret()

 # Validate high byte, bounds and mirror BEFORE writing to fixed WRAM.
 # DI throughout. Never CALL/PUSH/RET while replacing the active stack.
 label('stack_restore');emit(0x2a,0x47,0x7e);cp(0xcf);jnz('stack_fault')
 emit(0x78);cp(GUARD+IRQ);jc('stack_fault');cp(255-REGS);jnc('stack_fault')
 emit(0x1a,0xb8);jnz('stack_fault');emit(0x62,0x6f,0x5f,0x16,0xcf)
 fold('restore_stack_loop');emit(0x25,0x2c,0x7e,0xb9);jnz('stack_fault')
 choose('restored_')
 label('schedule_after');choose('schedule_')
 for i,n in enumerate(NAMES):
  label('schedule_'+n);nextslot(i,'switch_','schedule_idle')
 # No runnable peer: either sleep until hardware wakes one, finish normally,
 # or terminate an entirely deadlocked group with root status 125.
 label('schedule_idle');emit(0xf3)
 for i,n in enumerate(NAMES):
  get(SLOTS[i][0]);emit(0x3d);cp(2);jc('switch_'+n)
 for state,*_ in SLOTS:
  get(state);cp(8);jz('idle_halt')
 for state,*_ in SLOTS:
  get(state);emit(0xb7);jnz('group_deadlock')
 jp('proc_done')
 label('idle_halt');zero();put(PID);emit(0xfb,0x76,0xf3);jp('schedule_idle')
 label('group_deadlock');ld(125);put(SLOTS[0][2]);zero()
 for state,sp,ex,mail,full,ctr,tick in SLOTS:put(state);put(full)
 jp('proc_done')
 for i,n in enumerate(NAMES):
  state,sp,ex,mail,full,ctr,tick=SLOTS[i]
  label('switch_'+n);emit(0xf3);get(ctr+1);cp(127);jnz('dispatch_'+n+'_inc');get(ctr);cp(255);jz('dispatch_'+n+'_done')
  label('dispatch_'+n+'_inc');hl(ctr);emit(0x34);jnz('dispatch_'+n+'_done');emit(0x23,0x34)
  label('dispatch_'+n+'_done');ld(i+1);put(PID);call('bg_active');get(state);cp(1);jz('new_'+n)
  bank6();hl(sp);de(stk(i));jp('stack_restore')
  label('restored_'+n);copyloop('restore_fds_'+n,fds(i),FDS,16);get(cwd(i));put(CWD)
  loadsp(sp);ld(i+1);ldhput(0x70);jp('proc_resume')
  label('new_'+n);zero();put(0xc6eb)
  # Dynamic children have a separate saved path; prelinked PID2 keeps original arguments.
  if i:
   get(0xc6a5);emit(0xe6,1<<i);jz('proc_new')
   ld(1);put(0xc6eb);bank6();copyloop('restore_name_'+n,path(i),0xc6a8,38);copyloop('restore_args_'+n,args(i),LAUNCH_ARGS,38)
  jp('proc_new')
 label('proc_resume');emit(0xe1,0xd1,0xc1);zero();emit(0xfb);ret()
 label('proc_new');call('stack_parent');emit(0xf9);call('patchclose');call('bg_childcwd');jp('proc_first')
 label('proc_exit');put(TEMP);get(GROUP);emit(0xb7);jz('proc_fail');preflight(GUARD+IRQ+2);call('bg_root_guard');jc('proc_fail');get(TEMP)
 label('proc_finish');emit(0xf3);put(TEMP);preflight(GUARD+IRQ,True)
 label('finish_checked');call('stack_guard');call('stack_parent');emit(0xf9);call('patchclose');choose('finish_')
 for i,n in enumerate(NAMES):
  state,sp,ex,mail,full,ctr,tick=SLOTS[i]
  label('finish_'+n);get(TEMP);put(ex);zero();put(state);put(full);ld(i+1);call('workspace_release');call('lifecycle_exit');call('wake_waiters');nextslot(i,'switch_','schedule_idle')
 label('proc_done');call('clock_stop');zero();put(GROUP);put(PID);call('workspace_reset');put(TERMINAL_PID);put(FG_PENDING);get(PARENTCWD);put(CWD);call('stack_parent');emit(0xf9);ld(1);ldhput(0x70);get(SLOTS[0][2]);ret()
 label('proc_send');put(TEMP);get(GROUP);emit(0xb7);jz('proc_fail');get(PID);emit(0xb8);jz('proc_fail');emit(0x78)
 for i,n in enumerate(NAMES):cp(i+1);jz('send_'+n)
 jp('proc_fail')
 for i,n in enumerate(NAMES):
  state,sp,ex,mail,full,ctr,tick=SLOTS[i]
  label('send_'+n);get(state);emit(0xb7);jz('proc_fail');get(full);emit(0xb7);jnz('proc_fail');get(TEMP);put(mail);ld(1);put(full);get(state);cp(3);jnz('proc_ok');ld(2);put(state);jp('proc_ok')
 label('proc_recv');get(GROUP);emit(0xb7);jz('proc_fail');choose('recv_')
 for i,n in enumerate(NAMES):
  state,sp,ex,mail,full,ctr,tick=SLOTS[i]
  label('recv_'+n);get(full);emit(0xb7);jz('proc_fail');zero();put(full);get(mail);emit(0xb7);ret()
 # Legacy peer_status: root sees PID2, any child sees root. General exit via proc_info.
 label('proc_status');get(GROUP);emit(0xb7);jz('proc_fail');get(PID);cp(1);jz('status_two')
 for i,n in enumerate(NAMES[:2]):
  state,sp,ex,mail,full,ctr,tick=SLOTS[i];label('status_'+n);get(state);emit(0xb7);jnz('proc_fail');get(ex);emit(0xb7);ret()
 label('proc_ok');zero();ret()
 label('proc_fail');ld(255);emit(0x37);ret()
 for name,target in [('sd_yield','proc_yield'),('sd_pid','proc_pid'),('sd_recv','proc_recv'),('sd_status','proc_status')]:
  label(name);call(target);jp('sd_result')
 label('sd_send');hl(2);emit(0x39,0x2a,0x47,0x2a,0xb7);jnz('sd_fail');emit(0x2a,0x57,0x7e,0xb7);jnz('sd_fail');emit(0x7a);call('proc_send');jp('sd_result')

 # Label for prelinked peer (dynamic paths replace it).
 string('proc_peer_name','[peer]')
