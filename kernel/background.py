"""Persistent shell context and background jobs, slots 2..4.
PID1 is the ROM shell, or its attached single-bank foreground application."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, NATIVE_ACTIVE, WORKSPACE_OWNER, TERMINAL_PID, FG_PENDING, PROC_GENERATION
from kernel.processes import SLOTS,NAMES,path,cwd,BG,FG
def build_background(g):
 globals().update(g)
 # Called with A=PID, preserves no registers. In legacy groups ACTIVE stays set.
 label('bg_active');get(BG);emit(0xb7);jz('bg_ret');get(CURRENT_PID);cp(1);jz('bg_active_root');ld(1);jp('bg_active_set')
 label('bg_active_root');get(FG)
 label('bg_active_set');put(NATIVE_ACTIVE)
 label('bg_ret');ret()
 # Carry set only when persistent root attempts a destructive/blocking call.
 label('bg_root_guard');get(BG);emit(0xb7);jz('bg_ret');get(CURRENT_PID);cp(1);jnz('bg_guard_ok');emit(0x37);ret()
 label('bg_guard_ok');emit(0xb7);ret()
 label('bg_childcwd');get(BG);emit(0xb7);jz('bg_legacy_cwd')
 ld(6);ldhput(0x70);get(CURRENT_PID);emit(0x3d,0x5f,0x16,0);hl(cwd(0));emit(0x19,0x7e);put(CWD);ret()
 label('bg_legacy_cwd');get(0xc6eb);emit(0xb7);jnz('bg_dynamic_cwd');get(0xc684);put(CWD);ret()
 label('bg_dynamic_cwd');ld(6);ldhput(0x70);get(CURRENT_PID);emit(0x3d,0x5f,0x16,0);hl(cwd(0));emit(0x19,0x7e);put(CWD);ret()
 # Root metadata is always zero padded; bank1 is restored before returning.
 label('bg_name');emit(0xe5);ld(6);ldhput(0x70);hl(path(0));emit(0x06,38)
 label('bg_name_zero');zero();emit(0x22,0x05);jnz('bg_name_zero');emit(0xe1);de(path(0));call('copyz');ld(1);ldhput(0x70);ret()
 label('bg_foreground');ld(1);call('launch_generation');ld(1);put(FG);hl(CMD);call('bg_name');hl(0xcc40);jp(0xd000)
 label('bg_after');get(BG);emit(0xb7);jz('bg_clear_marker');ld(1);call('workspace_release');call('lifecycle_detach_root');zero();put(FG);hl('bg_shell');call('bg_name');jp('bg_pending')
 label('bg_clear_marker');zero();put(0xa004);ret()
 label('bg_pending');zero();put(0x4000)
 for state,*_ in SLOTS[1:]:
  get(state);emit(0xb7);jnz('bg_set_marker')
 jp('bg_clear_marker')
 label('bg_set_marker');ld(0xa5);put(0xa004);ret()
 label('bg_tick');get(BG);emit(0xb7);jz('bg_ret');call('proc_yield');jp('bg_pending')
 label('do_bg');get(SAFE);emit(0xb7);jnz('app_disabled');get(JFAULT);emit(0xb7);jnz('app_disabled');get(BG);emit(0xb7);jnz('bg_launch')
 call('proc_init');ld(1);put(BG);ld(2);put(SLOTS[0][0]);zero();put(FG);put(0xc682);ld(0xd0);put(0xc683);hl('bg_shell');call('bg_name');call('clock_start');emit(0xfb)
 label('bg_launch');call('getarg');emit(0xe5);call('sd_spawn');emit(0xe1,0x7a,0xb7);jnz('bg_error');emit(0x7b,0xf5);call('bg_pending');printstr('bg_started');emit(0xf1,0xc6,48);jp('putc')
 label('bg_error');printstr('bg_bad');ret()
 label('do_jobs');get(BG);emit(0xb7);jz('bg_none');printstr('bg_heading')
 for i in range(1,4):
  state,sp,ex,mail,full,ctr,tick=SLOTS[i]
  get(0xc9a6);emit(0xe6,1<<i);jz('jobs_skip_'+str(i))
  ld(49+i);call('putc');ld(32);call('putc');get(state);emit(0x5f,0x16,0);hl('jobs_states');emit(0x19,0x7e)
  label('jobs_state_'+str(i));call('putc');ld(32);call('putc');ld(6);ldhput(0x70);hl(path(i));call('jobs_basename');ld(1);ldhput(0x70);ld(10);call('putc')
  label('jobs_skip_'+str(i))
 ret()
 label('jobs_basename');emit(0x54,0x5d)
 label('jobs_scan');emit(0x2a,0xb7);jz('jobs_name_end');cp(47);jnz('jobs_scan');emit(0x54,0x5d);jp('jobs_scan')
 label('jobs_name_end');emit(0x62,0x6b);jp('puts')
 string('jobs_states','XNSBWWWWL')
 label('bg_restricted');printstr('bg_stop_first');ret()
 label('bg_none');printstr('bg_none_msg');ret()
 label('do_kill');get(BG);emit(0xb7);jz('bg_none');call('getarg');emit(0x2a,0xd6,48,0x5f,0x16,0,0x7e,0xb7);jnz('bg_error');emit(0xd5);call('sd_kill');emit(0xe1,0x7a,0xb7);jnz('bg_error');call('bg_pending');printstr('bg_killed');ret()
 label('do_bgstop');get(BG);emit(0xb7);jz('bg_none');call('clock_stop');zero();put(BG);put(FG);put(GROUP_ACTIVE);put(CURRENT_PID);put(0xc9a6);put(NATIVE_ACTIVE);call('workspace_reset');put(TERMINAL_PID);put(FG_PENDING);put(0xa004)
 for state,sp,ex,mail,full,ctr,tick in SLOTS:put(state);put(full)
 call('patchclose');printstr('bg_stopped');ret()
 for n,s in [('bg_shell','shell'),('bg_empty',''),('bg_started','Started PID '),('bg_bad','Job request failed.'),('bg_heading','PID S NAME\\n'),('bg_none_msg','No background mode.'),('bg_killed','Job terminated.'),('bg_stopped','Background stopped.'),('bg_stop_first','Run bgstop first.')]:string(n,s.replace(chr(92)+'n',chr(10)))
