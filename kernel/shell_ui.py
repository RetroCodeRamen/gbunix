"""Structural audit: extracted ROM emitter; layout and ABI unchanged."""
def build_shell_ui(g):
 globals().update(g)
 # Wait once per frame; use rising button edges.
 label('main'); call('bg_tick'); label('wait_visible'); ldhget(0x44); cp(144); jnc('wait_visible'); label('wait_blank'); ldhget(0x44); cp(144); jc('wait_blank'); call('joy'); put(KEYS); emit(0x47); get(PREV); emit(0x2f,0xa0,0x4f,0x78); put(PREV); emit(0x79,0xb7); jz('main'); emit(0x47)
 # B+Select clears command (check current held keys, when a new key is pressed).
 get(KEYS); emit(0xe6,0x60); cp(0x60); jnz('notclear'); zero(); put(LEN); put(CMD); jp('refresh')
 label('notclear'); get(KEYS); emit(0xe6,0x24); cp(0x24); jz('scrollup'); get(KEYS); emit(0xe6,0x28); cp(0x28); jz('scrolldown'); emit(0x78,0xe6,0x80); jnz('key_start'); emit(0x78,0xe6,0x40); jnz('key_select'); emit(0x78,0xe6,0x20); jnz('key_b'); emit(0x78,0xe6,0x10); jnz('key_a'); emit(0x78,0xe6,0x01); jnz('key_right'); emit(0x78,0xe6,0x02); jnz('key_left'); emit(0x78,0xe6,0x04); jnz('key_up'); emit(0x78,0xe6,0x08); jnz('key_down'); jp('main')
 label('scrollup'); get(VIEW); emit(0xb7); jz('main'); emit(0x3d); put(VIEW); jp('refresh'); label('scrolldown'); get(VIEW); cp(25); jnc('main'); emit(0xc6,7,0x47); get(ROW); emit(0xb8); jc('main'); get(VIEW); emit(0x3c); put(VIEW); jp('refresh'); label('key_right'); get(CUR); emit(0x3c); cp(40); jnz('savecur'); zero(); jp('savecur')
 label('key_left'); get(CUR); emit(0xb7); jnz('leftdec'); ld(40); label('leftdec'); emit(0x3d); jp('savecur')
 label('key_up'); get(CUR); cp(10); jnc('upsub'); emit(0xc6,40); label('upsub'); emit(0xd6,10); jp('savecur')
 label('key_down'); get(CUR); emit(0xc6,10); cp(40); jc('savecur'); emit(0xd6,40); label('savecur'); put(CUR); jp('refresh')
 label('key_select'); get(MODE); emit(0x3c); cp(3); jnz('savemode'); zero(); label('savemode'); put(MODE); jp('refresh')
 label('key_b'); get(LEN); emit(0xb7); jz('main'); emit(0x3d); put(LEN); emit(0x5f,0x16,0); hl(CMD); emit(0x19); zero(); emit(0x77); jp('refresh')
 label('key_a'); get(LEN); cp(37); jnc('main'); call('keyboard'); get(CUR); emit(0x5f,0x16,0,0x19,0x7e,0x47); get(LEN); emit(0x5f,0x16,0); hl(CMD); emit(0x19,0x78,0x22); zero(); emit(0x77); get(LEN); emit(0x3c); put(LEN); jp('refresh')
 label('key_start'); call('execute'); zero(); put(LEN); put(CMD); label('refresh'); call('drawui'); call('render'); jp('main')
