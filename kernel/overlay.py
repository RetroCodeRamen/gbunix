"""Ordinary overlay namespace flags and bounded metadata redo (A8).
BF80..BFFE for indices 0..126; BDD6..BDFE for indices 127 onward: 0 normal, 1 hidden, 2 force original legacy bytes.
No name or payload is duplicated for a factory-only deletion.
"""
MARK=0xbe05
RID=0xbe06    # ordinary record or ROOT
BASE=0xbe07   # factory file ID or ROOT
HEAD=0xbe08   # chain to reclaim
ACTION=0xbe09 # 1 unlink, 2 restore
FIRST=0xbe0a
SUM=0xbe0b
CM=0xc0a0; CF=0xc0a1; CI=0xc0a2; CH=0xc0a3; CL=0xc0a4; CN=0xc0a5; LL=0xc0a6; LH=0xc0a7; CS=0xc0a8; RS=0xc0a9; RB=0xc0aa
NEWNAME=0xbe0c
DIRMAP=0xbdd0
FLAG_SPILL=DIRMAP+6
FLAG_DIRECT=127

def build_overlay_fixed(g):
 globals().update(g)
 assert TOTAL-N<=FLAG_DIRECT+0xbdff-FLAG_SPILL
 # A=immutable ID. A is not a directory alias. Preserve BC/DE.
 label('overlay_addr');emit(0xd6,N);cp(FLAG_DIRECT);jnc('overlay_addr_spill')
 emit(0xf6,0x80,0x6f,0x26,0xbf);ret()
 label('overlay_addr_spill');emit(0xd6,FLAG_DIRECT,0xc6,FLAG_SPILL&255,0x6f,0x26,FLAG_SPILL>>8);ret()
 label('overlay_flag');call('overlay_addr');emit(0x7e);ret()
 # SRAM binding record retains the original directory ID for all children.
 label('dir_binding');emit(0xd6,BIN,0xc6,DIRMAP&255,0x6f,0x26,DIRMAP>>8,0x7e,0xb7);ret()
 label('ordinary_dir_record');emit(0xc5,0xf5);call('dir_binding');emit(0xb7);jz('ordinary_dir_base');cp(N+1);jnc('ordinary_dir_base');emit(0x3d,0x47,0xf1,0x78,0xc1);jp('record');label('ordinary_dir_base');emit(0xf1,0xc1);jp('legacy_record')
 label('binding_id');emit(0xf5);call('record');emit(0x19,0x23,0x7e);cp(2);jnz('binding_original');emit(0xf1,0xf5);call('record');de(12);emit(0x19,0x7e,0xb7);jz('binding_original');emit(0x47,0xf1,0x78);ret();label('binding_original');emit(0xf1);ret()
 label('lookup_flag');jnz('lookup_flag_visible');emit(0xf1);ld(ROOT);ret();label('lookup_flag_visible');emit(0xf1);ret()
 # Ordinary factory file eligibility (A=id; PARENT is actual traversal).
 label('overlay_eligible');cp(N);jc('overlay_no');cp(VSTART);jc('overlay_type');cp(FSTART);jc('overlay_no');cp(TOTAL);jnc('overlay_no')
 label('overlay_type');emit(0x47);call('writable_parent');jc('overlay_no');emit(0x78)
 call('type');cp(1);jnz('overlay_no');zero();ret()
 label('overlay_no');emit(0x37);ret()

 # A=resolved immutable file, CM=0 preserve or 1 truncate. Open one
 # source descriptor; prepare a record whose first name byte stays zero.
 label('copyup');put(TARGET);put(CS);call('overlay_eligible');jc('syserr')
 get(0xbe05);emit(0xb7);jnz('syserr');call('freefile');jc('syserr');put(CI)
 get(TARGET);call('openindex');jc('syserr');put(CF)
 zero();put(CH);put(CL);put(LL);put(LH)
 get(CM);cp(1);jz('copyup_inline')
 # Read the immutable snapshot into two 252-byte pieces. No published
 # directory or allocation flags are touched while preparing new blocks.
 label('copyup_read');get(CF);emit(0x47,0x0e,252);hl(IOBUF);call('sys_read');jc('copyup_fail');put(LL);zero();put(LH);get(LL);cp(252);jnz('copyup_length')
 get(CF);emit(0x47,0x0e,252);hl(IOBUF+252);call('sys_read');jc('copyup_fail');emit(0xc6,252);put(LL);ld(0);emit(0x8f);put(LH)
 label('copyup_length');get(LH);emit(0xb7);jnz('copyup_block');get(LL);cp(48);jnc('copyup_block');get(CH);emit(0xb7);jz('copyup_inline');get(LL);emit(0xb7);jz('copyup_record')
 label('copyup_block');get(CL);emit(0x3c,0x47)
 label('copyup_scan');get(CAPEND);emit(0xb8);jz('copyup_fail');emit(0x78,0xc5);call('mapaddr');emit(0xc1,0x7e,0xb7);jz('copyup_found');emit(0x04);jp('copyup_scan')
 label('copyup_found');emit(0x78);put(CN);put(SLOT)
 # CACHE <- IOBUF; saveblock writes data/checksum while map bit is clear.
 call('copyup_cache');call('txn_saveblock')
 get(CL);emit(0xb7);jz('copyup_first');put(0xcb41);get(CN);call('chain_setnext');jp('copyup_linked')
 label('copyup_first');get(CN);put(CH)
 label('copyup_linked');get(CN);put(CL);get(LH);cp(1);jnz('copyup_record');get(LL);cp(248);jz('copyup_read');jp('copyup_record')
 label('copyup_inline');call('copyup_cache');get(CI);put(DID);call('inline_save')
 label('copyup_record');get(CI);call('record');emit(0x23,0x54,0x5d);hl(NAME+1);emit(0x06,11);call('copyup_copy8')
 get(CI);call('record');de(12);emit(0x19);get(CH);emit(0x77)
 get(CI);call('record');emit(0x19);get(PARENT);emit(0x22,0x36,1)
 # Source still pinned. A8 only publishes new allocations and first name
 # byte; incomplete preparation before marker is invisible on reboot.
 get(CI);put(RID);ld(ROOT);put(BASE);get(CH);put(HEAD);ld(3);put(ACTION);get(CM);cp(2);jnz('copyup_publish');get(CS);put(BASE);ld(4);put(ACTION)
 label('copyup_publish');get(NAME);put(FIRST)
 call('overlay_commit');jc('copyup_fail')
 get(CF);emit(0x47);call('fdget');emit(0x36,1,0x23);get(CI);emit(0x22);zero();emit(0x22,0x77);get(CF);emit(0xb7);ret()
 label('copyup_fail');get(CF);emit(0x47);call('sys_close');jp('syserr')
 label('copyup_cache');get(LL);put(DLEN);emit(0x4f);get(LH);put(DLENHI);emit(0x47,0x78,0xb1,0xc8);hl(IOBUF);de(CACHE)
 label('copyup_copy16');emit(0x2a,0x12,0x13,0x0b,0x78,0xb1);jnz('copyup_copy16');ret()
 label('copyup_copy8');emit(0x2a,0x12,0x13,0x05);jnz('copyup_copy8');ret()

