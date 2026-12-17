"""WRAM ownership and bounded task workspace leasing."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, BACKGROUND_ACTIVE, FOREGROUND_ATTACHED, NATIVE_ACTIVE, WORKSPACE_OWNER
from kernel.processes import SLOTS
OWNER=WORKSPACE_OWNER
def build_resources(g):
 globals().update(g)
 # Bank 5 is available to exactly one live group task. Banks 2..4 stay
 # reserved for future tasks, bank 6 snapshots, bank 7 terminal hooks.
 label('workspace_context');get(NATIVE_ACTIVE);emit(0xb7);jz('syserr');get(CURRENT_PID);emit(0xb7);jz('syserr');cp(5);jnc('syserr');emit(0x4f);ldhget(0x70);emit(0xe6,7,0xb9);jnz('syserr');zero();ret()
 label('workspace_alloc');call('workspace_context');jc('syserr');get(OWNER);emit(0xb7);jnz('syserr');get(CURRENT_PID);put(OWNER);ld(5);put(0xcb71);ldhput(0x70);hl(0xd000);bc(4096);jp('bank_clear')
 label('workspace_require');emit(0x78);cp(5);jnz('syserr');call('workspace_context');jc('syserr');get(OWNER);emit(0xb9);jnz('syserr');zero();ret()
 label('workspace_release');emit(0xf5,0x47);get(OWNER);emit(0xb8);jnz('workspace_release_done');zero();put(OWNER)
 label('workspace_release_done');emit(0xf1);ret()
 label('resource_restore');get(GROUP_ACTIVE);emit(0xb7);jz('resource_restore_one');get(CURRENT_PID);jp('resource_map')
 label('resource_restore_one');ld(1)
 label('resource_map');ldhput(0x70);ret()
 # Raw query A=bank. 0 free, 1 kernel, 2 code, 3 data workspace,
 # 4 context, 5 hook, 6 task, 7 shell, 8 vacant reserved task slot.
 label('resource_role');emit(0xb7);jz('role_kernel');cp(8);jnc('syserr');cp(7);jz('role_hook');emit(0x47);get(GROUP_ACTIVE);emit(0xb7);jnz('role_group')
 emit(0x78);cp(1);jz('role_primary');get(NATIVE_ACTIVE);emit(0xb7);jz('role_free');call('bank_bit');emit(0x47);get(0xcb6c);emit(0xa0);jnz('role_code');get(0xcb70);emit(0xa0);jnz('role_data');jp('role_free')
 label('role_primary');get(NATIVE_ACTIVE);emit(0xb7);jnz('role_code');jp('role_shell')
 label('role_group');emit(0x78);cp(6);jz('role_context');cp(5);jz('role_workspace')
 for i,slot in enumerate(SLOTS,1):
  cp(i);jz('role_task_'+str(i))
 jp('syserr')
 for i,slot in enumerate(SLOTS,1):
  label('role_task_'+str(i))
  if i==1:
   get(BACKGROUND_ACTIVE);emit(0xb7);jz('role_task_live');get(FOREGROUND_ATTACHED);emit(0xb7);jz('role_shell')
  get(slot[0]);emit(0xb7);jz('role_reserved');jp('role_task_live')
 label('role_workspace');get(OWNER);emit(0xb7);jz('role_free');jp('role_data')
 for name,v in [('free',0),('kernel',1),('code',2),('data',3),('context',4),('hook',5),('task_live',6),('shell',7),('reserved',8)]:
  label('role_'+name);ld(v);emit(0xb7);ret()
def build_resource_abi(g):
 globals().update(g)
 # SDCC memory query: role 0..7, owner 8 (bank5), stack margin 9.
 label('sd_meminfo');hl(2);emit(0x39,0x2a,0x47,0x7e,0xb7);jnz('sd_fail');emit(0x78);cp(8);jc('mem_role');jz('mem_owner');cp(9);jnz('sd_fail')
 hl(0);emit(0x39);de(0xcf00);call('cmp16');jc('sd_fail');emit(0x7c);cp(0xd0);jnc('sd_fail');emit(0x5d,0x16,0);ret()
 label('mem_owner');call('resource_owner');jp('sd_result')
 label('resource_owner');get(GROUP_ACTIVE);emit(0xb7);jz('mem_owner_single');get(OWNER);emit(0xb7);ret()
 label('mem_owner_single');ld(5);call('resource_role');cp(3);jz('mem_owner_yes');zero();ret()
 label('mem_owner_yes');ld(1);emit(0xb7);ret()
 label('mem_role');call('resource_role');jp('sd_result')
 # SDCC wrappers for the established bank ABI.
 label('sd_bankalloc');call('sys_bank_alloc');jp('sd_result')
 label('sd_bankfree');hl(2);emit(0x39,0x2a,0x47,0x7e,0xb7);jnz('sd_fail');call('sys_bank_free');jp('sd_result')
 label('sd_bankread');zero();jp('sd_bankcopy')
 label('sd_bankwrite');ld(1)
 label('sd_bankcopy');emit(0xf5);hl(4);emit(0x39,0x2a,0x47,0x2a,0xb7);jnz('sd_bankbad');emit(0x2a,0x5f,0x2a,0x57,0xd5,0x2a,0x5f,0x2a,0x57,0x2a,0x4f,0x7e,0xb7);jnz('sd_bankbad_offset');emit(0xe1,0xf1,0xb7);jz('sd_bankread_call');call('sys_bank_write');jp('sd_result')
 label('sd_bankread_call');call('sys_bank_read');jp('sd_result')
 label('sd_bankbad_offset');emit(0xe1)
 label('sd_bankbad');emit(0xf1);jp('sd_fail')
