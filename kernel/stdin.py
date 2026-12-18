"""Blocking line-oriented console input, backed by the existing joypad keyboard."""
from kernel.state import GROUP_ACTIVE, NATIVE_ACTIVE
def build_stdin(g):
 globals().update(g)
 POS=0xc950; END=0xc951; EOF=0xc952; RAWLINE=0xc953; BUF=0xc960
 label('stdin_reset'); zero(); put(POS); put(END); put(EOF); put(RAWLINE); put(0xc696); ret()
 # Returns A byte, carry clear; carry set on EOF. No app memory touched.
 label('stdin_char'); jp('stream_get'); label('stdin_terminal'); call('terminal_owner');jc('stdin_eof'); get(EOF); emit(0xb7); jnz('stdin_eof'); get(POS); emit(0x47); get(END); emit(0xb8); jnz('stdin_take'); call('stdin_line'); get(EOF); emit(0xb7); jnz('stdin_eof')
 label('stdin_take'); get(POS); emit(0x5f,0x16,0,0x3c); put(POS); hl(BUF); emit(0x19,0x7e,0xb7); ret()
 label('stdin_eof'); ld(255); emit(0x37); ret()
 label('stdin_line'); zero(); put(LEN); put(CMD); put(POS); put(END); call('history_begin'); call('stdin_draw'); call('init_mark_ready'); call('stdin_release')
 label('stdin_poll'); call('stdin_frame'); call('joy'); emit(0xb7); jnz('stdin_key'); call('proc_yield'); jp('stdin_poll'); label('stdin_key'); emit(0x47,0xe6,0xa0); cp(0xa0); jz('stdin_cancel'); emit(0x78); cp(36); jz('stdin_scroll_up'); cp(40); jz('stdin_scroll_down'); cp(68); jz('stdin_hist_up'); cp(72); jz('stdin_hist_down'); emit(0x78,0xe6,0x80); jnz('stdin_submit'); emit(0x78,0xe6,0x40); jnz('stdin_mode'); emit(0x78,0xe6,0x20); jnz('stdin_back'); emit(0x78,0xe6,0x10); jnz('stdin_add'); emit(0x78,0xe6,1); jnz('stdin_right'); emit(0x78,0xe6,2); jnz('stdin_left'); emit(0x78,0xe6,4); jnz('stdin_up'); emit(0x78,0xe6,8); jnz('stdin_down'); jp('stdin_again')
 label('stdin_right'); get(CUR); emit(0x3c); cp(40); jnz('stdin_cur'); zero(); jp('stdin_cur')
 label('stdin_left'); get(CUR); emit(0xb7); jnz('stdin_left_dec'); ld(40); label('stdin_left_dec'); emit(0x3d); jp('stdin_cur')
 label('stdin_up'); get(CUR); cp(10); jnc('stdin_up_sub'); emit(0xc6,40); label('stdin_up_sub'); emit(0xd6,10); jp('stdin_cur')
 label('stdin_down'); get(CUR); emit(0xc6,10); cp(40); jc('stdin_cur'); emit(0xd6,40); label('stdin_cur'); put(CUR); jp('stdin_again')
 label('stdin_mode'); get(MODE); emit(0x3c); cp(3); jnz('stdin_mode_save'); zero(); label('stdin_mode_save'); put(MODE); jp('stdin_again')
 label('stdin_back'); get(LEN); emit(0xb7); jz('stdin_again'); emit(0x3d); put(LEN); emit(0x5f,0x16,0); hl(CMD); emit(0x19); zero(); emit(0x77); jp('stdin_again')
 label('stdin_add'); get(LEN); cp(37); jnc('stdin_again'); call('keyboard'); get(CUR); emit(0x5f,0x16,0,0x19,0x7e,0x47); get(LEN); emit(0x5f,0x16,0); hl(CMD); emit(0x19,0x78,0x22); zero(); emit(0x77); get(LEN); emit(0x3c); put(LEN)
 label('stdin_again'); call('stdin_draw'); call('stdin_release'); jp('stdin_poll')
 from kernel.state import CURRENT_PID, INIT_CHAIN
 label('stdin_submit'); get(CURRENT_PID); cp(1); jnz('stdin_save_input')
 zero(); put(INIT_CHAIN)
 label('stdin_save_input'); call('history_save'); hl(CMD); de(BUF); call('copyz'); get(LEN); emit(0x5f,0x16,0,0x3c); put(END); hl(BUF); emit(0x19,0x36,10); get(RAWLINE); emit(0xb7); jnz('stdin_finish'); hl(CMD); call('puts'); ld(10); call('putc'); jp('stdin_finish')
 label('stdin_cancel'); ld(1); put(EOF)
 label('stdin_finish'); zero(); put(LEN); put(CMD); call('stdin_release'); get(RAWLINE); emit(0xb7); jnz('stdin_finished'); call('stdin_draw'); label('stdin_finished'); ret()
 label('stdin_release'); call('stdin_frame'); call('joy'); emit(0xb7,0xc8); call('proc_yield'); jp('stdin_release')
 label('stdin_frame'); label('stdin_wait_visible'); ldhget(0x44); cp(144); jnc('stdin_wait_visible'); label('stdin_wait_blank'); ldhget(0x44); cp(144); jc('stdin_wait_blank'); ret()
 label('stdin_scroll_up'); call('console_up'); jp('stdin_scrolled')
 label('stdin_scroll_down'); call('console_down')
 label('stdin_scrolled'); call('stdin_redraw'); call('stdin_release'); jp('stdin_poll')
 label('stdin_hist_up'); call('history_older'); jp('stdin_again')
 label('stdin_hist_down'); call('history_newer'); jp('stdin_again')
 label('stdin_draw'); call('console_tail')
 label('stdin_redraw'); call('console_draw_input'); ld(62); put(SCREEN+180); copy('stdin_submit_control',SCREEN+320); copy('stdin_control',SCREEN+340); call('history_allowed'); jc('stdin_render'); copy('stdin_hist_control',SCREEN+340); label('stdin_render'); call('render'); ret()
 string('stdin_submit_control','A:TYPE B:DEL ST:OK '); string('stdin_control','SEL:PAGE B+ST:EOF  '); string('stdin_hist_control','B+UD:SC SEL+UD:HIST')

