"""Ordinary block writes: bounded delta redo (AB), staged block link (AC).

Bank zero is selected on entry/return. No yields or ROM/SVBK remapping;
the marker is set only after complete staging and cleared after application.
AB updates only the modified bytes and length/checksum of a reachable block.
AC prepares an unallocated block completely before publishing its allocation
and head/link. The redo body is shared with all other filesystem mutations.
"""
def build_blockredo(g):
 globals().update(g)
 OWNER=0xbe06; BLOCK=0xbe07; PREV=0xbe08
 OFFSET=PREV; NUM=0xbe0a; SIZE=0xbe0b; SUM=0xbe0d; JCHECK=0xbe0e; BYTES=0xbe0f; MARKER=0xbe05
 OFF=0xcb3d; AMT=0xcb3a; END=0xcb3f; DONE=0xcb39; CUR=0xcb41; WORK=0xcb44; HOPS=0xcb38
 def loadword(addr):get(addr);emit(0x6f);get(addr+1);emit(0x67)
 def cacheptr():loadword(OFF);de(CACHE);emit(0x19)
 def bankzero():zero();put(0x4000)
 # AC and AB share the marker; applicable SRAM bank is restored first.
 label('blockredo_clear');bankzero();put(MARKER);ret()
 # Replay validates bounds and ownership before any SRAM write. A block's
 # old length/checksum may already be partly updated, so do not load it.
 label('blockredo_replay');get(NUM);emit(0xb7);jz('pub_fault');cp(225);jnc('pub_fault')
 call('blockredo_sum');emit(0x47);get(JCHECK);emit(0xb8);jnz('pub_fault')
 get(SIZE+1);cp(2);jnc('pub_fault');get(SIZE);emit(0x6f);get(SIZE+1);emit(0x67);de(505);call('cmp16');jnc('pub_fault')
 emit(0xe5);loadword(OFFSET);get(NUM);emit(0x5f,0x16,0,0x19,0xd1);jc('pub_fault');call('cmp16');jc('blockredo_range_ok');jnz('pub_fault')
 label('blockredo_range_ok');get(BLOCK);call('blockredo_valid_id');jc('pub_fault');put(WORK);call('blockredo_reachable');jc('pub_fault')
 get(BLOCK);call('blockredo_owner');jnz('pub_fault')
 get(BLOCK);call('chain_next');emit(0xb7);jz('blockredo_replay_tail');call('capcheck');jnc('pub_fault');get(SIZE+1);cp(1);jnz('pub_fault');get(SIZE);cp(248);jnz('pub_fault')
 label('blockredo_replay_tail')
 for src,dst in ((BLOCK,SLOT),(OFFSET,OFF),(OFFSET+1,OFF+1),(NUM,AMT),(SIZE,DLEN),(SIZE+1,DLENHI),(SUM,CHECK)):
  get(src);put(dst)
 # Restore from raw payload, not potentially torn header length. Check
 # untouched bytes against the staged result checksum before any mutation.
 get(SLOT);call('blockaddr');de(5);emit(0x19);de(CACHE);get(DLENHI);emit(0x47);get(DLEN);emit(0x4f)
 label('blockredo_read_raw');emit(0x2a,0x12,0x13,0x0b,0x78,0xb1);jnz('blockredo_read_raw');bankzero()
 cacheptr();emit(0x54,0x5d);hl(BYTES);get(AMT);emit(0x47)
 label('blockredo_restore');emit(0x2a,0x12,0x13,0x05);jnz('blockredo_restore');call('checkcache');emit(0x47);get(CHECK);emit(0xb8);jnz('pub_fault');jp('blockredo_apply')
 # Stage promotion (all <=255 requested bytes fit with old inline data).
 label('blockredo_promote');call('findfree');jc('syserr');put(SLOT);zero();put(PREV)
 get(END);put(AMT)
 get(OFF);emit(0x6f,0x26,0);get(AMT);emit(0x5f,0x16,0,0x19,0x7d);put(DLEN);emit(0x7c);put(DLENHI);jp('blockredo_new')
 # Append from a full tail. Remaining request is <=255 and fits one block.
 label('blockredo_append');call('findfree');jc('chain_partial');put(SLOT);get(CUR);put(PREV)
 get(DONE);emit(0x47);get(END);emit(0x90);put(AMT);put(DLEN);zero();put(DLENHI);put(OFF);put(OFF+1)
 label('blockredo_new');call('chain_copy_write');call('blockredo_stage_cached');call('chain_progress');jp('chain_finish')
 # Also used for a CRC-validated IR receive into an empty record.
 label('blockredo_stage_cached');call('txn_saveblock')
 get(DID);put(OWNER);get(SLOT);put(BLOCK);call('blockredo_new_sum');put(JCHECK);ld(0xac);put(MARKER)
 jp('blockredo_link')
 label('blockredo_new_sum');get(OWNER);emit(0x47);get(BLOCK);emit(0x80,0x47);get(PREV);emit(0x80);ret()
 # Publish a prepared block. The map is set before the pointer; repeating
 # either store is harmless after an interruption, including a torn pair.
 label('blockredo_link');get(BLOCK);call('mapaddr');emit(0x36,1)
 get(PREV);emit(0xb7);jnz('blockredo_tail_link')
 get(OWNER);call('record');de(12);emit(0x19);get(BLOCK);emit(0x77);jp('blockredo_clear')
 label('blockredo_tail_link');get(BLOCK);emit(0x4f);get(PREV);call('blockaddr');de(509);emit(0x19,0x79,0x22,0x2f,0x77);jp('blockredo_clear')
 label('blockredo_new_replay');call('blockredo_new_sum');emit(0x47);get(JCHECK);emit(0xb8);jnz('pub_fault')
 get(BLOCK);call('blockredo_valid_id');jc('pub_fault');put(SLOT);call('mapaddr');emit(0x7e);cp(2);jnc('pub_fault')
 call('load_staged_block');get(SLOT);emit(0xb7);jz('pub_fault');get(DBASE);emit(0xb7);jnz('pub_fault')
 get(DLENHI);emit(0x47);get(DLEN);emit(0xb0);jz('pub_fault');call('checkcache');emit(0x47);get(CHECK);emit(0xb8);jnz('pub_fault')
 get(BLOCK);call('chain_next');emit(0xb7);jnz('pub_fault')
 get(PREV);emit(0xb7);jnz('blockredo_prev')
 call('blockredo_record');jc('pub_fault');emit(0xb7);jz('blockredo_link');emit(0x47);get(BLOCK);emit(0xb8);jnz('pub_fault');jp('blockredo_link')
 label('blockredo_prev');emit(0x47);get(BLOCK);emit(0xb8);jz('pub_fault');get(PREV);call('blockredo_valid_id');jc('pub_fault');put(WORK);call('blockredo_reachable');jc('pub_fault')
 # Verify previous block is ordinary and full, and each link byte is
 # either its original (0/FF) or committed (new/~new) value.
 get(PREV);call('blockaddr');emit(0x2a,0x47,0x2a,0x4f,0x23,0x23,0x7e,0x57);bankzero()
 emit(0x78);cp(248);jnz('pub_fault');emit(0x79,0xb7);jnz('pub_fault');emit(0x7a);cp(1);jnz('pub_fault')
 get(PREV);call('blockaddr');de(509);emit(0x19,0x2a,0x47,0x7e,0x4f);bankzero()
 get(BLOCK);emit(0x57,0x78,0xb7);jz('blockredo_prev_comp');emit(0xba);jnz('pub_fault')
 label('blockredo_prev_comp');emit(0x79);cp(255);jz('blockredo_link');emit(0x2f,0xba);jnz('pub_fault');jp('blockredo_link')

