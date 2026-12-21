"""Table-driven cooperative and application-preemptive scheduler.

Context switching is serialized with IME off. A descriptor index is independent of the
logical PID and of the physical WRAM bank (see kernel/proctable.py). The
running descriptor is CURRENT_PID-1 (the byte keeps its historical address;
it holds descriptor+1, 0 while idle). Every loop is bounded by NDESC.
"""
from kernel.state import (BREAK_HOLD, STACK_PROBE, STACK_LOW, STACK_PARENT, GROUP_ACTIVE,
    CURRENT_PID, BACKGROUND_ACTIVE, FOREGROUND_ATTACHED, TERMINAL_PID, LAUNCH_ARGS, IDLE, SWITCH_TICKS,
    SPAWN_MODE, SWAP_POLICY)
from kernel import proctable as T
from kernel.proctable import (NDESC, STATE, SLEEP, SPL, EXIT, MAIL, FULL, PARENTS, WAIT, BANK,
    FLAGS, TURN, PID as DPID, GEN, NEXT_PID, BIRTH, EPOCH, XBASE, XLAST, path, F_USED, F_DYN,
    F_OWNED, S_NEW, S_READY, S_RECV, S_WAIT, S_SLEEP, S_READ, S_WRITE)
BG = BACKGROUND_ACTIVE
FG = FOREGROUND_ATTACHED
assert T.STACKS == 0xd000 and NDESC <= 16


def zero_spans():
    """Contiguous fixed-WRAM runs cleared at every group start/clear."""
    runs = sorted([(T.ADDR[n], w * NDESC) for n, w in T.ARRAYS] +
                  [(T.ADDR[n], s) for n, s in T.GLOBALS])
    # SWAP_POLICY (V11 M3b) directly follows SPAWN_MODE: the automatic
    # backing policy is off at every group start and teardown.
    assert SWAP_POLICY == SPAWN_MODE + 1
    runs += [(IDLE, 2), (SWITCH_TICKS, 2), (TERMINAL_PID, SWAP_POLICY + 1 - TERMINAL_PID)]
    runs.sort()
    merged = []
    for a, n in runs:
        if merged and merged[-1][0] + merged[-1][1] == a:
            merged[-1][1] += n
        else:
            merged.append([a, n])
    assert all(n < 256 for _, n in merged)
    return merged


