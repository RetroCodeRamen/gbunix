"""Group process metadata. Read actual saved launch paths, including exited slots."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID
from kernel.processes import SLOTS,NAMES,path,USED
def build_procview(g):
 globals().update(g)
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
