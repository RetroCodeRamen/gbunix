"""Multi-block ROM covers; bounded validation and independent copy ownership.
All pointers are existing 8-bit block IDs. Maximum cover is 49 blocks / 24584 bytes.
"""
def build_covers(g):
 globals().update(g)
 OWNER=0xcc90; FIRST=0xcc91; CURR=0xcc92; LEFT=0xcc93; FP=0xcc94; NEXT=0xcc95; SRC=0xcc96; DST=0xcc97; TAIL=0xcc98; NEW=0xcc99; NL=0xcc9a
 # A=expected ROM ID, SLOT already loaded. Validate the entire chain, then reload head.
 label('validatecover'); put(OWNER); get(SLOT); emit(0xb7); jz('cover_setup_bad'); put(FIRST); put(CURR); get(OWNER); call('basecheck'); put(FP); ld(49); put(LEFT)
 jp('cover_validate');label('cover_setup_bad');emit(0x37);ret()
 # A=VFS ID; carry = ordinary chain or valid active cover. Caller preserves registers.
 label('chain_kind'); cp(N); jc('kind_chain'); emit(0x2b,0x7e); cp(2); jc('kind_rom'); label('kind_chain'); emit(0x37); ret(); label('kind_rom'); zero(); ret()
 # Called after resolving source; A=TARGET. Copy all source blocks; never alias source.
 label('stage_chain'); call('data'); jc('patchcorrupt'); get(SLOT); put(SRC); zero(); put(DST); put(TAIL); ld(49); put(LEFT); get(PATCHID); call('basecheck'); put(FP); get(SRC); emit(0xb7); jz('inline_stage')
 label('stage_loop'); get(SRC); call('loadblock'); get(SLOT); emit(0xb7); jz('stage_bad'); get(DBASE); emit(0xb7); jnz('stage_bad'); call('checkcache'); emit(0x47); get(CHECK); emit(0xb8); jnz('stage_bad'); get(SRC); call('chain_next'); put(NEXT); emit(0xb7); jz('stage_last'); call("capcheck"); jnc('stage_bad'); get(DLENHI); cp(1); jnz('stage_bad'); get(DLEN); cp(248); jnz('stage_bad'); get(PATCHID); cp(HOOKID); jz('stage_too_large'); get(LEFT); cp(1); jz('stage_too_large'); jp('stage_copy')
 label('stage_last'); get(PATCHID); cp(HOOKID); jnz('stage_last_limit'); get(DLENHI); emit(0xb7); jnz('stage_too_large'); label('stage_last_limit'); get(LEFT); cp(1); jnz('stage_copy'); get(DLENHI); cp(1); jc('stage_copy'); jnz('stage_too_large'); get(DLEN); cp(137); jnc('stage_too_large')
 label('stage_copy'); get(TAIL); emit(0x3c); call('findfree_at'); jc('stage_no_space'); put(NEW); put(SLOT); call('initblocklink'); get(PATCHID); put(DBASE); get(FP); put(BASECHK); call('savecover'); get(TAIL); emit(0xb7); jz('stage_first'); call('blockaddr'); de(509); emit(0x19); get(NEW); emit(0x22,0x2f,0x77); zero(); put(0x4000); jp('stage_linked'); label('stage_first'); get(NEW); put(DST)
 label('stage_linked'); get(NEW); put(TAIL); get(NEXT); emit(0xb7); jz('stage_publish'); put(SRC); get(LEFT); emit(0x3d); put(LEFT); jp('stage_loop')
 label('stage_publish'); get(DST); put(PNEW); jp('stage_install')
 label('stage_bad'); jp('patchcorrupt'); label('stage_no_space'); jp('patchfull'); label('stage_too_large'); printstr('coverlimit'); ret(); string('coverlimit','Cover too large.\nMax 24584B (hook255)')
 # Stream a historical cover for text inspection. Native binary is not a text editor.
 label('cover_show'); get(SLOT); put(CURR); label('cover_show_loop'); get(CURR); call('loadblock'); hl(CACHE); call('puts'); get(CURR); call('chain_next'); put(CURR); emit(0xb7); jnz('cover_show_loop'); ret()


def build_cover_service(g):
 globals().update(g)
 OWNER=0xcc90; FIRST=0xcc91; CURR=0xcc92; LEFT=0xcc93; FP=0xcc94; NEXT=0xcc95
 label('service_cover_validate');label('cover_validate_loop'); get(CURR); call('service_cover_load'); get(SLOT); emit(0xb7); jz('coverbad'); get(DBASE); emit(0x47); get(OWNER); emit(0xb8); jnz('coverbad'); get(BASECHK); emit(0x47); get(FP); emit(0xb8); jnz('coverbad'); call('checkcache'); emit(0x47); get(CHECK); emit(0xb8); jnz('coverbad'); get(CURR); call('chain_next'); put(NEXT); emit(0xb7); jz('cover_validate_last'); call("capcheck"); jnc('coverbad'); get(DLENHI); cp(1); jnz('coverbad'); get(DLEN); cp(248); jnz('coverbad'); get(OWNER); cp(HOOKID); jz('coverbad'); get(LEFT); emit(0x3d); put(LEFT); jz('coverbad'); get(NEXT); put(CURR); jp('cover_validate_loop')
 label('cover_validate_last'); get(OWNER); cp(HOOKID); jnz('cover_validate_limit'); get(DLENHI); emit(0xb7); jnz('coverbad'); label('cover_validate_limit'); get(LEFT); cp(1); jnz('cover_validate_ok'); get(DLENHI); cp(1); jc('cover_validate_ok'); jnz('coverbad'); get(DLEN); cp(137); jnc('coverbad') # 48*504+392=24584
 label('cover_validate_ok'); get(FIRST); call('service_cover_load'); zero(); ret(); label('coverbad'); emit(0x37); ret()
 # AD replay validates prepared, not necessarily allocated, blocks.
 label('service_cover_load');emit(0x4f);get(0xbe05);cp(0xad);emit(0x79);jnz('loadblock');put(SLOT);emit(0xb7);jz('emptyblock');call('capcheck');jnc('emptyblock');call('mapaddr');emit(0x7e);cp(2);jnc('emptyblock');jp('load_staged_block')
