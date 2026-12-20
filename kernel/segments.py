"""Resource-only extent slots and GBX6 logical far calls."""
from kernel import proctable as T
from kernel.state import CURRENT_PID, NATIVE_ACTIVE, STACK_PROBE
from kernel.stack import GUARD, IRQ
SEG_SLOT=0x20
SEG_MASK=0xe0
SEG_N=T.SEGLOAD; SEG_IDX=SEG_N+1; SEG_OWNER=SEG_N+2; SEG_SLOTNUM=SEG_N+3; SEG_REMAIN=SEG_N+4; SEG_DIRECT=SEG_N+6

def build_segments(g):
    globals().update(g)
    def at(a): T.at(emit,a)
    # A=owner descriptor+1. Dormant slots have no process identity.
    label('seg_release');emit(0xf5,0x47,0x0e,1)
    label('seg_release_loop');emit(0x79);at(T.FLAGS);emit(0x7e);cp(SEG_SLOT);jnz('seg_release_next')
    emit(0x79);at(T.WAIT);emit(0x7e,0xb8);jnz('seg_release_next')
    for a in (T.FLAGS,T.WAIT,T.MAIL,T.BANK,T.XBASE,T.XLAST):
        emit(0x79);at(a);emit(0x36,0)
    label('seg_release_next');emit(0x0c,0x79);cp(T.NDESC);jc('seg_release_loop');emit(0xf1);ret()

    # GBX6 calls the logical member entry only. GBX5 is unchanged.
    label('seg_farcall');get(NATIVE_ACTIVE);emit(0xb7);jz('syserr')
    emit(0x7c);cp(0xd0);jnz('syserr');emit(0x7d,0xb7);jnz('syserr')
    emit(0x78);cp(1);jc('syserr');cp(7);jnc('syserr')
    op16(0x08,STACK_PROBE);get(STACK_PROBE+1);cp(0xcf);jnz('stack_fault')
    get(STACK_PROBE);cp(GUARD+IRQ+16);jc('stack_fault')
    emit(0x78,0xcb,0x37,0x07,0xe6,SEG_MASK,0x47,0xf3)
    call('seg_switch');jc('seg_call_bad')
    emit(0xd5,0xfb);call('far_jump')
    emit(0xf3,0xd1,0xf5,0x43);call('seg_switch');jc('scheduler_fault')
    emit(0xf1,0xfb,0xb7);ret()
    label('seg_call_bad');emit(0xfb);jp('syserr')
    # DI. B=target logical selector in bits 5..7.
    # E=old selector, HL=new entry, mapper matches active extent.
    label('seg_switch');get(CURRENT_PID);cp(2);jc('seg_switch_bad');cp(T.NDESC+1);jnc('seg_switch_bad')
    emit(0x3d,0x4f);at(T.BANK);ldhget(0x70);emit(0xe6,7,0xbe);jnz('seg_switch_bad');emit(0x79);at(T.FLAGS);emit(0x7e,0xe6,T.F_USED);jz('seg_switch_bad')
    emit(0x7e,0xe6,SEG_MASK);jz('seg_switch_bad');emit(0x5f,0xb8);jz('seg_map')
    emit(0x16,1)
    label('seg_find');emit(0x7a);at(T.FLAGS);emit(0x7e);cp(SEG_SLOT);jnz('seg_find_next')
    emit(0x7a);at(T.WAIT);emit(0x79,0x3c,0xbe);jnz('seg_find_next')
    emit(0x7a);at(T.MAIL);emit(0x7e,0xb8);jz('seg_found')
    label('seg_find_next');emit(0x14,0x7a);cp(T.NDESC);jc('seg_find')
    label('seg_switch_bad');emit(0x37);ret()
    label('seg_found');emit(0x73)
    for a in (T.BANK,T.XBASE,T.XLAST):
        emit(0x79);at(a);emit(0x7e,0xf5,0x7a);at(a);emit(0x7e,0xf5,0x79);at(a);emit(0xf1,0x77,0x7a);at(a);emit(0xf1,0x77)
    emit(0x79);at(T.FLAGS);emit(0x7e,0xe6,0x1f,0xb0,0x77)
    label('seg_map');emit(0x79);at(T.BANK);emit(0x7e);ldhput(0x70)
    emit(0x79);at(T.XBASE);emit(0x6e,0x26,0,0x29,0x29,0x29,0x29,0x3e,0xd0,0x84,0x67,0xb7);ret()