def build_processes(g):
    globals().update(g)
    from kernel.stack import GUARD, IRQ, REGS, QUANTUM
    GROUP = GROUP_ACTIVE; CUR = CURRENT_PID; PARENTSP = 0xc682; PARENTCWD = 0xc684; TEMP = 0xc691
    def at(b): T.at(emit, b)
    def at2(b): T.at2(emit, b)
    def desc(): get(CUR); emit(0x3d)
    def preflight(minimum, allow_top=False):
        # LD (a16),SP does not consume any stack or clobber BC, DE or HL.
        op16(0x08, STACK_PROBE); get(STACK_PROBE+1); cp(0xcf)
        if allow_top:
            jz('finish_low'); cp(0xd0); jnz('stack_fault'); get(STACK_PROBE)
            emit(0xb7); jnz('stack_fault'); jp('finish_checked'); label('finish_low')
        else: jnz('stack_fault')
        get(STACK_PROBE); cp(minimum); jc('stack_fault')
        if not allow_top: cp(255); jnc('stack_fault')
    def fold(name):
        # Copy [SP,D000), rotating the running XOR into C after each byte.
        # Count is 256-SP: only this task's live bytes, never a neighbour's.
        emit(0x2f, 0x3c, 0x47, 0x0e, 0)
        label(name); emit(0x2a, 0x12, 0xa9, 0x07, 0x4f, 0x13, 0x05); jnz(name)
    def bank6(): ld(6); ldhput(0x70)

    # DI, valid stack, preserve BC/DE/HL. CURRENT_PID must name a descriptor
    # (1..NDESC): an out-of-range value indexes a neighbouring array. A mismatched SVBK would save
    # another task's stack/FDs under the current identity.
    label('check_mapping'); emit(0xe5); desc(); cp(NDESC); jnc('scheduler_fault'); at(BANK); ldhget(0x70); emit(0xe6, 7, 0xbe, 0xe1)
    jnz('scheduler_fault'); ret()
    label('context_copy'); emit(0x2a, 0x12, 0x13, 0x05); jnz('context_copy'); ret()
    label('proc_run'); get(BG); emit(0xb7); jnz('bg_foreground'); get(0xcc87); cp(2); jz('proc_group')
    cp(3); jz('proc_group'); call('clock_start'); hl(0xcc40); emit(0xfb); jp(0xd000)
    label('proc_group'); hl(0); emit(0x39, 0x7d); put(PARENTSP); emit(0x7c); put(PARENTSP+1)
    get(PARENTSP); put(STACK_PARENT); get(CWD); put(PARENTCWD); call('proc_init'); jp('proc_group_start')
    # Clear every descriptor, bank owner and identity counter. A=0 on return.
    label('reset_slots'); call('stream_reset'); call('workspace_reset'); put(0xc6eb); put(BREAK_HOLD)
    for first, n in zero_spans():
        hl(first); emit(0x06, n); call('patchcloseloop')
    ret()
    # Descriptor 0 is the session root role: PID 1, bank 1, generation 1.
    label('proc_init'); call('reset_slots'); ld(1)
    for a in (TERMINAL_PID, GROUP, CUR, STATE, TURN, BANK, DPID, GEN, FLAGS):
        put(a)
    ld(0xff); put(XLAST); ld(2); put(NEXT_PID); put(BIRTH); ret()
    # Prelinked peer: descriptor 1, PID 2, bank 2, owned by the root.
    label('proc_group_start'); get(0xcc87); cp(3); jz('proc_start_clock')
    ld(S_NEW); put(STATE+1); put(PARENTS+1); ld(F_USED | F_OWNED); put(FLAGS+1)
    ld(2); put(BANK+1); put(DPID+2); put(GEN+2); ld(0xff); put(XLAST+1)
    ld(3); put(NEXT_PID); put(BIRTH)
    label('proc_start_clock'); bank6(); hl(T.SIGS); emit(0x06, NDESC); call('patchcloseloop'); hl(path(0)); emit(0x06, 38)
    label('root_name_zero'); zero(); emit(0x22, 0x05); jnz('root_name_zero'); hl(CMD); de(path(0)); call('copyz')
    hl(path(1)); emit(0x06, 38); label('peer_name_zero'); zero(); emit(0x22, 0x05); jnz('peer_name_zero')
    hl('proc_peer_name'); de(path(1)); call('copyz'); ld(1); ldhput(0x70); call('clock_start')
    label('proc_first'); call('stack_parent'); emit(0xf9); desc(); at(BANK); emit(0x7e); ldhput(0x70)
    hl('proc_finish'); emit(0xe5); desc(); at(XBASE); emit(0x6e,0x26,0,0x29,0x29,0x29,0x29,0x3e,0xd0,0x84,0x67,0xe5); get(0xc6eb); emit(0xb7); jz('proc_original_args'); hl(LAUNCH_ARGS)
    jp('proc_enter'); label('proc_original_args'); hl(0xcc40); label('proc_enter'); ldhget(0x0f); emit(0xe6,4,0x28,5); ld(2); put(T.PREEMPT); emit(0xfb); ret()
    # Raw getpid: DE = logical PID, A = its low byte, carry clear.
    label('proc_pid'); get(GROUP); emit(0xb7); jz('proc_fail'); desc(); at2(DPID)
    emit(0x5e, 0x23, 0x56, 0x7b, 0xb7); ret()
    # The raw yield ABI preserves BC, DE and HL. Nothing may be pushed before
    # the stack preflight, so BC/HL are parked in YSAVE around the scan.
    def ysave(): emit(0x7d); put(T.YSAVE); emit(0x7c); put(T.YSAVE+1); emit(0x79); put(T.YSAVE+2); emit(0x78); put(T.YSAVE+3)
    def yload(): get(T.YSAVE); emit(0x6f); get(T.YSAVE+1); emit(0x67); get(T.YSAVE+2); emit(0x4f); get(T.YSAVE+3); emit(0x47)
    label('proc_yield'); get(GROUP); emit(0xb7); jz('proc_fail'); ysave(); desc(); cp(NDESC); jnc('scheduler_fault'); emit(0x4f); at(STATE)
    emit(0x7e, 0x3d); cp(2); jnc('scheduler_fault'); emit(0x06, NDESC-1)
    label('yield_probe'); emit(0x0c, 0x79); cp(NDESC); jc('yield_probe_in'); zero(); emit(0x4f)
    label('yield_probe_in'); at(STATE); emit(0x7e, 0x3d); cp(2); jc('yield_probe_found'); emit(0x05); jnz('yield_probe')
    yload(); jp('yield_alone')
    label('yield_probe_found'); yload(); jp('yield_save')
    label('yield_alone'); preflight(GUARD+IRQ); emit(0xf3); call('check_mapping'); ysave(); call('check_slots'); yload()
    call('stack_guard'); emit(0xfb); ret()
    # A=d: carry clear and A=k for the next runnable k != d in round-robin
    # order, carry set if none. Preserves DE. At most NDESC-1 probes.
    label('next_runnable'); emit(0x4f, 0x06, NDESC-1)
    label('next_loop'); emit(0x0c, 0x79); cp(NDESC); jc('next_in'); zero(); emit(0x4f)
    label('next_in'); at(STATE); emit(0x7e, 0x3d); cp(2); jc('next_found'); emit(0x05); jnz('next_loop')
    emit(0x37); ret()
    label('next_found'); emit(0x79, 0xb7); ret()
    # Save the outgoing context, then pick the next runnable descriptor.
    # Cooperative entry. The frame matches a preempted one (kernel/clock.py):
    # [PC][AF][HL][BC][DE]. AF is pushed as A=0 with only Z set, which is
    # exactly what the raw yield ABI returns (A=0, carry clear).
    label('yield_save'); emit(0xf3); preflight(GUARD+IRQ+REGS)
    call('check_mapping'); call('stack_guard'); emit(0xaf, 0xf5, 0xe5, 0xc5, 0xd5)
    # Timer preemption joins here with IME off, the same five-word frame on
    # the stack and every precondition of the cooperative path proven by the
    # fixed-ROM predicate (identity, state, SVBK, guard and headroom).
    # Audit descriptors before any context byte moves, so table corruption
    # is a scheduler fault and never a partially written page.
    label('context_save'); call('check_slots'); hl(0); emit(0x39)
    get(STACK_LOW); emit(0xbd); jc('yield_sampled'); emit(0x7d); put(STACK_LOW)
    label('yield_sampled'); emit(0x45); desc(); emit(0x4f)  # B = new SP low, C = descriptor
    emit(0x79); at(STATE); emit(0x7e); cp(S_RECV); jnc('save_state_kept'); emit(0x36, S_READY)
    label('save_state_kept'); bank6(); call('stack_save')
    desc(); emit(0xcb, 0x37, 0xc6, T.SAVED_FDS & 255, 0x5f, 0x16, T.SAVED_FDS >> 8); hl(FDS); emit(0x06, 16)
    call('context_copy'); desc(); at(T.CWDS); get(CWD); emit(0x77); jp('schedule_audited')
    # Pinned page of descriptor C (kernel/contexts.py): [0] SP mirror,
    # [1] checksum, live bytes at their own offsets [SP,256). B = SP low.
    # Descriptor and SP bounds are re-checked before the first write (both
    # were already checked by check_mapping/preflight). Only this page is
    # written.
    label('stack_save'); emit(0x79); cp(NDESC); jnc('scheduler_fault'); emit(0x78); cp(GUARD+IRQ); jc('stack_fault'); cp(255-REGS); jnc('stack_fault')
    emit(0x79); at(SPL); emit(0x70)
    emit(0x79, 0xc6, T.STACKS >> 8, 0x57, 0x1e, 0, 0x78, 0x12, 0x5f, 0x6f, 0x26, 0xcf)
    fold('save_stack_loop'); emit(0x15, 0x1c, 0x79, 0x12); ret()
    label('schedule_after'); call('check_slots'); label('schedule_audited'); get(T.INTERRUPT); emit(0xe6,15); jz('schedule_choose')
    call('stack_parent'); emit(0xf9); call('interrupt_service')
    label('schedule_choose'); desc(); call('next_runnable'); jnc('switch_to')
    # No runnable peer: either sleep until hardware wakes one, finish normally,
    # or terminate an entirely deadlocked group with root status 125.
    label('schedule_idle'); emit(0xf3); get(T.INTERRUPT); emit(0xe6,15); jz('idle_checked')
    call('stack_parent'); emit(0xf9); call('interrupt_service')
    label('idle_checked'); call('check_slots'); hl(STATE); emit(0x06, 0)
    label('idle_scan'); emit(0x2a, 0x3d); cp(2); jc('idle_found'); emit(0x04, 0x78); cp(NDESC); jc('idle_scan')
    hl(STATE); emit(0x06, NDESC); label('idle_sleep'); emit(0x2a); cp(S_SLEEP); jz('idle_halt'); emit(0x05)
    jnz('idle_sleep')
    hl(STATE); emit(0x06, NDESC); label('idle_block'); emit(0x2a, 0xb7); jnz('idle_stuck'); emit(0x05)
    jnz('idle_block'); jp('proc_done')
    label('idle_found'); emit(0x78); jp('switch_to')
    label('idle_halt'); zero(); put(CUR); emit(0xfb, 0x76, 0xf3); jp('schedule_idle')
    # V11 M3b: before declaring a deadlock, a pending automatic restore may
    # be what everyone waits for. Wake one RECV/WAIT task once per request
    # (STATE write only; kernel/swap.py swap_idle_wake); its syscall loop
    # re-tests and runs the restore at its boundary. Otherwise 125 as before.
    label('idle_stuck'); call('swap_idle_wake'); jnc('switch_to')
    label('group_deadlock'); get(BG); emit(0xb7); jnz('attached_deadlock')
    ld(125); put(EXIT); jp('proc_done')
    # A persistent shell has no native_return frame at D000. Its saved
    # attachment can resume instead. Only abort the direct blocked job.
    label('attached_deadlock'); get(FG); emit(0xb7); jz('scheduler_fault')
    get(STATE); cp(S_WAIT); jnz('scheduler_fault')
    get(WAIT); emit(0x47, 0x3d); at(PARENTS); emit(0x7e); cp(1); jnz('scheduler_fault')
    op16(0x31, 0xd000); ld(125); call('stop_child'); jp('schedule_idle')
    label('scheduler_fault'); ld(4); jp('stack_reset')
    # A=k. Restore runs with DI and never CALLs once CF00 is being replaced.
    label('switch_to'); emit(0xf3, 0x47); at2(TURN); call('dispatch_count'); emit(0x78, 0x3c); put(CUR)
    call('bg_active'); desc(); at(STATE); emit(0x7e); cp(S_NEW); jz('switch_new')
    # Integrity-checked restore of a saved stack (one per resumed switch).
    # Descriptor bound, SPL bound and header mirror are all checked before
    # the copy; the checksum is checked after it, before any resumed code
    # runs (a mismatch abandons the group, so the scratch copy is dead).
    label('stack_restore'); bank6(); desc(); cp(NDESC); jnc('scheduler_fault'); emit(0x4f); at(SPL); emit(0x46)
    emit(0x78); cp(GUARD+IRQ); jc('stack_fault'); cp(255-REGS); jnc('stack_fault')
    emit(0x79, 0xc6, T.STACKS >> 8, 0x57, 0x1e, 0, 0x1a, 0xb8); jnz('stack_fault')
    emit(0x62, 0x6f, 0x5f, 0x16, 0xcf)
    fold('restore_stack_loop'); emit(0x25, 0x2c, 0x7e, 0xb9); jnz('stack_fault')
    desc(); emit(0xcb, 0x37, 0xc6, T.SAVED_FDS & 255, 0x6f, 0x26, T.SAVED_FDS >> 8); de(FDS); emit(0x06, 16)
    label('restore_fds'); emit(0x2a, 0x12, 0x13, 0x05); jnz('restore_fds')
    desc(); at(T.CWDS); emit(0x7e); put(CWD)
    desc(); at(SPL); emit(0x6e, 0x26, 0xcf, 0xf9)
    desc(); at(BANK); emit(0x7e); ldhput(0x70); jp('proc_resume')
    # Dynamic children have a separate saved path; prelinked peers keep original arguments.
    label('switch_new'); desc(); at(SPL); emit(0x7e, 0xb7); jnz('scheduler_fault'); zero(); put(0xc6eb)
    desc(); at(FLAGS); emit(0x7e, 0xe6, F_DYN); jz('proc_new')
    ld(1); put(0xc6eb); bank6()
    desc(); call('ctx_path'); de(0xc6a8); emit(0x06, 38); call('context_copy')
    desc(); call('ctx_args'); de(LAUNCH_ARGS); emit(0x06, 38); call('context_copy')
    jp('proc_new')
    # Every dispatch starts a fresh quantum and drops a deferred request.
    # It no longer clears the emergency chord count (M2d): with preemption
    # several CPU-bound tasks are dispatched every QUANTUM ticks, and the
    # 64-sample hold must still complete. A released button clears it.
    label('dispatch_count'); ld(QUANTUM); put(T.QLEFT); zero(); put(T.PREEMPT); emit(0x23, 0x7e, 0x2b); cp(127); jnz('dispatch_inc')
    emit(0x7e); cp(255); jz('dispatch_done')
    label('dispatch_inc'); emit(0x34); jnz('dispatch_done'); emit(0x23, 0x34)
    label('dispatch_done'); ret()
    # One resume path for both kinds of context. RETI sets IME as the last
    # instruction, so the next interrupt can only be taken at the resumed
    # application (or kernel yield point) instruction. A timer tick that
    # became pending while the masked dispatch ran (a nine-context switch
    # can exceed one tick) is taken immediately after RETI: credit it to the
    # dispatch, so the resumed task still gets QUANTUM whole ticks and
    # cannot be livelocked by its own switch cost. A and HL are restored
    # from the frame below.
    label('proc_resume'); ldhget(0x0f); emit(0xe6, 4, 0x28, 5); ld(2); put(T.PREEMPT)
    label('proc_pop'); emit(0xd1, 0xc1, 0xe1, 0xf1, 0xd9)
    label('proc_new'); call('stack_parent'); emit(0xf9); call('patchclose'); call('stream_install')
    call('bg_childcwd'); jp('proc_first')
    label('proc_exit'); put(TEMP); get(GROUP); emit(0xb7); jz('proc_fail'); preflight(GUARD+IRQ+2)
    call('bg_root_guard'); jc('proc_fail'); get(TEMP)
    label('proc_finish'); emit(0xf3); put(TEMP); preflight(GUARD+IRQ, True)
    label('finish_checked'); call('check_mapping'); call('check_slots'); call('stack_guard')
    call('stack_parent'); emit(0xf9); call('patchclose')
    desc(); at(EXIT); get(TEMP); emit(0x77); get(CUR); call('lifecycle_exit'); jp('schedule_after')
    label('proc_done'); get(BG); emit(0xb7); jnz('scheduler_fault')
    call('clock_stop'); get(EXIT); put(TEMP); call('group_clear')
    get(PARENTCWD); put(CWD); call('stack_parent'); emit(0xf9); get(TEMP); ret()
    # Invalidate every descriptor snapshot even on deadlock, emergency
    # recovery or bgstop. Keep the caller's return frame and saved CWD.
    label('group_clear'); call('reset_slots'); bank6(); hl(T.SAVED_FDS); emit(0x06, 16 * NDESC)
    call('patchcloseloop'); hl(T.STACKS); emit(0x06, NDESC)
    label('group_clear_pages'); emit(0x36, 0, 0x2c, 0x36, 0, 0x2d, 0x24, 0x05); jnz('group_clear_pages')
    zero(); call('swap_sweep')  # V11 M3: no process survives teardown
    ld(1); ldhput(0x70); zero(); put(GROUP); put(CUR); ret()
    # Raw send: A=value, DE=target PID.
    # Raw ABI 3081 keeps its register contract: B = PID (so only PIDs
    # 1..255 are addressable from raw assembly), A = byte; DE preserved.
    label('proc_send'); emit(0xd5, 0x58, 0x16, 0); call('proc_send_de'); emit(0xd1); ret()
    # A = byte, DE = 16-bit PID (SDCC send()).
    label('proc_send_de'); put(TEMP); get(GROUP); emit(0xb7); jz('proc_fail')
    call('pid_lookup'); jc('proc_fail'); emit(0x47); get(CUR); emit(0x3d, 0xb8); jz('proc_fail')
    emit(0x78); at(STATE); emit(0x7e, 0xb7); jz('proc_fail')
    emit(0x78); at(FULL); emit(0x7e, 0xb7); jnz('proc_fail'); emit(0x34)
    emit(0x78); at(MAIL); get(TEMP); emit(0x77)
    emit(0x78); at(STATE); emit(0x7e); cp(S_RECV); jnz('proc_ok'); emit(0x36, S_READY); jp('proc_ok')
    label('proc_recv'); get(GROUP); emit(0xb7); jz('proc_fail'); desc(); emit(0x47); at(FULL)
    emit(0x7e, 0xb7); jz('proc_fail'); emit(0x36, 0, 0x78); at(MAIL); emit(0x7e, 0xb7); ret()
    # Legacy peer_status: root sees descriptor 1, any child sees the root.
    label('proc_status'); get(GROUP); emit(0xb7); jz('proc_fail'); get(CUR); cp(1); ld(1); jz('status_of'); zero()
    label('status_of'); emit(0x47); at(STATE); emit(0x7e, 0xb7); jnz('proc_fail'); emit(0x78); at(EXIT)
    emit(0x7e, 0xb7); ret()
    label('proc_ok'); zero(); ret()
    label('proc_fail'); ld(255); emit(0x37); ret()
    # V11 M3b: SDCC yield() is a safe syscall boundary for the automatic
    # restore pass (one flag test unless a restore is pending; kernel/swap.py).
    # The raw proc_yield ABI is unchanged.
    label('sd_yield'); call('swap_boundary')
    for name, target in [('sd_yield_raw', 'proc_yield'), ('sd_recv', 'proc_recv'), ('sd_status', 'proc_status')]:
        label(name); call(target); jp('sd_result')
    label('sd_pid'); call('proc_pid'); jc('sd_fail'); ret()
    label('sd_send'); hl(2); emit(0x39, 0x2a, 0x5f, 0x2a, 0x57, 0x2a, 0x47, 0x7e, 0xb7); jnz('sd_fail')
    emit(0x78); call('proc_send_de'); jp('sd_result')
    # Label for prelinked peer (dynamic paths replace it).
    string('proc_peer_name', '[peer]')