def build_overlay(g):
 globals().update(g)
 label('sd_unlink');ld(1);jp('overlay_sd')
 label('sd_restore');ld(2)
 label('overlay_sd');emit(0xf5);call('mutation_guard');jc('overlay_guard_fail');emit(0xf1);put(ACTION);emit(0xf8,2,0x2a,0x66,0x6f);call('overlay_path');jp('sd_result')
 label('overlay_guard_fail');emit(0xf1);jp('sd_fail')
 # HL=path, ACTION=1 or 2 (guard already executed).
 label('overlay_path');call('resolve');jc('overlay_missing');cp(ROOT);jz('syserr');put(RID);call('type');cp(2);jz('restore_dir_current');cp(1);jnz('syserr')
 get(RID);cp(N);jc('overlay_resolved');ld(ROOT);put(RID);jp('overlay_resolved')
 label('overlay_missing');get(ACTION);cp(2);jnz('syserr');get(TMP);cp(1);jnz('syserr');ld(ROOT);put(RID)
 label('overlay_resolved');call('writable_parent');jc('syserr')
 call('lookup_base');put(BASE);cp(ROOT);jz('overlay_no_base');cp(USRBIN+1);jc('restore_dir_missing')
 call('overlay_eligible');jc('syserr');jp('overlay_validate')
 label('overlay_no_base');get(ACTION);cp(2);jz('syserr');get(RID);cp(ROOT);jz('syserr')
 label('overlay_validate');zero();put(HEAD);get(RID);cp(ROOT);jz('overlay_commit_normal')
 call('pub_validate');jc('syserr');get(0xcb36);put(HEAD)
 label('overlay_commit_normal');zero();put(FIRST)
 label('overlay_commit');call('overlay_sum');put(SUM);ld(0xa8);put(MARK);call('overlay_replay');get(JFAULT);emit(0xb7);jnz('syserr');zero();ret()
 label('overlay_sum');hl(RID);emit(0x06,5);zero();label('overlay_sum_loop');emit(0x86,0x23,0x05);jnz('overlay_sum_loop');emit(0x47);get(ACTION);cp(5);jc('overlay_sum_end');cp(7);jnc('overlay_sum_end');emit(0x78);hl(NEWNAME);emit(0x06,12);label('overlay_name_sum');emit(0x86,0x23,0x05);jnz('overlay_name_sum');ret();label('overlay_sum_end');emit(0x78);ret()
 label('overlay_replay');call('overlay_sum');emit(0x47);get(SUM);emit(0xb8);jnz('pub_fault')
 get(ACTION);cp(3);jz('overlay_new_record');cp(4);jz('overlay_new_record');cp(5);jz('overlay_rename_replay');cp(6);jz('overlay_rename_replay');cp(7);jz('restore_dir_replay');cp(8);jz('overlay_trunc_replay');cp(9);jz('rmdir_replay');cp(1);jz('overlay_action_ok');cp(2);jnz('pub_fault')
 label('overlay_action_ok');get(HEAD);call('capcheck');jnc('pub_fault')
 get(RID);cp(ROOT);jz('overlay_rid_ok');cp(N);jnc('pub_fault');call('type');cp(1);jnz('pub_fault')
 label('overlay_rid_ok');get(BASE);cp(ROOT);jz('overlay_clear_record');cp(N);jc('pub_fault');cp(TOTAL);jnc('pub_fault');cp(VSTART);jc('overlay_apply_flag');cp(FSTART);jc('pub_fault')
 label('overlay_apply_flag');call('overlay_addr');get(ACTION);emit(0x77)
 label('overlay_clear_record');get(RID);cp(ROOT);jz('overlay_finish');call('record');zero();emit(0x77);get(HEAD);call('chain_free')
 label('overlay_finish');zero();put(MARK);ret()

 label('restore_dir_current');get(ACTION);cp(2);jnz('syserr');get(RID);cp(BIN);jc('syserr');cp(USRBIN+1);jnc('syserr');jp('restore_dir')
 label('restore_dir_missing');get(ACTION);cp(2);jnz('syserr');get(RID);cp(ROOT);jnz('syserr');get(BASE)
 label('restore_dir');put(BASE);call('dir_binding');emit(0xb7);jz('restore_dir_done');cp(N+1);jnc('syserr');emit(0x3d);put(RID)
 # Original name may have been reused after rename. Never overwrite it.
 get(BASE);call('legacy_record');emit(0xe5,0x19,0x7e);put(PARENT);emit(0xe1);de(NAME);call('copyz')
 call('lookup_sram');cp(ROOT);jz('restore_dir_commit');emit(0x47);get(RID);emit(0xb8);jnz('syserr')
 label('restore_dir_commit');ld(7);put(ACTION);zero();put(HEAD);put(FIRST);jp('overlay_commit')
 label('restore_dir_done');get(BASE);call('overlay_addr');zero();emit(0x77);ret()
 label('restore_dir_replay');get(BASE);cp(BIN);jc('pub_fault');cp(USRBIN+1);jnc('pub_fault');get(RID);cp(N);jnc('pub_fault');call('type');cp(2);jnz('pub_fault')
 get(RID);call('record');de(12);emit(0x19,0x46);get(BASE);emit(0xb8);jnz('pub_fault')
 get(BASE);call('dir_binding');zero();emit(0x77);get(BASE);call('overlay_addr');zero();emit(0x77);jp('overlay_clear_record')

