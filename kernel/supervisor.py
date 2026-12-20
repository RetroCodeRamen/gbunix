"""Synchronous, non-returning init requests from a live native session."""
from kernel.state import (INIT_READY, INIT_REASON, INIT_SWITCH, INIT_CHAIN,
    GROUP_ACTIVE, CURRENT_PID, BACKGROUND_ACTIVE, NATIVE_ACTIVE, TERMINAL_PID,
    STACK_PROBE)
from kernel import proctable as T
from kernel.stack import GUARD, IRQ

def build_supervisor(g):
    globals().update(g)
    # Check SP before any nested push. Reject requests outside the init
    # frame, including manual ROM launches and persistent background mode.
    label('sd_init_switch')
    op16(0x08,STACK_PROBE); get(STACK_PROBE+1); cp(0xcf); jnz('stack_fault')
    get(STACK_PROBE); cp(GUARD+IRQ+6); jc('stack_fault'); cp(251); jnc('sd_fail')
    for field,expected in ((INIT_REASON,2),(INIT_READY,1),(NATIVE_ACTIVE,1),
                           (GROUP_ACTIVE,1),(BACKGROUND_ACTIVE,0),(SAFE,0),(JFAULT,0)):
        get(field); cp(expected); jnz('sd_fail')
    get(CURRENT_PID); emit(0x47); get(TERMINAL_PID); emit(0xb8); jnz('sd_fail')
    # Action word at SP+2, optional path at SP+4. Preserve action in C.
    hl(2); emit(0x39,0x2a,0x4f,0x2a,0xb7); jnz('sd_fail')
    emit(0x79); cp(4); jnc('sd_fail')
    emit(0x78); cp(1); jz('init_root_request')
    # Only a direct foreground child for whom the root is waiting may
    # request a configured restart. It cannot nominate a new executable.
    emit(0x79); cp(2); jnc('sd_fail')
    # B = caller descriptor+1 (the terminal owner). Its parent must be the
    # root, it must be a foreground child, and the root must be waiting on it.
    emit(0x78,0x3d); T.at(emit,T.PARENTS); emit(0x7e); cp(1); jnz('sd_fail')
    emit(0x78,0x3d); T.at(emit,T.FLAGS); emit(0x7e,0xe6,T.F_FG); jz('sd_fail')
    get(T.STATE); cp(T.S_WAIT); jnz('sd_fail'); get(T.WAIT); emit(0xb8); jnz('sd_fail')
    jp('init_authorized')
    label('init_root_request')
    get(T.STATE); emit(0x3d); cp(2); jnc('sd_fail')
    label('init_authorized')
    emit(0x79,0xb7); jz('sd_result')  # permission query, returns zero
    cp(2); jnz('init_commit_request')
    # Copy from the live caller before losing SVBK. No dereference outside
    # D000-DFFF. SCRIPT_BUF is inactive while init owns the session.
    emit(0x2a,0x66,0x6f,0xc5);bc(1);call('own_range');emit(0xc1);jc('sd_fail')
    emit(0x7e); cp(47); jnz('sd_fail')
    de(SCRIPT_BUF); emit(0x06,38)
    label('init_copy_path');emit(0xc5);bc(1);call('own_range');emit(0xc1);jc('sd_fail')
    emit(0x2a,0x12,0x13,0xb7); jz('init_commit_request')
    cp(33); jc('sd_fail'); cp(127); jnc('sd_fail')
    emit(0x05); jnz('init_copy_path'); jp('sd_fail')
    # No filesystem activity until the old group and all handles are gone.
    # Discard this stack only after validating the saved native return.
    label('init_commit_request'); emit(0xf3,0x79); put(INIT_SWITCH)
    call('check_mapping'); call('check_slots'); call('stack_guard'); call('stack_parent')
    emit(0xf9); call('patchclose'); zero(); put(T.EXIT); jp('proc_done')

    # Back on the original init frame with clock stopped and bank 1 mapped.
    # Turn a self-relaunch loop into recovery after three unattended reloads.
    label('init_handoff')
    emit(0x47,0xc5); zero(); put(INIT_SWITCH); put(INIT_READY); put(INIT_REASON)
    put(LEN); put(CMD); put(MODE); put(CUR)
    call('clearout'); emit(0xc1)
    get(SAFE); emit(0xb7); jnz('init_safe')
    get(JFAULT); emit(0xb7); jnz('init_safe')
    emit(0x78); cp(3); jz('init_requested')
    get(INIT_CHAIN); cp(3); jnc('init_limit')
    emit(0x3c); put(INIT_CHAIN)
    emit(0x78); cp(1); jz('init_configure')
    hl(SCRIPT_BUF); jp('init_select')
    label('init_requested'); ld(9); put(INIT_REASON); printstr('init_recover_msg'); jp('init_repair')
    label('init_limit'); ld(10); put(INIT_REASON); printstr('init_limit_msg'); jp('init_repair')
    string('init_recover_msg','Init: recovery.')
    string('init_limit_msg','Init: restart limit.')