def build_process_leaves(g):
    """Fixed-ROM leaves shared by resident code and bank-15 services."""
    globals().update(g)
    def at(b): T.at(emit, b)
    def at2(b): T.at2(emit, b)
    # DE=PID -> A=descriptor, carry clear; carry set if no descriptor holds
    # it (live, zombie or exited-reclaimable). Preserves C, DE. Uses B, HL.
    label('pid_lookup'); emit(0x06, 0)
    label('pid_lookup_loop'); emit(0x78); at(FLAGS); emit(0x7e, 0xe6, F_USED); jz('pid_lookup_next')
    emit(0x78); at2(DPID); emit(0x2a, 0xbb); jnz('pid_lookup_next'); emit(0x7e, 0xba); jnz('pid_lookup_next')
    emit(0x78, 0xb7); ret()
    label('pid_lookup_next'); emit(0x04, 0x78); cp(NDESC); jc('pid_lookup_loop'); emit(0x37); ret()
    # A=descriptor -> HL=bank-6 launch path/arguments. Preserves BC, DE.
    label('ctx_args'); hl(T.ARGS); jp('ctx_mul')
    label('ctx_path'); hl(T.PATHS)
    label('ctx_mul'); emit(0xd5); de(38); emit(0xb7); jz('ctx_mul_done')
    label('ctx_mul_loop'); emit(0x19, 0x3d); jnz('ctx_mul_loop')
    label('ctx_mul_done'); emit(0xd1); ret()
    # B=descriptor: carry if the caller may not kill it. Preserves B.
    # Root/parent, or the terminal-owning foreground child of the root
    # targeting a background sibling. Never the root or the caller itself.
    label('kill_check'); emit(0x78, 0xb7); jz('kill_denied'); at(STATE); emit(0x7e, 0xb7); jz('kill_denied')
    get(CURRENT_PID); emit(0x3d, 0xb8); jz('kill_denied'); get(CURRENT_PID); cp(1); jz('kill_allowed')
    emit(0x78); at(PARENTS); get(CURRENT_PID); emit(0xbe); jz('kill_allowed')
    emit(0x7e); cp(1); jnz('kill_denied'); call('terminal_owner'); jc('kill_denied')
    emit(0x78); at(FLAGS); emit(0x7e, 0xe6, T.F_FG); jnz('kill_denied')
    get(CURRENT_PID); emit(0x3d); at(PARENTS); emit(0x7e); cp(1); jnz('kill_denied')
    label('kill_allowed'); zero(); ret()
    label('kill_denied'); emit(0x37); ret()