def build_segment_loader(g):
    globals().update(g)
    from kernel.spawn import SDESC,SBANK,SSPAN,SSTART
    FD=0xc697; HEAD=0xc698
    def at(a): T.at(emit,a)
    # Prefer a different physical bank for successive segments; fall back
    # to ordinary first fit so a busy pool may still share a bank.
    label('seg_fit');get(SEG_N);emit(0xb7);jz('ext_fit');get(SEG_IDX);cp(0x20);jz('ext_fit')
    get(SBANK);cp(T.POOL_BANKS[-1]);jnc('ext_fit');emit(0x3c,0x47)
    call('ext_fit_start');emit(0xd0);jp('ext_fit')
    # Bound every member read, leaving outer prefix/EOF reads unbounded.
    label('segment_read');get(SEG_N);emit(0xb7);jz('sys_read')
    emit(0xe5);get(SEG_REMAIN);emit(0x91,0x6f);get(SEG_REMAIN+1);emit(0xde,0,0x67);jc('seg_read_bad')
    emit(0x7d);put(SEG_REMAIN);emit(0x7c);put(SEG_REMAIN+1);emit(0xe1);jp('sys_read')
    label('seg_read_bad');emit(0xe1,0x37);ret()
    # C=255 normally; limit the relocation prefetch to this member.
    label('seg_prefetch');get(SEG_N);emit(0xb7);emit(0xc8);get(SEG_REMAIN+1);emit(0xb7);emit(0xc0);get(SEG_REMAIN);emit(0x4f);ret()

    # Outer header already in HEAD. No metadata changes on malformed header.
    label('seg_begin');get(HEAD+4);cp(2);jc('spawn_bad');cp(7);jnc('spawn_bad')
    for i in (5,6,7):
        get(HEAD+i);emit(0xb7);jnz('spawn_bad')
    get(HEAD+4);put(SEG_N);ld(0x20);put(SEG_IDX);get(SDESC);put(SEG_OWNER);put(SEG_SLOTNUM)
    jp('seg_member')
    label('seg_member');get(FD);emit(0x47);hl(HEAD);emit(0x0e,2);call('sys_read');jc('spawn_bad');cp(2);jnz('spawn_bad')
    get(HEAD);put(SEG_REMAIN);get(HEAD+1);put(SEG_REMAIN+1);emit(0xb7);jnz('seg_member_head');get(SEG_REMAIN);cp(16);jc('spawn_bad')
    label('seg_member_head');get(FD);emit(0x47);hl(HEAD);emit(0x0e,8);call('segment_read');jc('spawn_bad');cp(8);jnz('spawn_bad');jp('spawn_magic')
    # Fully read/relocated member; reserve extent in the ordinary table
    # before fitting the next. Only publish active PID after outer EOF.
    label('seg_finish_member');get(SEG_REMAIN);emit(0x47);get(SEG_REMAIN+1);emit(0xb0);jnz('spawn_bad')
    get(SEG_SLOTNUM);at(T.BANK);get(SBANK);emit(0x77)
    get(SEG_SLOTNUM);at(T.XBASE);get(SSTART);emit(0x77,0x47)
    get(SEG_SLOTNUM);at(T.XLAST);get(SSPAN);emit(0x80,0x77)
    get(SEG_OWNER);emit(0x47);get(SEG_SLOTNUM);emit(0xb8);jz('seg_member_done')
    at(T.FLAGS);emit(0x36,SEG_SLOT)
    get(SEG_SLOTNUM);at(T.WAIT);get(SEG_OWNER);emit(0x3c,0x77)
    get(SEG_SLOTNUM);at(T.MAIL);get(SEG_IDX);emit(0x77)
    for a in (T.STATE,T.SLEEP,T.PARENTS,T.SPL):
        get(SEG_SLOTNUM);at(a);emit(0x36,0)
    label('seg_member_done');get(SEG_IDX);emit(0xcb,0x37,0x0f,0x47);get(SEG_N);emit(0xb8);jz('seg_all_loaded')
    get(SEG_IDX);emit(0xc6,0x20);put(SEG_IDX);emit(0x0e,1)
    label('seg_slot_loop');emit(0x79);at(T.FLAGS);emit(0x7e,0xb7);jnz('seg_slot_next')
    emit(0x79);at(T.BANK);emit(0x7e,0xb7);jz('seg_slot_found')
    label('seg_slot_next');emit(0x0c,0x79);cp(T.NDESC);jc('seg_slot_loop');de(0xfffd);jp('seg_fail_code')
    label('seg_slot_found');emit(0x79);put(SEG_SLOTNUM);jp('seg_member')
    label('seg_all_loaded');get(SEG_OWNER);at(T.BANK);emit(0x7e);put(SBANK)
    get(SEG_OWNER);at(T.XBASE);emit(0x7e);put(SSTART);emit(0x47)
    get(SEG_OWNER);at(T.XLAST);emit(0x7e,0x90);put(SSPAN);jp('spawn_tail')

    # Resource-specific admission errors without partial publication.
    label('seg_fit_fail');call('ext_free');emit(0x7c,0xb7);jnz('seg_fit_frag')
    get(SSPAN);emit(0xbd);jc('seg_fit_frag');de(0xfffc);jp('seg_fail_code')
    label('seg_fit_frag');de(0xfffb)
    label('seg_fail_code');emit(0xd5);call('seg_rollback');call('resource_restore')
    get(FD);emit(0x47);call('sys_close');emit(0xd1);ret()

    # All provisional resource slots released on any error.
    label('seg_rollback');get(SEG_N);emit(0xb7);emit(0xc8)
    get(SEG_OWNER);emit(0x3c);call('seg_release')
    for a in (T.BANK,T.XBASE,T.XLAST):
        get(SEG_OWNER);at(a);emit(0x36,0)
    zero();put(SEG_N);ret()

