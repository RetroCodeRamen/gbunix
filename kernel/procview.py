"""Group process metadata. Read actual saved launch paths, including exited slots."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, START_ARGS, DYNAMIC_SLOTS
from kernel.processes import SLOTS,NAMES,path,args,USED
START_MAX=37  # bytes before the NUL; callers supply a 38-byte buffer
def build_procview(g):
 globals().update(g)
 # gb_startup_arg(which, buf): the caller's own launch name (0) or raw
 # argument text (1), copied into a 38-byte buffer in its arena.
 # A dynamically spawned group child reads its persistent bank-6 copy
 # (valid for its lifetime, independent of later spawns). Every other
 # native context (standalone, session root, prelinked peer, background
 # attached foreground, init, script, recovery) reads the launch command
 # CMD/ARGS, exactly the source the old SDK startup headers used. The
 # PID/slot/bank coupling stays inside the kernel; no fixed WRAM added.
 label('service_sd_startup')
 hl(4);emit(0x39,0x2a,0x4f,0x2a,0xb7);jnz('sd_fail')  # C=which, high byte 0
 emit(0x79);cp(2);jnc('sd_fail')
 emit(0x2a,0x5f,0x7e,0x57)                             # DE=buf
 # Whole 38-byte buffer inside D000-DFFF: D000 <= buf <= DFDA.
 emit(0x7a);cp(0xd0);jc('sd_fail');cp(0xdf);jc('startup_buf_ok');jnz('sd_fail')
 emit(0x7b);cp(0x100-START_MAX);jnc('sd_fail')              # DFDA+37 = DFFF
 label('startup_buf_ok')
 get(GROUP_ACTIVE);emit(0xb7);jz('startup_root')
 get(CURRENT_PID);cp(2);jc('startup_root');cp(len(NAMES)+1);jnc('startup_root')
 emit(0x3d,0x47,0xc5,0x3e,1)                           # B=slot, saved; A=1
 label('startup_mask');emit(0x87,0x05);jnz('startup_mask')
 hl(DYNAMIC_SLOTS);emit(0xa6,0xc1);jz('startup_root')  # A&=mask; B=slot
 emit(0x79,0xb7);hl(path(0));jz('startup_slot');hl(args(0))
 label('startup_slot');emit(0xd5);de(38)
 label('startup_offset');emit(0x19,0x05);jnz('startup_offset')
 emit(0xd1)                                            # HL=path/args(slot)
 # Toggle SVBK per byte: bank 6 hides the caller's buffer at D000-DFFF.
 ldhget(0x70);emit(0xe6,7,0x4f,0x06,START_MAX)
 label('startup_dynamic');ld(6);ldhput(0x70);emit(0x2a,0xf5,0x79);ldhput(0x70);emit(0xf1,0xb7);jz('startup_done')
 emit(0x12,0x13,0x05);jnz('startup_dynamic');jp('startup_done')
 label('startup_root');emit(0x79,0xb7);hl(CMD);jz('startup_fixed');hl(START_ARGS)
 label('startup_fixed');emit(0x06,START_MAX)
 label('startup_fixed_loop');emit(0x2a,0xb7);jz('startup_done');emit(0x12,0x13,0x05);jnz('startup_fixed_loop')
 label('startup_done');zero();emit(0x12);ld(START_MAX);emit(0x90);jp('sd_result')
 label('service_sd_namechar');get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail')
 hl(4);emit(0x39,0x2a,0x47,0x2a,0xb7);jnz('sd_fail')
 emit(0x2a);cp(38);jnc('sd_fail');emit(0x4f,0x7e,0xb7);jnz('sd_fail')
 emit(0x78)
 for i,n in enumerate(NAMES):cp(i+1);jz('name_'+n)
 jp('sd_fail')
 for i,n in enumerate(NAMES):
  label('name_'+n);get(USED);emit(0xe6,1<<i);jz('sd_fail')
  ldhget(0x70);emit(0xf5);ld(6);ldhput(0x70);hl(path(i));emit(0x59,0x16,0,0x19,0x46)
  emit(0xf1);ldhput(0x70);emit(0x78,0xb7);jp('sd_result')
