"""v9 dense chained files: 504 bytes/block, 16-bit offsets, 65,520 byte limit."""
def build_chains(g):
 globals().update(g)
 FD=0xcb30; POS=0xcb32; REM=0xcb34; HEAD=0xcb36; LINK=0xcb37; HOPS=0xcb38; DONE=0xcb39; AMT=0xcb3a; PTR=0xcb3b; OFF=0xcb3d; END=0xcb3f; PREVBL=0xcb40; CURBL=0xcb41; WANT=0xcb42; WORK=0xcb44; MARK=0xcb45
 def load16(a):get(a);emit(0x6f);get(a+1);emit(0x67)
 def store16(a):emit(0x7d);put(a);emit(0x7c);put(a+1)
 def length():get(DLEN);emit(0x6f);get(DLENHI);emit(0x67)
 def setlength():emit(0x7d);put(DLEN);emit(0x7c);put(DLENHI)
 def sub():emit(0x7d,0x93,0x6f,0x7c,0x9a,0x67) # HL-=DE
 def compare():emit(0x7c,0xba); jnz('cmp16_end');emit(0x7d,0xbb);label('cmp16_end');ret()
 label('cmp16');compare()
 label('chain_setnext'); put(WORK); get(CURBL); call('blockaddr'); de(509); emit(0x19); get(WORK); emit(0x22,0x2f,0x77); zero(); put(0x4000); ret()
 label('chain_free'); put(CURBL); zero(); put(MARK); jp('chain_sweep')
 label('chain_mark'); put(CURBL); ld(1); put(MARK)
 label('chain_sweep'); ld(240); put(HOPS)
 label('chain_sweep_loop'); get(CURBL); emit(0xb7); jz('chain_sweep_done'); call("capcheck"); jnc('chain_sweep_done'); call('mapaddr'); emit(0x7e); cp(2); jz('chain_sweep_done'); get(CURBL); call('chain_next'); put(LINK); get(CURBL); call('mapaddr'); get(MARK); emit(0x77); get(LINK); put(CURBL); get(HOPS); emit(0x3d); put(HOPS); jnz('chain_sweep_loop'); label('chain_sweep_done'); ret()
 label('single_only'); get(DLENHI); emit(0xb7); jnz('single_bad'); get(SLOT); emit(0xb7); jnz('single_check_link'); jp('single_ok'); label('single_check_link'); get(SLOT); call('chain_next'); emit(0xb7); jnz('single_bad'); label('single_ok'); hl(CACHE); zero(); ret(); label('single_bad'); emit(0x37); ret()
 label('largeunsupported'); printstr('largeunsupported_text'); ret(); string('largeunsupported_text','File >255 bytes.\nNot supported here.')
 label('chain_setup'); call('fdget'); jc('syserr'); emit(0x23,0x2a); put(DID); store16(FD); emit(0x2a,0x4f,0x7e,0x67,0x69); store16(POS); get(DID); cp(N); jc('chain_setup_user'); load16(FD); emit(0x2b,0x2b,0x7e,0x3d); jp('chain_setup_head'); label('chain_setup_user'); call('record'); de(12); emit(0x19,0x7e); label('chain_setup_head'); put(HEAD); zero(); ret()
 label('chain_storepos'); load16(FD); get(POS); emit(0x22); get(POS+1); emit(0x77); ret()
 label('chain_load'); get(CURBL); call('loadblock'); get(SLOT); emit(0xb7); jz('syserr'); call('chain_owner'); get(DBASE); emit(0xb8); jnz('syserr'); call('checkcache'); emit(0x47); get(CHECK); emit(0xb8); jnz('syserr'); get(CURBL); call('chain_next'); put(LINK); emit(0xb7); jz('chain_load_ok'); call("capcheck"); jnc('syserr'); get(DLENHI); cp(1); jnz('syserr'); get(DLEN); cp(248); jnz('syserr'); label('chain_load_ok'); zero(); ret()
 label('chain_owner'); get(DID); cp(N); jnc('chain_owner_rom'); zero(); label('chain_owner_rom'); emit(0x47); ret()
 # Skip full blocks cheaply, check allocation, owner and shape before following link.
 label('chain_locate'); get(HEAD); emit(0xb7); jz('inline_locate'); load16(POS); de(65520); call('cmp16'); jc('loc_range'); jnz('syserr'); label('loc_range'); load16(POS); store16(REM); get(HEAD); put(CURBL); ld(130); put(HOPS)
 label('chain_locloop'); load16(REM); de(504); call('cmp16'); jc('chain_loadlast'); get(CURBL); emit(0xb7); jz('syserr'); call("capcheck"); jnc('syserr'); call('mapaddr'); emit(0x7e); cp(1); jnz('syserr'); get(CURBL); call('blockaddr'); emit(0x2a,0x47,0x2a,0x4f,0x23,0x23,0x7e,0x57); zero(); put(0x4000); emit(0x7a); cp(1); jnz('syserr'); emit(0x78); cp(248); jnz('syserr'); call('chain_owner'); emit(0x79,0xb8); jnz('syserr'); get(CURBL); call('chain_next'); put(LINK); emit(0xb7); jz('chain_loadlast'); call("capcheck"); jnc('syserr'); put(CURBL); load16(REM); de(504); sub(); store16(REM); get(HOPS); emit(0x3d); put(HOPS); jnz('chain_locloop'); jp('syserr')
 label('chain_loadlast'); call('chain_load'); jc('syserr'); length(); emit(0x54,0x5d); load16(REM); call('cmp16'); jc('loc_ok'); jnz('syserr'); label('loc_ok'); store16(OFF); zero(); ret()
 label('chain_size'); get(HEAD); emit(0xb7); jz('inline_size'); hl(0); store16(POS); get(HEAD); put(CURBL); ld(130); put(HOPS)
 label('chain_sizeloop'); call('chain_load'); jc('syserr'); length(); emit(0x54,0x5d); load16(POS); emit(0x19); jc('syserr'); store16(POS); de(65520); call('cmp16'); jc('size_range'); jnz('syserr'); label('size_range'); get(LINK); emit(0xb7); jz('chain_size_done'); put(CURBL); get(HOPS); emit(0x3d); put(HOPS); jnz('chain_sizeloop'); jp('syserr'); label('chain_size_done'); zero(); ret()
 label('chain_end'); call('chain_setup'); jc('syserr'); call('chain_size'); jc('syserr'); call('chain_storepos'); zero(); ret()
 label('sys_seek'); store16(WANT); call('fdget'); jc('syserr'); emit(0x23,0x7e,0xc5); cp(FSTART); jnc('factory_seek_args'); call('chain_kind'); emit(0xc1); jnc('seek_rom_setup'); call('chain_setup'); jc('syserr'); load16(WANT); store16(POS); call('chain_locate'); jc('syserr'); call('chain_storepos'); zero(); ret()
 label('seek_rom_setup'); call('fdget'); jc('syserr'); emit(0x23,0x7e); label('seek_rom'); get(WANT+1); emit(0xb7); jnz('syserr'); emit(0x23); store16(FD); emit(0x2b,0x7e); call('legacy_fddata'); get(WANT); emit(0x47); get(DLEN); emit(0xb8); jc('syserr'); load16(FD); get(WANT); emit(0x22); zero(); emit(0x77); ret()
 # Select min(remaining request, HL available). Also limits each transfer to 255.
 label('chain_amount'); get(DONE); emit(0x47); get(END); emit(0x90,0x4f,0x7c,0xb7); jnz('amount_request'); emit(0x7d,0xb9); jc('amount_set'); label('amount_request'); emit(0x79); label('amount_set'); put(AMT); ret()
 label('chain_read'); store16(PTR); emit(0x79); put(END); call('chain_setup'); jc('syserr'); zero(); put(DONE); call('chain_locate'); jc('syserr')
 label('chain_read_loop'); get(DONE); emit(0x47); get(END); emit(0xb8); jz('chain_finish'); load16(OFF); emit(0x54,0x5d); length(); sub(); emit(0x7c,0xb5); jz('chain_read_next'); call('chain_amount'); call('chain_copy_read'); call('chain_progress'); jp('chain_read_loop')
 label('chain_read_next'); get(LINK); emit(0xb7); jz('chain_finish'); put(CURBL); call('chain_load'); jc('chain_partial'); hl(0); store16(OFF); jp('chain_read_loop')
 label('chain_write'); store16(PTR); emit(0x79); put(END); get(JFAULT); emit(0xb7); jnz('syserr'); get(0xbe05); emit(0xb7); jnz('syserr'); call('fdwritable'); jc('syserr'); call('chain_setup'); jc('syserr'); zero(); put(DONE); call('chain_locate'); jc('syserr'); get(HEAD); emit(0xb7); jz('inline_write')
 label('chain_write_loop'); get(DONE); emit(0x47); get(END); emit(0xb8); jz('chain_finish'); load16(POS); de(65520); call('cmp16'); jnc('chain_partial'); load16(OFF); emit(0x54,0x5d); hl(504); sub(); emit(0x7c,0xb5); jz('chain_write_next'); call('chain_amount'); get(AMT); cp(225); jc('chain_write_amount'); ld(224); put(AMT); label('chain_write_amount'); # bounded redo unit
 call('chain_copy_write'); load16(OFF); get(AMT); emit(0x5f,0x16,0,0x19,0xe5); length(); emit(0x54,0x5d,0xe1); call('cmp16'); jc('chain_write_keep'); setlength(); label('chain_write_keep'); get(CURBL); put(SLOT); call('blockredo_commit'); call('chain_progress'); jp('chain_write_loop')
 label('chain_write_next'); get(LINK); emit(0xb7); jnz('chain_write_existing'); jp('blockredo_append')
 label('chain_write_existing'); put(CURBL); call('chain_load'); jc('chain_partial'); hl(0); store16(OFF); jp('chain_write_loop')
 label('chain_partial'); get(DONE); emit(0xb7); jz('syserr'); label('chain_finish'); call('chain_storepos'); get(DONE); emit(0xb7); ret()
 label('chain_cacheptr'); load16(OFF); de(CACHE); emit(0x19,0xe5); load16(PTR); emit(0x54,0x5d,0xe1); get(AMT); emit(0x47); ret()
 label('chain_copy_read'); call('chain_cacheptr'); label('chain_copy_read_loop'); emit(0x2a,0x12,0x13,0x05); jnz('chain_copy_read_loop'); ret()
 label('chain_copy_write'); call('chain_cacheptr'); label('chain_copy_write_loop'); emit(0x1a,0x13,0x22,0x05); jnz('chain_copy_write_loop'); ret()
 label('chain_progress');
 for addr in (POS,PTR,OFF):load16(addr);get(AMT);emit(0x5f,0x16,0,0x19);store16(addr)
 get(AMT); emit(0x47); get(DONE); emit(0x80); put(DONE); ret()
 from kernel.overlay import build_truncate; build_truncate(g)


