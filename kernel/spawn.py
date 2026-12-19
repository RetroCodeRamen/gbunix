"""Load a single-bank GBX executable into the vacant peer slot."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, BACKGROUND_ACTIVE, FOREGROUND_ATTACHED, PARENT_PID, TERMINAL_PID, SPAWN_MODE, LAUNCH_ARGS, FG_PENDING, PROC_GENERATION, PROC_UNREAPED
from kernel.processes import SLOTS,NAMES,path,USED,SLEEP,cwd,args
def build_spawn(g):
 globals().update(g)
 FD=0xc697; HEAD=0xc698; LEFT=0xc6a0; DEST=0xc6a2; NUM=0xc6a4
 # Legacy spawn is root-only; foreground spawn is available to the terminal owner.
 # Resolve/open and copy arguments before changing the caller bank.
 label('sd_spawn');zero();put(SPAWN_MODE);put(LAUNCH_ARGS);get(CURRENT_PID);cp(1);jnz('sd_fail');jp('spawn_select')
 label('sd_spawn_writer');call('terminal_owner');jc('sd_fail');zero();put(SPAWN_MODE);jp('spawn_args')
 label('sd_spawn_fg');call('terminal_owner');jc('sd_fail');ld(1);put(SPAWN_MODE)
 label('spawn_args');hl(4);emit(0x39,0x2a,0x66,0x6f);de(LAUNCH_ARGS);emit(0x06,38)
 label('spawn_arg_copy');emit(0x2a,0x12,0x13,0xb7);jz('spawn_select');emit(0x05);jnz('spawn_arg_copy');jp('sd_fail')
 label('spawn_select');get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail');
 for i,n in enumerate(NAMES[1:],1):
  get(FG_PENDING);emit(0xe6,1<<i);jnz('spawn_skip_'+n);get(SLOTS[i][0]);emit(0xb7);jnz('spawn_skip_'+n);ld(i+1);call('spawn_slot_available');jc('spawn_skip_'+n);ld(i+1);emit(0x47);call('workspace_owner_ptr');emit(0x7e,0xb7);jz('spawn_slot_'+n);label('spawn_skip_'+n)
 jp('sd_fail')
 for i,n in enumerate(NAMES[1:],1):
  label('spawn_slot_'+n);ld(i+1);put(0xc6a7);jp('spawn_path')
 label('spawn_path');hl(0xc6a8);emit(0x06,38);label('spawn_name_zero');zero();emit(0x22,0x05);jnz('spawn_name_zero')
 hl(2);emit(0x39,0x2a,0x66,0x6f);de(0xc6a8);emit(0x06,38)
 label('spawn_name');emit(0x2a,0x12,0x13,0xb7);jz('spawn_open');emit(0x05);jnz('spawn_name');jp('sd_fail')
 label('spawn_open');hl(0xc6a8);call('resolve');jc('spawn_notfound');call('openindex');jc('sd_fail');put(FD)
 emit(0x47);hl(HEAD);emit(0x0e,8);call('sys_read');jc('spawn_bad');cp(8);jnz('spawn_bad')
 for i,v in enumerate(b'GBX\x04'):
  get(HEAD+i);cp(v);jnz('spawn_bad')
 get(HEAD+6);emit(0xb7);jnz('spawn_bad');get(HEAD+7);cp(2);jc('spawn_flags_ok');cp(3);jnz('spawn_bad');get(SPAWN_MODE);emit(0xb7);jz('spawn_bad');label('spawn_flags_ok')
 get(HEAD+5);cp(16);jc('spawn_len');jnz('spawn_bad');get(HEAD+4);emit(0xb7);jnz('spawn_bad')
 label('spawn_len');get(HEAD+4);put(LEFT);emit(0x47);get(HEAD+5);put(LEFT+1);emit(0xb0);jz('spawn_bad')
 get(0xc6a7);ldhput(0x70);call('clear_mapped_bank')
 hl(0xd000);emit(0x7d);put(DEST);emit(0x7c);put(DEST+1)
 label('spawn_loop');get(LEFT+1);emit(0xb7);jnz('spawn_chunk');get(LEFT);emit(0xb7);jz('spawn_eof');cp(128);jc('spawn_n')
 label('spawn_chunk');ld(128)
 label('spawn_n');put(NUM);emit(0x4f);get(FD);emit(0x47);get(DEST);emit(0x6f);get(DEST+1);emit(0x67);call('sys_read');jc('spawn_bad');emit(0x47);get(NUM);emit(0xb8);jnz('spawn_bad')
 get(DEST);emit(0x6f);get(DEST+1);emit(0x67);get(NUM);emit(0x5f,0x16,0,0x19,0x7d);put(DEST);emit(0x7c);put(DEST+1)
 get(NUM);emit(0x47);get(LEFT);emit(0x90);put(LEFT);get(LEFT+1);emit(0xde,0);put(LEFT+1);jp('spawn_loop')
 label('spawn_eof');get(FD);emit(0x47);hl(HEAD);emit(0x0e,1);call('sys_read');jc('spawn_bad');emit(0xb7);jnz('spawn_bad')
 get(FD);emit(0x47);call('sys_close')
 get(0xc6a7)
 for i,n in enumerate(NAMES[1:],1):cp(i+1);jz('spawn_ready_'+n)
 jp('spawn_bad')
 for i,n in enumerate(NAMES[1:],1):
  state,sp,exit,mail,full,ctr,tick=SLOTS[i]
  label('spawn_ready_'+n);ld(6);ldhput(0x70);hl(0xc6a8);de(path(i));emit(0x06,38)
  label('spawn_path_'+n);emit(0x2a,0x12,0x13,0x05);jnz('spawn_path_'+n);get(CWD);put(cwd(i))
  hl(LAUNCH_ARGS);de(args(i));emit(0x06,38);label('spawn_args_'+n);emit(0x2a,0x12,0x13,0x05);jnz('spawn_args_'+n)
  get(CURRENT_PID);ldhput(0x70);put(PARENT_PID+i)
  get(BACKGROUND_ACTIVE);emit(0xb7);jz('spawn_parent_'+n);get(FOREGROUND_ATTACHED);emit(0xb7);jnz('spawn_parent_'+n);get(CURRENT_PID);cp(1);jnz('spawn_parent_'+n);zero();put(PARENT_PID+i)
  label('spawn_parent_'+n);get(SPAWN_MODE);emit(0xb7);jz('spawn_no_fg_'+n);ld(i+1);put(TERMINAL_PID);call('gfx_console');get(FG_PENDING);emit(0xf6,1<<i);put(FG_PENDING);call('stdin_reset')
  label('spawn_no_fg_'+n);emit(0xf3);zero()
  for a in (exit,sp+1,mail,full,ctr,ctr+1,tick,tick+1,SLEEP+i):put(a)
  get(USED);emit(0xf6,1<<i);put(USED)
  get(PARENT_PID+i);emit(0xb7);jz('spawn_unowned_'+n)
  get(PROC_UNREAPED);emit(0xf6,1<<i);put(PROC_UNREAPED)
  label('spawn_unowned_'+n)
  ld(i+1);call('launch_generation')
  get(0xc6a5);emit(0xf6,1<<i);put(0xc6a5);ld(1);put(state);de(i+1);emit(0xfb);ret()
 label('spawn_bad');get(CURRENT_PID);ldhput(0x70);get(FD);emit(0x47);call('sys_close');jp('sd_fail')

 # Foreground launch distinguishes an unresolved path without a second lookup.
 label('spawn_notfound');get(SPAWN_MODE);emit(0xb7);jz('sd_fail');de(0xfffe);ret()


def build_spawn_identity(g):
 globals().update(g)
 # Exits are reserved even against their original parent. Parentless
 # recovery jobs have no waiter. Retire exhausted identities until reset.
 label('spawn_slot_available');emit(0x47);call('generation_ptr')
 emit(0x2a);cp(255);jnz('slot_owner');emit(0x7e);cp(127);jz('slot_busy')
 label('slot_owner');emit(0x78,0x3d,0x5f,0x16,0);hl(PARENT_PID);emit(0x19,0x7e,0xb7);jz('slot_available')
 emit(0x78,0x3d,0x4f);ld(1);label('slot_mask');emit(0x87,0x0d);jnz('slot_mask')
 emit(0x4f);get(PROC_UNREAPED);emit(0xa1);jz('slot_available')
 label('slot_busy');emit(0x37);ret()
 label('slot_available');zero();ret()
 label('generation_ptr');emit(0x3d,0x87,0x5f,0x16,0);hl(PROC_GENERATION);emit(0x19);ret()
 label('launch_generation');call('generation_ptr');emit(0x34);jnz('gen_done');emit(0x23,0x34);label('gen_done');ret()
