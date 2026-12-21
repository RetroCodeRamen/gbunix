"""Process inspection, enumeration, termination and pad polling, by logical PID."""
from kernel.state import GROUP_ACTIVE, CURRENT_PID, NATIVE_ACTIVE, IDLE, SWITCH_TICKS, BACKGROUND_ACTIVE, TERMINAL_PID
from kernel import proctable as T
from kernel.proctable import (NDESC, STATE, EXIT, FULL, PARENTS, WAIT, BANK, FLAGS, TURN, TICK,
    PID as DPID, GEN, EPOCH, LEASES, XBASE, XLAST, POOL_BANKS, F_USED, S_NEW, S_READY, S_RECV, S_WAIT, S_SLEEP)
# proc_info fields. 0..9 are the historical fields (PARENT and GENERATION now
# return logical PIDs and 15-bit birth stamps); 10..11 are new.
F_STATE,F_COUNT,F_FDS,F_MAIL,F_EXIT,F_TICKS,F_PERSIST,F_PARENT,F_GEN,F_KILL,F_BANK,F_WAITPID,F_BASE,F_BYTES=range(14)
# V11 M3 (kernel/swap.py): backing blocks held and suspended image bytes.
F_BACKING,F_IMAGE=14,15
# V11 M4a (kernel/signals.py): pending/caught signal byte of a live process.
F_SIGNALS=16
# proc_info(0, field): system accounting, never an application process.
SYS_IDLE,SYS_BG,SYS_CAPACITY,SYS_LIVE,SYS_EPOCH,SYS_FREE_BANKS,SYS_FREE_BYTES,SYS_LARGEST=5,6,10,11,12,13,14,15
SYS_BACKING,SYS_SUSPENDED=17,18
STATE_SUSPENDED=7  # proc_info(pid, PROC_STATE) of a process held in SRAM backing

def build_monitor(g):
 globals().update(g)
 def at(b):T.at(emit,b)
 # Generation-checked kill: both PID and 15-bit birth stamp must match the
 # same descriptor, compared without a scheduling point.
 label('sd_kill_gen');get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail')
 hl(2);emit(0x39,0x5e,0x23,0x56,0x23,0x4e,0x23,0x46,0xc5);call('pid_lookup');emit(0xc1);jc('sd_fail')
 emit(0xf5);T.at2(emit,GEN);emit(0x2a,0xb9);jnz('kill_gen_bad');emit(0x7e,0xb8);jnz('kill_gen_bad');emit(0xf1);jp('kill_have')
 label('kill_gen_bad');emit(0xf1);jp('sd_fail')
 label('sd_kill');hl(2);emit(0x39,0x5e,0x23,0x56)
 label('kill_validate');get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail');call('pid_lookup');jc('sd_fail')
 label('kill_have');emit(0x47);call('kill_check');jc('sd_fail')
 emit(0xf3,0x04);ld(143);call('stop_child');de(0);emit(0xfb);ret()
 # B target descriptor+1, A status. Shared with attached deadlock recovery.
 label('stop_child');emit(0xf5,0x78,0x3d);at(EXIT);emit(0xf1,0x77,0x78);jp('lifecycle_exit')
 # Scheduler-only, on a fresh parent stack with IME off. The latch is
 # cleared before termination; a released descriptor also clears its request.
 label('interrupt_service');get(T.INTERRUPT);emit(0xe6,15,0x47);hl(T.INTERRUPT);emit(0x7e,0xe6,128,0x77)
 emit(0x78);cp(2);emit(0xd8);cp(NDESC+1);emit(0xd0);get(TERMINAL_PID);emit(0xb8,0xc0)
 emit(0x78,0x3d);at(STATE);emit(0x7e,0xb7,0xc8);jp('sig_chord')  # V11 M4a: SIGINT
 # Count actual allocation-map entries, with SRAM bank zero restored.
 label('sd_storage');get(NATIVE_ACTIVE);emit(0xb7);jz('sd_fail');call('pool_count');jp('sd_result')
 # At most one frame wait; never waits for a button. Rising edges only.
 label('sd_poll');call('terminal_owner');jc('sd_fail')
 label('poll_owner'); call('stdin_frame'); call('input_sample'); emit(0x78,0xb7); jp('sd_result')


