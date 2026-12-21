"""Load a single-bank GBX5 executable into a free extent for a new descriptor.

Descriptor, extent and identity are reserved independently and only
published after the image is fully loaded and relocated. A relocatable image
takes ceil(memory/16) granules anywhere they fit (kernel/extents.py); a
fixed image takes a whole empty bank at D000. Only the extent is cleared:
co-resident images in the same bank are never touched. Any invalid header,
short read, bad relocation record or trailing byte fails the launch with
nothing published (the extent stays free). Exhaustion is reported per
resource: -3 no descriptor (or generation budget spent), -4 not enough free
pool memory, -5 enough free memory but fragmented, -2 unresolved path
(foreground spawn), -1 any other failure.
"""
from kernel.segments import SEG_N as SEGCOUNT, SEG_DIRECT
from kernel.state import (GROUP_ACTIVE, CURRENT_PID, BACKGROUND_ACTIVE, FOREGROUND_ATTACHED,
    TERMINAL_PID, SPAWN_MODE, LAUNCH_ARGS)
from kernel import proctable as T
from kernel.proctable import (NDESC, STATE, SLEEP, SPL, EXIT, MAIL, FULL, PARENTS, WAIT, BANK, FLAGS,
    TURN, TICK, PID as DPID, GEN, NEXT_PID, BIRTH, EPOCH, POOL_BANKS, PID_MAX,
    XBASE, XLAST, LHDR, LBASE, LTGT, F_USED, F_DYN, F_OWNED, F_FG, S_NEW, S_STAGED)
NO_DESC = 0xfffd
NO_BANK = 0xfffc   # -4: not enough free pool memory in total
NO_SPAN = 0xfffb   # -5: enough free bytes, but no contiguous span (fragmented)
SSPAN = LTGT       # granules - 1 of the extent being loaded
SSTART = LTGT + 1  # its first granule
SDESC = 0xc6a7   # descriptor being launched (was the target slot PID)
SBANK = 0xc6a5   # pool bank being loaded (was the dynamic-slot mask)
assert POOL_BANKS == tuple(range(POOL_BANKS[0], POOL_BANKS[0] + len(POOL_BANKS)))

