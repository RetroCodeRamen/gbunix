"""Banked immutable factory files, synthesized VFS directory records.
RFS1 metadata is read through the fixed-bank mapper trampoline.
"""
def build_romfs(g):
 globals().update(g)
 RR=0xcab4; RB=0xc6da; OFF=0xc6dc; DST=0xc6de; CNT=0xc6e0
 FD=0xcb30; POS=0xcb32; PTR=0xcb3b; END=0xcb3f; WANT=0xcb42
 def load16(a):get(a);emit(0x6f);get(a+1);emit(0x67)
 def store16(a):emit(0x7d);put(a);emit(0x7c);put(a+1)
 def put16(a,v):hl(v);store16(a)
 def size():load16(RR+16)
 # A = factory ID. Preserve BC like record(). A failed extent is an empty record.
 label('factory_record');emit(0xc5,0xf5);get(0xc6e1);emit(0xb7);jnz('factory_rec_enabled');emit(0xf1);jp('factory_rec_bad');label('factory_rec_enabled');emit(0xf1);emit(0xd6,FSTART,0x6f,0x26,0,0x29,0x29,0x54,0x5d,0x29,0x29,0x19);de(8);emit(0x19);store16(OFF)
 put16(RB,2);put16(DST,RR);ld(20);put(CNT);call('rom_dst_ok')
 emit(0x7a,0xb7);jnz('factory_rec_bad')
 get(RR);emit(0xb7);jz('factory_rec_bad');get(RR+11);emit(0xb7);jnz('factory_rec_bad')
 get(RR+18);emit(0x47);get(RR+19);emit(0xb0);jnz('factory_rec_bad')
 size();emit(0x7c,0xb5);jz('factory_rec_bad');de(24585);call('cmp16');jnc('factory_rec_bad')
 get(RR+15);emit(0xb7);jnz('factory_rec_bad')
 get(RR+14);cp(128);jnc('factory_rec_bad')
 call('factory_location')
 load16(RB);de(2);call('cmp16');jc('factory_rec_bad');jnz('factory_rec_range')
 load16(OFF);de(8+20*(TOTAL-FSTART));call('cmp16');jc('factory_rec_bad')
 label('factory_rec_range')
 # End position: start bank + ((start offset + size - 1) >> 14).
 load16(OFF);emit(0xe5);size();emit(0xd1,0x19,0x2b,0x7c,0x07,0x07,0xe6,3,0x5f,0x16,0)
 load16(RB);emit(0x19);de(ROM_SIZE//16384);call('cmp16');jnc('factory_rec_bad')
 ld(USRBIN);put(RR+62);ld(1);put(RR+63);jp('factory_rec_done')
 label('factory_rec_bad');zero();put(RR);put(RR+63)
 label('factory_rec_done');hl(RR);emit(0xc1);de(62);ret()
 # Compute physical location from little-endian absolute offset.
 label('factory_location');get(RR+12);put(OFF);get(RR+13);emit(0xe6,63);put(OFF+1)
 get(RR+14);emit(0x6f,0x26,0,0x29,0x29);get(RR+13);emit(0x07,0x07,0xe6,3,0xb5,0x6f);store16(RB);ret()
 # B=fd: retain pointer to 16-bit offset, synthesize and validate record.
 label('factory_setup');call('fdget');jc('syserr');emit(0x23,0x2a,0xf5);store16(FD);emit(0x2a,0x4f,0x7e,0x67,0x69);store16(POS);emit(0xf1);call('factory_record');get(RR);emit(0xb7);jz('syserr');zero();ret()
 label('factory_store');load16(FD);get(POS);emit(0x22);get(POS+1);emit(0x77);zero();ret()
 label('factory_end_args');emit(0xc1);jp('factory_end')
 label('factory_end');call('factory_setup');jc('syserr');size();store16(POS);jp('factory_store')
 label('factory_seek_args');emit(0xc1);jp('factory_seek')
 label('factory_seek');call('factory_setup');jc('syserr');size();emit(0x54,0x5d);load16(WANT);call('cmp16');jc('factory_seek_ok');jnz('syserr')
 label('factory_seek_ok');store16(POS);jp('factory_store')
 # Normal descriptor read into any kernel/app buffer, including loader header.
 label('factory_read_args');emit(0xe1,0xc1);store16(PTR);emit(0x79);put(END);call('factory_setup');jc('syserr')
 size();emit(0x54,0x5d);load16(POS);call('cmp16');jc('factory_read_more');jz('factory_eof');jp('syserr')
 label('factory_eof');zero();ret()
 label('factory_read_more');emit(0x54,0x5d);size();emit(0x7d,0x93,0x6f,0x7c,0x9a,0x67);get(END);emit(0x4f,0x7c,0xb7);jnz('factory_amount');emit(0x7d,0xb9);jc('factory_amount_set')
 label('factory_amount');emit(0x79)
 label('factory_amount_set');put(END);emit(0xb7);jz('factory_eof')
 call('factory_location');load16(POS);emit(0x54,0x5d);load16(OFF);emit(0x19)
 # No 16-bit overflow: validated max file length 24584 plus offset <16384.
 emit(0x7c,0x07,0x07,0xe6,3,0x47,0x7c,0xe6,63,0x67);store16(OFF)
 load16(RB);emit(0x58,0x16,0,0x19);store16(RB)
 load16(PTR);store16(DST);get(END);put(CNT);call('rom_dst_ok');emit(0x7a,0xb7);jnz('syserr')
 load16(POS);get(END);emit(0x5f,0x16,0,0x19);store16(POS);call('factory_store');get(END);emit(0xb7);ret()
 # Generic inline-data callers must not interpret large binary ROM files as text.
 label('factory_large_data');zero();put(SLOT);put(DLEN);ld(1);put(DLENHI);hl(CACHE);ret()

def build_romfs_helpers(g):
 globals().update(g)
 # Header validation once at boot. The index count is compiled from the same
 # deterministic packer. The record reader validates every extent separately.
 label('factory_init');zero();put(0xc6e1);put(0xc6dc);put(0xc6dd);put(0xc6db);ld(2);put(0xc6da);hl(0xcab4);emit(0x7d);put(0xc6de);emit(0x7c);put(0xc6df);ld(8);put(0xc6e0);call('rom_dst_ok')
 emit(0x7a,0xb7);jnz('factory_init_done')
 for i,v in enumerate(b'RFS1'+bytes([TOTAL-FSTART,0,20,0])):
  get(0xcab4+i);cp(v);jnz('factory_init_done')
 ld(1);put(0xc6e1)
 label('factory_init_done');ret()
 # Return current factory ID when not shadowed; otherwise return SRAM ID.
 # IDX belongs to the directory listing; EXTEND holds the factory ID.
 label('factory_shadow');zero();put(IDX)
 label('factory_shadow_loop');get(IDX);call('record');emit(0x7e,0xb7);jz('factory_shadow_next')
 emit(0xe5);emit(0x19,0x7e);cp(USRBIN);emit(0xe1);jnz('factory_shadow_next')
 de(NAME);call('strcmp');jz('factory_shadow_found')
 label('factory_shadow_next');get(IDX);emit(0x3c);put(IDX);cp(N);jc('factory_shadow_loop');get(EXTEND);ret()
 label('factory_shadow_found');get(IDX);ret()
