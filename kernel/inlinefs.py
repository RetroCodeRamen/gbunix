"""Inline ordinary files (head=0, length/checksum, 47 payload bytes)."""
def build_inline(g):
 globals().update(g)
 # A=record id, DID already set by caller. Return validated data in CACHE.
 label('inline_load');call('record');de(13);emit(0x19,0x2a);cp(48);jnc('inline_bad')
 put(DLEN);emit(0x2a);put(CHECK);de(CACHE);get(DLEN);emit(0x47,0xb7);jz('inline_loaded')
 label('inline_load_loop');emit(0x2a,0x12,0x13,0x05);jnz('inline_load_loop')
 label('inline_loaded');zero();emit(0x12);put(DLENHI);put(SLOT);put(DBASE);put(BASECHK)
 call('checkcache');emit(0x47);get(CHECK);emit(0xb8);jnz('inline_bad');hl(CACHE);zero();ret()
 label('inline_bad');zero();put(DLEN);put(DLENHI);put(SLOT);put(CACHE);hl(CACHE);emit(0x37);ret()
 # Save cached data (<=47) into existing head-zero file. DID selects record.
 label('inline_save');call('checkcache');put(CHECK);get(DID);call('record');de(13);emit(0x19,0xe5);get(DLEN);emit(0x47,0x23,0x23);de(CACHE);emit(0x78,0xb7);jz('inline_save_meta')
 label('inline_save_loop');emit(0x1a,0x13,0x22,0x05);jnz('inline_save_loop')
 label('inline_save_meta');emit(0xe1);get(DLEN);emit(0x22);get(CHECK);emit(0x77);zero();ret()
 # chain_locate uses the same cache and offset for both representations.
 label('inline_locate');get(DID);call('inline_load');jc('syserr');zero();put(0xcb37);get(0xcb33);emit(0xb7);jnz('syserr');get(0xcb32);emit(0x47);get(DLEN);emit(0xb8);jc('syserr');emit(0x78);put(0xcb3d);zero();put(0xcb3e);ret()
 label('inline_size');get(DID);call('inline_load');jc('syserr');get(DLEN);put(0xcb32);zero();put(0xcb33);ret()
 # Called after chain_locate, with source PTR, requested END, DONE=0.
 # For writes fitting inline capacity, reuse the ordinary cache-copy routine.
 label('inline_write');get(0xcb3f);emit(0xb7);jz('chain_finish');emit(0x47);get(0xcb32);emit(0x80);jc('inline_promote');cp(48);jnc('inline_promote');put(0xcb3a)
  # Compare new end with old length
 get(0xcb3a);emit(0x47);get(DLEN);emit(0xb8);jnc('inline_keep_len');emit(0x78);put(DLEN)
 label('inline_keep_len');get(0xcb3f);put(0xcb3a);call('chain_copy_write');call('inline_commit');jc('syserr');call('chain_progress');jp('chain_finish')
 # Allocate and initialize chain before publishing its head. Full-pool failure
 # leaves original inline bytes and offset intact. No power-cut atomicity claim.
 label('inline_promote');call('alloc');jc('syserr');put(SLOT);put(0xcb36);put(0xcb41);call('saveblock');get(DID);call('record');de(12);emit(0x19);get(SLOT);emit(0x77);jp('chain_write_loop')
 # Truncate inline in place. For chains keep existing head (legacy semantics).
 # Empty records must initialize length and checksum when reusing a slot.
 label('inline_create');zero();put(SLOT);jp('create_meta')
 # stage_chain can copy an inline source through the normal one-block cover path.
 label('inline_stage');zero();put(0xcc95);jp('stage_copy')

 # Ordinary inline writes use the same single-owner redo marker as other
 # filesystem transactions. No allocation, no pointer changes, no yielding.
 # Record id, length, checksum, bounded payload at BE06..BE37.
 label('inline_commit');get(0xbe05);emit(0xb7);jnz('syserr')
 get(DID);put(0xbe06);get(DLEN);put(0xbe07);emit(0x47)
 hl(CACHE);de(0xbe09)
 label('inline_stage_bytes');emit(0x2a,0x12,0x13,0x05);jnz('inline_stage_bytes')
 call('inline_sum');put(0xbe08);ld(0xaa);put(0xbe05)
 call('inline_save');zero();put(0xbe05);ret()
 label('inline_sum');get(0xbe06);emit(0x4f);get(0xbe07);emit(0x47,0x81)
 hl(0xbe09);label('inline_sum_loop');emit(0x86,0x23,0x05);jnz('inline_sum_loop');ret()
 label('inline_replay');get(0xbe07);emit(0xb7);jz('pub_fault');cp(48);jnc('pub_fault')
 call('inline_sum');emit(0x47);get(0xbe08);emit(0xb8);jnz('pub_fault')
 get(0xbe06);cp(N);jnc('pub_fault');put(DID);call('type');cp(1);jnz('pub_fault');get(DID);call('record');emit(0x7e,0xb7);jz('pub_fault')
 de(12);emit(0x19,0x7e,0xb7);jnz('pub_fault')
 get(0xbe07);put(DLEN);emit(0x47);zero();put(DLENHI)
 hl(0xbe09);de(CACHE);label('inline_redo_bytes');emit(0x2a,0x12,0x13,0x05);jnz('inline_redo_bytes')
 call('inline_save');zero();put(0xbe05);ret()
