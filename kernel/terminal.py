"""Full-screen character-cell terminal services. All coordinates zero based."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, NATIVE_ACTIVE, TERMINAL_PID
def build_terminal(g):
 globals().update(g)
 # Native app only: shell owns the screen otherwise. No direct VRAM writes except render.
 label('term_clear'); call('terminal_owner'); jc('syserr'); hl(SCREEN); bc(360)
 label('term_clear_loop'); ld(32); emit(0x22,0x0b,0x78,0xb1); jnz('term_clear_loop'); call('color_clear'); zero(); ret()
 # B=row C=column A=ASCII tile (bit 7 selects inverse). Preserve bounds.
 label('term_cell'); emit(0x57); call('terminal_owner'); jc('syserr')
 emit(0x78); cp(18); jnc('syserr'); emit(0x79); cp(20); jnc('syserr')
 emit(0x7a,0xe6,127); cp(32); jc('syserr'); cp(127); jnc('syserr')
 # Save tile, calculate y*20+x in constant time.
 emit(0xd5,0x68,0x26,0,0x54,0x5d,0x29,0x29,0x19,0x29,0x29);de(SCREEN);emit(0x19,0x59,0x16,0,0x19,0xd1,0x72);zero();ret()
 label('term_refresh'); call('terminal_owner'); jc('syserr'); call('gfx_console'); call('render'); call('color_render'); zero(); ret()
 # Wait for a fresh press and its release; return the raw joypad mask in A.
 label('term_key');call('terminal_owner');jc('syserr'); call('stdin_release')
 label('term_poll'); call('stdin_frame'); call('input_sample'); emit(0xb7); jnz('term_pressed'); call('proc_yield'); jp('term_poll')
 label('term_pressed');
 emit(0x47,0xc5); call('stdin_release'); emit(0xc1,0x78,0xb7); ret()
 # SDCC call(0) wrapper: 3 unsigned int stack args, DE result 0/-1.
 label('term_sdcc_cell'); hl(2); emit(0x39,0x2a,0x47,0x2a,0xb7); jnz('term_sdcc_fail')
 emit(0x2a,0x4f,0x2a,0xb7); jnz('term_sdcc_fail')
 emit(0x2a,0x57,0x7e,0xb7); jnz('term_sdcc_fail'); emit(0x7a); call('term_cell'); jc('term_sdcc_fail'); de(0); ret()
 label('term_sdcc_key'); call('term_key'); jc('term_sdcc_fail'); emit(0x5f,0x16,0); ret()
 label('term_sdcc_fail'); de(0xffff); ret()

 # Public console services; directory rendering does not invoke shell dispatch.
 label('sd_console_pwd'); call('terminal_owner'); jc('sd_fail'); call('console_pwd'); de(0); ret()
 label('sd_console_list'); call('terminal_owner'); jc('sd_fail'); hl(2); emit(0x39,0x2a,0x66,0x6f); call('console_list'); jp('sd_result')
 label('sd_console_reset'); call('terminal_owner'); jc('sd_fail'); call('clearout'); de(0); ret()

def build_terminal_owner(g):
 globals().update(g)
 label('terminal_owner'); get(GROUP_ACTIVE); emit(0xb7); jz('terminal_native'); emit(0xc5);get(TERMINAL_PID);emit(0x47);get(CURRENT_PID);emit(0xb8,0xc1);jnz('syserr');emit(0xb7);jz('syserr'); label('terminal_native'); get(NATIVE_ACTIVE); emit(0xb7); jz('syserr'); zero(); ret()