def build_segment_shell(g):
    globals().update(g)
    from kernel.state import (BACKGROUND_ACTIVE,FOREGROUND_ATTACHED,RECOVERY_ACTIVE,LAUNCH_ARGS,SPAWN_MODE)
    # Existing recovery/ROM-shell direct exec wraps a segmented child in a
    # temporary scheduler root, or uses the existing persistent root.
    # The child therefore has the identical loader and lifecycle as G-Shell.
    label('seg_shell_launch');get(RECOVERY_ACTIVE);emit(0xb7);jnz('app_bad_close')
    get(0xcb61);emit(0x47);call('sys_close')
    get(BACKGROUND_ACTIVE);emit(0xf5,0xb7);jnz('seg_shell_ready')
    call('proc_init');ld(1);put(BACKGROUND_ACTIVE);ld(T.S_READY);put(T.STATE)
    zero();put(0xc682);ld(0xd0);put(0xc683);hl('bg_shell');call('bg_name');call('clock_start')
    label('seg_shell_ready');ld(1);put(FOREGROUND_ATTACHED);put(NATIVE_ACTIVE)
    ld(0xa5);put(0xa004);emit(0xfb)
    hl(0xcc40);de(LAUNCH_ARGS);call('copyz');ld(1);put(SPAWN_MODE);put(SEG_DIRECT)
    call('spawn_select');emit(0xcb,0x7a);jnz('seg_shell_cleanup')
    emit(0xd5);call('sd_waitpid');emit(0xe1)
    label('seg_shell_cleanup');emit(0xf1,0xd5,0xb7);jnz('seg_shell_existing')
    call('clock_stop');call('group_clear');zero();put(BACKGROUND_ACTIVE);put(FOREGROUND_ATTACHED);put(NATIVE_ACTIVE);put(0xa004);jp('seg_shell_status')
    label('seg_shell_existing');call('bg_after');zero();put(NATIVE_ACTIVE)
    label('seg_shell_status');emit(0xd1,0xcb,0x7a);jnz('app_invalid')
    emit(0x7b,0xb7);emit(0xc8);put(0xcb6a);printstr('app_exit_msg')
    get(0xcb6a);emit(0xcb,0x37,0xe6,15);call('app_hex');get(0xcb6a);emit(0xe6,15);jp('app_hex')

    label('seg_direct_open');zero();put(SEG_DIRECT)
    hl(0xc6a8);emit(0x06,38);label('seg_path_zero');zero();emit(0x22,0x05);jnz('seg_path_zero')
    hl(CMD);de(0xc6a8);call('copyz');get(0xcb60);jp('spawn_open_index')