def build_overlay_replay(g):
 globals().update(g)
 label('overlay_new_record');get(RID);cp(N);jnc('pub_fault');call('type');cp(1);jnz('pub_fault')
 get(HEAD);call('capcheck');jnc('pub_fault');get(RID);call('record');de(12);emit(0x19,0x46);get(HEAD);emit(0xb8);jnz('pub_fault')
 get(FIRST);cp(33);jc('pub_fault');cp(127);jnc('pub_fault');cp(47);jz('pub_fault')
 get(HEAD);call('chain_mark');get(RID);call('pub_validate');jc('pub_fault')
 get(RID);call('record');get(FIRST);emit(0x77);get(ACTION);cp(4);jnz('overlay_finish');jp('overlay_rename_mask')
 # Writable-open selects preserve or atomic truncate mode.
 label('sd_openwrite');emit(0xf8,4,0x2a,0x47,0x7e,0xb7);jnz('sd_fail');emit(0x78);cp(2);jnc('sd_fail');put(CM)
 emit(0xf8,2,0x2a,0x66,0x6f);call('sys_create_mode');jp('sd_result')

 # First-shadow short replacement uses the existing A6 whole-file redo.
 # For compare-and-swap read one extra byte; never compare a truncated base.
 label('replace_factory');put(TARGET);call('overlay_eligible');jc('sd_fail')
 zero();put(0xcb36);put(0xcb40)
 emit(0xf8,11,0x7e);cp(255);jz('replace_factory_ready')
 label('replace_factory_compare');get(TARGET);call('openindex');jc('sd_fail');put(CF)
 emit(0x47,0x0e,225);hl(IOBUF);call('sys_read');jc('replace_factory_bad');put(LL)
 get(CF);emit(0x47);call('sys_close')
 zero();put(LH);call('copyup_cache');get(LL);put(0xcb32);zero();put(0xcb33);put(0xcb36);put(0xcb40)
 label('replace_factory_ready');call('freefile');jc('sd_fail');put(DID);ld(1);jp('replace_run')
 label('replace_factory_bad');get(CF);emit(0x47);call('sys_close');jp('sd_fail')

 # A5/A6/A7 retain existing redo layouts. A8 action 5 renames a RAM
 # record; action 6 publishes/updates a stable-identity directory binding.
 label('overlay_rename_replay');get(RID);cp(N);jnc('pub_fault');call('type');cp(1);jz('rename_replay_valid');cp(2);jnz('pub_fault')
 label('rename_replay_valid');get(ACTION);cp(6);jnz('rename_replay_copy');get(BASE);cp(BIN);jc('pub_fault');cp(USRBIN+1);jnc('pub_fault')
 label('rename_replay_copy');get(RID);call('record');emit(0x54,0x5d);hl(NEWNAME);emit(0x06,12);call('copyup_copy8')
 get(ACTION);cp(6);jnz('overlay_rename_mask');get(BASE);call('dir_binding');get(RID);emit(0x3c,0x77);get(BASE);call('overlay_addr');ld(3);emit(0x77);jp('overlay_finish')
 label('overlay_rename_mask');get(BASE);cp(ROOT);jz('overlay_finish');cp(N);jc('pub_fault');cp(TOTAL);jnc('pub_fault');call('overlay_addr');ld(1);emit(0x77);jp('overlay_finish')

