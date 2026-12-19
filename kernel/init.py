"""Boot supervisor: bounded configuration, native shell launch, immutable fallback."""
from kernel.state import INIT_SWITCH, INIT_CHAIN, INIT_CAPS, INIT_LAYOUT, INIT_REASON, INIT_EXIT, INIT_FD, INIT_LEN, INIT_READY, GROUP_ACTIVE, CURRENT_PID, NATIVE_ACTIVE, RECOVERY_ACTIVE
def build_init(g):
 globals().update(g)
 # Device discovery contract. No dock transport yet; never infer keyboard from
 # dock presence. A future bounded handshake returns only validated ready bits.
 label('init_probe'); zero(); ret()
 label('init_layout_select'); emit(0xe6,3); cp(3); jz('init_external'); zero(); ret(); label('init_external'); ld(1); ret()
 label('init_start'); call('init_probe'); put(INIT_CAPS); call('init_layout_select'); put(INIT_LAYOUT); zero(); put(INIT_REASON); put(INIT_READY); put(INIT_SWITCH); put(INIT_CHAIN); ld(255); put(INIT_EXIT)
 # SAFE includes the existing Start+Select chord, invalid journal and reset marker.
 call('joy'); put(PREV); emit(0xe6,32); jz('init_auto'); get(SAFE); emit(0xb7); jz('init_manual'); ld(8); put(INIT_REASON); jp('init_finish')
 label('init_auto'); get(SAFE); emit(0xb7); jnz('init_safe')
 # Missing config resolves the ordinary editable G-Shell path.
 label('init_configure'); hl('init_config'); call('resolve'); jc('init_default'); call('openindex'); jc('init_badconfig'); put(INIT_FD)
 emit(0x47); hl(SCRIPT_BUF); emit(0x0e,46); call('sys_read'); jc('init_readfail'); put(INIT_LEN)
 get(INIT_FD); emit(0x47); call('sys_close'); get(INIT_LEN); cp(7); jc('init_badconfig'); cp(46); jnc('init_badconfig')
 # Trim only a final LF or CRLF. No embedded whitespace/NUL or multi-line input.
 emit(0x5f,0x16,0); hl(SCRIPT_BUF); emit(0x19,0x36,0,0x2b,0x7e); cp(10); jnz('init_prefix'); zero(); emit(0x32); get(INIT_LEN); emit(0x3d); put(INIT_LEN); emit(0x7e); cp(13); jnz('init_prefix'); zero(); emit(0x77); get(INIT_LEN); emit(0x3d); put(INIT_LEN)
 label('init_prefix'); hl(SCRIPT_BUF)
 for c in b'shell=':emit(0x2a); cp(c); jnz('init_badconfig')
 # First validate every remaining byte against actual read length; a NUL in
 # the file must not silently truncate a path. See init_validate below.
 call('init_validate'); jc('init_badconfig')
 hl(SCRIPT_BUF+6); de('init_recovery'); call('strcmp'); jz('init_configrecovery'); hl(SCRIPT_BUF+6); de('init_factory'); call('strcmp'); jz('init_immutable')
 hl(SCRIPT_BUF+6); emit(0x7e); cp(47); jnz('init_badconfig'); jp('init_select')
 label('init_default'); hl('init_default_path'); jp('init_select')
 label('init_immutable'); copy('init_default_path',CMD); ld(GSH_ID); put(0xcb60); de('gsh_extent'); call('verify_factory_entry'); jc('init_unavailable'); jp('init_launch')
 label('init_select'); de(CMD); call('copyz'); hl(CMD); call('resolve'); jc('init_unavailable'); put(0xcb60); call('type'); cp(1); jnz('init_unavailable'); get(0xcb60); cp(GSH_ID); jnz('init_launch'); de('gsh_extent'); call('verify_factory_entry'); jc('init_unavailable')
 label('init_launch')
 # Do not invoke recovery shell parsing/dispatch. Reuse validated native loader.
 hl('init_empty'); emit(0x7d); put(ARG); emit(0x7c); put(ARG+1); call('clearout'); ld(1); put(INIT_REASON); call('app_load')
 get(INIT_REASON); cp(2); jnz('init_unavailable')
 get(INIT_SWITCH); emit(0xb7); jnz('init_handoff')
 get(0xcb6a); put(INIT_EXIT); ld(7); put(INIT_REASON); printstr('init_return_msg'); jp('init_finish')
 label('init_readfail'); get(INIT_FD); emit(0x47); call('sys_close')
 label('init_badconfig'); ld(5); put(INIT_REASON); printstr('init_bad_msg'); jp('init_repair')
 label('init_unavailable'); ld(6); put(INIT_REASON); printstr('init_missing_msg'); jp('init_repair')
 label('init_configrecovery'); ld(4); put(INIT_REASON); jp('init_repair')
 label('init_manual'); ld(3); put(INIT_REASON); jp('init_finish')
 label('init_safe'); ld(8); put(INIT_REASON)
 label('init_repair'); call('recovery_load')
 label('init_finish'); call('patchclose'); zero(); put(INIT_READY); put(LEN); put(CMD); call('drawui'); call('render'); ret()
 # Called only after full GBX validation, before entering native code.
 label('init_loaded'); get(INIT_REASON); cp(1); jnz('init_loaded_done'); ld(2); put(INIT_REASON)
 label('init_loaded_done'); ret()
 # Validate every byte after prefix using the trimmed length, not strlen.
 label('init_validate'); get(INIT_LEN); emit(0xd6,6); jc('init_invalid'); emit(0x47,0xb7); jz('init_invalid')
 hl(SCRIPT_BUF+6); emit(0x0e,0)
 label('init_validloop'); emit(0x2a,0xb7); jz('init_validend'); cp(33); jc('init_invalid'); cp(127); jnc('init_invalid'); emit(0x0c,0x05); jnz('init_validloop'); jp('init_validcount')
 label('init_validend'); jp('init_invalid')
 label('init_validcount'); emit(0x79,0xb7); jz('init_invalid'); cp(38); jnc('init_invalid'); zero(); ret()
 label('init_invalid'); emit(0x37); ret()
 # Public read-only status fields: capabilities, layout, reason, exit.
 label('sd_init_info'); hl(2); emit(0x39,0x2a,0x47,0x7e,0xb7); jnz('sd_fail'); emit(0x78); cp(4); jz('init_info_ready'); jnc('sd_fail'); emit(0x5f,0x16,0); hl(INIT_CAPS); emit(0x19,0x5e,0x16,0); ret()
 label('init_info_ready'); get(INIT_READY); emit(0x5f,0x16,0); ret()
 # A live startup marker is only needed until the initial shell is ready.
 # This is not a watchdog: failures after readiness require the recovery chord.
 label('init_mark_ready'); get(INIT_REASON); cp(2); jnz('syserr'); get(NATIVE_ACTIVE); emit(0xb7); jz('syserr')
 get(GROUP_ACTIVE); emit(0xb7); jz('init_ready_owner'); get(CURRENT_PID); cp(1); jnz('syserr')
 label('init_ready_owner'); get(INIT_READY); emit(0xb7); jnz('init_ready_done'); ld(1); put(INIT_READY); zero(); put(0x4000); put(0xa004)
 label('init_ready_done'); zero(); ret()
 label('sd_init_ready'); call('init_mark_ready'); jp('sd_result')
 # Only the verified native recovery executable can request a destructive reset.
 label('sd_factory_reset'); get(RECOVERY_ACTIVE); cp(1); jnz('sd_fail'); get(NATIVE_ACTIVE); cp(1); jnz('sd_fail'); get(GROUP_ACTIVE); emit(0xb7); jnz('sd_fail')
 hl(2); emit(0x39,0x2a); cp(0x42); jz('recovery_reboot'); cp(0x52); jnz('sd_fail'); emit(0x7e); cp(0x46); jnz('sd_fail')
 emit(0xf3); zero(); put(0x4000); put(0xa000); jp('boot')
 label('recovery_reboot'); emit(0x7e); cp(0x52); jnz('sd_fail'); emit(0xf3); jp('boot')
 string('init_config' ,'/etc/init.conf'); string('init_default_path','/usr/bin/gsh'); string('init_recovery','recovery'); string('init_factory','factory'); string('init_empty','')
 string('init_bad_msg','\nInit: bad config.'); string('init_missing_msg','\nInit: shell failed.'); string('init_return_msg','\nInit: recovery.')
