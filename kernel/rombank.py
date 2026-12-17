"""Fixed-bank MBC5 reader. No code or calls in switchable ROM while mapped.
All calls restore bank 1, preserve SRAM/WRAM selection, and mask timer
interrupts only during the bounded transfer. Trusted app pointers only.
"""
from kernel.state import GROUP_ACTIVE
def build_rombank(g):
 globals().update(g)
 RB=0xc6da; OFF=0xc6dc; DST=0xc6de; CNT=0xc6e0
 def load16(a):get(a);emit(0x6f);get(a+1);emit(0x67)
 def store16(a):emit(0x7d);put(a);emit(0x7c);put(a+1)
 def incbank():
  hl(RB);emit(0x34);jnz('rom_inc_done');emit(0x23,0x34);label('rom_inc_done')
 # C call(0): bank, offset, buffer, count (all 16-bit).
 label('sd_rom_read');hl(2);emit(0x39)
 for a in (RB,OFF,DST):
  emit(0x2a);put(a);emit(0x2a);put(a+1)
 emit(0x2a);put(CNT);emit(0x7e,0xb7);jnz('sd_fail')
 # Validate destination wholly within current app's WRAM bank.
 get(DST+1);cp(0xd0);jc('sd_fail');cp(0xe0);jnc('sd_fail')
 load16(DST);get(CNT);emit(0x5f,0x16,0,0x19);de(0xe000);call('cmp16');jc('rom_dst_ok');jnz('sd_fail')
 label('rom_dst_ok');get(OFF+1);cp(0x40);jnc('sd_fail')
 # Header size code 0..8 -> 2..512 banks.
 get(0x148);cp(9);jnc('sd_fail');emit(0x47);hl(2)
 label('rom_limit_loop');emit(0x78,0xb7);jz('rom_limit_ready');emit(0x29,0x05);jp('rom_limit_loop')
 label('rom_limit_ready');emit(0x54,0x5d);load16(RB);call('cmp16');jnc('sd_fail')
 # If crossing 16 KiB boundary, also validate the next bank.
 emit(0xd5);load16(OFF);get(CNT);emit(0x5f,0x16,0,0x19);de(0x4000);call('cmp16');emit(0xd1);jc('rom_range_ok');jz('rom_range_ok')
 load16(RB);emit(0x23);call('cmp16');jnc('sd_fail')
 label('rom_range_ok');get(CNT);emit(0xb7);jz('sd_result')
 # All validation complete: no calls to bank 1 until mapping restored.
 emit(0xf3);call('rom_map');load16(OFF);emit(0x7c,0xc6,0x40,0x67);get(DST);emit(0x5f);get(DST+1);emit(0x57);get(CNT);emit(0x47)
 label('rom_copy');emit(0x2a,0x12,0x13,0x05);jz('rom_restore');emit(0x7c);cp(0x80);jnz('rom_copy')
 incbank();call('rom_map');hl(0x4000);jp('rom_copy')
 label('rom_restore');ld(1);put(0x2000);zero();put(0x3000)
 get(GROUP_ACTIVE);emit(0xb7);jz('rom_read_done');emit(0xfb)
 label('rom_read_done');get(CNT);emit(0xb7);jp('sd_result')
 label('rom_map');get(RB);put(0x2000);get(RB+1);put(0x3000);ret()