def build_monitor_service(g):
 """Bank-15 leaves: proc_info and the PID cursor. No yielding, no switching."""
 globals().update(g)
 def at(b):T.at(emit,b)
 def at2(b):T.at2(emit,b)
 def word16(): emit(0x5e,0x23,0x56,0xb7)   # DE=(HL) 16-bit, carry clear
 # int proc_info(pid, field). Every PID is resolved through the table;
 # no address, slot or bank is implied by the number.
 label('service_sd_info');get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail')
 hl(4);emit(0x39,0x5e,0x23,0x56,0x23,0x2a,0x4f,0x7e,0xb7);jnz('sd_fail')
 emit(0x7a,0xb3);jz('info_system');call('pid_lookup');jc('sd_fail');emit(0x47,0x79)
 cp(F_STATE);jz('info_state');cp(F_COUNT);jz('info_count');cp(F_FDS);jz('info_fds');cp(F_MAIL);jz('info_mail')
 cp(F_EXIT);jz('info_exit');cp(F_TICKS);jz('info_ticks');cp(F_PARENT);jz('info_parent');cp(F_GEN);jz('info_gen')
 cp(F_KILL);jz('info_kill');cp(F_BANK);jz('info_bank');cp(F_WAITPID);jz('info_waitpid');cp(F_BASE);jz('info_base');cp(F_BYTES);jz('info_bytes')
 cp(F_BACKING);jz('info_backing');cp(F_IMAGE);jz('sw_info_image');cp(F_SIGNALS);jz('info_signals');jp('sd_fail')
 label('info_backing');call('sw_info_blocks');jp('info_a')
 # 0 exited, 1 new, 2 running, 3 ready, 4 blocked (mail/pipe), 5 waiting for a child, 6 sleeping,
 # 7 suspended (image in SRAM backing, any wait reason).
 label('info_state');emit(0x78);at(STATE);emit(0x7e,0xb7);jz('info_a');emit(0xcb,0x7f);jnz('info_suspended');get(CURRENT_PID);emit(0x3d,0xb8);jz('info_running')
 emit(0x7e);cp(S_NEW);jz('info_a');cp(S_READY);jz('info_ready');cp(S_WAIT);jz('info_waiting');cp(S_SLEEP);jz('info_sleeping')
 ld(4);jp('info_a')
 label('info_suspended');ld(STATE_SUSPENDED);jp('info_a')
 label('info_running');ld(2);jp('info_a')
 label('info_ready');ld(3);jp('info_a')
 label('info_waiting');ld(5);jp('info_a')
 label('info_sleeping');ld(6);jp('info_a')
 label('info_count');emit(0x78);at2(TURN);word16();ret()
 label('info_mail');emit(0x78);at(FULL);jp('info_byte')
 label('info_bank');emit(0x78);at(BANK);jp('info_byte')
 # A suspended process has no resident executable: base and bytes are 0
 # (PROC_IMAGE reports the bytes held in backing).
 label('info_base');emit(0x78);at(STATE);emit(0x7e,0xb7);jz('info_a');emit(0xcb,0x7f);jnz('info_none')
 emit(0x78);at(XBASE);emit(0x6e,0x26,0,0x29,0x29,0x29,0x29,0x3e,0xd0,0x84,0x67,0x54,0x5d,0xb7);ret()
 label('info_none');zero();jp('info_a')
 label('info_bytes');emit(0x78);at(STATE);emit(0x7e,0xb7);jz('info_a');emit(0xcb,0x7f);jnz('info_none')
 emit(0x78);at(XBASE);emit(0x4e,0x78);at(XLAST);emit(0x7e,0x91,0x5f,0x16,0,0x13,0x0e,1)
 label('info_segments');emit(0x79);at(FLAGS);emit(0x7e);cp(0x20);jnz('info_segment_next')
 emit(0x79);at(WAIT);emit(0x78,0x3c,0xbe);jnz('info_segment_next')
 emit(0xc5,0x79);at(XBASE);emit(0x46,0x79);at(XLAST);emit(0x7e,0x90,0x6f,0x26,0,0x23,0x19,0x54,0x5d,0xc1)
 label('info_segment_next');emit(0x0c,0x79);cp(NDESC);jc('info_segments');emit(0x62,0x6b);jp('info_granules')
 label('info_free_bytes');call('ext_free')
 label('info_granules');emit(0x29,0x29,0x29,0x29,0x54,0x5d,0xb7);ret()
 label('info_exit');emit(0x78);at(STATE);emit(0x7e,0xb7);jnz('sd_fail');emit(0x78);at(EXIT)
 label('info_byte');emit(0x7e)
 label('info_a');emit(0x5f,0x16,0,0xb7);ret()
 label('info_ticks');emit(0x78);at2(TICK);emit(0xf3);word16();emit(0xfb);ret()
 label('info_gen');emit(0x78);at2(GEN);word16();ret()
 label('info_parent');emit(0x78);at(PARENTS);emit(0x7e)
 label('info_desc_pid');emit(0xb7);jz('info_a');emit(0x3d);at2(DPID);word16();ret()
 label('info_waitpid');emit(0x78);at(STATE);emit(0x7e);cp(S_WAIT);ld(0);jnz('info_a');emit(0x78);at(WAIT);emit(0x7e);jp('info_desc_pid')
 label('info_kill');call('kill_check');ld(0);jc('info_a');ld(1);jp('info_a')
 # Saved descriptors are counted from bank 6 with the caller's SVBK restored.
 label('info_fds');emit(0x78);at(STATE);emit(0x7e,0xb7);jz('info_a');get(CURRENT_PID);emit(0x3d,0xb8);jz('info_livefds')
 emit(0x7e);cp(S_NEW);jz('info_no_fds');cp(T.S_STAGED);jnz('info_saved_fds');label('info_no_fds');zero();jp('info_a');label('info_saved_fds');emit(0x78,0xcb,0x37,0xc6,T.SAVED_FDS&255,0x6f,0x26,T.SAVED_FDS>>8)
 ldhget(0x70);emit(0xf5);ld(6);ldhput(0x70);call('info_countfds');emit(0x47,0xf1);ldhput(0x70);emit(0x78);jp('info_a')
 label('info_livefds');hl(FDS);call('info_countfds');jp('info_a')
 label('info_countfds');emit(0x06,4,0x0e,0);de(4)
 label('info_fdloop');emit(0x7e,0xb7);jz('info_fdnext');emit(0x0c)
 label('info_fdnext');emit(0x19,0x05);jnz('info_fdloop');emit(0x79);ret()
 label('info_system');emit(0x79);cp(SYS_IDLE);jz('info_idle');cp(SYS_BG);jz('info_background');cp(SYS_CAPACITY);jz('info_capacity')
 cp(SYS_LIVE);jz('info_live');cp(SYS_EPOCH);jz('info_epoch');cp(SYS_FREE_BANKS);jz('info_free_banks');cp(SYS_FREE_BYTES);jz('info_free_bytes');cp(SYS_LARGEST);jz('service_ext_largest');cp(16);jz('info_switch')
 cp(SYS_BACKING);jz('info_sys_backing');cp(SYS_SUSPENDED);jz('info_sys_suspended');jp('sd_fail')
 label('info_sys_backing');call('sw_info_backing');jp('info_a')
 label('info_sys_suspended');call('sw_info_count');jp('info_a')
 label('info_idle');hl(IDLE);jp('info_tick_word')
 label('info_switch');hl(SWITCH_TICKS)
 label('info_tick_word');emit(0xf3);word16();emit(0xfb);ret()
 label('info_epoch');hl(EPOCH);emit(0xf3);word16();emit(0xfb);ret()
 label('info_background');get(BACKGROUND_ACTIVE);jp('info_a')
 label('info_capacity');ld(NDESC);jp('info_a')
 label('info_live');hl(FLAGS);emit(0x06,NDESC,0x0e,0)
 label('info_live_loop');emit(0x2a,0xe6,F_USED);jz('info_live_next');emit(0x0c)
 label('info_live_next');emit(0x05);jnz('info_live_loop');emit(0x79);jp('info_a')
 label('info_free_banks');emit(0x06,POOL_BANKS[0],0x0e,0)
 label('info_free_loop');emit(0x78,0xd6,POOL_BANKS[0]);at(LEASES);emit(0x7e,0xb7);jnz('info_free_next');emit(0x78);call('extent_owner');jnz('info_free_next');emit(0x0c)
 label('info_free_next');emit(0x04,0x78);cp(POOL_BANKS[-1]+1);jc('info_free_loop');emit(0x79);jp('info_a')
 # int proc_next(after): smallest PID greater than `after` held by any
 # descriptor (live, blocked, sleeping, zombie or exited-unreused), or -1.
 # Cursor order is by PID, so concurrent exits/spawns never repeat or skip
 # a process that stays alive; validate identity with PROC_GENERATION.
 label('service_sd_proc_next');get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail')
 hl(4);emit(0x39,0x4e,0x23,0x46);de(0xffff);emit(0x3e,0)
 label('next_pid_loop');emit(0xf5);at(FLAGS);emit(0x7e,0xe6,F_USED);jz('next_pid_skip')
 emit(0xf1,0xf5);at2(DPID);emit(0x2a,0x66,0x6f)          # HL = candidate PID
 # candidate > after (BC) and candidate < best (DE)?
 emit(0x79,0x95,0x78,0x9c);jnc('next_pid_skip')        # after - cand: no borrow -> cand <= after
 emit(0x7d,0x93,0x7c,0x9a);jnc('next_pid_skip')        # cand - best: no borrow -> cand >= best
 emit(0x54,0x5d)
 label('next_pid_skip');emit(0xf1,0x3c);cp(NDESC);jc('next_pid_loop')
 emit(0x7a,0xa3,0x3c);jz('sd_fail');emit(0xb7);ret()
def build_counts(g):
 globals().update(g)
 # Shared diagnostics: bank zero, A=count, carry clear. No scheduling.
 label('service_pool_count');zero();put(0x4000);hl(MAP);get(CAPEND);emit(0x3d,0x47,0x0e,0);jz('pool_count_done')
 label('pool_count_loop');emit(0x2a,0xb7);jz('pool_count_next');emit(0x0c)
 label('pool_count_next');emit(0x05);jnz('pool_count_loop')
 label('pool_count_done');emit(0x79,0xb7);ret()
 label('service_record_count');hl(REC);de(64);emit(0x06,N,0x0e,0)
 label('record_count_loop');emit(0x7e,0xb7);jz('record_count_next');emit(0x0c)
 label('record_count_next');emit(0x19,0x05);jnz('record_count_loop');emit(0x79,0xb7);ret()