def build_readline(g):
 globals().update(g)
 # SDCC call(0): char buf[38], title (NUL or 20 bytes), restore_colors (0/1).
 # Same keyboard editor as stdin; no character echo or intermediate render.
 # Separate API so libc getchar/fgets retain their original stream semantics.
 label('sd_console_readline'); call('terminal_owner'); jc('sd_fail')
 hl(6); emit(0x39,0x2a,0x47,0x7e,0xb7); jnz('sd_fail'); emit(0x78); cp(2); jnc('sd_fail'); emit(0xb7); jz('readline_header')
 call('color_clear'); call('color_render')
 label('readline_header'); hl(4); emit(0x39,0x2a,0x66,0x6f); de(SCREEN); emit(0x06,20)
 label('readline_title'); emit(0x7e,0xb7); jz('readline_pad'); emit(0x23,0x12,0x13,0x05); jnz('readline_title'); jp('readline_rule')
 label('readline_pad'); ld(32); emit(0x12,0x13,0x05); jnz('readline_pad')
 label('readline_rule'); emit(0x06,20); ld(45)
 label('readline_rule_loop'); emit(0x12,0x13,0x05); jnz('readline_rule_loop')
 call('stdin_reset'); ld(1); put(0xc953); call('stdin_line'); zero(); put(0xc953)
 get(0xc952); emit(0xb7); jnz('sd_fail')
 # END includes a newline; return the count before it and NUL terminate.
 hl(2); emit(0x39,0x2a,0x56,0x5f); get(0xc951); emit(0x3d,0x47,0xc5); hl(0xc960); emit(0x78,0xb7); jz('readline_copy_done')
 label('readline_copy'); emit(0x2a,0x12,0x13,0x05); jnz('readline_copy')
 label('readline_copy_done'); zero(); emit(0x12); put(0xc950); put(0xc951); emit(0xc1,0x58,0x16,0); ret()
