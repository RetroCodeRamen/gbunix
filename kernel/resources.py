"""WRAM ownership: one bank-owner table for child executables and workspace leases.

LEASES[b-2] for pool banks 2..5: 0 free, descriptor+1 for a primary
executable, LEASE|descriptor+1 for a workspace lease. A bank is either an
executable or a workspace, never both. Bank 1 is the root's executable.
Standalone (non-group) native programs keep their own bank mask allocator.
"""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, BACKGROUND_ACTIVE, FOREGROUND_ATTACHED, NATIVE_ACTIVE, SWAP_POLICY
from kernel import proctable as T
from kernel.proctable import NDESC, STATE, BANK, LEASES, PID as DPID, POOL_BANKS, LEASE
P0=POOL_BANKS[0]; PN=POOL_BANKS[-1]
def build_resources(g):
 globals().update(g)
 def at(b):T.at(emit,b)
 # Dynamic group lease routines live in permanently mapped ROM bank 1.
 label('workspace_context');get(NATIVE_ACTIVE);emit(0xb7);jz('syserr');get(CURRENT_PID);emit(0xb7);jz('syserr');cp(NDESC+1);jnc('syserr')
 emit(0x3d);at(BANK);ldhget(0x70);emit(0xe6,7,0xbe);jnz('syserr');zero();ret()
 # Map the running descriptor's own bank (bank 1 outside a group or while idle).
 label('resource_restore');emit(0xe5);get(GROUP_ACTIVE);emit(0xb7);jz('resource_one');get(CURRENT_PID);emit(0xb7);jz('resource_one')
 emit(0x3d);at(BANK);emit(0x7e,0xb7);jnz('resource_map')
 label('resource_one');ld(1)
 label('resource_map');emit(0xe1);ldhput(0x70);ret()
def build_resource_abi(g):
 globals().update(g)
 def at(b):T.at(emit,b)
 label('extent_owner');emit(0xc5,0x47,0x0e,0)
 label('extent_owner_loop');emit(0x79);at(BANK);emit(0x7e,0xb8);jz('extent_owner_found');emit(0x0c,0x79);cp(NDESC);jc('extent_owner_loop');zero();emit(0xc1);ret()
 label('extent_owner_found');emit(0x79);at(T.FLAGS);emit(0x7e);cp(0x20);jnz('extent_owner_process');emit(0x79);at(T.WAIT);emit(0x7e,0xc1,0xb7);ret();label('extent_owner_process');emit(0x79,0x3c,0xc1,0xb7);ret()
 # SDCC memory query: role 0..7, owner 8 (bank 5), stack margin 9,
 # owners 10..12 (banks 2..4), stack 14/15, owner PID of bank 0..7 at 16..23.
 label('sd_meminfo');hl(2);emit(0x39,0x2a,0x47,0x7e,0xb7);jnz('sd_fail');emit(0x78);cp(8);jc('mem_role');jz('mem_owner_five');cp(9);jnz('mem_extra_owner')
 hl(0);emit(0x39);de(0xcf00);call('cmp16');jc('sd_fail');emit(0x7c);cp(0xd0);jnc('sd_fail');emit(0x5d,0x16,0);ret()
 label('mem_extra_owner');emit(0x78);cp(16);jnc('mem_bank_owner');cp(13);jnc('stack_query');emit(0xd6,8);jp('resource_owner')
 label('mem_bank_owner');cp(24);jnc('sd_fail');emit(0xd6,16);jp('resource_owner')
 label('mem_owner_five');ld(5);jp('resource_owner')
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
 def at(b):T.at(emit,b)
 label('workspace_reset');hl(LEASES);emit(0x06,len(POOL_BANKS));jp('patchcloseloop')   # A=0
 # Highest free pool bank first (children allocate from the lowest), so
 # leases and executables meet in the middle. No relocation, no eviction.
 label('workspace_alloc');call('workspace_context');jc('syserr');hl(LEASES+len(POOL_BANKS)-1);emit(0x06,PN)
 label('lease_loop');emit(0x7e,0xb7);jnz('lease_next');emit(0xe5,0x78);call('extent_owner');emit(0xe1,0xb7);jz('workspace_claim');label('lease_next');emit(0x2b,0x05,0x78);cp(P0);jnc('lease_loop');jp('syserr')
 label('workspace_claim');get(CURRENT_PID);emit(0xf6,LEASE,0x77,0x78);put(0xcb71);ldhput(0x70);jp('bank_clear')
 label('workspace_require');emit(0x78);cp(P0);jc('syserr');cp(PN+1);jnc('syserr');call('workspace_context');jc('syserr')
 emit(0x78,0xd6,P0);at(LEASES);get(CURRENT_PID);emit(0xf6,LEASE,0xbe);jnz('syserr');zero();ret()
 # V11 M3c: a freed lease may be the only thing keeping an auto-suspended
 # image out of its exact range (sw_range refuses leased banks). Request one
 # bounded restore pass, exactly as release_resident does: a flag write only
 # (BIT 5 / SET 6 on SWAP_POLICY, C unaffected), never SRAM work. The final
 # XOR A keeps the old A=0, Z, NC result.
 label('workspace_free');hl(SWAP_POLICY);emit(0xcb,0x6e,0x28,2,0xcb,0xf6)
 get(0xcb71);emit(0xd6,P0);at(LEASES);zero();emit(0x77);ret()
 # A=descriptor+1 (preserved): drop its executable bank and every lease.
 label('workspace_release');emit(0xf5,0x47);hl(LEASES);emit(0x0e,len(POOL_BANKS))
 label('workspace_release_loop');emit(0x7e,0xe6,0x7f,0xb8);jnz('workspace_keep');emit(0x36,0)
 label('workspace_keep');emit(0x23,0x0d);jnz('workspace_release_loop');emit(0xf1);ret()

