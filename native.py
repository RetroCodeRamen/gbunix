"""SM83 native process loader, VFS command dispatch and per-process arena."""
def build_native(g):
 globals().update(g)
 AID=0xcb60; AFD=0xcb61; REMN=0xcb62; DEST=0xcb64; HEAP=0xcb66; REQ=0xcb68; ACTIVE=0xcb69; STATUS=0xcb6a; HDR=0xcc80; ARGS=0xcc40; PENDING=0xa004
 def load16(a):get(a);emit(0x6f);get(a+1);emit(0x67)
 def store16(a):emit(0x7d);put(a);emit(0x7c);put(a+1)
 label('app_boot'); zero(); put(ACTIVE); get(PENDING); cp(0xa5); jnz('app_boot_done'); ld(1); put(SAFE); zero(); put(PENDING); label('app_boot_done'); ret()
 # Bare names use /bin then /usr/bin; explicit path names use the resolver.
 label('vfs_dispatch'); hl(CMD); emit(0x7e,0xb7); jz('do_help'); label('app_scan'); emit(0x2a,0xb7); jz('app_bare'); cp(47); jnz('app_scan'); hl(CMD); call('resolve'); jc('app_unknown'); jp('app_found')
 label('app_bare'); hl(CMD); call('strlen'); cp(12); jnc('app_unknown'); hl(CMD); de(NAME); call('copyz'); ld(BIN); put(PARENT); call('lookup'); cp(ROOT); jnz('app_found'); ld(USRBIN); put(PARENT); call('lookup'); cp(ROOT); jz('app_unknown')
 label('app_found'); put(AID); call('type'); cp(1); jnz('app_unknown'); get(AID); cp(N); jc('app_load'); # ROM commands may have executable covers; otherwise dispatch immutable implementation.
 call('data'); get(DLENHI); emit(0xb7); jnz('app_magic'); get(DLEN); cp(4); jc('app_builtin'); label('app_magic');  emit(0x2a); cp(71); jnz('app_builtin'); emit(0x2a); cp(66); jnz('app_builtin'); emit(0x7e); cp(88); jz('app_load')
 label('app_builtin'); get(AID); call('record'); de(60); emit(0x19,0x2a,0x66,0x6f,0x7c,0xb5); jz('app_unknown'); emit(0xe9)
 label('app_unknown'); printstr('unknown'); ret()
 # Header: GBX, ABI byte 4, payload length LE, 2 zero reserved bytes.
 label('app_load'); get(SAFE); emit(0xb7); jnz('app_disabled'); get(JFAULT); emit(0xb7); jnz('app_disabled'); get(ACTIVE); emit(0xb7); jnz('app_disabled'); call('getarg'); de(ARGS); call('copyz'); get(AID); call('openindex'); jc('app_invalid'); put(AFD)
 get(AFD); emit(0x47); hl(HDR); emit(0x0e,8); call('sys_read'); jc('app_bad_close'); cp(8); jnz('app_bad_close')
 for i,v in enumerate(b'GBX\x04'):get(HDR+i); cp(v); jnz('app_bad_close')
 get(HDR+6); emit(0x47); get(HDR+7); emit(0xb0); jnz('app_bad_close')
 get(HDR+5); cp(16); jc('app_size_ok'); jnz('app_bad_close'); get(HDR+4); emit(0xb7); jnz('app_bad_close')
 label('app_size_ok'); get(HDR+4); emit(0x47); get(HDR+5); emit(0xb0); jz('app_bad_close'); get(HDR+4); put(REMN); get(HDR+5); put(REMN+1)
 ld(1); ldhput(0x70); hl(0xd000); bc(0x1000); label('app_zero'); zero(); emit(0x22,0x0b,0x78,0xb1); jnz('app_zero'); hl(0xd000); store16(DEST)
 label('app_readloop'); get(REMN+1); emit(0xb7); jnz('app_fullchunk'); get(REMN); emit(0xb7); jz('app_eof'); cp(128); jc('app_chunk'); label('app_fullchunk'); ld(128); label('app_chunk'); put(REQ); load16(DEST); get(AFD); emit(0x47); get(REQ); emit(0x4f); call('sys_read'); jc('app_bad_close'); emit(0x47); get(REQ); emit(0xb8); jnz('app_bad_close'); load16(DEST); get(REQ); emit(0x5f,0x16,0,0x19); store16(DEST); get(REQ); emit(0x47); get(REMN); emit(0x90); put(REMN); get(REMN+1); emit(0xde,0); put(REMN+1); jp('app_readloop')
 label('app_eof'); get(AFD); emit(0x47); hl(HDR); emit(0x0e,1); call('sys_read'); jc('app_bad_close'); emit(0xb7); jnz('app_bad_close'); get(AFD); emit(0x47); call('sys_close'); load16(DEST); store16(HEAP); call('bank_reset'); call('stdin_reset'); ld(1); put(ACTIVE); ld(0xa5); put(PENDING); hl(ARGS); call(0xd000); put(STATUS)
 # Native code is trusted and must preserve stack and mapping. Close all its handles.
 zero(); put(PENDING); put(ACTIVE); call('bank_reset'); call('patchclose'); copy('controls1',SCREEN+320); copy('controls2',SCREEN+340); get(STATUS); emit(0xb7); jz('app_return'); printstr('app_exit_msg'); get(STATUS); emit(0xcb,0x37,0xe6,15); call('app_hex'); get(STATUS); emit(0xe6,15); call('app_hex'); label('app_return'); ret()
 label('app_hex'); cp(10); jc('app_digit'); emit(0xc6,7); label('app_digit'); emit(0xc6,48); jp('putc')
 label('app_bad_close'); get(AFD); emit(0x47); call('sys_close'); label('app_invalid'); printstr('app_invalid_msg'); ret(); label('app_disabled'); printstr('app_disabled_msg'); ret()
 # BC size -> HL pointer. Zero size and allocation outside active process fail.
 label('sys_alloc'); get(ACTIVE); emit(0xb7); jz('app_alloc_fail'); emit(0x78,0xb1); jz('app_alloc_fail'); load16(HEAP); emit(0xe5,0x09); jc('app_alloc_pop'); emit(0x7c); cp(0xe0); jc('app_alloc_ok'); jnz('app_alloc_pop'); emit(0x7d,0xb7); jnz('app_alloc_pop'); label('app_alloc_ok'); store16(HEAP); emit(0xe1); zero(); ret(); label('app_alloc_pop'); emit(0xe1); label('app_alloc_fail'); hl(0); jp('syserr')
 label('do_path'); printstr('app_path_msg'); ret(); label('do_help5'); printstr('app_help_msg'); ret()
 for n,t in {'app_invalid_msg':'Invalid executable.\nNeed GBX ABI 4.','app_disabled_msg':'Native apps blocked.\nFactory mode.','app_exit_msg':'\nExit: 0x','app_path_msg':'/bin:/usr/bin','app_help_msg':'Native apps: GBX 4\nPATH /bin:/usr/bin\nUse ./app or /path\nPass text arguments\nrun: text scripts\nSafe mode blocks apps'}.items():string(n,t)
