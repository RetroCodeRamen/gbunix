"""Structural audit: extracted ROM emitter; layout and ABI unchanged."""
def build_console_core(g):
 globals().update(g)
 # Screen string: copyz writes trailing zero (blank tile).
 label('keyboard'); get(MODE); emit(0xb7); jz('kb0'); cp(1); jz('kb1'); hl('keys2'); ret(); label('kb0'); hl('keys0'); ret(); label('kb1'); hl('keys1'); ret()
 label('drawui'); call('viewrender'); hl(SCREEN+180); emit(0x06,40); label('promptclear'); ld(32); emit(0x22,0x05); jnz('promptclear'); ld(36); put(SCREEN+180); hl(CMD); de(SCREEN+182); call('copyz'); get(LEN); emit(0x5f,0x16,0); hl(SCREEN+182); emit(0x19,0x36,95)
 # status line mode
 copy('status0',SCREEN+220); get(MODE); emit(0xb7); jz('drawkeys'); cp(1); jz('statusupper'); copy('status2',SCREEN+220); jp('drawkeys'); label('statusupper'); copy('status1',SCREEN+220)
 label('drawkeys'); call('keyboard'); de(SCREEN+240); emit(0x06,0); label('drawkeyloop'); emit(0x2a); cp(32); jnz('keyvisible'); ld(95); label('keyvisible'); emit(0x4f); get(CUR); emit(0xb8,0x79); jnz('drawnormal'); emit(0xc6,128); label('drawnormal'); emit(0x12,0x13); ld(32); emit(0x12,0x13,0x04,0x78); cp(40); jnz('drawkeyloop'); ret()
 # Copy 20 columns x 18 rows into 32-column hardware map, wait while PPU mode 3.
 label('render'); hl(SCREEN); de(0x9800); emit(0x06,18); label('renderrow'); emit(0x0e,20); label('rendercol'); label('vrwait'); ldhget(0x41); emit(0xe6,3); cp(2); jnc('vrwait'); emit(0x2a,0x12,0x13,0x0d); jnz('rendercol'); emit(0x7b,0xc6,12,0x5f,0x7a,0xce,0,0x57,0x05); jnz('renderrow'); ret()
 # 32-line output buffer, 7 visible lines. New command resets viewport.
 label('clearout'); zero(); put(OUT); put(ROW); put(VIEW); hl(SCROLL); bc(640); label('outclearloop'); ld(32); emit(0x22,0x0b,0x78,0xb1); jnz('outclearloop'); ret()
 # A=row, HL=scroll row address; B preserved.
 label('rowaddr'); hl(SCROLL); emit(0xb7); jz('rowdone'); de(20); label('rowloop'); emit(0x19,0x3d); jnz('rowloop'); label('rowdone'); ret()
 label('viewrender'); get(VIEW); call('rowaddr'); de(SCREEN+40); emit(0x06,140); label('viewcopy'); emit(0x2a,0x12,0x13,0x05); jnz('viewcopy'); ret()
 label('puts'); emit(0x2a,0xb7); jz('putsdone'); emit(0xe5); call('putc'); emit(0xe1); jp('puts'); label('putsdone'); ret()
 label('putc'); cp(10); jz('newline'); emit(0x47); get(ROW); cp(32); jnc('putdone'); call('rowaddr'); get(OUT); emit(0x5f,0x16,0,0x19,0x70); get(OUT); emit(0x3c); cp(20); jz('nextrow'); put(OUT); label('putdone'); ret()
 label('newline'); get(OUT); emit(0xb7); jz('putdone'); label('nextrow'); zero(); put(OUT); get(ROW); cp(32); jnc('putdone'); emit(0x3c); put(ROW); ret()
