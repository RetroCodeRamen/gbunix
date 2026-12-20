"""SM83 native process loader, VFS command dispatch and per-process arena."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, BACKGROUND_ACTIVE, FOREGROUND_ATTACHED, NATIVE_ACTIVE, TERMINAL_PID, CONSOLE_SESSION, RECOVERY_ACTIVE
from kernel.proctable import LHDR,LBASE,SEGLOAD
def build_native(g):
 globals().update(g)
 AID=0xcb60; AFD=0xcb61; REMN=0xcb62; DEST=0xcb64; HEAP=0xcb66; REQ=0xcb68; ACTIVE=NATIVE_ACTIVE; STATUS=0xcb6a; HDR=0xcc80; ARGS=0xcc40; PENDING=0xa004; LOADBANK=0xcb6b; CODEMASK=0xcb6c; FARRET=0xcb6d
 def load16(a):get(a);emit(0x6f);get(a+1);emit(0x67)
 def store16(a):emit(0x7d);put(a);emit(0x7c);put(a+1)
 label('app_boot'); call('stream_reset'); zero(); put(SEGLOAD); put(GROUP_ACTIVE); put(BACKGROUND_ACTIVE); put(FOREGROUND_ATTACHED); call('workspace_reset'); put(TERMINAL_PID); put(ACTIVE); put(RECOVERY_ACTIVE); put(CODEMASK); put(CONSOLE_SESSION); get(PENDING); cp(0xa5); jnz('app_boot_done'); ld(1); put(SAFE); zero(); put(PENDING); label('app_boot_done'); ret()
 # Bare names use /bin then /usr/bin; explicit path names use the resolver.
 label('vfs_dispatch'); hl(CMD); emit(0x7e,0xb7); jz('do_help'); label('app_scan'); emit(0x2a,0xb7); jz('app_bare'); cp(47); jnz('app_scan'); hl(CMD); call('resolve'); jc('app_unknown'); jp('app_found')
 label('app_bare'); hl(CMD); emit(0x7e); cp(114); jnz('app_bare_normal'); de('init_recovery'); call('strcmp'); jz('recovery_load'); label('app_bare_normal'); hl(CMD); call('strlen'); cp(12); jnc('app_unknown'); hl(CMD); de(NAME); call('copyz'); ld(BIN); put(PARENT); call('lookup'); cp(ROOT); jnz('app_found'); ld(USRBIN); put(PARENT); call('lookup'); cp(ROOT); jz('app_unknown')
 label('app_found'); put(AID); call('type'); cp(1); jnz('app_unknown'); get(AID); cp(N); jc('app_load'); cp(FSTART); jnc('app_load'); # ROM commands may have executable covers; otherwise dispatch immutable implementation.
 call('path_data'); get(DLENHI); emit(0xb7); jnz('app_magic'); get(DLEN); cp(4); jc('app_builtin'); label('app_magic');  emit(0x2a); cp(71); jnz('app_builtin'); emit(0x2a); cp(66); jnz('app_builtin'); emit(0x7e); cp(88); jz('app_load')
 label('app_builtin'); get(AID); call('legacy_body'); emit(0x2a,0x66,0x6f,0x7c,0xb5); jz('app_unknown'); emit(0xe9)
 label('app_unknown'); printstr('unknown'); ret()
 # Header: GBX, ABI byte 4, payload length LE, extra-bank count and image flags.
 label('app_load'); get(SAFE); emit(0xb7); jnz('app_disabled'); get(JFAULT); emit(0xb7); jnz('app_disabled'); label('app_load_checked'); get(ACTIVE); emit(0xb7); jnz('app_disabled'); call('getarg'); de(ARGS); call('copyz'); get(AID); call('openindex'); jc('app_invalid'); put(AFD)
 get(AFD); emit(0x47); hl(HDR); emit(0x0e,8); call('sys_read'); jc('app_bad_close'); cp(8); jnz('app_bad_close')
 for i,v in enumerate(b'GBX'):get(HDR+i); cp(v); jnz('app_bad_close')
 get(HDR+3);cp(4);jnz('app_header5');get(HDR+7);cp(4);jnc('app_bad_close');jp('app_header_ok');label('app_header5');cp(6);jz('seg_shell_launch');cp(5);jnz('app_bad_close');get(HDR+4);emit(0x5f);get(HDR+5);emit(0x57);get(HDR+7);emit(0x47);get(AFD);call('gbx_header2');jc('app_bad_close');get(HDR+7);emit(0xe6,0x80);jz('app_header_ok');get(HDR+6);emit(0xb7);jnz('app_bad_close');get(HDR+7);emit(0xe6,3);cp(2);jz('app_bad_close');label('app_header_ok')
 # Header byte 6 is number of additional code banks (0..5); byte 7: 0 normal, 1 compact single bank, 2 cooperative two-task group.
 get(HDR+7); emit(0xe6,0x7f); cp(4); jnc('app_bad_close'); emit(0xb7); jz('app_flag_ok'); cp(2); jz('app_group_flag'); get(HDR+6); emit(0xb7); jnz('app_bad_close'); jp('app_flag_ok'); label('app_group_flag'); get(HDR+6); cp(1); jnz('app_bad_close'); label('app_flag_ok'); get(BACKGROUND_ACTIVE);emit(0xb7);jz('app_bg_ok');get(HDR+6);emit(0xb7);jnz('app_bad_close')
 # The root generation advances on both attachment and return.
 call('birth_check');jc('app_bad_close')
 label('app_bg_ok'); get(HDR+6); cp(6); jnc('app_bad_close')
 get(HDR+5); cp(0x60); jc('app_size_ok'); jnz('app_bad_close'); get(HDR+4); emit(0xb7); jnz('app_bad_close')
 label('app_size_ok'); get(HDR+4); emit(0x47); get(HDR+5); emit(0xb0); jz('app_bad_close')
 # Compute extra banks as (length - 1) >> 12, validate against the header.
 get(HDR+4); put(REMN); emit(0x6f); get(HDR+5); put(REMN+1); emit(0x67,0x2b,0x7c,0xcb,0x37,0xe6,15,0x47); get(HDR+6); emit(0xb8); jnz('app_bad_close')
 ld(1); put(LOADBANK); call('app_clearbank'); hl(0xd000); store16(DEST)
 label('app_readloop'); get(REMN+1); emit(0xb7); jnz('app_fullchunk'); get(REMN); emit(0xb7); jz('app_eof'); cp(128); jc('app_chunk'); label('app_fullchunk'); ld(128); label('app_chunk'); put(REQ); load16(DEST); get(AFD); emit(0x47); get(REQ); emit(0x4f); call('sys_read'); jc('app_bad_close'); emit(0x47); get(REQ); emit(0xb8); jnz('app_bad_close'); load16(DEST); get(REQ); emit(0x5f,0x16,0,0x19); store16(DEST); get(REQ); emit(0x47); get(REMN); emit(0x90); put(REMN); get(REMN+1); emit(0xde,0); put(REMN+1); emit(0x47); get(REMN); emit(0xb0); jz('app_readloop'); get(DEST+1); cp(0xe0); jnz('app_readloop'); get(LOADBANK); emit(0x3c); put(LOADBANK); call('app_clearbank'); hl(0xd000); store16(DEST); jp('app_readloop')
 # Clear selected code bank before loading, including the unused final tail.
 label('app_clearbank'); get(LOADBANK); ldhput(0x70); jp('clear_mapped_bank')
 label('app_eof'); get(HDR+3);cp(5);jnz('app_tail');get(HDR+7);emit(0xe6,0x80);jz('app_tail');hl(0xd000);store16(LBASE);get(AFD);call('gbx_relocate');jc('app_bad_close');label('app_tail');get(HDR+7);emit(0xe6,0x7f);put(HDR+7);get(AFD); emit(0x47); hl(HDR); emit(0x0e,1); call('sys_read'); jc('app_bad_close'); emit(0xb7); jnz('app_bad_close'); get(AFD); emit(0x47); call('sys_close'); ld(1); ldhput(0x70); get(RECOVERY_ACTIVE); emit(0xb7); jz('app_eof_normal'); call('recovery_verify_body'); jc('app_invalid'); label('app_eof_normal'); load16(DEST);get(HDR+3);cp(5);jnz('app_heap_legacy');load16(LHDR);de(0xd000);emit(0x19);label('app_heap_legacy'); get(HDR+6); emit(0x47); get(HDR+7); emit(0xb0); jz('app_heap_set'); hl(0xe000); label('app_heap_set'); store16(HEAP); get(HDR+6); emit(0x5f,0x16,0); hl('app_code_masks'); emit(0x19,0x7e); put(CODEMASK); call('bank_reset'); call('stdin_reset'); ld(1); put(ACTIVE); get(RECOVERY_ACTIVE); emit(0xb7); jnz('app_enter'); ld(0xa5); put(PENDING); label('app_enter'); call('init_loaded'); call('proc_run'); label('native_return'); put(STATUS);call('stack_guard');call('gfx_console');get(BACKGROUND_ACTIVE);emit(0xb7);jnz('return_checked_clock');call('clock_stop');label('return_checked_clock')
 # Native code is trusted and must preserve stack and mapping. Close all its handles.
 ld(1); ldhput(0x70); zero(); put(ACTIVE); put(CODEMASK); put(CONSOLE_SESSION); get(RECOVERY_ACTIVE); emit(0xb7); jnz('app_recovery_return'); call('bg_after'); label('app_recovery_return'); call('bank_reset'); call('patchclose'); call('color_clear'); call('color_render'); copy('banner',SCREEN); copy('rule',SCREEN+20); copy('controls1',SCREEN+320); copy('controls2',SCREEN+340); get(STATUS); emit(0xb7); jz('app_return'); printstr('app_exit_msg'); get(STATUS); emit(0xcb,0x37,0xe6,15); call('app_hex'); get(STATUS); emit(0xe6,15); call('app_hex'); label('app_return'); ret()
 label('app_hex'); cp(10); jc('app_digit'); emit(0xc6,7); label('app_digit'); emit(0xc6,48); jp('putc')
 label('app_bad_close'); ld(1); ldhput(0x70); get(AFD); emit(0x47); call('sys_close'); label('app_invalid'); printstr('app_invalid_msg'); ret(); label('app_disabled'); printstr('app_disabled_msg'); ret()
 # This private factory entry is the ONLY bypass for SAFE/JFAULT. Leave
 # SAFE set, preventing covered hooks and other native launches. It cannot
 # attach to a background group, and never changes the pending marker.
 label('recovery_load'); get(ACTIVE); emit(0xb7); jnz('app_disabled'); get(BACKGROUND_ACTIVE); emit(0xb7); jnz('app_disabled')
 ld(1); put(SAFE); call('patchclose'); ld(RECOVERY_ID); put(AID); de('recovery_extent'); call('verify_factory_entry'); jc('app_invalid')
 hl('init_empty'); store16(ARG); ld(1); put(RECOVERY_ACTIVE); call('app_load_checked')
 zero(); put(RECOVERY_ACTIVE); ret()
 # Verify exact immutable record (name, extent and bounds) rather than a
 # writable path or a potentially corrupted redirected archive extent.
 label('verify_factory_entry'); emit(0xd5); call('factory_record'); emit(0xd1,0x06,20)
 label('verify_factory_byte'); emit(0x1a,0xbe); jnz('verify_factory_bad'); emit(0x23,0x13,0x05); jnz('verify_factory_byte'); zero(); ret()
 label('verify_factory_bad'); emit(0x37); ret()
 label('recovery_extent'); emit(*factory_entry('recovery'))
 label('gsh_extent'); emit(*factory_entry('gsh'))
 # Recovery is a single compact bank; checksum the actual loaded bytes.
 # This detects accidental corruption, not a cryptographic trust boundary.
 label('recovery_verify_body')
 for i,v in enumerate((RECOVERY_SIZE&255,RECOVERY_SIZE>>8,0,1),4):get(HDR+i); cp(v); jnz('verify_factory_bad')
 hl(0xd000); de(RECOVERY_SIZE); bc(0)
 label('recovery_sum'); emit(0x2a,0x80,0x47,0x81,0x4f,0x1b,0x7a,0xb3); jnz('recovery_sum')
 emit(0x78); cp(RECOVERY_SUM1); jnz('verify_factory_bad'); emit(0x79); cp(RECOVERY_SUM2); jnz('verify_factory_bad'); zero(); ret()
 # BC size -> HL pointer. Zero size and allocation outside active process fail.
 label('sys_alloc'); get(GROUP_ACTIVE);emit(0xb7);jz('app_alloc_root');get(CURRENT_PID);cp(1);jnz('extent_heap_alloc');label('app_alloc_root'); ldhget(0x70); emit(0xe6,7); cp(1); jnz('app_alloc_fail'); get(ACTIVE); emit(0xb7); jz('app_alloc_fail'); emit(0x78,0xb1); jz('app_alloc_fail'); load16(HEAP); emit(0xe5,0x09); jc('app_alloc_pop'); emit(0x7c); cp(0xe0); jc('app_alloc_ok'); jnz('app_alloc_pop'); emit(0x7d,0xb7); jnz('app_alloc_pop'); label('app_alloc_ok'); store16(HEAP); emit(0xe1); zero(); ret(); label('app_alloc_pop'); emit(0xe1); label('app_alloc_fail'); hl(0); jp('syserr')
 # B=target code bank (1..6), HL=entry in D000-DFFF. A=return byte, carry clear on success.
 # Callee may call other code banks; previous mapping lives on the fixed kernel stack.
 label('app_code_masks'); emit(0,1,3,7,15,31)
 label('sys_farcall'); get(GROUP_ACTIVE); emit(0xb7); jnz('seg_farcall'); get(ACTIVE); emit(0xb7); jz('syserr'); emit(0x7c); cp(0xd0); jc('syserr'); cp(0xe0); jnc('syserr'); emit(0x78); cp(1); jc('syserr'); cp(7); jnc('syserr'); cp(1); jz('far_valid'); emit(0xe5,0xc5); call('bank_bit'); emit(0x47); get(CODEMASK); emit(0xa0,0xc1,0xe1); jz('syserr')
 label('far_valid'); emit(0x48); ldhget(0x70); emit(0xe6,7,0x47,0xc5,0x79); ldhput(0x70); call('far_jump'); put(FARRET); emit(0xc1,0x78); ldhput(0x70); get(FARRET); emit(0xb7); ret()
 label('far_jump'); emit(0xe9)
 label('do_path'); printstr('app_path_msg'); ret(); label('do_help5'); printstr('app_help_msg'); ret()
 for n,t in {'app_invalid_msg':'Invalid executable.\nNeed GBX ABI 5.','app_disabled_msg':'Native apps blocked.\nFactory mode.','app_exit_msg':'\nExit: 0x','app_path_msg':'/bin:/usr/bin','app_help_msg':'Native apps: GBX 5\nPATH /bin:/usr/bin\nUse ./app or /path\nPass text arguments\nrun: text scripts\nSafe mode blocks apps'}.items():string(n,t)