def build_blockredo_helpers(g):
 globals().update(g)
 OWNER=0xbe06; WORK=0xcb44; HOPS=0xcb38
 def bankzero():zero();put(0x4000)
 # Journal IDs must be in-range and nonzero; helpers return carry on error.
 label('blockredo_valid_id');emit(0xb7);jz('blockredo_bad_helper');call('capcheck');emit(0x3f);ret()
 label('blockredo_record');get(OWNER);cp(N);jnc('blockredo_bad_record');put(DID);call('type');cp(1);jnz('blockredo_bad_record');get(DID);call('record');emit(0x7e,0xb7);jz('blockredo_bad_record');de(12);emit(0x19,0x7e,0xb7);ret();label('blockredo_bad_record');emit(0x37);ret()
 label('blockredo_owner');call('blockaddr');emit(0x23,0x46);bankzero();emit(0x78,0xb7);ret()
 # Find WORK in the record's chain without interpreting potentially torn
 # payload metadata. Stop at the target before following its link.
 label('blockredo_reachable');call('blockredo_record');jc('blockredo_bad_helper');emit(0xf5);ld(130);put(HOPS);emit(0xf1)
 label('blockredo_walk');emit(0xb7);jz('blockredo_bad_helper');call('capcheck');jnc('blockredo_bad_helper');emit(0x47);call('mapaddr');emit(0x7e);cp(1);jnz('blockredo_bad_helper');get(WORK);emit(0xb8);emit(0xc8)
 emit(0x78);call('chain_next');emit(0x47);get(HOPS);emit(0x3d);put(HOPS);jz('blockredo_bad_helper');emit(0x78);jp('blockredo_walk')
 label('blockredo_bad_helper');emit(0x37);ret()

