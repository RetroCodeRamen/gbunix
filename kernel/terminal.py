"""Full-screen character-cell terminal services. All coordinates zero based."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, NATIVE_ACTIVE
def build_terminal(g):
 globals().update(g)
 # Native app only: shell owns the screen otherwise. No direct VRAM writes except render.
 label('term_clear'); get(GROUP_ACTIVE); emit(0xb7); jz('term_clear_owner'); get(CURRENT_PID); cp(1); jnz('syserr'); label('term_clear_owner'); get(NATIVE_ACTIVE); emit(0xb7); jz('syserr'); hl(SCREEN); bc(360)
 label('term_clear_loop'); ld(32); emit(0x22,0x0b,0x78,0xb1); jnz('term_clear_loop'); call('color_clear'); zero(); ret()
 # B=row C=column A=ASCII tile (bit 7 selects inverse). Preserve bounds.
 label('term_cell'); emit(0x57); get(GROUP_ACTIVE); emit(0xb7); jz('term_cell_owner'); get(CURRENT_PID); cp(1); jnz('syserr'); label('term_cell_owner'); get(NATIVE_ACTIVE); emit(0xb7); jz('syserr')
 emit(0x78); cp(18); jnc('syserr'); emit(0x79); cp(20); jnc('syserr')
 emit(0x7a,0xe6,127); cp(32); jc('syserr'); cp(127); jnc('syserr')
 # Save tile on fixed kernel stack, compute y*20+x with a bounded loop.
 emit(0xd5); hl(SCREEN); de(20); emit(0x78,0xb7); jz('term_col')
 label('term_row'); emit(0x19,0x3d); jnz('term_row')
 label('term_col'); emit(0x59,0x16,0,0x19,0xd1,0x72); zero(); ret()
 label('term_refresh'); get(GROUP_ACTIVE); emit(0xb7); jz('term_refresh_owner'); get(CURRENT_PID); cp(1); jnz('syserr'); label('term_refresh_owner'); get(NATIVE_ACTIVE); emit(0xb7); jz('syserr'); call('render'); call('color_render'); zero(); ret()
 # Wait for a fresh press and its release; return the raw joypad mask in A.
 label('term_key'); get(GROUP_ACTIVE); emit(0xb7); jnz('syserr'); get(NATIVE_ACTIVE); emit(0xb7); jz('syserr'); call('stdin_release')
 label('term_poll'); call('stdin_frame'); call('joy'); emit(0xb7); jz('term_poll')
 emit(0x47,0xc5); call('stdin_release'); emit(0xc1,0x78,0xb7); ret()
 # SDCC call(0) wrapper: 3 unsigned int stack args, DE result 0/-1.
 label('term_sdcc_cell'); hl(2); emit(0x39,0x2a,0x47,0x2a,0xb7); jnz('term_sdcc_fail')
 emit(0x2a,0x4f,0x2a,0xb7); jnz('term_sdcc_fail')
 emit(0x2a,0x57,0x7e,0xb7); jnz('term_sdcc_fail'); emit(0x7a); call('term_cell'); jc('term_sdcc_fail'); de(0); ret()
 label('term_sdcc_key'); call('term_key'); jc('term_sdcc_fail'); emit(0x5f,0x16,0); ret()
 label('term_sdcc_fail'); de(0xffff); ret()
