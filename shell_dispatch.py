"""Structural audit: extracted ROM emitter; layout and ABI unchanged."""
def build_shell_dispatch(g):
 globals().update(g)
 # Parse command in-place. ARG points to argument text (possibly empty).
 label('execute'); call('clearout'); call('dispatch'); jp('viewrender'); label('dispatch'); hl(CMD); label('split'); emit(0x7e,0xb7); jz('savearg'); cp(32); jz('splitspace'); emit(0x23); jp('split'); label('splitspace'); emit(0x36,0,0x23); label('skipspaces'); emit(0x7e); cp(32); jnz('savearg'); emit(0x23); jp('skipspaces'); label('savearg'); emit(0x7d); put(ARG); emit(0x7c); put(ARG+1)
 jp('vfs_dispatch')
 label('getarg'); get(ARG); emit(0x6f); get(ARG+1); emit(0x67); ret()
 label('getcontent'); get(CONTENT); emit(0x6f); get(CONTENT+1); emit(0x67); ret()
 for c,s in [('help','helptext'),('mem','memtext'),('ver','vertext'),('abi','abitext'),('help2','help2text'),('mount','mounttext'),('help3','help3text'),('help4','help4text')]: label('do_'+c); printstr(s); ret()
 label('do_clear'); call('clearout'); ret()
 label('do_echo'); call('getarg'); call('puts'); ret()