def build_resource_query(g):
 globals().update(g)
 def at(b):T.at(emit,b)
 def at2(b):T.at2(emit,b)
 # Raw query A=bank. 0 free, 1 kernel, 2 code, 3 data workspace,
 # 4 context, 5 hook, 6 task, 7 shell, 8 reserved root slot.
 label('service_resource_role');emit(0xb7);jz('role_kernel');cp(8);jnc('syserr');cp(7);jz('role_hook');emit(0x47);get(GROUP_ACTIVE);emit(0xb7);jnz('role_group')
 emit(0x78);cp(1);jz('role_primary');get(NATIVE_ACTIVE);emit(0xb7);jz('role_free');call('bank_bit');emit(0x47);get(0xcb6c);emit(0xa0);jnz('role_code');get(0xcb70);emit(0xa0);jnz('role_data');jp('role_free')
 label('role_primary');get(NATIVE_ACTIVE);emit(0xb7);jnz('role_code');jp('role_shell')
 label('role_group');emit(0x78);cp(6);jz('role_context');cp(1);jz('role_root');cp(PN+1);jnc('syserr')
 emit(0xd6,P0);at(LEASES);emit(0x7e,0xb7);jnz('role_data');emit(0x78);call('extent_owner');jz('role_free');jp('role_task_live')
 label('role_root');get(BACKGROUND_ACTIVE);emit(0xb7);jz('role_root_state');get(FOREGROUND_ATTACHED);emit(0xb7);jz('role_shell')
 label('role_root_state');get(STATE);emit(0xb7);jz('role_reserved');jp('role_task_live')
 for name,v in [('free',0),('kernel',1),('code',2),('data',3),('context',4),('hook',5),('task_live',6),('shell',7),('reserved',8)]:
  label('role_'+name);ld(v);emit(0xb7);ret()
 # A=bank -> DE = owning logical PID (executable or lease), 0 if none.
 # Outside a group a standalone program (PID 1) owns its code/data banks.
 label('service_resource_owner');emit(0xf5);get(GROUP_ACTIVE);emit(0xb7);jz('owner_single');emit(0xf1);cp(1);jz('owner_root')
 cp(P0);jc('owner_none');cp(PN+1);jnc('owner_none');emit(0x47,0xd6,P0);at(LEASES);emit(0x7e,0xe6,0x7f);jnz('owner_desc');emit(0x78);call('extent_owner');jz('owner_none');label('owner_desc')
 emit(0x3d);at2(DPID);emit(0x5e,0x23,0x56,0xb7);ret()
 label('owner_root');get(DPID);emit(0x5f);get(DPID+1);emit(0x57,0xb7);ret()
 label('owner_single');emit(0xf1);call('service_resource_role');cp(2);jz('owner_one');cp(3);jz('owner_one')
 label('owner_none');de(0);emit(0xb7);ret()
 label('owner_one');de(1);emit(0xb7);ret()