def build_rename(g):
 globals().update(g)
 # HL=source path, DE=single destination component in same parent.
 label('sd_rename');emit(0xf8,2,0x2a,0x5f,0x2a,0x57,0x2a,0x66,0x6f,0xe5,0x62,0x6b,0xd1)
 call('overlay_rename');jp('sd_result')
 label('overlay_rename');emit(0xe5,0xd5);call('mutation_guard');jc('rename_bad_stack');emit(0xd1,0xe1,0xd5);call('resolve');jc('rename_bad');cp(ROOT);jz('rename_bad');put(RS)
 call('writable_parent');jc('rename_bad')
 get(RS);call('parentof');put(PARENT);get(RS);call('record');de(NAME);call('copyz');get(RS);cp(4);jz('rename_bad');cp(N);jc('rename_source_base');cp(BIN);jc('rename_bad');cp(USRBIN+1);jc('rename_base_dir');call('overlay_eligible');jc('rename_bad');jp('rename_source_base')
 label('rename_base_dir');get(RS);put(RB);jp('rename_get_name')
 label('rename_source_base');call('lookup_base');put(RB)
 label('rename_get_name');emit(0xe1);de(NAME);emit(0x06,0)
 label('rename_name_loop');emit(0x2a,0xb7);jz('rename_name_end');cp(33);jc('syserr');cp(127);jnc('syserr');cp(47);jz('syserr');emit(0x12,0x13,0x04,0x78);cp(12);jnc('syserr');jp('rename_name_loop')
 label('rename_name_end');emit(0x78,0xb7);jz('syserr');zero();emit(0x12);hl(NAME);de('dot');call('strcmp');jz('syserr');hl(NAME);de('dotdot');call('strcmp');jz('syserr');call('lookup');cp(ROOT);jnz('syserr')
 get(RS);cp(N);jc('rename_ram');cp(USRBIN+1);jc('rename_dir')
 ld(2);put(CM);get(RS);call('copyup');jc('syserr');emit(0x47);jp('sys_close')
 label('rename_ram');call('type');cp(1);jnz('rename_ram_dir');get(RS);call('pub_validate');jc('syserr');jp('rename_ram_ready')
 label('rename_ram_dir');cp(2);jnz('syserr')
 label('rename_ram_ready');get(RS);put(RID);ld(5);jp('rename_prepare')
 label('rename_dir');get(RS);call('dir_binding');emit(0xb7);jz('rename_dir_new');emit(0x3d);put(RID);jp('rename_dir_ready')