def build_chain_diagnostics(g):
 globals().update(g)
 WORK=0xcb44; MARK=0xcb45
 # Bounded unsigned byte output, at most three fixed console calls.
 label('service_printnum8'); emit(0x06,0)
 label('num8hloop'); cp(100); jc('num8hdone'); emit(0xd6,100,0x04); jp('num8hloop')
 label('num8hdone'); put(WORK); emit(0x78,0xb7); jz('num8small'); emit(0xc6,48); call('putc'); ld(1); put(MARK); jp('num8tstart')
 label('num8small'); zero(); put(MARK)
 label('num8tstart'); get(WORK); emit(0x06,0)
 label('num8loop'); cp(10); jc('num8done'); emit(0xd6,10,0x04); jp('num8loop')
 label('num8done'); put(WORK); get(MARK); emit(0xb7); jnz('num8ten'); emit(0x78,0xb7); jz('num8ones')
 label('num8ten'); emit(0x78,0xc6,48); call('putc')
 label('num8ones'); get(WORK); emit(0xc6,48); jp('putc')

def build_chain_fixed(g):
 globals().update(g)
 label('chain_next'); call('blockaddr'); de(509); emit(0x19,0x2a,0x47,0x2f,0xbe); jz('link_valid'); ld(255); emit(0x47); label('link_valid'); zero(); put(0x4000); emit(0x78); ret()