def build_blockredo_service(g):
 globals().update(g)
 OWNER=0xbe06; BLOCK=0xbe07; OFFSET=0xbe08; NUM=0xbe0a; SIZE=0xbe0b; SUM=0xbe0d; JCHECK=0xbe0e; BYTES=0xbe0f; MARKER=0xbe05
 OFF=0xcb3d; AMT=0xcb3a
 def cacheptr():get(OFF);emit(0x6f);get(OFF+1);emit(0x67);de(CACHE);emit(0x19)
 def bankzero():zero();put(0x4000)
 # Write delta to the journal (not the live block). Keep entire CACHE
 # coherent so multiple bounded commits can update one block in a syscall.
 label('service_blockredo_commit')
 for src,dst in ((DID,OWNER),(SLOT,BLOCK),(OFF,OFFSET),(OFF+1,OFFSET+1),(AMT,NUM),(DLEN,SIZE),(DLENHI,SIZE+1)):
  get(src);put(dst)
 call('checkcache');put(CHECK);put(SUM)
 cacheptr();de(BYTES);get(AMT);emit(0x47)
 label('blockredo_stage');emit(0x2a,0x12,0x13,0x05);jnz('blockredo_stage')
 call('service_blockredo_sum');put(JCHECK);ld(0xab);put(MARKER)
 label('service_blockredo_apply');cacheptr();emit(0xe5);get(SLOT);call('blockaddr')
 get(DLEN);emit(0x22,0x23);get(CHECK);emit(0x22,0x23);get(DLENHI);emit(0x22)
 # HL = block payload start. DE = delta offset then source.
 get(OFF);emit(0x5f);get(OFF+1);emit(0x57,0x19,0xd1);get(AMT);emit(0x47)
 label('blockredo_patch');emit(0x1a,0x13,0x22,0x05);jnz('blockredo_patch')
 label('service_blockredo_clear');bankzero();put(MARKER);ret()
 label('service_blockredo_sum');hl(OWNER);emit(0x06,8);zero()
 label('blockredo_sum_header');emit(0x86,0x23,0x05);jnz('blockredo_sum_header')
 emit(0x23,0x4f);get(NUM);emit(0x47,0x79)
 label('blockredo_sum_data');emit(0x86,0x23,0x05);jnz('blockredo_sum_data');ret()
