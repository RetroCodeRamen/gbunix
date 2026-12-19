"""Kernel text output and LCD rendering services."""
from kernel.state import COLS, SCREEN_ROWS, OUTPUT_ROWS, VISIBLE_OUTPUT_ROWS, CONSOLE_HEAD, CONSOLE_SESSION
def build_console_core(g):
 globals().update(g)
 # Fixed ROM. Restore the console without changing IME or touching VBK.
 label('gfx_console'); ldhget(0x40); emit(0xe6,0xf5); ldhput(0x40); ret()
 # Copy one bounded row at a time with interrupt sources masked. Keep IME
 # unchanged, preserve IE and pending IF; the timer can run between rows.
 label('render'); hl(SCREEN); de(0x9800); emit(0x06,SCREEN_ROWS); label('renderrow'); ldhget(0xff); emit(0xf5); zero(); ldhput(0xff); emit(0x0e,COLS); label('rendercol'); label('vrwait'); ldhget(0x41); emit(0xe6,3); cp(2); jnc('vrwait'); emit(0x2a,0x12,0x13,0x0d); jnz('rendercol'); emit(0xf1); ldhput(0xff); emit(0x7b,0xc6,12,0x5f,0x7a,0xce,0,0x57,0x05); jnz('renderrow'); ret()
 # 32-line output buffer, 7 visible lines. Opt-in session ring retains output.
 label('clearout'); zero(); put(OUT); put(ROW); put(VIEW); put(CONSOLE_HEAD); hl(SCROLL); bc(COLS*OUTPUT_ROWS); label('outclearloop'); ld(32); emit(0x22,0x0b,0x78,0xb1); jnz('outclearloop'); ret()
 # A=row, HL=scroll row address; B preserved.
 label('rowaddr'); emit(0xc5,0x47); get(CONSOLE_HEAD); emit(0x80,0xe6,31,0x6f,0x26,0,0x54,0x5d,0x29,0x29,0x19,0x29,0x29); de(SCROLL); emit(0x19,0xc1); ret()
 label('viewrender'); get(VIEW); call('rowaddr'); de(SCREEN+40); emit(0x06,VISIBLE_OUTPUT_ROWS)
 label('viewrow'); emit(0x0e,COLS); label('viewcopy'); emit(0x2a,0x12,0x13,0x0d); jnz('viewcopy')
 emit(0x7c); cp((SCROLL+COLS*OUTPUT_ROWS)>>8); jnz('viewnext'); emit(0x7d); cp((SCROLL+COLS*OUTPUT_ROWS)&255); jnz('viewnext'); hl(SCROLL)
 label('viewnext'); emit(0x05); jnz('viewrow'); ret()
 label('puts'); emit(0x2a,0xb7); jz('putsdone'); emit(0xe5); call('putc'); emit(0xe1); jp('puts'); label('putsdone'); ret()
 label('putc'); cp(10); jz('newline'); emit(0x47); get(ROW); cp(OUTPUT_ROWS); jc('putrow'); get(CONSOLE_SESSION); emit(0xb7); jz('putdone'); call('console_evict'); label('putrow'); call('rowaddr'); get(OUT); emit(0x5f,0x16,0,0x19,0x70); get(OUT); emit(0x3c); cp(COLS); jz('nextrow'); put(OUT); label('putdone'); ret()
 label('newline'); get(OUT); emit(0xb7); jz('putdone'); label('nextrow'); zero(); put(OUT); get(ROW); cp(OUTPUT_ROWS); jnc('putdone'); emit(0x3c); put(ROW); ret()
 # Viewport operations: carry set when movement is unavailable.
 label('console_up'); get(VIEW); emit(0xb7); jz('console_no_move'); emit(0x3d); put(VIEW); zero(); ret()
 label('console_down'); get(VIEW); cp(OUTPUT_ROWS-VISIBLE_OUTPUT_ROWS); jnc('console_no_move'); emit(0xc6,VISIBLE_OUTPUT_ROWS,0x47); get(ROW); emit(0xb8); jc('console_no_move'); get(VIEW); emit(0x3c); put(VIEW); zero(); ret()
 label('console_no_move'); emit(0x37); ret()
 label('console_tail'); get(ROW); cp(VISIBLE_OUTPUT_ROWS); jc('console_tail_zero'); emit(0xd6,VISIBLE_OUTPUT_ROWS-1); cp(OUTPUT_ROWS-VISIBLE_OUTPUT_ROWS+1); jc('console_tail_set'); ld(OUTPUT_ROWS-VISIBLE_OUTPUT_ROWS); jp('console_tail_set'); label('console_tail_zero'); zero(); label('console_tail_set'); put(VIEW); ret()
