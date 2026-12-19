"""v5 patch history and replayable SRAM pointer transactions.
History slots are relative positions; block IDs are physical identifiers, not permanent revision IDs.
Journal payload: ROM ID, active, staged, history[3], victim; checksum, marker.
Commit point is the final single-byte marker write. Recovery replays the complete desired state.
"""
def build_history(g):
 globals().update(g)
 # A = ROM ID, HL = three history bytes. Preserve B/C.
 label('histaddr'); emit(0xd6,N,0x5f,0x16,0,0x6b,0x62,0x29,0x19); de(HISTORY); emit(0x19); ret()
 # Desired state cached at HSTATE: active, stage, h1, h2, h3; HVICTIM follows.
 label('histread'); get(PATCHID); call('patchaddr'); emit(0x2a); put(HSTATE); emit(0x7e); put(HSTATE+1); get(PATCHID); call('histaddr'); de(HSTATE+2); emit(0x06,3); label('histreadloop'); emit(0x2a,0x12,0x13,0x05); jnz('histreadloop'); zero(); put(HVICTIM); ret()
 # Push current active onto history, discard oldest if full. No push for factory.
 label('histpush'); get(HSTATE); emit(0xb7); jz('histpushdone'); get(HSTATE+4); put(HVICTIM); get(HSTATE+3); put(HSTATE+4); get(HSTATE+2); put(HSTATE+3); get(HSTATE); put(HSTATE+2); label('histpushdone'); ret()
 # Checksum of 7 journal bytes (owner, 5 pointers, victim); marker at +8.
 label('journalcheck'); hl(JOURNAL); emit(0x06,7); zero(); label('journalcheckloop'); emit(0x86,0x23,0x05); jnz('journalcheckloop'); ret()
 label('histtxn'); get(JFAULT); emit(0xb7); jnz('historyblocked'); get(PATCHID); put(JOURNAL); hl(HSTATE); de(JOURNAL+1); emit(0x06,6); label('journalcopy'); emit(0x2a,0x12,0x13,0x05); jnz('journalcopy'); call('journalcheck'); put(JOURNAL+7); ld(0xa5); put(JOURNAL+8); call('journalreplay'); call('patchclose'); zero(); ret()
 label('historyblocked'); printstr('journalbadmsg'); emit(0x37); ret()
 # Replay validates record owner and range of all pointers before modifying metadata.
 label('journalreplay'); get(JOURNAL+8); emit(0xb7); jz('journalret'); cp(0xa5); jnz('journalbad'); call('journalcheck'); emit(0x47); get(JOURNAL+7); emit(0xb8); jnz('journalbad'); get(JOURNAL); cp(N); jc('journalbad'); cp(VSTART); jnc('journalbad'); put(PATCHID); call('type'); cp(1); jnz('journalbad'); hl(JOURNAL+1); emit(0x06,6); label('journalrange'); emit(0x2a); call("capcheck"); jnc('journalbad'); emit(0x05); jnz('journalrange'); get(PATCHID); call('patchaddr'); get(JOURNAL+1); emit(0x22); get(JOURNAL+2); emit(0x77); get(PATCHID); call('histaddr'); de(JOURNAL+3); emit(0x06,3); label('journalapply'); emit(0x1a,0x13,0x22,0x05); jnz('journalapply');
 # A new legacy patch activation supersedes a force-original restore.
 get(JOURNAL+1);emit(0xb7);jz('journal_mask_done');get(PATCHID);call('overlay_addr');emit(0x7e);cp(2);jnz('journal_mask_done');zero();emit(0x77);label('journal_mask_done')
 # Never free a block that remains referenced by the new state (covers interrupted old commits).
 get(JOURNAL+6); emit(0xb7); jz('journalclear'); emit(0x4f); hl(JOURNAL+1); emit(0x06,5); label('journalalias'); emit(0x2a,0xb9); jz('journalclear'); emit(0x05); jnz('journalalias'); emit(0x79); call('chain_free'); label('journalclear'); zero(); put(JOURNAL+8); label('journalret'); ret()
 label('journalbad'); ld(1); put(JFAULT); put(SAFE); ret()
 label('history_boot'); zero(); put(SAFE); put(JFAULT); call('journalreplay'); call('joy'); emit(0xe6,0xc0); cp(0xc0); jnz('historybootdone'); ld(1); put(SAFE); label('historybootdone'); ret()
 label('history_commit'); call('ptarget'); jc('patchinvalid'); call('histread'); get(HSTATE+1); emit(0xb7); jz('patchnone'); call('loadblock'); get(PATCHID); call('validatecover'); jc('patchcorrupt'); get(HSTATE); emit(0x47); get(HSTATE+1); emit(0xb8); jz('histcommit_same'); call('histpush'); label('histcommit_same'); get(HSTATE+1); put(HSTATE); zero(); put(HSTATE+1); call('histtxn'); jc('histreturn'); printstr('activated'); label('histreturn'); ret()
 label('history_restore'); call('ptarget'); jc('patchinvalid'); call('histread'); call('histpush'); zero(); put(HSTATE); call('histtxn'); jc('histreturn'); printstr('restored'); ret()
 # History displays all three relative slots, including empty slots, with valid/invalid status.
 label('patch_history'); call('ptarget'); jc('patchinvalid'); call('histread'); printstr('histhead'); get(HSTATE); call('histdescribe'); zero(); put(HINDEX); label('histdisplayloop'); get(HINDEX); emit(0xc6,49); call('putc'); ld(58); call('putc'); ld(32); call('putc'); get(HINDEX); emit(0x5f,0x16,0); hl(HSTATE+2); emit(0x19,0x7e); call('histdescribe'); get(HINDEX); emit(0x3c); put(HINDEX); cp(3); jc('histdisplayloop'); printstr('histfactory'); ret()
 label('histdescribe'); emit(0xb7); jz('histempty'); call('loadblock'); get(PATCHID); call('validatecover'); jc('histinvalid'); printstr('histvalidtxt'); ret(); label('histempty'); printstr('histemptytxt'); ret(); label('histinvalid'); printstr('histinvalidtxt'); ret()
 # rollback PATH 1..3: swap active with chosen slot (factory = 0).
 label('patch_rollback'); zero(); put(PMODE); jp('histparse'); label('patch_show'); ld(1); put(PMODE); label('histparse'); call('getarg'); label('histargsplit'); emit(0x7e,0xb7); jz('patchinvalid'); cp(32); jz('histargfound'); emit(0x23); jp('histargsplit'); label('histargfound'); emit(0x36,0,0x23,0x7e); cp(48); jc('patchinvalid'); cp(52); jnc('patchinvalid'); emit(0xd6,48); put(HISTSEL); emit(0x23,0x7e,0xb7); jnz('patchinvalid'); get(HISTSEL); emit(0xb7); jnz('histnonzero'); get(PMODE); emit(0xb7); jnz('patch_factory'); jp('history_restore'); label('histnonzero'); call('ptarget'); jc('patchinvalid'); call('histread'); call('histseladdr'); emit(0x7e,0xb7); jz('histnorev'); put(PNEW); call('loadblock'); get(PATCHID); call('validatecover'); jc('patchcorrupt'); get(PMODE); emit(0xb7); jnz('histshow'); call('histseladdr'); get(HSTATE); emit(0x77); get(PNEW); put(HSTATE); call('histtxn'); jc('histreturn'); printstr('histrolled'); ret()
 label('histshow'); jp('cover_show')
 label('histseladdr'); get(HISTSEL); emit(0x3d,0x5f,0x16,0); hl(HSTATE+2); emit(0x19); ret()
 label('histnorev'); printstr('histnorevtxt'); ret()
 label('patch_safe'); ld(1); put(SAFE); call('patchclose'); printstr('safebanner'); ret()
 label('patch_normal'); get(JFAULT); emit(0xb7); jnz('historyblocked'); zero(); put(SAFE); call('patchclose'); printstr('normalbanner'); ret()
 # Verify all active/staged/history pointers of a selected file; report individual status.
 label('patch_verify'); call('ptarget'); jc('patchinvalid'); call('histread'); printstr('histhead'); get(HSTATE); call('histdescribe'); printstr('histstage'); get(HSTATE+1); call('histdescribe'); printstr('histhistory'); zero(); put(HINDEX); label('histverifyloop'); get(HINDEX); emit(0x5f,0x16,0); hl(HSTATE+2); emit(0x19,0x7e); call('histdescribe'); get(HINDEX); emit(0x3c); put(HINDEX); cp(3); jc('histverifyloop'); ret()
 # GC explicitly drops one historical slot, never active or staged. Reuse journal.
 label('patch_gc'); call('ptarget'); jc('patchinvalid'); call('histread'); get(HSTATE+4); emit(0xb7); jnz('histgc3'); get(HSTATE+3); emit(0xb7); jnz('histgc2'); get(HSTATE+2); emit(0xb7); jz('histnorev'); put(HVICTIM); zero(); put(HSTATE+2); jp('histgccommit'); label('histgc2'); put(HVICTIM); zero(); put(HSTATE+3); jp('histgccommit'); label('histgc3'); put(HVICTIM); zero(); put(HSTATE+4); label('histgccommit'); call('histtxn'); jc('histreturn'); printstr('histgctxt'); ret()
 # Emergency reset: only in factory mode with explicit confirmation. Rebuild the
 # allocation map from ordinary file records, dropping all covers. Marker stays
 # invalid throughout so a power cut can never boot with half-reset overlays.
 label('patch_reset'); get(0xbe05); emit(0xb7); jnz('historyblocked'); get(SAFE); emit(0xb7); jz('resetrefuse'); call('getarg'); de('resetyes'); call('strcmp'); jnz('resetrefuse'); ld(0x5a); put(JOURNAL+8); hl(PATCH); bc(128); label('resetpatchloop'); zero(); emit(0x22,0x0b,0x78,0xb1); jnz('resetpatchloop'); hl(HISTORY); bc(192); label('resethistloop'); zero(); emit(0x22,0x0b,0x78,0xb1); jnz('resethistloop'); hl(MAP); bc(240); label('resetmaploop'); zero(); emit(0x22,0x0b,0x78,0xb1); jnz('resetmaploop'); zero(); put(HINDEX); label('resetrecordloop'); get(HINDEX); call('record'); emit(0x7e,0xb7); jz('resetrecordnext'); get(HINDEX); call('type'); cp(1); jnz('resetrecordnext'); get(HINDEX); call('record'); de(12); emit(0x19,0x7e,0xb7); jz('resetrecordnext'); call("capcheck"); jnc('resetrecordnext'); call('chain_mark'); label('resetrecordnext'); get(HINDEX); emit(0x3c); put(HINDEX); cp(N); jc('resetrecordloop'); zero(); put(JOURNAL+8); put(JFAULT); call('patchclose'); printstr('resetdone'); ret()
 label('resetrefuse'); printstr('resetwarning'); ret()
 for n,t in {'resetyes':'yes','resetdone':'All covers removed.\nUser files kept.','resetwarning':'Factory mode first.\npatch reset yes','histhead':'Active: ','histfactory':'0: factory ROM','histvalidtxt':'valid\n','histemptytxt':'none/ROM\n','histinvalidtxt':'INVALID\n','histnorevtxt':'No saved revision.','histrolled':'Rollback active.','histstage':'Stage: ','histhistory':'History:\n','histgctxt':'Oldest removed.','safebanner':'\nFactory mode: ON.','normalbanner':'Covers enabled.','journalbadmsg':'Journal invalid.\nFactory mode only.'}.items(): string(n,t)