def build_slot_checks(g, start):
    """Descriptor table invariants. Only called with IME off."""
    if start:
        return
    globals().update(g)
    from kernel.streams import RD, WR
    def at(b): T.at(emit, b)
    label('check_slots'); emit(0x0e, 0)
    label('chk_loop'); emit(0x79); at(STATE); emit(0x7e, 0xb7); jz('chk_idle'); emit(0xcb, 0x7f); jnz('chk_suspended'); jp('audit_extent')
    label('chk_idle'); emit(0x79); at(FLAGS); emit(0x7e); cp(0x20); jnz('chk_awake'); jp('audit_extent')
    # V11 M3: a suspended process owns no extent, is dynamic, has no
    # segments, and keeps a valid wait reason (kernel/swap.py).
    label('chk_suspended'); emit(0x79); at(FLAGS); emit(0x7e, 0xe6, F_USED | F_DYN | 0xe0); cp(F_USED | F_DYN); jnz('scheduler_fault')
    for arr in (BANK, XBASE, XLAST):
        emit(0x79); at(arr); emit(0x7e, 0xb7); jnz('scheduler_fault')
    emit(0x79); at(STATE); emit(0x7e, 0xe6, 0x7f); cp(S_SLEEP); jz('chk_sleep')
    for s in (S_NEW, S_READY, S_RECV, S_WAIT, S_READ, S_WRITE):
        cp(s); jz('chk_awake')
    jp('scheduler_fault')
    label('chk_after_extent'); emit(0x79);at(STATE);emit(0x7e,0xb7);jz('chk_segment')
    emit(0x47, 0x79); at(FLAGS); emit(0x7e, 0xe6, F_USED); jz('scheduler_fault'); emit(0x78)
    cp(S_NEW); jz('chk_new'); cp(T.S_STAGED); jz('chk_new'); cp(S_READY); jz('chk_awake'); cp(S_RECV); jz('chk_awake')
    cp(S_WAIT); jz('chk_wait'); cp(S_SLEEP); jz('chk_sleep'); cp(S_READ); jz('chk_read')
    cp(S_WRITE); jnz('scheduler_fault'); get(WR); jp('chk_endpoint')
    label('chk_read'); get(RD)
    label('chk_endpoint'); emit(0x47, 0x79, 0x3c, 0xb8); jnz('scheduler_fault'); jp('chk_awake')
    label('chk_new'); emit(0x79); at(SPL); emit(0x7e, 0xb7); jnz('scheduler_fault'); jp('chk_awake')
    # Explicit wait edge: a live child descriptor (never the root or self).
    label('chk_wait'); emit(0x79); at(WAIT); emit(0x7e); cp(2); jc('scheduler_fault'); cp(NDESC+1)
    jnc('scheduler_fault'); emit(0x47, 0x79, 0x3c, 0xb8); jz('scheduler_fault')
    emit(0x78, 0x3d); at(PARENTS); emit(0x79, 0x3c, 0xbe); jnz('scheduler_fault'); jp('chk_awake')
    label('chk_sleep'); emit(0x79); at(SLEEP); emit(0x7e, 0xb7); jz('scheduler_fault'); jp('chk_next')
    label('chk_segment'); emit(0x79); at(FLAGS); emit(0x7e); cp(0x20); jnz('scheduler_fault')
    emit(0x79); at(WAIT); emit(0x7e); cp(2); jc('scheduler_fault'); cp(NDESC+1); jnc('scheduler_fault')
    emit(0x3d); at(STATE); emit(0x7e,0xb7); jz('scheduler_fault')
    emit(0x79); at(WAIT); emit(0x7e,0x3d); at(FLAGS); emit(0x7e,0xe6,0xe0); jz('scheduler_fault'); emit(0x47)
    emit(0x79); at(MAIL); emit(0x7e,0xb8); jz('scheduler_fault'); emit(0x7e,0xe6,0x1f); jnz('scheduler_fault'); emit(0x7e,0xb7); jz('scheduler_fault'); cp(0xe0); jnc('scheduler_fault'); jp('chk_next')
    label('chk_awake'); emit(0x79); at(SLEEP); emit(0x7e, 0xb7); jnz('scheduler_fault')
    label('chk_next'); emit(0x0c, 0x79); cp(NDESC); jc('chk_loop'); ret()
