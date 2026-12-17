"""Load a single-bank GBX executable into the vacant peer slot."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID
from kernel.processes import SLOTS,NAMES,path,USED,SLEEP,cwd
def build_spawn(g):
 globals().update(g)
 FD=0xc697; HEAD=0xc698; LEFT=0xc6a0; DEST=0xc6a2; NUM=0xc6a4
 # Only root can spawn; input points to root memory. Resolve/open before bank change.
 label('sd_spawn');get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail');get(CURRENT_PID);cp(1);jnz('sd_fail');
 for i,n in enumerate(NAMES[1:],1):
  get(SLOTS[i][0]);emit(0xb7);jz('spawn_slot_'+n)
 jp('sd_fail')
 for i,n in enumerate(NAMES[1:],1):
  label('spawn_slot_'+n);ld(i+1);put(0xc6a7);jp('spawn_path')
 label('spawn_path');hl(0xc6a8);emit(0x06,38);label('spawn_name_zero');zero();emit(0x22,0x05);jnz('spawn_name_zero')
 hl(2);emit(0x39,0x2a,0x66,0x6f);de(0xc6a8);emit(0x06,38)
 label('spawn_name');emit(0x2a,0x12,0x13,0xb7);jz('spawn_open');emit(0x05);jnz('spawn_name');jp('sd_fail')
 label('spawn_open');hl(0xc6a8);call('sys_open');jc('sd_fail');put(FD)
 emit(0x47);hl(HEAD);emit(0x0e,8);call('sys_read');jc('spawn_bad');cp(8);jnz('spawn_bad')
 for i,v in enumerate(b'GBX\x04'):
  get(HEAD+i);cp(v);jnz('spawn_bad')
 get(HEAD+6);emit(0xb7);jnz('spawn_bad');get(HEAD+7);cp(2);jnc('spawn_bad')
 get(HEAD+5);cp(16);jc('spawn_len');jnz('spawn_bad');get(HEAD+4);emit(0xb7);jnz('spawn_bad')
 label('spawn_len');get(HEAD+4);put(LEFT);emit(0x47);get(HEAD+5);put(LEFT+1);emit(0xb0);jz('spawn_bad')
 get(0xc6a7);ldhput(0x70);hl(0xd000);bc(4096)
 label('spawn_zero');zero();emit(0x22,0x0b,0x78,0xb1);jnz('spawn_zero')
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
  ld(1);ldhput(0x70);emit(0xf3);zero()
  for a in (exit,full,ctr,ctr+1,tick,tick+1,SLEEP+i):put(a)
  get(USED);emit(0xf6,1<<i);put(USED)
  get(0xc6a5);emit(0xf6,1<<i);put(0xc6a5);ld(1);put(state);de(i+1);emit(0xfb);ret()
 label('spawn_bad');ld(1);ldhput(0x70);get(FD);emit(0x47);call('sys_close');jp('sd_fail')
