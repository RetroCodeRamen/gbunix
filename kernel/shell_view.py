"""Shared console input presentation (recovery and native stdin)."""
def build_shell_view(g):
 globals().update(g)
 label('service_keyboard_char');call('keyboard');get(CUR);emit(0x5f,0x16,0,0x19,0x7e);ret()
 # Screen string: copyz writes trailing zero (blank tile).
 label('keyboard'); get(MODE); emit(0xb7); jz('kb0'); cp(1); jz('kb1'); hl('keys2'); ret(); label('kb0'); hl('keys0'); ret(); label('kb1'); hl('keys1'); ret()
 label('service_drawui'); call('viewrender'); hl(SCREEN+180); emit(0x06,40); label('promptclear'); ld(32); emit(0x22,0x05); jnz('promptclear'); ld(36); put(SCREEN+180); hl(CMD); de(SCREEN+182); call('copyz'); get(LEN); emit(0x5f,0x16,0); hl(SCREEN+182); emit(0x19,0x36,95)
 label('service_keyboard_draw')
 # status line mode
 copy('status0',SCREEN+220); get(MODE); emit(0xb7); jz('drawkeys'); cp(1); jz('statusupper'); copy('status2',SCREEN+220); jp('drawkeys'); label('statusupper'); copy('status1',SCREEN+220)
 label('drawkeys'); call('keyboard'); de(SCREEN+240); emit(0x06,0); label('drawkeyloop'); emit(0x2a); cp(32); jnz('keyvisible'); ld(95); label('keyvisible'); emit(0x4f); get(CUR); emit(0xb8,0x79); jnz('drawnormal'); emit(0xc6,128); label('drawnormal'); emit(0x12,0x13); ld(32); emit(0x12,0x13,0x04,0x78); cp(40); jnz('drawkeyloop'); ret()
 for n,s in {
'status0':'[abc]  KEYBOARD     ','status1':'[ABC]  KEYBOARD     ','status2':'[!?#]  KEYBOARD     ',
'keys0':'qwertyuiop'+'asdfghjkl '+'zxcvbnm.,/'+'1234567890',
'keys1':'QWERTYUIOP'+'ASDFGHJKL '+'ZXCVBNM.,/'+'1234567890',
'keys2':'!@#$%^&*()'+'-_=+[]{}; '+'\'":<>?\\|`~'+'0123456789',
 }.items():string(n,s)
