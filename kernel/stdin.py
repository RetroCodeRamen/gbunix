"""Blocking line-oriented console input, backed by the existing joypad keyboard."""
from kernel.state import GROUP_ACTIVE, NATIVE_ACTIVE
def build_stdin(g):
 globals().update(g)
 POS=0xc950; END=0xc951; EOF=0xc952; BUF=0xc960
 label('stdin_reset'); zero(); put(POS); put(END); put(EOF); put(0xc696); ret()
 # Returns A byte, carry clear; carry set on EOF. No app memory touched.
 label('stdin_char'); get(GROUP_ACTIVE); emit(0xb7); jnz('stdin_eof'); get(NATIVE_ACTIVE); emit(0xb7); jz('stdin_eof'); get(EOF); emit(0xb7); jnz('stdin_eof'); get(POS); emit(0x47); get(END); emit(0xb8); jnz('stdin_take'); call('stdin_line'); get(EOF); emit(0xb7); jnz('stdin_eof')
 label('stdin_take'); get(POS); emit(0x5f,0x16,0,0x3c); put(POS); hl(BUF); emit(0x19,0x7e,0xb7); ret()
 label('stdin_eof'); ld(255); emit(0x37); ret()
 label('stdin_line'); zero(); put(LEN); put(CMD); put(POS); put(END); call('stdin_draw'); call('stdin_release')
 label('stdin_poll'); call('stdin_frame'); call('joy'); emit(0xb7); jz('stdin_poll'); emit(0x47,0xe6,0xa0); cp(0xa0); jz('stdin_cancel'); emit(0x78,0xe6,0x80); jnz('stdin_submit'); emit(0x78,0xe6,0x40); jnz('stdin_mode'); emit(0x78,0xe6,0x20); jnz('stdin_back'); emit(0x78,0xe6,0x10); jnz('stdin_add'); emit(0x78,0xe6,1); jnz('stdin_right'); emit(0x78,0xe6,2); jnz('stdin_left'); emit(0x78,0xe6,4); jnz('stdin_up'); emit(0x78,0xe6,8); jnz('stdin_down'); jp('stdin_again')
 label('stdin_right'); get(CUR); emit(0x3c); cp(40); jnz('stdin_cur'); zero(); jp('stdin_cur')
 label('stdin_left'); get(CUR); emit(0xb7); jnz('stdin_left_dec'); ld(40); label('stdin_left_dec'); emit(0x3d); jp('stdin_cur')
 label('stdin_up'); get(CUR); cp(10); jnc('stdin_up_sub'); emit(0xc6,40); label('stdin_up_sub'); emit(0xd6,10); jp('stdin_cur')
 label('stdin_down'); get(CUR); emit(0xc6,10); cp(40); jc('stdin_cur'); emit(0xd6,40); label('stdin_cur'); put(CUR); jp('stdin_again')
 label('stdin_mode'); get(MODE); emit(0x3c); cp(3); jnz('stdin_mode_save'); zero(); label('stdin_mode_save'); put(MODE); jp('stdin_again')
 label('stdin_back'); get(LEN); emit(0xb7); jz('stdin_again'); emit(0x3d); put(LEN); emit(0x5f,0x16,0); hl(CMD); emit(0x19); zero(); emit(0x77); jp('stdin_again')
 label('stdin_add'); get(LEN); cp(37); jnc('stdin_again'); call('keyboard'); get(CUR); emit(0x5f,0x16,0,0x19,0x7e,0x47); get(LEN); emit(0x5f,0x16,0); hl(CMD); emit(0x19,0x78,0x22); zero(); emit(0x77); get(LEN); emit(0x3c); put(LEN)
 label('stdin_again'); call('stdin_draw'); call('stdin_release'); jp('stdin_poll')
 label('stdin_submit'); hl(CMD); de(BUF); call('copyz'); get(LEN); emit(0x5f,0x16,0,0x3c); put(END); hl(BUF); emit(0x19,0x36,10); hl(CMD); call('puts'); ld(10); call('putc'); jp('stdin_finish')
 label('stdin_cancel'); ld(1); put(EOF)
 label('stdin_finish'); zero(); put(LEN); put(CMD); call('stdin_release'); call('stdin_draw'); ret()
 label('stdin_release'); call('stdin_frame'); call('joy'); emit(0xb7); jnz('stdin_release'); ret()
 label('stdin_frame'); label('stdin_wait_visible'); ldhget(0x44); cp(144); jnc('stdin_wait_visible'); label('stdin_wait_blank'); ldhget(0x44); cp(144); jc('stdin_wait_blank'); ret()
 label('stdin_draw'); get(ROW); cp(7); jc('stdin_view_zero'); emit(0xd6,6); cp(26); jc('stdin_view_set'); ld(25); jp('stdin_view_set'); label('stdin_view_zero'); zero(); label('stdin_view_set'); put(VIEW); call('drawui'); ld(62); put(SCREEN+180); copy('stdin_submit_control',SCREEN+320); copy('stdin_control',SCREEN+340); call('render'); ret()
 string('stdin_submit_control','A:TYPE B:DEL ST:OK'); string('stdin_control','SEL:PAGE B+ST:EOF')
