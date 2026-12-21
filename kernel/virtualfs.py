"""Live, bounded virtual text files and null/zero character devices."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, NATIVE_ACTIVE
from kernel.state import IDLE
from kernel import proctable as T
PS_NAME=9
PS_LINE=5+1+5+1+1+1+1+1+PS_NAME+1
assert len('PID PPID S B NAME\n')+T.NDESC*PS_LINE<255  # CACHE producer bound, even with maximum PIDs
def build_virtualfs(g):
 globals().update(g)
 label('do_ps');ld(PSINFO);call('data');jp('puts')
 label('zero_read_args');emit(0xe1,0xc1,0x79,0xb7);jz('zero_read_done');emit(0x41)
 label('zero_read_loop');zero();emit(0x22,0x05);jnz('zero_read_loop')
 label('zero_read_done');emit(0x79,0xb7);ret()
 # Permission probe for C libc: -1 missing, 0 read-only, 1 writable.
 label('sd_canwrite');hl(2);emit(0x39,0x2a,0x66,0x6f);call('resolve');jc('sd_fail')
 cp(DEVNULL);jz('vwrite_yes');cp(DEVZERO);jz('vwrite_yes');cp(N);jc('vwrite_user');call('overlay_eligible');jnc('vwrite_yes')
 zero();jp('sd_result')
 label('vwrite_user');call('type');cp(1);jz('vwrite_yes');zero();jp('sd_result')
 label('vwrite_yes');ld(1);emit(0xb7);jp('sd_result')
 label('device_write');emit(0xc5,0xe5);call('fdget');jc('read_bad_args');emit(0x23,0x7e,0xe1,0xc1);cp(DEVNULL);jz('device_discard');cp(DEVZERO);jz('device_discard');jp('chain_write')
 label('device_discard');emit(0x79,0xb7);ret()
 label('device_truncate');call('fdget');jc('syserr');emit(0x23,0x7e);cp(DEVNULL);jz('device_trunc_ok');cp(DEVZERO);jz('device_trunc_ok');jp('overlay_truncate')
 label('device_trunc_ok');zero();ret()
 string('zero_msg','Infinite device.\nUse bounded read.')

def build_virtual_producers(g):
 globals().update(g)
 # Fixed scratch formerly used by row palettes, separate from task metadata.
 VOUT=0xc6d2; VPID=0xc6d4; VSTATE=0xc6d5; VBANK=0xc6d6; VNUM=0xc6d7; VBLOCK=0xc6d9
 def append(n):hl(n);call('vappend')
 def char(n):ld(n);call('vchar')
 def number(n):hl(n);call('service_vnumber')
 def wordval(addr):
  # Coherent read across timer rollover, without changing interrupt policy.
  get(addr+1);emit(0x47);get(addr);emit(0x6f);get(addr+1);emit(0xb8);jz('vword_'+hex(addr)[2:]);get(addr);emit(0x6f);get(addr+1)
  label('vword_'+hex(addr)[2:]);emit(0x67)
 label('service_vinit');zero();put(SLOT);put(DLENHI);hl(CACHE);emit(0x7d);put(VOUT);emit(0x7c);put(VOUT+1);ret()
 label('service_virtual_data');call('service_vinit');get(DID)
 for ident,n in [(DEVNULL,'vfinish'),(DEVZERO,'vfinish'),(CPUINFO,'vcpu'),(MEMINFO,'vmem'),(SCHEDINFO,'vsched'),(PSINFO,'vps'),(ROMINFO,'vrom')]:cp(ident);jz(n)
 for i,ident in enumerate(STATUS_IDS):cp(ident);jz('vstatus_'+str(i+1))
 jp('vfinish')
 label('vcpu');append('vcpu_text');jp('vfinish')
 label('vrom');append('vrom_text');get(CAPBANKS);emit(0x6f,0x26,0);call('service_vnumber');char(10);jp('vfinish')
 label('vmem');append('vmem_text');get(CAPBANKS);emit(0x6f,0x26,0,0x29,0x29,0x29);call('service_vnumber');append('vmem_blocks');get(CAPEND);emit(0x3d,0x6f,0x26,0);call('service_vnumber');append('vmem_used');call('service_pool_count');put(VBLOCK);emit(0x6f,0x26,0);call('service_vnumber');append('vfree_text');get(VBLOCK);emit(0x47);get(CAPEND);emit(0x3d,0x90,0x6f,0x26,0);call('service_vnumber');append('vrecords_text');call('service_record_count');emit(0x6f,0x26,0);call('service_vnumber');char(10);label('service_vbank_report');append('vbanks_text');zero();put(VNUM)
 label('vbank_loop');get(VNUM);call('service_resource_role');emit(0x5f,0x16,0);hl('vbank_chars');emit(0x19,0x7e);call('vchar');get(VNUM);emit(0x3c);put(VNUM);cp(8);jc('vbank_loop')
 append('vowner_text');ld(5);call('service_resource_owner');emit(0x62,0x6b);call('service_vnumber');char(10);jp('vfinish')
 label('vsched');append('vsched_text');get(GROUP_ACTIVE);emit(0xb7);jz('vsched_off');append('von');append('vidle');wordval(IDLE);call('service_vnumber');char(10);jp('vfinish')
 label('vsched_off');append('voff');append('vidle');hl(0);call('service_vnumber');char(10);jp('vfinish')
 # One line per held descriptor (live, blocked, sleeping, zombie, exited),
 # by logical PID; no fixed row count. Outside a group, the shell is PID 1.
 label('vps');append('vps_text');get(GROUP_ACTIVE);emit(0xb7);jnz('vps_group')
 hl(1);call('vnumber_short');char(32);hl(0);call('vnumber_short');append('vps_outside');ld(82);put(VSTATE);call('vpid_name');char(10);jp('vfinish')
 label('vps_group');zero();put(VPID)
 label('vps_loop');get(VPID);T.at(emit,T.FLAGS);emit(0x7e,0xe6,T.F_USED);jz('vps_next')
 call('service_vpid_state');get(VPID);T.at2(emit,T.PID);emit(0x2a,0x66,0x6f);call('vnumber_short');char(32)
 get(VPID);T.at(emit,T.PARENTS);emit(0x7e);hl(0);emit(0xb7);jz('vps_ppid');emit(0x3d);T.at2(emit,T.PID);emit(0x2a,0x66,0x6f)
 label('vps_ppid');call('vnumber_short');char(32);get(VSTATE);call('vchar');char(32)
 get(VPID);T.at(emit,T.BANK);emit(0x7e,0xc6,48);call('vchar');char(32);call('vpid_name');char(10)
 label('vps_next');get(VPID);emit(0x3c);put(VPID);cp(T.NDESC);jc('vps_loop');jp('vfinish')
 # /proc/N/status for the static ROM nodes N=1..4 names the literal PID N.
 for i in range(1,5):
  label('vstatus_'+str(i));hl(i);jp('vstatus')
 label('vstatus');emit(0x7d);put(VNUM);zero();put(VNUM+1);ld(255);put(VPID);get(GROUP_ACTIVE);emit(0xb7);jz('vstatus_show')
 get(VNUM);emit(0x5f,0x16,0);call('pid_lookup');jc('vstatus_show');put(VPID)
 label('vstatus_show');call('service_vpid_state');append('vpid_text');get(VNUM);emit(0x6f,0x26,0);call('service_vnumber');append('vstate_text');get(VSTATE);call('vchar');append('vname_text');call('vpid_name');append('vticks_text');call('service_vpid_ticks');call('service_vnumber');append('vturns_text');call('service_vpid_turns');call('service_vnumber');char(10);jp('vfinish')
 # /proc/ps uses a bounded 9-column basename; status retains all 11.
 label('vpid_name');get(VSTATE);cp(45);jz('vname_unused');get(GROUP_ACTIVE);emit(0xb7);jz('vname_shell')
 ldhget(0x70);emit(0xe6,7);put(VBANK);ld(6);ldhput(0x70);get(VPID);call('ctx_path')
 label('vname_scan');emit(0x54,0x5d)
 label('vname_scanloop');emit(0x2a,0xb7);jz('vname_found');cp(47);jnz('vname_scanloop');emit(0x54,0x5d);jp('vname_scanloop')
 label('vname_found');emit(0x62,0x6b);call('vname_copy');get(VBANK);ldhput(0x70);ret()
 label('vname_unused');hl('vunused');jp('vname_copy')
 label('vname_shell');get(NATIVE_ACTIVE);emit(0xb7);jz('vname_romshell');hl('vnative');jp('vname_copy');label('vname_romshell');hl('vshell');jp('vname_copy')
 label('vname_copy');emit(0x06,11);get(DID);cp(PSINFO);jnz('vname_loop');emit(0x06,PS_NAME)
 label('vname_loop');emit(0x2a,0xb7);jz('vname_pad');emit(0xc5,0xe5);call('vchar');emit(0xe1,0xc1,0x05);jnz('vname_loop');ret()
 label('vname_pad');emit(0xc5);ld(32);call('vchar');emit(0xc1,0x05);jnz('vname_pad');ret()
 # Append NUL strings and characters to bounded CACHE. Each producer has static max <255 bytes.
 label('vappend');get(VOUT);emit(0x5f);get(VOUT+1);emit(0x57);call('copyz');emit(0x1b,0x7b);put(VOUT);emit(0x7a);put(VOUT+1);ret()
 label('vchar');emit(0x47);get(VOUT);emit(0x6f);get(VOUT+1);emit(0x67,0x70,0x23,0x7d);put(VOUT);emit(0x7c);put(VOUT+1);ret()
 label('vfinish');get(VOUT);emit(0x6f);get(VOUT+1);emit(0x67);zero();emit(0x77,0x7d,0xd6,CACHE&255);put(DLEN);hl(CACHE);ret()
 for n,s in {
 'vcpu_text':'CPU: SM83\nModel: CGB\nClock: 4194304 Hz\n',
 'vmem_text':'WRAM: 32 KiB\nSRAM: ', 'vmem_blocks':' KiB\nBlocks: ', 'vmem_used':'\nUsed: ',
 'vfree_text':'\nFree: ',
 'vrecords_text':'\nRecords: 00112\nR used: ',
 'vbanks_text':'Banks: ','vbank_chars':'.KCDXHTSR','vowner_text':'\nB5 owner: ',
 'vrom_text':f'ROM: {ROM_SIZE//1024:05d} KiB\nBanks: {ROM_SIZE//16384:05d}\nMapper: MBC5\nRAM banks: ',
 'vsched_text':'Timer: 64 Hz\nGroup: ',
 'von':'active  \n','voff':'inactive\n','vidle':'Idle ticks: ',
 'vps_text':'PID PPID S B NAME\n','vps_outside':' R 1 ','vpid_text':'PID: ','vstate_text':'\nState: ','vname_text':'\nName: ','vticks_text':'\nTicks: ','vturns_text':'\nTurns: ',
 'vunused':'-','vshell':'shell','vnative':'native',

 }.items():string(n,s)


def build_virtualfs_service(g):
 globals().update(g)
 VPID=0xc6d4; VSTATE=0xc6d5; VNUM=0xc6d7
 string('vstates','XNSBW---L-BB')
 # VPID = descriptor (255 = none). Z marks an exit still owed to its parent.
 label('service_vpid_state');get(GROUP_ACTIVE);emit(0xb7);jz('vstate_outside');get(VPID);cp(T.NDESC);jnc('vstate_unused')
 T.at(emit,T.FLAGS);emit(0x7e,0xe6,T.F_USED);jz('vstate_unused')
 get(CURRENT_PID);emit(0x3d,0x47);get(VPID);emit(0xb8);jz('vstate_running')
 get(VPID);T.at(emit,T.STATE);emit(0x7e,0xb7);jnz('vstate_lookup');get(VPID);T.at(emit,T.FLAGS);emit(0x7e,0xe6,T.F_OWNED);jz('vstate_lookup_zero')
 ld(90);put(VSTATE);ret()
 label('vstate_lookup_zero');zero()
 label('vstate_lookup');cp(T.S_SUSPENDED);jc('vstate_index');ld(84);put(VSTATE);ret()  # T: suspended
 label('vstate_index');emit(0x5f,0x16,0);hl('vstates');emit(0x19,0x7e);put(VSTATE);ret()
 label('vstate_outside');get(VNUM);cp(1);jz('vstate_running')
 label('vstate_unused');ld(45);put(VSTATE);ret()
 label('vstate_running');ld(82);put(VSTATE);ret()
 # Coherent 16-bit read of TICK/TURN[VPID] across timer rollover, without
 # changing interrupt policy: re-read the low byte if the high byte moved.
 for kind,arr in [('ticks',T.TICK),('turns',T.TURN)]:
  label('service_vpid_'+kind);get(GROUP_ACTIVE);emit(0xb7);jz('vvalue_zero');get(VSTATE);cp(45);jz('vvalue_zero');get(VPID);T.at2(emit,arr);jp('vword_indexed')
 label('vword_indexed');emit(0x23,0x46,0x2b,0x5e,0x23,0x7e,0xb8);jz('vword_same');emit(0x2b,0x5e,0x23,0x7e)
 label('vword_same');emit(0x67,0x6b);ret()
 label('vvalue_zero');hl(0);ret()
 # 5-digit unsigned decimal, fixed width so chunked read offsets remain meaningful.
 label('service_vnumber')
 for n in (10000,1000,100,10,1):
  de(n);emit(0x06,48)
  label('vdigit_'+str(n));call('vservice_cmp16');jc('vdigit_done_'+str(n));emit(0x7d,0x93,0x6f,0x7c,0x9a,0x67,0x04);jp('vdigit_'+str(n))
  label('vdigit_done_'+str(n));emit(0xe5,0x78);call('vchar');emit(0xe1)
 ret()
 label('vservice_cmp16');emit(0x7c,0xba,0xc0,0x7d,0xbb);ret()
 # HL unsigned decimal without leading zeros (process listings).
 label('vnumber_short');emit(0x0e,0)
 for n in (10000,1000,100,10):
  de(n);emit(0x06,48)
  label('vshort_'+str(n));call('vservice_cmp16');jc('vshort_done_'+str(n));emit(0x7d,0x93,0x6f,0x7c,0x9a,0x67,0x04);jp('vshort_'+str(n))
  label('vshort_done_'+str(n));emit(0x78);cp(48);jnz('vshort_emit_'+str(n));emit(0x79,0xb7);jz('vshort_skip_'+str(n))
  label('vshort_emit_'+str(n));emit(0x0e,1,0xe5,0xc5,0x78);call('vchar');emit(0xc1,0xe1)
  label('vshort_skip_'+str(n))
 emit(0x7d,0xc6,48);jp('vchar')
