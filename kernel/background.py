"""Persistent shell context and background jobs on dynamic descriptors.
Descriptor 0 is the ROM shell, or its attached single-bank foreground application."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, NATIVE_ACTIVE, TERMINAL_PID, BACKGROUND_ACTIVE, FOREGROUND_ATTACHED
from kernel import proctable as T
from kernel.proctable import NDESC, STATE, MAIL, FULL, path
BG=BACKGROUND_ACTIVE; FG=FOREGROUND_ATTACHED
def build_background(g):
 globals().update(g)
 def at(b):T.at(emit,b)
 # Called with A=PID, preserves no registers. In legacy groups ACTIVE stays set.
 label('bg_active');get(BG);emit(0xb7);jz('bg_ret');get(CURRENT_PID);cp(1);jz('bg_active_root');ld(1);jp('bg_active_set')
 label('bg_active_root');get(FG)
 label('bg_active_set');put(NATIVE_ACTIVE)
 label('bg_ret');ret()
 # Carry set only when persistent root attempts a destructive/blocking call.
 label('bg_root_guard');get(BG);emit(0xb7);jz('bg_ret');get(CURRENT_PID);cp(1);jnz('bg_guard_ok');emit(0x37);ret()
 label('bg_guard_ok');emit(0xb7);ret()
 label('bg_childcwd');get(BG);emit(0xb7);jnz('bg_dynamic_cwd');get(0xc6eb);emit(0xb7);jnz('bg_dynamic_cwd');get(0xc684);put(CWD);ret()
 label('bg_dynamic_cwd');ld(6);ldhput(0x70);get(CURRENT_PID);emit(0x3d);at(T.CWDS);emit(0x7e);put(CWD);ret()
 # Root metadata is always zero padded; bank1 is restored before returning.
 label('bg_name');emit(0xe5);ld(6);ldhput(0x70);hl(path(0));emit(0x06,38)
 label('bg_name_zero');zero();emit(0x22,0x05);jnz('bg_name_zero');emit(0xe1);de(path(0));call('copyz');ld(1);ldhput(0x70);ret()
 label('bg_foreground');zero();put(MAIL);put(FULL);call('birth_take');ld(1);put(FG);hl(CMD);call('bg_name');hl(0xcc40);jp(0xd000)
 label('bg_after');get(BG);emit(0xb7);jz('bg_clear_marker');call('lifecycle_detach_root');zero();put(FG);hl('bg_shell');call('bg_name');jp('bg_pending')
 label('bg_clear_marker');zero();put(0xa004);ret()
 label('bg_pending');zero();put(0x4000);hl(STATE+1);emit(0x06,NDESC-1)
 label('bg_pending_loop');emit(0x2a,0xb7);jnz('bg_set_marker');emit(0x05);jnz('bg_pending_loop');jp('bg_clear_marker')
 label('bg_set_marker');ld(0xa5);put(0xa004);ret()
 label('bg_tick');get(BG);emit(0xb7);jz('bg_ret');call('proc_yield');jp('bg_pending')
 label('do_bg');get(SAFE);emit(0xb7);jnz('app_disabled');get(JFAULT);emit(0xb7);jnz('app_disabled');get(BG);emit(0xb7);jnz('bg_launch')
 call('proc_init');ld(1);put(BG);ld(2);put(STATE);zero();put(FG);put(0xc682);ld(0xd0);put(0xc683);hl('bg_shell');call('bg_name');call('clock_start');emit(0xfb)
 label('bg_launch');call('getarg');emit(0xe5);call('sd_spawn');emit(0xe1,0xcb,0x7a);jnz('bg_error');emit(0xd5);call('bg_pending');printstr('bg_started');emit(0xe1);jp('printnum16')
 label('bg_error');printstr('bg_bad');ret()
 label('do_jobs');get(BG);emit(0xb7);jz('bg_none');jp('jobs_list')
 label('bg_restricted');printstr('bg_stop_first');ret()
 label('bg_none');printstr('bg_none_msg');ret()
 # kill PID: decimal, any width the PID space allows.
 label('do_kill');get(BG);emit(0xb7);jz('bg_none');call('getarg');call('parse_pid');jc('bg_error');emit(0xd5);call('sd_kill');emit(0xe1,0xcb,0x7a);jnz('bg_error');call('bg_pending');printstr('bg_killed');ret()
 # HL=NUL text -> DE in 1..32767, carry on empty, non-digit, or overflow.
 label('parse_pid');de(0);emit(0x7e,0xb7);jz('parse_bad')
 label('parse_digit');emit(0x2a,0xb7);jz('parse_end');emit(0xd6,48);jc('parse_bad');cp(10);jnc('parse_bad')
 emit(0xf5,0x7a);cp(0x0c);jc('parse_fits');jnz('parse_pop');emit(0x7b);cp(0xcd);jnc('parse_pop')
 label('parse_fits');emit(0xe5,0x62,0x6b,0x29,0x44,0x4d,0x29,0x29,0x09,0xc1,0xf1,0x5f,0x16,0,0x19,0x54,0x5d,0x60,0x69)
 emit(0x7a);cp(0x80);jc('parse_digit')
 label('parse_bad');emit(0x37);ret()
 label('parse_pop');emit(0xf1);jp('parse_bad')
 label('parse_end');emit(0x7a,0xb3);jz('parse_bad');emit(0xb7);ret()
 label('do_bgstop');get(BG);emit(0xb7);jz('bg_none');call('clock_stop');call('group_clear');put(BG);put(FG);put(NATIVE_ACTIVE);put(0xa004)
 call('patchclose');printstr('bg_stopped');ret()
 for n,s in [('bg_shell','shell'),('bg_empty',''),('bg_started','Started PID '),('bg_bad','Job request failed.'),('bg_none_msg','No background mode.'),('bg_killed','Job terminated.'),('bg_stopped','Background stopped.'),('bg_stop_first','Run bgstop first.')]:string(n,s.replace(chr(92)+'n',chr(10)))


def build_jobs_service(g):
 """Bank-15 `jobs` and decimal output. Console leaves only; bank 6 restored."""
 globals().update(g)
 def at(b):T.at(emit,b)
 def at2(b):T.at2(emit,b)
 JD=0xc6d4  # shared virtual-file scratch (VPID), unused while the ROM shell runs
 # HL -> unsigned decimal via putc, no leading zeros, at most five digits.
 label('service_printnum16');emit(0x0e,0)
 for n in (10000,1000,100,10):
  de(n);emit(0x06,48)
  label('pn16_'+str(n));emit(0x7c,0xba);jc('pn16_out_'+str(n));jnz('pn16_sub_'+str(n));emit(0x7d,0xbb);jc('pn16_out_'+str(n))
  label('pn16_sub_'+str(n));emit(0x7d,0x93,0x6f,0x7c,0x9a,0x67,0x04,0x0e,1);jp('pn16_'+str(n))
  label('pn16_out_'+str(n));emit(0x79,0xb7);jz('pn16_skip_'+str(n));emit(0xe5,0xc5,0x78);call('putc');emit(0xc1,0xe1)
  label('pn16_skip_'+str(n))
 emit(0x7d,0xc6,48);jp('putc')
 label('service_jobs_list');hl('jobs_heading');call('puts');ld(1);put(JD)
 label('jobs_loop');get(JD);at(T.FLAGS);emit(0x7e,0xe6,T.F_USED);jz('jobs_next')
 get(JD);at2(T.PID);emit(0x2a,0x66,0x6f);call('service_printnum16');ld(32);call('putc')
 get(JD);at(STATE);emit(0x7e);cp(T.S_SUSPENDED);ld(84);jnc('jobs_state_out')  # T: image in SRAM backing
 get(JD);at(STATE);emit(0x7e,0x5f,0x16,0);hl('jobs_states');emit(0x19,0x7e);label('jobs_state_out');call('putc');ld(32);call('putc')
 ld(6);ldhput(0x70);get(JD);call('ctx_path')
 label('jobs_base');emit(0x54,0x5d)
 label('jobs_scan');emit(0x2a,0xb7);jz('jobs_name');cp(47);jnz('jobs_scan');emit(0x54,0x5d);jp('jobs_scan')
 label('jobs_name');emit(0x62,0x6b)
 label('jobs_name_loop');emit(0x2a,0xb7);jz('jobs_name_end');emit(0xe5);call('putc');emit(0xe1);jp('jobs_name_loop')
 label('jobs_name_end');ld(1);ldhput(0x70);ld(10);call('putc')
 label('jobs_next');get(JD);emit(0x3c);put(JD);cp(NDESC);jc('jobs_loop');ret()
 string('jobs_heading','PID S NAME\n')
 string('jobs_states','XNSBW---L-BB')