def build_spawn(g):
 globals().update(g)
 def at(b):T.at(emit,b)
 def at2(b):T.at2(emit,b)
 FD=0xc697; HEAD=0xc698; LEFT=0xc6a0; DEST=0xc6a2; NUM=0xc6a4
 # Legacy spawn is root-only; foreground spawn is available to the terminal owner.
 # Resolve/open and copy arguments before changing the caller bank.
 label('sd_spawn');zero();put(SEG_DIRECT);zero();put(SPAWN_MODE);put(LAUNCH_ARGS);get(CURRENT_PID);cp(1);jnz('sd_fail');jp('spawn_select')
 label('sd_spawn_writer');zero();put(SEG_DIRECT);call('terminal_owner');jc('sd_fail');zero();put(SPAWN_MODE);jp('spawn_args')
 label('sd_spawn_fg');zero();put(SEG_DIRECT);call('terminal_owner');jc('sd_fail');ld(1);put(SPAWN_MODE);jp('spawn_args')
 # Stage a writer (0) or foreground (1) without making it runnable.
 label('sd_spawn_stage');zero();put(SEG_DIRECT);call('terminal_owner');jc('sd_fail');hl(6);emit(0x39,0x2a,0x47,0x7e,0xb7);jnz('sd_fail');emit(0x78);cp(2);jnc('sd_fail');emit(0xf6,2);put(SPAWN_MODE)
 label('spawn_args');hl(4);emit(0x39,0x2a,0x66,0x6f);de(LAUNCH_ARGS);emit(0x06,38)
 label('spawn_arg_copy');emit(0x2a,0x12,0x13,0xb7);jz('spawn_select');emit(0x05);jnz('spawn_arg_copy');jp('sd_fail')
 # Descriptor: never in use, or exited with nobody owed its status.
 label('spawn_select');zero();put(SEGCOUNT);get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail');call('birth_check');jc('spawn_no_desc');emit(0x0e,1)
 label('spawn_desc_loop');emit(0x79);at(BANK);emit(0x7e,0xb7);jnz('spawn_desc_next');emit(0x79);at(FLAGS);emit(0x7e,0xe6,F_USED);jz('spawn_desc_found')
 emit(0x7e,0xe6,F_OWNED|F_FG);jnz('spawn_desc_next');emit(0x79);at(STATE);emit(0x7e,0xb7);jz('spawn_desc_found')
 label('spawn_desc_next');emit(0x0c,0x79);cp(NDESC);jc('spawn_desc_loop')
 label('spawn_no_desc');de(NO_DESC);ret()
 label('spawn_desc_found');emit(0x79);put(SDESC);get(SEG_DIRECT);emit(0xb7);jnz('seg_direct_open')
 label('spawn_path');hl(0xc6a8);emit(0x06,38);label('spawn_name_zero');zero();emit(0x22,0x05);jnz('spawn_name_zero')
 hl(2);emit(0x39,0x2a,0x66,0x6f);de(0xc6a8);emit(0x06,38)
 label('spawn_name');emit(0x2a,0x12,0x13,0xb7);jz('spawn_open');emit(0x05);jnz('spawn_name');jp('sd_fail')
 label('spawn_open');hl(0xc6a8);call('resolve');jc('spawn_notfound');label('spawn_open_index');call('openindex');jc('sd_fail');put(FD)
 emit(0x47);hl(HEAD);emit(0x0e,8);call('sys_read');jc('spawn_bad');cp(8);jnz('spawn_bad')
 label('spawn_magic')
 for i,v in enumerate(b'GBX'):
  get(HEAD+i);cp(v);jnz('spawn_bad')
 get(SEGCOUNT);emit(0xb7);jnz('spawn_member_version');get(HEAD+3);cp(6);jz('seg_begin');cp(4);jz('spawn_version_ok');cp(5);jnz('spawn_bad');jp('spawn_version_ok')
 label('spawn_member_version');get(HEAD+3);cp(5);jnz('spawn_bad');get(HEAD+7);emit(0xe6,0xfe);cp(0x80);jnz('spawn_bad');label('spawn_version_ok')
 # Single bank; kind 0/1, or 3 (leader) only for a foreground spawn.
 get(HEAD+6);emit(0xb7);jnz('spawn_bad');get(HEAD+7);emit(0xe6,3);cp(2);jc('spawn_flags_ok');cp(3);jnz('spawn_bad');get(SPAWN_MODE);emit(0xe6,1);jz('spawn_bad');label('spawn_flags_ok')
 get(HEAD+5);cp(16);jc('spawn_len');jnz('spawn_bad');get(HEAD+4);emit(0xb7);jnz('spawn_bad')
 label('spawn_len');get(HEAD+4);put(LEFT);emit(0x47);get(HEAD+5);put(LEFT+1);emit(0xb0);jz('spawn_bad')
 get(HEAD+3);cp(4);jnz('spawn_header5');get(HEAD+7);cp(4);jnc('spawn_bad');jp('spawn_header_ok');label('spawn_header5');get(HEAD+4);emit(0x5f);get(HEAD+5);emit(0x57);get(HEAD+7);emit(0x47);get(FD);call('gbx_header2');jc('spawn_bad');label('spawn_header_ok')
 # Extent: ceil(memory/16) granules for a relocatable image, else a whole bank.
 get(HEAD+7);emit(0xe6,0x80,0x0e,0xff);jz('spawn_span')
 get(LHDR);emit(0x6f);get(LHDR+1);emit(0x67,0x2b,0x7d,0xcb,0x37,0xe6,0x0f,0x4f,0x7c,0xcb,0x37,0xe6,0xf0,0xb1,0x4f)
 label('spawn_span');emit(0x79);put(SSPAN);call('seg_fit');jnc('spawn_fit')
 # No span: -5 if enough free granules exist in total (fragmented), else -4.
 # V11 M3b (opt-in): an ordinary unsegmented spawn may auto-suspend one
 # victim whose removal provably makes this span fit, then retries once.
 get(SEGCOUNT);emit(0xb7);jnz('seg_fit_fail');call('swap_evict');jc('spawn_nofit')
 get(SSPAN);emit(0x4f);call('seg_fit');jnc('spawn_fit')
 label('spawn_nofit');call('ext_free');get(FD);emit(0x47,0xe5);call('sys_close');emit(0xe1)
 emit(0x7c,0xb7);jnz('spawn_frag');get(SSPAN);emit(0xbd);jc('spawn_frag');de(NO_BANK);ret()
 label('spawn_frag');de(NO_SPAN);ret()
 label('spawn_fit');put(SSTART);emit(0x6f,0x26,0,0x29,0x29,0x29,0x29,0x3e,0xd0,0x84,0x67);emit(0x7d);put(LBASE);emit(0x7c);put(LBASE+1)
 emit(0x78);put(SBANK);ldhput(0x70);get(SSPAN);emit(0x3c,0x47);call('ext_clear')
 get(LBASE);put(DEST);get(LBASE+1);put(DEST+1)
 label('spawn_loop');get(LEFT+1);emit(0xb7);jnz('spawn_chunk');get(LEFT);emit(0xb7);jz('spawn_eof');cp(128);jc('spawn_n')
 label('spawn_chunk');ld(128)
 label('spawn_n');put(NUM);emit(0x4f);get(FD);emit(0x47);get(DEST);emit(0x6f);get(DEST+1);emit(0x67);call('segment_read');jc('spawn_bad');emit(0x47);get(NUM);emit(0xb8);jnz('spawn_bad')
 get(DEST);emit(0x6f);get(DEST+1);emit(0x67);get(NUM);emit(0x5f,0x16,0,0x19,0x7d);put(DEST);emit(0x7c);put(DEST+1)
 get(NUM);emit(0x47);get(LEFT);emit(0x90);put(LEFT);get(LEFT+1);emit(0xde,0);put(LEFT+1);jp('spawn_loop')
 label('spawn_eof');get(HEAD+7);emit(0xe6,0x80);jz('spawn_tail');get(FD);call('gbx_relocate');jc('spawn_bad');get(SEGCOUNT);emit(0xb7);jnz('seg_finish_member')
 label('spawn_tail');get(FD);emit(0x47);hl(HEAD);emit(0x0e,1);call('sys_read');jc('spawn_bad');emit(0xb7);jnz('spawn_bad')
 get(FD);emit(0x47);call('sys_close')
 # Publish: context strings, parent, flags, identity, bank ownership.
 ld(6);ldhput(0x70);get(SDESC);call('ctx_path');emit(0x54,0x5d);hl(0xc6a8);emit(0x06,38);call('context_copy')
 get(SDESC);at(T.CWDS);get(CWD);emit(0x77);get(SDESC);at(T.SIGS);emit(0x36,0)
 get(SDESC);call('ctx_args');emit(0x54,0x5d);hl(LAUNCH_ARGS);emit(0x06,38);call('context_copy')
 call('resource_restore');get(CURRENT_PID);emit(0x47)
 # Persistent-shell background jobs have no waiter.
 get(BACKGROUND_ACTIVE);emit(0xb7);jz('spawn_parent');get(FOREGROUND_ATTACHED);emit(0xb7);jnz('spawn_parent');get(CURRENT_PID);cp(1);jnz('spawn_parent');emit(0x06,0)
 label('spawn_parent');get(SDESC);at(PARENTS);emit(0x70);ld(F_USED|F_DYN);emit(0x4f,0x78,0xb7);jz('spawn_unowned');emit(0x79,0xf6,F_OWNED,0x4f)
 # Only ordinary kind-0 images have a raw bump heap (compact and leaders do not).
 label('spawn_unowned');get(HEAD+7);emit(0xe6,3);jnz('spawn_no_heap');emit(0x79,0xf6,T.F_HEAP,0x4f)
 label('spawn_no_heap');get(SEGCOUNT);emit(0xb7);jz('spawn_plain_flags');emit(0x79,0xe6,0xef,0xf6,0x20,0x4f);label('spawn_plain_flags');get(SPAWN_MODE);emit(0xe6,1);jz('spawn_no_fg');emit(0x79,0xf6,F_FG,0x4f,0xc5)
 get(SDESC);emit(0x3c);put(TERMINAL_PID);call('gfx_console');call('stdin_reset');emit(0xc1)
 label('spawn_no_fg');emit(0xf3);get(SDESC);at(FLAGS);emit(0x71)
 for arr in (EXIT,SPL,MAIL,FULL,SLEEP,WAIT):
  get(SDESC);at(arr);emit(0x36,0)
 for arr in (TURN,TICK):
  get(SDESC);at2(arr);emit(0xaf,0x22,0x77)
 get(SDESC);call('birth_take');get(SBANK);emit(0x47);get(SDESC);at(BANK);emit(0x70)
 get(SDESC);at(XBASE);get(SSTART);emit(0x77,0x47);get(SDESC);at(XLAST);get(SSPAN);emit(0x80,0x77)
 call('pid_alloc');get(SDESC);at2(DPID);emit(0x73,0x23,0x72);get(SDESC);at(STATE);get(SPAWN_MODE);emit(0xe6,2);ld(S_NEW);jz('spawn_publish_state');ld(S_STAGED);label('spawn_publish_state');emit(0x77)
 hl(EPOCH);emit(0x34);jnz('spawn_done');emit(0x23,0x34)
 label('spawn_done');zero();put(SEGCOUNT);emit(0xfb);ret()
 label('spawn_bad');call('seg_rollback');call('resource_restore');get(FD);emit(0x47);call('sys_close');jp('sd_fail')

 # Foreground launch distinguishes an unresolved path without a second lookup.
 label('spawn_notfound');get(SPAWN_MODE);emit(0xe6,1);jz('sd_fail');de(0xfffe);ret()


def build_spawn_identity(g):
 globals().update(g)
 def at2(b):T.at2(emit,b)
 # Fresh PID in DE: NEXT_PID advances 2..PID_MAX and wraps to 2, skipping
 # every PID still held by a descriptor (live, zombie or exited). At most
 # NDESC+1 candidates. PID 1 is the session root and never allocated here.
 label('pid_alloc');get(NEXT_PID);emit(0x6f);get(NEXT_PID+1);emit(0x67,0x54,0x5d,0x23,0x7c);cp((PID_MAX+1)>>8)
 jc('pid_store');hl(2)
 label('pid_store');emit(0x7d);put(NEXT_PID);emit(0x7c);put(NEXT_PID+1);call('pid_lookup');jnc('pid_alloc');ret()
 # A=descriptor: GEN[d] = BIRTH, BIRTH+1. Generations never repeat in a
 # session; birth_check refuses launches once fewer than 256 remain.
 label('birth_take');at2(GEN);get(BIRTH);emit(0x22);get(BIRTH+1);emit(0x77)
 hl(BIRTH);emit(0x34);jnz('birth_done');emit(0x23,0x34);label('birth_done');ret()
 label('birth_check');get(BIRTH+1);cp(0x7f);emit(0x3f);ret()