def build_rename_tail(g):
 globals().update(g)
 label('rename_dir_new');call('freefile');jc('syserr');put(RID);call('record');de(12);emit(0x19);get(RS);emit(0x77);get(RID);call('record');emit(0x19);get(PARENT);emit(0x22,0x36,2)
 label('rename_dir_ready');ld(6)
 label('rename_prepare');put(ACTION);get(RB);put(BASE);zero();put(HEAD);put(FIRST)
 hl(NAME);de(NEWNAME);emit(0x06,12);label('rename_journal_name');emit(0x7e,0x12,0x13,0xb7);jz('rename_journal_pad');emit(0x23);label('rename_journal_pad');emit(0x05);jnz('rename_journal_name');jp('overlay_commit')
 label('rename_bad_stack');emit(0xd1);label('rename_bad');emit(0xe1);jp('syserr')

def build_truncate(g):
 globals().update(g)
 # B=fd, validate the old chain before committing an empty inline record.
 label('overlay_truncate');emit(0x78);put(CF);get(JFAULT);emit(0xb7);jnz('syserr');get(MARK);emit(0xb7);jnz('syserr');call('fdget');jc('syserr');emit(0x23,0x7e);cp(N);jnc('syserr');put(RID);call('pub_validate');jc('syserr');get(0xcb36);put(HEAD);ld(ROOT);put(BASE);ld(8);put(ACTION);zero();put(FIRST)
 call('overlay_commit');jc('syserr');get(CF);emit(0x47);call('fdget');emit(0x23,0x23);zero();emit(0x22,0x77);ret()
 label('overlay_trunc_replay');get(RID);cp(N);jnc('pub_fault');call('type');cp(1);jnz('pub_fault');get(HEAD);call('capcheck');jnc('pub_fault')
 get(RID);call('record');de(12);emit(0x19);zero();emit(0x22,0x22,0x77);get(HEAD);call('chain_free');jp('overlay_finish')

