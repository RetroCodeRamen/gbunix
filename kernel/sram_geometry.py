"""Structural audit: extracted ROM emitter; layout and ABI unchanged."""
# The two independent samples must be reserved in BOTH bank-zero metadata
# and every data bank. BFFF is reserved: overlay flags spill into BDD6..BDFE.
PROBE_LO=0xbdff
PROBE_HI=0xbfff
assert 0xbdd6<=PROBE_LO<=0xbdff and PROBE_HI==0xbfff
assert PROBE_LO%512==PROBE_HI%512==511

def build_sram_probe(g):
 globals().update(g)
 # Boot-only SRAM geometry detection. Tags and originals in fixed WRAM; interrupts off.
 # BDFF and BFFF are reserved in metadata and byte 511 in data blocks.
 # Both probes must agree; no writes to filesystem metadata until probe restores them.
 label('service_sram_detect'); hl(PROBE_LO); call('sram_probe'); jc('sram_bad'); put(CAPBANKS)
 hl(PROBE_HI); call('sram_probe'); jc('sram_bad'); emit(0x47); get(CAPBANKS); emit(0xb8); jnz('sram_bad')
 # Header caps the usable capacity because flashcart save export may honor it.
 get(0x0149); cp(3); jnz('sram_header_full'); get(CAPBANKS); cp(5); jc('sram_header_full'); ld(4); put(CAPBANKS)
 label('sram_header_full'); get(CAPBANKS); emit(0x3d,0xcb,0x37,0x3c); put(CAPEND); zero(); ret()
 label('sram_bad'); emit(0x37); ret()
 # HL = mapped probe address, A = count 1/4/8/16; carry if unsupported.
 label('sram_probe'); de(0xc700); emit(0x06,0)
 label('sram_save'); emit(0x78); put(0x4000); emit(0x7e,0x12,0x13,0x04,0xcb,0x60); jz('sram_save')
 emit(0x06,0); label('sram_tag'); emit(0x78); put(0x4000); emit(0xc6,0x50,0x77,0x04,0xcb,0x60); jz('sram_tag')
 zero(); put(0x4000); emit(0x7e,0x47); ld(0x5f); emit(0x90,0x4f)
 # C = bank mask; B = index; D = base tag of last mirrored group.
 cp(0); jz('sram_mask_ok'); cp(3); jz('sram_mask_ok'); cp(7); jz('sram_mask_ok'); cp(15); jnz('sram_invalid')
 label('sram_mask_ok'); ld(0x5f); emit(0x91,0x57,0x06,0)
 label('sram_verify'); emit(0x78); put(0x4000); emit(0xa1,0x82,0xbe); jnz('sram_invalid'); emit(0x04,0xcb,0x60); jz('sram_verify'); jp('sram_restore')
 label('sram_invalid'); emit(0x0e,0xff)
 label('sram_restore'); de(0xc700); emit(0x06,0)
 label('sram_restore_loop'); emit(0x78); put(0x4000); emit(0x1a,0x77,0x13,0x04,0xcb,0x60); jz('sram_restore_loop')
 de(0xc700); emit(0x06,0)
 label('sram_restore_check'); emit(0x78); put(0x4000); emit(0x1a,0xbe); jz('sram_restore_next'); emit(0x0e,0xff)
 label('sram_restore_next'); emit(0x13,0x04,0xcb,0x60); jz('sram_restore_check')
 zero(); put(0x4000); emit(0x79,0x3c); jz('sram_bad'); emit(0xb7); ret()
 

def build_sram_geometry(g):
 globals().update(g)
 label('capacity_marker'); get(CAPEND); cp(241); jnz('capacity_small'); zero(); label('capacity_small'); ret()
 label('capcheck'); emit(0xe5); hl(CAPEND); emit(0xbe,0xe1); ret()
 label('sd_capacity'); get(CAPEND); emit(0x3d,0x5f,0x16,0); ret()
