"""Load a single-bank GBX executable into the vacant peer slot."""
def build_spawn(g):
 globals().update(g)
 FD=0xc697; HEAD=0xc698; LEFT=0xc6a0; DEST=0xc6a2; NUM=0xc6a4
 # Only root can spawn; input points to root memory. Resolve/open before bank change.
 label('sd_spawn');get(0xc680);emit(0xb7);jz('sd_fail');get(0xc681);cp(1);jnz('sd_fail');get(0xc686);emit(0xb7);jnz('sd_fail')
 hl(2);emit(0x39,0x2a,0x66,0x6f);de(0xc6a8);emit(0x06,38)
 label('spawn_name');emit(0x2a,0x12,0x13,0xb7);jz('spawn_open');emit(0x05);jnz('spawn_name');jp('sd_fail')
 label('spawn_open');hl(0xc6a8);call('sys_open');jc('sd_fail');put(FD)
 emit(0x47);hl(HEAD);emit(0x0e,8);call('sys_read');jc('spawn_bad');cp(8);jnz('spawn_bad')
 for i,v in enumerate(b'GBX\x04'):
  get(HEAD+i);cp(v);jnz('spawn_bad')
 get(HEAD+6);emit(0xb7);jnz('spawn_bad');get(HEAD+7);cp(2);jnc('spawn_bad')
 get(HEAD+5);cp(16);jc('spawn_len');jnz('spawn_bad');get(HEAD+4);emit(0xb7);jnz('spawn_bad')
 label('spawn_len');get(HEAD+4);put(LEFT);emit(0x47);get(HEAD+5);put(LEFT+1);emit(0xb0);jz('spawn_bad')
 ld(2);ldhput(0x70);hl(0xd000);bc(4096)
 label('spawn_zero');zero();emit(0x22,0x0b,0x78,0xb1);jnz('spawn_zero')
 hl(0xd000);emit(0x7d);put(DEST);emit(0x7c);put(DEST+1)
 label('spawn_loop');get(LEFT+1);emit(0xb7);jnz('spawn_chunk');get(LEFT);emit(0xb7);jz('spawn_eof');cp(128);jc('spawn_n')
 label('spawn_chunk');ld(128)
 label('spawn_n');put(NUM);emit(0x4f);get(FD);emit(0x47);get(DEST);emit(0x6f);get(DEST+1);emit(0x67);call('sys_read');jc('spawn_bad');emit(0x47);get(NUM);emit(0xb8);jnz('spawn_bad')
 get(DEST);emit(0x6f);get(DEST+1);emit(0x67);get(NUM);emit(0x5f,0x16,0,0x19,0x7d);put(DEST);emit(0x7c);put(DEST+1)
 get(NUM);emit(0x47);get(LEFT);emit(0x90);put(LEFT);get(LEFT+1);emit(0xde,0);put(LEFT+1);jp('spawn_loop')
 label('spawn_eof');get(FD);emit(0x47);hl(HEAD);emit(0x0e,1);call('sys_read');jc('spawn_bad');emit(0xb7);jnz('spawn_bad')
 get(FD);emit(0x47);call('sys_close');ld(1);ldhput(0x70)
 zero();put(0xc68c);put(0xc690);put(0xc694);put(0xc695)
 ld(1);put(0xc686);put(0xc6a5);de(2);ret()
 label('spawn_bad');ld(1);ldhput(0x70);get(FD);emit(0x47);call('sys_close');jp('sd_fail')
