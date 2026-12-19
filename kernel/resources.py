"""WRAM ownership and bounded task workspace leasing."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, BACKGROUND_ACTIVE, FOREGROUND_ATTACHED, NATIVE_ACTIVE, WORKSPACE_OWNER, WORKSPACE_EXTRA
from kernel.processes import SLOTS
OWNER=WORKSPACE_OWNER
def build_resources(g):
 globals().update(g)
 # Dynamic group lease routines live in permanently mapped ROM bank 1.
 label('workspace_context');get(NATIVE_ACTIVE);emit(0xb7);jz('syserr');get(CURRENT_PID);emit(0xb7);jz('syserr');cp(5);jnc('syserr');emit(0x4f);ldhget(0x70);emit(0xe6,7,0xb9);jnz('syserr');zero();ret()
 label('resource_restore');get(GROUP_ACTIVE);emit(0xb7);jz('resource_restore_one');get(CURRENT_PID);jp('resource_map')
 label('resource_restore_one');ld(1)
 label('resource_map');ldhput(0x70);ret()
def build_resource_abi(g):
 globals().update(g)
 # SDCC memory query: role 0..7, owner 8 (bank5), stack margin 9.
 label('sd_meminfo');hl(2);emit(0x39,0x2a,0x47,0x7e,0xb7);jnz('sd_fail');emit(0x78);cp(8);jc('mem_role');jz('mem_owner');cp(9);jnz('mem_extra_owner')
 hl(0);emit(0x39);de(0xcf00);call('cmp16');jc('sd_fail');emit(0x7c);cp(0xd0);jnc('sd_fail');emit(0x5d,0x16,0);ret()
 label('mem_extra_owner');emit(0x78);cp(13);jnc('stack_query');emit(0xd6,8,0x47);jp('workspace_query')
 label('mem_owner');call('resource_owner');jp('sd_result')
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

def build_dynamic_resources(g):
 globals().update(g)
 label('workspace_reset');zero()
 for addr in (OWNER,WORKSPACE_EXTRA,WORKSPACE_EXTRA+1,WORKSPACE_EXTRA+2):put(addr)
 ret()
 # Bank 5 first; borrow vacant physical task slots only, no relocation.
 label('workspace_alloc');call('workspace_context');jc('syserr')
 for bank in (5,4,3,2):
  if bank!=5:
   get(SLOTS[bank-1][0]);emit(0xb7);jnz('lease_next_'+str(bank))
  ld(bank);emit(0x47);call('workspace_owner_ptr');emit(0x7e,0xb7);jz('workspace_claim')
  if bank!=5:label('lease_next_'+str(bank))
 jp('syserr')
 label('workspace_claim');get(CURRENT_PID);emit(0x77,0x78);put(0xcb71);ldhput(0x70);jp('bank_clear')
 label('workspace_require');emit(0x78);cp(2);jc('syserr');cp(6);jnc('syserr');call('workspace_context');jc('syserr');call('workspace_owner_ptr');emit(0x7e,0xb9);jnz('syserr');zero();ret()
 label('workspace_free');get(0xcb71);emit(0x47);call('workspace_owner_ptr');zero();emit(0x77);ret()
 label('workspace_release');emit(0xf5,0x47)
 for bank,addr in ((5,OWNER),(2,WORKSPACE_EXTRA),(3,WORKSPACE_EXTRA+1),(4,WORKSPACE_EXTRA+2)):
  get(addr);emit(0xb8);jnz('workspace_keep_'+str(bank));zero();put(addr);label('workspace_keep_'+str(bank))
 emit(0xf1);ret()
 # Extended mem_info fields 10..12: workspace owner for banks 2..4.
 label('workspace_query');get(GROUP_ACTIVE);emit(0xb7);jz('workspace_query_single');call('workspace_owner_ptr');emit(0x7e,0xb7);jp('sd_result')
 label('workspace_query_single');emit(0x78);call('resource_role');cp(3);jz('workspace_query_one');zero();jp('sd_result')
 label('workspace_query_one');ld(1);emit(0xb7);jp('sd_result')

def build_resource_query(g):
 globals().update(g)
 # Raw query A=bank. 0 free, 1 kernel, 2 code, 3 data workspace,
 # 4 context, 5 hook, 6 task, 7 shell, 8 reserved root slot.
 label('service_resource_role');emit(0xb7);jz('role_kernel');cp(8);jnc('syserr');cp(7);jz('role_hook');emit(0x47);get(GROUP_ACTIVE);emit(0xb7);jnz('role_group')
 emit(0x78);cp(1);jz('role_primary');get(NATIVE_ACTIVE);emit(0xb7);jz('role_free');call('bank_bit');emit(0x47);get(0xcb6c);emit(0xa0);jnz('role_code');get(0xcb70);emit(0xa0);jnz('role_data');jp('role_free')
 label('role_primary');get(NATIVE_ACTIVE);emit(0xb7);jnz('role_code');jp('role_shell')
 label('role_group');emit(0x78);cp(6);jz('role_context');cp(5);jz('role_workspace')
 for i,slot in enumerate(SLOTS,1):
  cp(i);jz('role_task_'+str(i))
 jp('syserr')
 for i,slot in enumerate(SLOTS,1):
  label('role_task_'+str(i))
  if i==1:
   get(BACKGROUND_ACTIVE);emit(0xb7);jz('role_root_state');get(FOREGROUND_ATTACHED);emit(0xb7);jz('role_shell');label('role_root_state');get(slot[0]);emit(0xb7);jz('role_reserved');jp('role_task_live')
  if i>1:
   ld(i);emit(0x47);call('workspace_owner_ptr');emit(0x7e,0xb7);jnz('role_data')
  get(slot[0]);emit(0xb7);jz('role_free');jp('role_task_live')
 label('role_workspace');get(OWNER);emit(0xb7);jz('role_free');jp('role_data')
 for name,v in [('free',0),('kernel',1),('code',2),('data',3),('context',4),('hook',5),('task_live',6),('shell',7),('reserved',8)]:
  label('role_'+name);ld(v);emit(0xb7);ret()
 label('service_resource_owner');get(GROUP_ACTIVE);emit(0xb7);jz('mem_owner_single');get(OWNER);emit(0xb7);ret()
 label('mem_owner_single');ld(5);call('service_resource_role');cp(3);jz('mem_owner_yes');zero();ret()
 label('mem_owner_yes');ld(1);emit(0xb7);ret()

def build_workspace_pointer(g):
 globals().update(g)
 # B=bank 2..5, return HL pointing to owner; B and C preserved.
 label('workspace_owner_ptr');emit(0x78);cp(5);jz('workspace_owner_five');emit(0xd6,2,0x5f,0x16,0);hl(WORKSPACE_EXTRA);emit(0x19);ret()
 label('workspace_owner_five');hl(OWNER);ret()
