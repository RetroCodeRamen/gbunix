"""CGB terminal row palette selection. Font uses indices 0 and 3."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, NATIVE_ACTIVE
def build_color(g):
 globals().update(g)
 ROWS=0xca00
 # Original shell palette, then navy/cream, teal/white, green, amber, red, gray, blue.
 palettes=[(0x77ff,0x4ed5,0x2529,0x0c83),(0x24a3,0x3189,0x56b5,0x7fff),(0x3500,0x4e00,0x5ef0,0x7fff),(0x1b04,0x2788,0x43ca,0x7fff),(0x0dff,0x1aff,0x427f,0x0806),(0x10b2,0x25b9,0x4e7f,0x7fff),(0x56b5,0x4631,0x318c,0x18c6),(0x7f10,0x6eab,0x4d28,0x1003)]
 label('color_init');ld(0x80);ldhput(0x68);hl('color_data');emit(0x06,64)
 label('color_init_loop');emit(0x2a);ldhput(0x69);emit(0x05);jnz('color_init_loop');jp('color_clear')
 label('color_clear');hl(ROWS);emit(0x06,180)
 label('color_clear_loop');zero();emit(0x22,0x05);jnz('color_clear_loop');ret()
 label('sd_rowcolor');get(NATIVE_ACTIVE);emit(0xb7);jz('sd_fail');get(GROUP_ACTIVE);emit(0xb7);jz('color_owner');get(CURRENT_PID);cp(1);jnz('sd_fail')
 label('color_owner');hl(2);emit(0x39,0x2a);cp(18);jnc('sd_fail');emit(0x47,0x2a,0xb7);jnz('sd_fail')
 emit(0x2a);cp(8);jnc('sd_fail');emit(0x4f,0x7e,0xb7);jnz('sd_fail')
 emit(0x78);call('color_rowaddr');emit(0x79,0xcb,0x37,0xb1,0x06,10)
 label('color_fill');emit(0x22,0x05);jnz('color_fill');zero();jp('sd_result')
 # A=row, HL points to packed row; preserve BC.
 label('color_rowaddr');hl(ROWS);de(10);emit(0xb7);jz('color_addr_done')
 label('color_addr_loop');emit(0x19,0x3d);jnz('color_addr_loop')
 label('color_addr_done');ret()
 label('sd_cellcolor');get(NATIVE_ACTIVE);emit(0xb7);jz('sd_fail');get(GROUP_ACTIVE);emit(0xb7);jz('cellcolor_owner');get(CURRENT_PID);cp(1);jnz('sd_fail')
 label('cellcolor_owner');hl(2);emit(0x39,0x2a);cp(18);jnc('sd_fail');emit(0x47,0x2a,0xb7);jnz('sd_fail')
 emit(0x2a);cp(20);jnc('sd_fail');emit(0x4f,0x2a,0xb7);jnz('sd_fail')
 emit(0x2a);cp(8);jnc('sd_fail');put(0xc9a7);emit(0x7e,0xb7);jnz('sd_fail')
 emit(0x78);call('color_rowaddr');emit(0x79,0x0f,0xe6,127,0x5f,0x16,0,0x19,0x79,0xe6,1);jnz('cellcolor_odd')
 get(0xc9a7);emit(0x47,0x7e,0xe6,0xf0,0xb0,0x77);zero();jp('sd_result')
 label('cellcolor_odd');get(0xc9a7);emit(0xcb,0x37,0x47,0x7e,0xe6,15,0xb0,0x77);zero();jp('sd_result')
 label('color_render');ld(1);ldhput(0x4f);hl(ROWS);de(0x9800);emit(0x06,18)
 label('color_row');emit(0x0e,20)
 label('color_col')
 emit(0x79,0xe6,1);jnz('color_high');emit(0x7e,0xe6,7);jp('color_write')
 label('color_high');emit(0x2a,0xcb,0x37,0xe6,7)
 label('color_write');emit(0xf5);label('color_wait');ldhget(0x41);emit(0xe6,3);cp(2);jnc('color_wait');emit(0xf1,0x12,0x13,0x0d);jnz('color_col')
 emit(0x7b,0xc6,12,0x5f,0x7a,0xce,0,0x57,0x05);jnz('color_row');zero();ldhput(0x4f);ret()
 label('color_data')
 for pal in palettes:
  for v in pal:emit(v&255,v>>8)
