"""Structural audit: extracted ROM emitter; layout and ABI unchanged."""
def build_shell_ui(g):
 globals().update(g)
 # Wait once per frame; use rising button edges.
 label('main'); call('bg_tick'); label('wait_visible'); ldhget(0x44); cp(144); jnc('wait_visible'); label('wait_blank'); ldhget(0x44); cp(144); jc('wait_blank'); call('joy'); put(KEYS); emit(0x47); get(PREV); emit(0x2f,0xa0,0x4f,0x78); put(PREV); emit(0x79,0xb7); jz('main'); emit(0x47)
 # B+Select clears command (check current held keys, when a new key is pressed).
 get(KEYS); emit(0xe6,0x60); cp(0x60); jnz('notclear'); zero(); put(LEN); put(CMD); jp('refresh')
 label('notclear'); get(KEYS); emit(0xe6,0x24); cp(0x24); jz('scrollup'); get(KEYS); emit(0xe6,0x28); cp(0x28); jz('scrolldown'); emit(0x78,0xe6,0x80); jnz('key_start'); emit(0x78,0xe6,0x40); jnz('key_select'); emit(0x78,0xe6,0x20); jnz('key_b'); emit(0x78,0xe6,0x10); jnz('key_a'); emit(0x78,0xe6,0x01); jnz('key_right'); emit(0x78,0xe6,0x02); jnz('key_left'); emit(0x78,0xe6,0x04); jnz('key_up'); emit(0x78,0xe6,0x08); jnz('key_down'); jp('main')
 label('scrollup'); call('console_up'); jc('main'); jp('refresh'); label('scrolldown'); call('console_down'); jc('main'); jp('refresh');
 for key,edit in [('right','right'),('left','left'),('up','up'),('down','down'),('select','mode'),('b','back'),('a','add')]:
  label('key_'+key);call('edit_'+edit)
  if key in ('a','b'):jc('main')
  jp('refresh')
 label('key_start'); call('execute'); zero(); put(LEN); put(CMD); label('refresh'); call('drawui'); call('render'); jp('main')

 # Resident keyboard edit primitives. Carry reports a blocked insertion/deletion.
 label('edit_right');get(CUR);emit(0x3c);cp(40);jnz('edit_cur');zero();jp('edit_cur')
 label('edit_left');get(CUR);emit(0xb7);jnz('edit_left_dec');ld(40);label('edit_left_dec');emit(0x3d);jp('edit_cur')
 label('edit_up');get(CUR);cp(10);jnc('edit_up_sub');emit(0xc6,40);label('edit_up_sub');emit(0xd6,10);jp('edit_cur')
 label('edit_down');get(CUR);emit(0xc6,10);cp(40);jc('edit_cur');emit(0xd6,40)
 label('edit_cur');put(CUR);ret()
 label('edit_mode');get(MODE);emit(0x3c);cp(3);jnz('edit_modesave');zero();label('edit_modesave');put(MODE);ret()
 label('edit_back');get(LEN);emit(0xb7);jz('edit_blocked');emit(0x3d);put(LEN);emit(0x5f,0x16,0);hl(CMD);emit(0x19);zero();emit(0x77);ret()
 label('edit_add');get(LEN);cp(37);jnc('edit_blocked');call('keyboard');get(CUR);emit(0x5f,0x16,0,0x19,0x7e,0x47);get(LEN);emit(0x5f,0x16,0);hl(CMD);emit(0x19,0x78,0x22);zero();emit(0x77);get(LEN);emit(0x3c);put(LEN);zero();ret()
 label('edit_blocked');emit(0x37);ret()
