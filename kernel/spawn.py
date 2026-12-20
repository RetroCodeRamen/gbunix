"""Load a single-bank GBX executable for a new descriptor in any free pool bank.

Descriptor, bank and identity are reserved independently and only published
after the image is fully loaded. Exhaustion is reported per resource:
-3 no descriptor (or generation budget spent), -4 no free WRAM bank,
-2 unresolved path (foreground spawn), -1 any other failure.
"""
from kernel.state import (GROUP_ACTIVE, CURRENT_PID, BACKGROUND_ACTIVE, FOREGROUND_ATTACHED,
    TERMINAL_PID, SPAWN_MODE, LAUNCH_ARGS)
from kernel import proctable as T
from kernel.proctable import (NDESC, STATE, SLEEP, SPL, EXIT, MAIL, FULL, PARENTS, WAIT, BANK, FLAGS,
    TURN, TICK, PID as DPID, GEN, NEXT_PID, BIRTH, EPOCH, BANKOWN, POOL_BANKS, PID_MAX,
    F_USED, F_DYN, F_OWNED, F_FG, S_NEW)
NO_DESC = 0xfffd
NO_BANK = 0xfffc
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
 label('sd_spawn');zero();put(SPAWN_MODE);put(LAUNCH_ARGS);get(CURRENT_PID);cp(1);jnz('sd_fail');jp('spawn_select')
 label('sd_spawn_writer');call('terminal_owner');jc('sd_fail');zero();put(SPAWN_MODE);jp('spawn_args')
 label('sd_spawn_fg');call('terminal_owner');jc('sd_fail');ld(1);put(SPAWN_MODE)
 label('spawn_args');hl(4);emit(0x39,0x2a,0x66,0x6f);de(LAUNCH_ARGS);emit(0x06,38)
 label('spawn_arg_copy');emit(0x2a,0x12,0x13,0xb7);jz('spawn_select');emit(0x05);jnz('spawn_arg_copy');jp('sd_fail')
 # Descriptor: never in use, or exited with nobody owed its status.
 label('spawn_select');get(GROUP_ACTIVE);emit(0xb7);jz('sd_fail');call('birth_check');jc('spawn_no_desc');emit(0x0e,1)
 label('spawn_desc_loop');emit(0x79);at(FLAGS);emit(0x7e,0xe6,F_USED);jz('spawn_desc_found')
 emit(0x7e,0xe6,F_OWNED|F_FG);jnz('spawn_desc_next');emit(0x79);at(STATE);emit(0x7e,0xb7);jz('spawn_desc_found')
 label('spawn_desc_next');emit(0x0c,0x79);cp(NDESC);jc('spawn_desc_loop')
 label('spawn_no_desc');de(NO_DESC);ret()
 label('spawn_desc_found');emit(0x79);put(SDESC);hl(BANKOWN);emit(0x06,POOL_BANKS[0])
 label('spawn_bank_loop');emit(0x2a,0xb7);jz('spawn_bank_found');emit(0x04,0x78);cp(POOL_BANKS[-1]+1);jc('spawn_bank_loop')
 de(NO_BANK);ret()
 label('spawn_bank_found');emit(0x78);put(SBANK)
 label('spawn_path');hl(0xc6a8);emit(0x06,38);label('spawn_name_zero');zero();emit(0x22,0x05);jnz('spawn_name_zero')
 hl(2);emit(0x39,0x2a,0x66,0x6f);de(0xc6a8);emit(0x06,38)
 label('spawn_name');emit(0x2a,0x12,0x13,0xb7);jz('spawn_open');emit(0x05);jnz('spawn_name');jp('sd_fail')
 label('spawn_open');hl(0xc6a8);call('resolve');jc('spawn_notfound');call('openindex');jc('sd_fail');put(FD)
 emit(0x47);hl(HEAD);emit(0x0e,8);call('sys_read');jc('spawn_bad');cp(8);jnz('spawn_bad')
 for i,v in enumerate(b'GBX\x04'):
  get(HEAD+i);cp(v);jnz('spawn_bad')
 get(HEAD+6);emit(0xb7);jnz('spawn_bad');get(HEAD+7);cp(2);jc('spawn_flags_ok');cp(3);jnz('spawn_bad');get(SPAWN_MODE);emit(0xb7);jz('spawn_bad');label('spawn_flags_ok')
 get(HEAD+5);cp(16);jc('spawn_len');jnz('spawn_bad');get(HEAD+4);emit(0xb7);jnz('spawn_bad')
 label('spawn_len');get(HEAD+4);put(LEFT);emit(0x47);get(HEAD+5);put(LEFT+1);emit(0xb0);jz('spawn_bad')
 get(SBANK);ldhput(0x70);call('clear_mapped_bank')
 hl(0xd000);emit(0x7d);put(DEST);emit(0x7c);put(DEST+1)
 label('spawn_loop');get(LEFT+1);emit(0xb7);jnz('spawn_chunk');get(LEFT);emit(0xb7);jz('spawn_eof');cp(128);jc('spawn_n')
 label('spawn_chunk');ld(128)
 label('spawn_n');put(NUM);emit(0x4f);get(FD);emit(0x47);get(DEST);emit(0x6f);get(DEST+1);emit(0x67);call('sys_read');jc('spawn_bad');emit(0x47);get(NUM);emit(0xb8);jnz('spawn_bad')
 get(DEST);emit(0x6f);get(DEST+1);emit(0x67);get(NUM);emit(0x5f,0x16,0,0x19,0x7d);put(DEST);emit(0x7c);put(DEST+1)
 get(NUM);emit(0x47);get(LEFT);emit(0x90);put(LEFT);get(LEFT+1);emit(0xde,0);put(LEFT+1);jp('spawn_loop')
 label('spawn_eof');get(FD);emit(0x47);hl(HEAD);emit(0x0e,1);call('sys_read');jc('spawn_bad');emit(0xb7);jnz('spawn_bad')
 get(FD);emit(0x47);call('sys_close')
 # Publish: context strings, parent, flags, identity, bank ownership.
 ld(6);ldhput(0x70);get(SDESC);call('ctx_path');emit(0x54,0x5d);hl(0xc6a8);emit(0x06,38);call('context_copy')
 get(SDESC);at(T.CWDS);get(CWD);emit(0x77)
 get(SDESC);call('ctx_args');emit(0x54,0x5d);hl(LAUNCH_ARGS);emit(0x06,38);call('context_copy')
 call('resource_restore');get(CURRENT_PID);emit(0x47)
 # Persistent-shell background jobs have no waiter.
 get(BACKGROUND_ACTIVE);emit(0xb7);jz('spawn_parent');get(FOREGROUND_ATTACHED);emit(0xb7);jnz('spawn_parent');get(CURRENT_PID);cp(1);jnz('spawn_parent');emit(0x06,0)
 label('spawn_parent');get(SDESC);at(PARENTS);emit(0x70);ld(F_USED|F_DYN);emit(0x4f,0x78,0xb7);jz('spawn_unowned');emit(0x79,0xf6,F_OWNED,0x4f)
 label('spawn_unowned');get(SPAWN_MODE);emit(0xb7);jz('spawn_no_fg');emit(0x79,0xf6,F_FG,0x4f,0xc5)
 get(SDESC);emit(0x3c);put(TERMINAL_PID);call('gfx_console');call('stdin_reset');emit(0xc1)
 label('spawn_no_fg');emit(0xf3);get(SDESC);at(FLAGS);emit(0x71)
 for arr in (EXIT,SPL,MAIL,FULL,SLEEP,WAIT):
  get(SDESC);at(arr);emit(0x36,0)
 for arr in (TURN,TICK):
  get(SDESC);at2(arr);emit(0xaf,0x22,0x77)
 get(SDESC);call('birth_take');get(SBANK);emit(0x47);get(SDESC);at(BANK);emit(0x70)
 emit(0x78,0xd6,POOL_BANKS[0]);at(BANKOWN);get(SDESC);emit(0x3c,0x77)
 call('pid_alloc');get(SDESC);at2(DPID);emit(0x73,0x23,0x72);get(SDESC);at(STATE);emit(0x36,S_NEW)
 hl(EPOCH);emit(0x34);jnz('spawn_done');emit(0x23,0x34)
 label('spawn_done');emit(0xfb);ret()
 label('spawn_bad');call('resource_restore');get(FD);emit(0x47);call('sys_close');jp('sd_fail')

 # Foreground launch distinguishes an unresolved path without a second lookup.
 label('spawn_notfound');get(SPAWN_MODE);emit(0xb7);jz('sd_fail');de(0xfffe);ret()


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