def build_rmdir(g):
 globals().update(g)
 from kernel.state import GROUP_ACTIVE,CURRENT_PID
 from kernel import proctable as T
 # Only an empty effective directory, not root/home/live virtual mounts.
 # Protect the active CWD, monitor return CWD and each live saved CWD.
 label('sd_rmdir');emit(0xf8,2,0x2a,0x66,0x6f);call('overlay_rmdir');jp('sd_result')
 # Shared kernel/monitor path; HL=path. Carry with A=reason on failure.
 label('overlay_rmdir');emit(0xe5);call('mutation_guard');emit(0xe1);jc('rmdir_busy');get(JFAULT);emit(0xb7);jnz('syserr');get(MARK);emit(0xb7);jnz('syserr')
 call('resolve');jc('rmdir_missing');cp(ROOT);jz('rmdir_busy');cp(4);jz('rmdir_busy');cp(USRBIN+1);jnc('syserr');put(RS)
 call('type');cp(2);jnz('rmdir_notdir');get(RS);emit(0x47);get(CWD);emit(0xb8);jz('rmdir_busy')
 get(GROUP_ACTIVE);emit(0xb7);jz('rmdir_scan');get(0xc684);emit(0xb8);jz('rmdir_busy')
 # mutation_guard already excludes background, pipes, non-owner and
 # active descriptors. Cooperative peers cannot change CWD during this
 # bounded scan. Refuse unstarted peers (prelinked CWD not initialized).
 emit(0xf3);ldhget(0x70);emit(0xf5);ld(6);ldhput(0x70)
 emit(0x0e,0)
 label('rmdir_desc_loop');get(CURRENT_PID);emit(0x3d,0xb9);jz('rmdir_desc_next')
 emit(0x79);T.at(emit,T.STATE);emit(0x7e,0xb7);jz('rmdir_desc_next');cp(T.S_NEW);jz('rmdir_group_busy');cp(T.S_STAGED);jz('rmdir_group_busy')
 emit(0x79);T.at(emit,T.CWDS);emit(0x7e,0xb8);jz('rmdir_group_busy')
 label('rmdir_desc_next');emit(0x0c,0x79);cp(T.NDESC);jc('rmdir_desc_loop')
 emit(0xf1);ldhput(0x70);emit(0xfb);jp('rmdir_scan')
 label('rmdir_group_busy');emit(0xf1);ldhput(0x70);emit(0xfb);jp('rmdir_busy')
 label('rmdir_scan');get(RS);put(PARENT);zero();put(IDX);ld(255);put(COUNT);call('lsloop');jnc('rmdir_nonempty')
 ld(ROOT);put(BASE);get(RS);cp(N);jc('rmdir_prepare')
 put(BASE);call('dir_binding');emit(0xb7);jz('rmdir_nobind');emit(0x3d);jp('rmdir_prepare')
 label('rmdir_nobind');ld(ROOT)
 label('rmdir_prepare');put(RID);ld(9);put(ACTION);zero();put(HEAD);put(FIRST);jp('overlay_commit')
 for name,code in [('missing',1),('busy',2),('notdir',3),('nonempty',4)]:
  label('rmdir_'+name);ld(code);emit(0x37);ret()
 label('rmdir_replay');get(RID);cp(ROOT);jz('rmdir_base');cp(N);jnc('pub_fault');call('type');cp(2);jnz('pub_fault')
 label('rmdir_base');get(BASE);cp(ROOT);jz('overlay_clear_record');cp(BIN);jc('pub_fault');cp(USRBIN+1);jnc('pub_fault');call('dir_binding');zero();emit(0x77);get(BASE);call('overlay_addr');ld(1);emit(0x77);jp('overlay_clear_record')
