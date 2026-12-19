"""Live, bounded virtual text files and null/zero character devices."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, NATIVE_ACTIVE
from kernel.processes import SLOTS,USED,IDLE,path
def build_virtualfs(g):
 globals().update(g)
 # Fixed scratch formerly used by row palettes, separate from task metadata.
 VOUT=0xc6d2; VPID=0xc6d4; VSTATE=0xc6d5; VBANK=0xc6d6; VNUM=0xc6d7; VBLOCK=0xc6d9
 def append(n):hl(n);call('vappend')
 def char(n):ld(n);call('vchar')
 def number(n):hl(n);call('vnumber')
 def wordval(addr):
  # Coherent read across timer rollover, without changing interrupt policy.
  get(addr+1);emit(0x47);get(addr);emit(0x6f);get(addr+1);emit(0xb8);jz('vword_'+hex(addr)[2:]);get(addr);emit(0x6f);get(addr+1)
  label('vword_'+hex(addr)[2:]);emit(0x67)
 label('vinit');zero();put(SLOT);put(DLENHI);hl(CACHE);emit(0x7d);put(VOUT);emit(0x7c);put(VOUT+1);ret()
 label('virtual_data');call('vinit');get(DID)
 for ident,n in [(DEVNULL,'vfinish'),(DEVZERO,'vfinish'),(CPUINFO,'vcpu'),(MEMINFO,'vmem'),(SCHEDINFO,'vsched'),(PSINFO,'vps'),(ROMINFO,'vrom')]:cp(ident);jz(n)
 for i,ident in enumerate(STATUS_IDS):cp(ident);jz('vstatus_'+str(i+1))
 jp('vfinish')
 label('vcpu');append('vcpu_text');jp('vfinish')
 label('vrom');append('vrom_text');get(CAPBANKS);emit(0x6f,0x26,0);call('vnumber');char(10);jp('vfinish')
 label('vmem');append('vmem_text');get(CAPBANKS);emit(0x6f,0x26,0,0x29,0x29,0x29);call('vnumber');append('vmem_blocks');get(CAPEND);emit(0x3d,0x6f,0x26,0);call('vnumber');append('vmem_used');zero();put(0x4000);hl(MAP);get(CAPEND);emit(0x3d,0x47,0x0e,0);jz('vmem_counted')
 label('vmem_count');emit(0x2a,0xb7);jz('vmem_next');emit(0x0c)
 label('vmem_next');emit(0x05);jnz('vmem_count');label('vmem_counted');emit(0x79);put(VBLOCK);emit(0x6f,0x26,0);call('vnumber');append('vfree_text');get(VBLOCK);emit(0x47);get(CAPEND);emit(0x3d,0x90,0x6f,0x26,0);call('vnumber');append('vrecords_text');hl(REC);de(64);emit(0x06,N,0x0e,0)
 label('vrecord_count');emit(0x7e,0xb7);jz('vrecord_next');emit(0x0c)
 label('vrecord_next');emit(0x19,0x05);jnz('vrecord_count');emit(0x69,0x26,0);call('vnumber');char(10);label('vbank_report');append('vbanks_text');zero();put(VNUM)
 label('vbank_loop');get(VNUM);call('resource_role');emit(0x5f,0x16,0);hl('vbank_chars');emit(0x19,0x7e);call('vchar');get(VNUM);emit(0x3c);put(VNUM);cp(8);jc('vbank_loop')
 append('vowner_text');call('resource_owner');emit(0xc6,48);call('vchar');char(10);jp('vfinish')
 label('vsched');append('vsched_text');get(GROUP_ACTIVE);emit(0xb7);jz('vsched_off');append('von');append('vidle');wordval(IDLE);call('vnumber');char(10);jp('vfinish')
 label('vsched_off');append('voff');append('vidle');hl(0);call('vnumber');char(10);jp('vfinish')
 label('vps');append('vps_text')
 for i in range(1,5):
  ld(i);put(VPID);call('vpid_state');get(VPID);emit(0xc6,48);call('vchar');char(32);get(VSTATE);call('vchar');char(32);call('vpid_name');char(10)
 jp('vfinish')
 for i in range(1,5):
  label('vstatus_'+str(i));ld(i);put(VPID);jp('vstatus')
 label('vstatus');call('vpid_state');append('vpid_text');get(VPID);emit(0xc6,48);call('vchar');append('vstate_text');get(VSTATE);call('vchar');append('vname_text');call('vpid_name');append('vticks_text');call('vpid_ticks');call('vnumber');append('vturns_text');call('vpid_turns');call('vnumber');char(10);jp('vfinish')
 # Names are 11-byte fixed fields; use actual basename from the saved path.
 label('vpid_name');get(VSTATE);cp(45);jz('vname_unused');get(GROUP_ACTIVE);emit(0xb7);jz('vname_shell')
 ldhget(0x70);emit(0xe6,7);put(VBANK);ld(6);ldhput(0x70);get(VPID);emit(0x3d);hl(path(0));de(38);emit(0xb7);jz('vname_scan')
 label('vname_addr');emit(0x19,0x3d);jnz('vname_addr')
 label('vname_scan');emit(0x54,0x5d)
 label('vname_scanloop');emit(0x2a,0xb7);jz('vname_found');cp(47);jnz('vname_scanloop');emit(0x54,0x5d);jp('vname_scanloop')
 label('vname_found');emit(0x62,0x6b);call('vname_copy');get(VBANK);ldhput(0x70);ret()
 label('vname_unused');hl('vunused');jp('vname_copy')
 label('vname_shell');get(NATIVE_ACTIVE);emit(0xb7);jz('vname_romshell');hl('vnative');jp('vname_copy');label('vname_romshell');hl('vshell');jp('vname_copy')
 label('vname_copy');emit(0x06,11)
 label('vname_loop');emit(0x2a,0xb7);jz('vname_pad');emit(0xc5,0xe5);call('vchar');emit(0xe1,0xc1,0x05);jnz('vname_loop');ret()
 label('vname_pad');emit(0xc5);ld(32);call('vchar');emit(0xc1,0x05);jnz('vname_pad');ret()
 # Append NUL strings and characters to bounded CACHE. Each producer has static max <255 bytes.
 label('vappend');get(VOUT);emit(0x5f);get(VOUT+1);emit(0x57);call('copyz');emit(0x1b,0x7b);put(VOUT);emit(0x7a);put(VOUT+1);ret()
 label('vchar');emit(0x47);get(VOUT);emit(0x6f);get(VOUT+1);emit(0x67,0x70,0x23,0x7d);put(VOUT);emit(0x7c);put(VOUT+1);ret()
 label('vfinish');get(VOUT);emit(0x6f);get(VOUT+1);emit(0x67);zero();emit(0x77,0x7d,0xd6,CACHE&255);put(DLEN);hl(CACHE);ret()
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
 for n,s in {
 'vcpu_text':'CPU: SM83\nModel: CGB\nClock: 4194304 Hz\n',
 'vmem_text':'WRAM: 32 KiB\nSRAM: ', 'vmem_blocks':' KiB\nBlocks: ', 'vmem_used':'\nUsed: ',
 'vfree_text':'\nFree: ',
 'vrecords_text':'\nRecords: 00112\nR used: ',
 'vbanks_text':'Banks: ','vbank_chars':'.KCDXHTSR','vowner_text':'\nB5 owner: ',
 'vrom_text':f'ROM: {ROM_SIZE//1024:05d} KiB\nBanks: {ROM_SIZE//16384:05d}\nMapper: MBC5\nRAM banks: ',
 'vsched_text':'Timer: 64 Hz\nGroup: ',
 'von':'active  \n','voff':'inactive\n','vidle':'Idle ticks: ',
 'vps_text':'PID S NAME\n','vpid_text':'PID: ','vstate_text':'\nState: ','vname_text':'\nName: ','vticks_text':'\nTicks: ','vturns_text':'\nTurns: ',
 'vunused':'-','vshell':'shell','vnative':'native',
 'zero_msg':'Infinite device.\nUse bounded read.'
 }.items():string(n,s)


def build_virtualfs_service(g):
 globals().update(g)
 VPID=0xc6d4; VSTATE=0xc6d5
 def wordval(addr):
  # Coherent read across timer rollover, without changing interrupt policy.
  get(addr+1);emit(0x47);get(addr);emit(0x6f);get(addr+1);emit(0xb8);jz('vword_'+hex(addr)[2:]);get(addr);emit(0x6f);get(addr+1)
  label('vword_'+hex(addr)[2:]);emit(0x67)
 string('vstates','XNSBWWWWL?BB')
 label('service_vpid_state');get(GROUP_ACTIVE);emit(0xb7);jz('vstate_outside');get(VPID)
 for i,(state,*_) in enumerate(SLOTS,1):cp(i);jz('vstate_'+str(i))
 jp('vstate_unused')
 for i,(state,*_) in enumerate(SLOTS,1):
  label('vstate_'+str(i));get(USED);emit(0xe6,1<<(i-1));jz('vstate_unused')
  get(CURRENT_PID);cp(i);jz('vstate_running')
  get(state);emit(0x5f,0x16,0);hl('vstates');emit(0x19,0x7e);put(VSTATE);ret()
 label('vstate_outside');get(VPID);cp(1);jz('vstate_running')
 label('vstate_unused');ld(45);put(VSTATE);ret()
 label('vstate_running');ld(82);put(VSTATE);ret()
 for kind,idx in [('ticks',6),('turns',5)]:
  label('service_vpid_'+kind);get(GROUP_ACTIVE);emit(0xb7);jz('vvalue_zero');get(VSTATE);cp(45);jz('vvalue_zero');get(VPID)
  for i,slot in enumerate(SLOTS,1):cp(i);jz('v'+kind+str(i))
  jp('vvalue_zero')
  for i,slot in enumerate(SLOTS,1):
   label('v'+kind+str(i));wordval(slot[idx]);ret()
 label('vvalue_zero');hl(0);ret()
 # 5-digit unsigned decimal, fixed width so chunked read offsets remain meaningful.
 label('service_vnumber')
 for n in (10000,1000,100,10,1):
  de(n);emit(0x06,48)
  label('vdigit_'+str(n));call('vservice_cmp16');jc('vdigit_done_'+str(n));emit(0x7d,0x93,0x6f,0x7c,0x9a,0x67,0x04);jp('vdigit_'+str(n))
  label('vdigit_done_'+str(n));emit(0xe5,0x78);call('vchar');emit(0xe1)
 ret()
 label('vservice_cmp16');emit(0x7c,0xba,0xc0,0x7d,0xbb);ret()
