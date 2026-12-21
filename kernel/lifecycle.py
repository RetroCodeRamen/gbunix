"""Resident non-recursive cleanup over the descriptor table. Enter with IME off."""
from kernel.state import TERMINAL_PID, CURRENT_PID, SWAP_POLICY
from kernel import proctable as T
from kernel.proctable import (NDESC, STATE, SLEEP, SPL, EXIT, MAIL, FULL, PARENTS, WAIT, BANK, XBASE, XLAST,
    FLAGS, EPOCH, F_DYN, F_OWNED, F_FG, S_READY)

def build_lifecycle(g):
 globals().update(g)
 def at(b):T.at(emit,b)
 # A = exiting descriptor+1, status already recorded. Every exit invalidates
 # saved handles and releases every bank the descriptor owned. An owned
 # exit keeps its descriptor (PID, generation, status, name) as a zombie.
 label('lifecycle_exit');emit(0xf5);call('release_slot')
 # Orphans: any child whose parent is no longer live loses its parent link
 # and reaping obligation; a live dynamic orphan is terminated (143).
 # Restart after each termination; at most NDESC-1 restarts of NDESC probes.
 # No recursion on the native stack.
 label('orphan_scan');emit(0x0e,1)
 label('orphan_loop');emit(0x79);at(PARENTS);emit(0x7e,0xb7);jz('orphan_next')
 emit(0x3d);at(STATE);emit(0x7e,0xb7);jnz('orphan_next')
 emit(0x79);at(PARENTS);emit(0x36,0)
 emit(0x79);at(FLAGS);emit(0x7e,0xe6,255^(F_OWNED|F_FG),0x77,0x47)
 # An uncollected zombie of the dead parent can never be collected: free it.
 emit(0x79);at(STATE);emit(0x7e,0xb7);jnz('orphan_live')
 emit(0x79);at(FLAGS);emit(0x36,0);jp('orphan_next')
 # The legacy prelinked peer has an independent lifetime.
 label('orphan_live');emit(0x78,0xe6,F_DYN);jz('orphan_next')
 # A live dynamic orphan is terminated and, with no parent to collect it,
 # its identity ends at once.
 emit(0x79);at(EXIT);emit(0x36,143);emit(0xc5,0x79,0x3c);call('release_slot');emit(0xc1)
 emit(0x79);at(FLAGS);emit(0x36,0);jp('orphan_scan')
 label('orphan_next');emit(0x0c,0x79);cp(NDESC);jc('orphan_loop')
 # The original parent is the nearest surviving terminal owner even
 # when a grandchild was holding it. Leave unrelated owners alone.
 get(TERMINAL_PID);emit(0x3d);cp(NDESC);jnc('scheduler_fault');at(STATE);emit(0x7e,0xb7,0xc1);jnz('lifecycle_done')
 emit(0x78,0x3d);at(PARENTS);emit(0x7e,0xb7);jnz('owner_set');ld(1)
 label('owner_set');put(TERMINAL_PID);call('gfx_console');jp('stdin_reset')
 label('lifecycle_done');ret()

 # A=descriptor+1. Clear run state, close saved handles, release banks,
 # wake waiters. Root keeps bank 1 (its attachment may resume).
 label('release_slot');emit(0x47);get(T.INTERRUPT);emit(0xe6,15,0xb8);jnz('release_interrupt_done');get(T.INTERRUPT);emit(0xe6,128);put(T.INTERRUPT)
 label('release_interrupt_done');emit(0x78);call('seg_release');call('stream_release');call('workspace_release');emit(0xf5,0x3d,0x4f)
 ld(6);ldhput(0x70);call('stack_release')
 # V11 M3: a suspended process owns SRAM backing, not an extent. Clear the
 # suspended state first so the sweep no longer counts its record, then free it.
 emit(0x79);at(STATE);emit(0xcb,0x7e);jz('release_resident');emit(0x36,0,0xc5);ld(1);call('swap_sweep');emit(0xc1)
 label('release_resident')
 # V11 M3b: an extent or a backing record was released. If auto-suspended
 # images may exist, request one bounded restore pass at the next safe
 # syscall boundary (kernel/swap.py). No SRAM work here (IME is off).
 hl(SWAP_POLICY);emit(0xcb,0x6e,0x28,2,0xcb,0xf6)
 for arr in (STATE,MAIL,FULL,SLEEP,WAIT):
  emit(0x79);at(arr);emit(0x36,0)
 emit(0x79,0xb7);jz('release_root_bank');at(BANK);emit(0x36,0);emit(0x79);at(XBASE);emit(0x36,0);emit(0x79);at(XLAST);emit(0x36,0)
 label('release_root_bank');emit(0x79,0xcb,0x37,0xc6,T.SAVED_FDS&255,0x6f,0x26,T.SAVED_FDS>>8)
 ld(6);ldhput(0x70);emit(0x06,16);call('patchcloseloop')
 call('resource_restore');hl(EPOCH);emit(0x34);jnz('release_epoch');emit(0x23,0x34)
 label('release_epoch');emit(0xf1);jp('wake_waiters')

 # Leave parentless persistent jobs untouched. The ROM shell reclaims
 # descriptor 0 after disposing of everything owned by the attachment.
 label('lifecycle_detach_root');emit(0xf3);ld(1);call('lifecycle_exit')
 ld(S_READY);put(STATE);zero();call('birth_take');emit(0xfb);ret()
