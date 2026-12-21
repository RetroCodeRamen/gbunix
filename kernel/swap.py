"""V11 M3 prototype: explicit, opt-in SRAM-backed process suspension.

A suspended process keeps its descriptor, PID, generation, parent, wait
reason/target, mailbox, saved stack page, saved FDs, CWD, path, arguments
and stream endpoints exactly where they are. Only its primary executable
extent (code, data, BSS and grown heap: granules XBASE..XLAST of BANK) is
copied to GBUFS data blocks and released, so the WRAM becomes allocatable.
Resume copies it back to the *same* bank and address: SM83 code has raw
pointers and return addresses into its own image, so nothing is relocated.

Supported subset (everything else is refused with no change):
* a live dynamic non-root process other than the caller, permitted by the
  existing kill policy (kill_check), not the terminal owner or one of its
  ancestors, without GBX6 segments or workspace leases, in state NEW,
  READY, RECV, WAIT, SLEEP, pipe READ or pipe WRITE;
* a quiescent writable volume: no pending redo marker and not write-blocked.

Backing ownership. The ordinary v10 allocation map remains the only
ownership record: 0 free, 1 committed filesystem data, and now 2
"ephemeral process backing". Every reader that allocates only takes 0;
every chain walk requires 1; so a backing block is never handed to a file
and never reachable from one. A backing block carries a 5-byte tag
[53 'S', descriptor+1, generation lo, generation hi, sequence]; ordinary
data blocks have owner byte 0 or a ROM ID >= 112 at offset 1, so the tag
cannot match a valid file block. Payload uses bytes 5..508 (504 bytes);
bytes 509..511 (link pair and the geometry probe byte) are never written.

Order of SRAM writes when suspending: (1) tag a free block, (2) set its map
byte 0 -> 2, (3) copy the payload, (4) read back and compare every byte
with the still-resident image while computing a running checksum, (5) only
then publish the bank-6 record, set STATE bit 7 and release the extent.
An interruption at any store leaves committed files untouched; the cold
boot sweep returns every tagged map-2 block to 0 (processes do not survive
power loss). A failed reservation or verify returns the blocks at once and
the process stays resident and runnable.

Resume validates the record, the free target range and every block (map 2,
tag, sequence, generation) and the checksum before the image may run. A
bad image never runs: the process is terminated (status 139) through the
ordinary lifecycle, which wakes its parent and frees the backing.

The sweep frees a map-2 block only if its tag is valid and (cold boot, group
teardown) or no suspended descriptor lists it. It is called at boot after
journal replay, at group teardown, when a suspended process is released
(kill, orphan, interrupt) and before every reservation, so leaks from an
emergency reset are reclaimed. It never runs while the volume is
write-blocked.
"""
"""
V11 M3b: bounded, opt-in automatic policy (docs/M3B-AUTOMATIC-BACKING.md).

* Control: proc_swap(0, mode, 3) (OP_POLICY), session root only, mode 0/1,
  returns the previous mode. Off by default; SWAP_POLICY is cleared at every
  group start and teardown, so existing callers keep M3a semantics.
* Origin: byte 15 of the bank-6 record is 1 for an automatic suspension and
  0 for an explicit one. It is written by every suspend and only read while
  STATE bit 7 is set, so a reused descriptor never inherits it. Explicit
  (manual T) suspensions are never resumed automatically.
* Admission (swap_auto, from spawn when no extent fits, ordinary unstaged
  unsegmented GBX5 only): pick at most ONE victim whose removal provably
  makes the requested span fit (a fit test that ignores that descriptor),
  suspend it through the M3a path, and let spawn retry the fit once.
  Blocked victims (RECV, WAIT, SLEEP) are preferred over NEW/READY; the
  candidate order rotates after the last victim. Never the root, the
  caller, the terminal owner or its ancestors, a staged, segmented,
  leased, foreground-flagged or non-dynamic process, a stream endpoint, a
  pipe-blocked process, or a process another live process is waiting for.
  Any failure (ENOSPC, verify, write-blocked) leaves everything as before
  and spawn returns its existing -4/-5.
* Restore (swap_restore, from swap_boundary at the SDCC yield, sleep_ticks,
  recv_wait and after waitpid reaps): only when a release requested it
  (bit 6). One image at most per boundary; the original bank and range
  must be free (no relocation). A bad image terminates the process (139).
"""
from kernel.state import (GROUP_ACTIVE, TERMINAL_PID, CURRENT_PID, SPAWN_MODE, SWAP_POLICY,
    STACK_PROBE, STREAM_BASE)
from kernel.segments import SEG_N, SEG_DIRECT
from kernel import proctable as T
from kernel.proctable import (NDESC, STATE, BANK, XBASE, XLAST, FLAGS, GEN, PARENTS, WAIT, LEASES,
    EPOCH, POOL_BANKS, SWAPS, SWAP_MAX_BLOCKS, S_SUSPENDED, F_DYN, F_USED, F_FG, S_NEW, S_READY,
    S_SLEEP, S_STAGED, S_RECV, S_WAIT, S_READ, S_WRITE, XI, XS, XE, LTGT)

P0, PN = POOL_BANKS[0], POOL_BANKS[-1]
MAGIC = 0x53
HEADER = 5
PAYLOAD = 504
FLOOR = 4            # free GBUFS blocks that must remain after a reservation
EXIT_LOST = 139      # status of a process whose backing failed verification
OP_SUSPEND, OP_RESUME, OP_POLICY = 1, 2, 3
POL_ON, POL_PENDING, POL_AUTO, POL_WOKE, POL_CURSOR = 0x80, 0x40, 0x20, 0x10, 0x0f
ORIGIN = 15          # record byte: 1 automatic, 0 explicit suspension
SSPAN = LTGT         # granules - 1 of the extent spawn is placing (kernel/spawn.py)
# Automatic work needs this much of the shared stack page below the caller's
# frame (SP low byte); otherwise it is skipped and spawn/restore proceed as M3a.
HEADROOM = 0x40
EINVAL, ESRCH, EPERM, EUNSUP, EBUSY, ENOSPC, EADDR, EWRITE, EREAD = (
    0xffff, 0xfffe, 0xfffd, 0xfffc, 0xfffb, 0xfffa, 0xfff9, 0xfff8, 0xfff7)
ERRORS = {'invalid': -1, 'no_such_process': -2, 'not_permitted': -3, 'unsupported': -4,
          'busy': -5, 'no_backing_space': -6, 'address_in_use': -7, 'write_verify': -8,
          'backing_lost': -9}
assert SWAP_MAX_BLOCKS * PAYLOAD >= T.BANK_BYTES
assert T.S_SUSPENDED == 0x80 and NDESC < 16

# Transient scratch in the fixed 256-byte I/O buffer (kernel/build.py IOBUF).
# Like every other IOBUF user it never spans a yield: the service runs to
# completion inside one system call with the kernel non-preemptible.
SW = 0xc700
SW_D, SW_OP, SW_SVBK = SW, SW + 1, SW + 2
SW_BANK, SW_XB, SW_XL, SW_N, SW_S1, SW_S2 = SW + 3, SW + 4, SW + 5, SW + 6, SW + 7, SW + 8
SW_LIST = SW + 9                     # SWAP_MAX_BLOCKS block IDs
SW_REM, SW_PTR, SW_I, SW_MODE = SW + 18, SW + 20, SW + 22, SW + 23
SW_GEN, SW_E1, SW_E2, SW_K = SW + 24, SW + 26, SW + 27, SW + 28
SW_AUTO, SW_PASS, SW_CNT, SW_CAND, SW_SKIP = SW + 29, SW + 30, SW + 31, SW + 32, SW + 33
RECORD = 15                          # SW_BANK..SW_LIST+8 == bank-6 record bytes 0..14
assert SW_LIST + SWAP_MAX_BLOCKS == SW_REM and SW_BANK + RECORD == SW_REM and RECORD == ORIGIN
assert NDESC - 1 <= POL_CURSOR and T.SWAP_REC == 16
assert (OP_SUSPEND, OP_RESUME) == (1, 2)


def build_swap_resident(g):
    """Mapped ROM bank 1: the ABI entry, the lost-image termination and the
    two M3b entry points (spawn admission and the syscall-boundary restore)."""
    globals().update(g)
    label('sd_swap'); call('swap_op')
    label('swap_lost_check')
    emit(0x7b); cp(EREAD & 255); emit(0xc0, 0x7a, 0x3c, 0xc0)          # RET unless DE == EREAD
    emit(0xf3); get(SW_D); emit(0x3c, 0x47); ld(EXIT_LOST); call('stop_child')
    de(EREAD); emit(0xfb); ret()
    # Spawn found no extent. Carry: nothing suspended (policy off, too little
    # stack headroom, or no provable victim); spawn keeps its -4/-5.
    label('swap_evict'); get(SWAP_POLICY); emit(0x07, 0x3f, 0xd8)     # RET C if disabled
    call('swap_room'); emit(0xd8); jp('swap_auto')
    # Safe syscall boundary (kernel entry, IME on, no transaction open):
    # one flag test unless a release requested a restore pass. Preserves
    # BC, DE and HL; clobbers AF.
    label('swap_boundary'); get(SWAP_POLICY); emit(0xe6, POL_PENDING, 0xc8)
    call('swap_room'); emit(0xd8)
    emit(0xc5, 0xd5, 0xe5); call('swap_restore'); call('swap_lost_check'); emit(0xe1, 0xd1, 0xc1); ret()
    # Carry unless SP is in the shared stack page with HEADROOM bytes left.
    label('swap_room'); op16(0x08, STACK_PROBE); get(STACK_PROBE + 1); cp(0xcf); jnz('swap_room_no')
    get(STACK_PROBE); cp(HEADROOM); ret()
    label('swap_room_no'); emit(0x37); ret()
    # Scheduler, IME off (possibly from the timer path): nothing is runnable
    # and some task is blocked. If a restore is pending for an automatic
    # image and no wake was spent on this request yet, make the first RECV
    # or WAIT task READY (both syscall loops re-test their condition and pass
    # swap_boundary) and return it in A, carry clear. Otherwise carry: the
    # caller declares the deadlock as before. A STATE/WAIT write only; no
    # SRAM, mapper or stack work. POL_WOKE is cleared by the restore pass,
    # so each release request costs at most one spurious wake.
    label('swap_idle_wake'); get(SWAP_POLICY); emit(0xe6, POL_PENDING | POL_AUTO | POL_WOKE)
    cp(POL_PENDING | POL_AUTO); jnz('swi_no')
    hl(SWAP_POLICY); emit(0xcb, 0xe6); emit(0x0e, 0)          # SET 4,(HL)
    label('swi_loop'); emit(0x79); T.at(emit, STATE); emit(0x7e); cp(S_RECV); jz('swi_wake'); cp(S_WAIT); jz('swi_wake')
    emit(0x0c, 0x79); cp(NDESC); jc('swi_loop')
    label('swi_no'); emit(0x37); ret()
    label('swi_wake'); emit(0x36, S_READY, 0x79); T.at(emit, WAIT); emit(0x36, 0, 0x79, 0xb7); ret()


def build_swap_service(g):
    """Bank-15 leaf service: suspend, resume and the backing sweep."""
    globals().update(g)
    assert IOBUF == SW and MAP == 0xbc10
    def at(b): T.at(emit, b)
    def at2(b): T.at2(emit, b)
    MARKER = 0xbe05

    # int proc_swap(pid, generation, op): 0 or a negative reason (ERRORS).
    label('service_swap_op')
    ldhget(0x70); emit(0xe6, 7); put(SW_SVBK)
    get(GROUP_ACTIVE); emit(0xb7); jz('sw_einval')
    # Args: SP+0 thunk return, +2 sd_swap return, +4 caller return, +6 pid.
    hl(6); emit(0x39, 0x5e, 0x23, 0x56, 0x23)                 # DE = pid
    emit(0x2a); put(SW_GEN); emit(0x2a); put(SW_GEN + 1)
    emit(0x2a); put(SW_OP); emit(0x7e, 0xb7); jnz('sw_einval')
    get(SW_OP); cp(OP_SUSPEND); jz('sw_op_ok'); cp(OP_RESUME); jz('sw_op_ok')
    cp(OP_POLICY); jz('sw_policy'); jp('sw_einval')
    label('sw_op_ok'); call('pid_lookup'); jc('sw_esrch'); put(SW_D)
    at2(GEN); emit(0x2a, 0x4f, 0x46)                           # BC = generation
    get(SW_GEN); emit(0xb9); jnz('sw_esrch'); get(SW_GEN + 1); emit(0xb8); jnz('sw_esrch')
    get(SW_D); emit(0x47); call('kill_check'); jc('sw_eperm')
    get(SW_OP); cp(OP_RESUME); jz('sw_resume')
    zero(); put(SW_AUTO)                                       # explicit (manual T)

    # ---- suspend: every check before the first SRAM write ----
    # Entered with SW_D, SW_GEN and SW_AUTO set; returns DE = 0 or a reason.
    label('sw_suspend'); get(SW_D); at(STATE); emit(0x7e, 0xcb, 0x7f); jnz('sw_ebusy')
    cp(S_STAGED); jz('sw_eunsup')
    get(SW_D); at(FLAGS); emit(0x7e, 0xe6, F_DYN | 0xe0); cp(F_DYN); jnz('sw_eunsup')
    # Not the terminal owner nor any ancestor it could return the terminal to.
    get(TERMINAL_PID); emit(0x0e, NDESC)
    label('sw_anc'); emit(0xb7); jz('sw_anc_done'); emit(0x47)
    get(SW_D); emit(0x3c, 0xb8); jz('sw_eunsup')
    emit(0x78, 0x3d); at(PARENTS); emit(0x7e, 0x0d); jnz('sw_anc')
    label('sw_anc_done'); get(SW_D); emit(0x3c, 0x47); hl(LEASES); emit(0x0e, len(POOL_BANKS))
    label('sw_lease'); emit(0x2a, 0xe6, 0x7f, 0xb8); jz('sw_eunsup'); emit(0x0d); jnz('sw_lease')
    get(SW_D); at(BANK); emit(0x7e); cp(P0); jc('sw_eunsup'); cp(PN + 1); jnc('sw_eunsup'); put(SW_BANK)
    get(SW_D); at(XBASE); emit(0x7e); put(SW_XB); emit(0x47)
    get(SW_D); at(XLAST); emit(0x7e); put(SW_XL); emit(0xb8); jc('sw_eunsup')
    get(JFAULT); emit(0xb7); jnz('sw_ebusy')
    zero(); put(0x4000); get(MARKER); emit(0xb7); jnz('sw_ebusy')
    call('sw_size'); jc('sw_eunsup')
    ld(1); call('sw_sweep')
    # Free blocks below the detected capacity; keep FLOOR for files.
    zero(); put(0x4000); hl(MAP); bc(0x0001)
    label('sw_count'); get(CAPEND); emit(0xb9); jz('sw_count_done'); jc('sw_count_done')
    emit(0x2a, 0xb7); jnz('sw_count_next'); emit(0x04)
    label('sw_count_next'); emit(0x0c); jp('sw_count')
    label('sw_count_done'); get(SW_N); emit(0xc6, FLOOR, 0x4f, 0x78, 0xb9); jc('sw_enospc')
    # Reserve: tag each free block, then claim it (map 0 -> 2).
    get(SW_N); put(SW_K); de(SW_LIST); emit(0x0e, 1)
    label('sw_res'); get(CAPEND); emit(0xb9); jz('sw_enospc_undo'); jc('sw_enospc_undo')
    zero(); put(0x4000); emit(0x79, 0xd5); call('mapaddr'); emit(0xd1, 0x7e, 0xb7); jnz('sw_res_next')
    emit(0xd5, 0xc5, 0x79); call('blockaddr')
    ld(MAGIC); emit(0x22); get(SW_D); emit(0x3c, 0x22); get(SW_GEN); emit(0x22); get(SW_GEN + 1); emit(0x22)
    emit(0xc1, 0xd1, 0x7b, 0xd6, SW_LIST & 255, 0x77)
    zero(); put(0x4000); emit(0x79, 0xd5); call('mapaddr'); emit(0xd1, 0x36, 2)
    emit(0x79, 0x12, 0x13)
    get(SW_K); emit(0x3d); put(SW_K); jz('sw_reserved')
    label('sw_res_next'); emit(0x0c); jp('sw_res')
    label('sw_reserved'); zero(); put(SW_MODE); call('sw_xfer'); jc('sw_write_fail')
    zero(); put(SW_S1); put(SW_S2); ld(1); put(SW_MODE); call('sw_xfer'); jc('sw_write_fail')
    # Publish: record, then the one-byte state transition, then release.
    emit(0xf3); ld(6); ldhput(0x70); get(SW_D); call('sw_recaddr'); de(SW_BANK); emit(0x06, RECORD)
    label('sw_rec_out'); emit(0x1a, 0x22, 0x13, 0x05); jnz('sw_rec_out')
    get(SW_AUTO); emit(0x77)                                   # record byte 15: origin
    get(SW_SVBK); ldhput(0x70)
    get(SW_D); at(STATE); emit(0xcb, 0xfe)
    for arr in (BANK, XBASE, XLAST):
        get(SW_D); at(arr); emit(0x36, 0)
    # M3b bookkeeping: an automatic suspension records itself as the last
    # victim and requests a restore pass (if the spawn that needed the
    # space fails later, the range is free again). An explicit suspension
    # freed an extent too: request a pass if auto images may exist.
    hl(SWAP_POLICY); get(SW_AUTO); emit(0xb7); jz('sw_pub_manual')
    emit(0x7e, 0xe6, 0xf0, 0xf6, POL_PENDING | POL_AUTO, 0x47); get(SW_D); emit(0xb0, 0x77); jp('sw_pub_done')
    label('sw_pub_manual'); emit(0xcb, 0x6e); jz('sw_pub_done'); emit(0xcb, 0xf6)
    label('sw_pub_done'); call('sw_epoch'); emit(0xfb); de(0); jp('sw_exit')
    label('sw_write_fail'); ld(1); call('sw_sweep'); de(EWRITE); jp('sw_exit')
    label('sw_enospc_undo'); ld(1); call('sw_sweep'); jp('sw_enospc')

    # ---- resume ----
    label('sw_resume'); get(SW_D); at(STATE); emit(0x7e, 0xcb, 0x7f); jz('sw_ebusy')
    # Entered with SW_D (suspended) and SW_GEN set; returns DE = 0 or a reason.
    label('sw_resume_d'); call('sw_load')
    get(SW_S1); put(SW_E1); get(SW_S2); put(SW_E2); zero(); put(SW_S1); put(SW_S2)
    get(SW_BANK); cp(P0); jc('sw_lost'); cp(PN + 1); jnc('sw_lost')
    get(SW_XB); emit(0x47); get(SW_XL); emit(0xb8); jc('sw_lost')
    get(SW_N); put(SW_K); call('sw_size'); jc('sw_lost'); get(SW_K); emit(0x47); get(SW_N); emit(0xb8); jnz('sw_lost')
    # The original range must be free: unleased bank, no overlapping extent
    # (live process, segment slot or another resident image).
    call('sw_range'); jc('sw_eaddr')
    ld(2); put(SW_MODE); call('sw_xfer'); jc('sw_lost')
    get(SW_S1); emit(0x47); get(SW_E1); emit(0xb8); jnz('sw_lost')
    get(SW_S2); emit(0x47); get(SW_E2); emit(0xb8); jnz('sw_lost')
    emit(0xf3)
    get(SW_D); at(BANK); get(SW_BANK); emit(0x77)
    get(SW_D); at(XBASE); get(SW_XB); emit(0x77)
    get(SW_D); at(XLAST); get(SW_XL); emit(0x77)
    get(SW_D); at(STATE); emit(0x7e, 0xe6, 0x7f)
    for s in (S_NEW, S_READY, S_SLEEP):
        cp(s); jz('sw_state_keep')
    # Wakeups compare exact states, so a blocked process was not woken while
    # suspended. Wake it; receive, waitpid and pipe I/O all re-test.
    emit(0xe5); get(SW_D); at(WAIT); emit(0x36, 0, 0xe1); ld(S_READY)
    label('sw_state_keep'); emit(0x77)
    call('sw_epoch'); emit(0xfb)
    zero(); put(SW_K)
    label('sw_free'); get(SW_K); emit(0x47); get(SW_N); emit(0xb8); jz('sw_freed')
    get(SW_K); emit(0xc6, SW_LIST & 255, 0x6f, 0x26, SW_LIST >> 8, 0x7e)
    call('mapaddr'); emit(0x7e); cp(2); jnz('sw_free_next'); emit(0x36, 0)
    label('sw_free_next'); get(SW_K); emit(0x3c); put(SW_K); jp('sw_free')
    label('sw_freed'); ld(6); ldhput(0x70); get(SW_D); call('sw_recaddr'); emit(0x23, 0x23, 0x23, 0x36, 0)
    de(ORIGIN - 3); emit(0x19, 0x36, 0)                       # origin cleared with the count
    de(0); jp('sw_exit')

    # SW_D -> record bytes 0..14 at SW_BANK; caller's SVBK restored.
    label('sw_load'); ld(6); ldhput(0x70); get(SW_D); call('sw_recaddr'); de(SW_BANK); emit(0x06, RECORD)
    label('sw_rec_in'); emit(0x2a, 0x12, 0x13, 0x05); jnz('sw_rec_in')
    get(SW_SVBK); ldhput(0x70); ret()
    # Carry if SW_BANK is leased or SW_XB..SW_XL overlaps any descriptor's
    # extent (resident image, segment slot). Uses A, BC, HL.
    label('sw_range'); get(SW_BANK); emit(0xd6, P0); at(LEASES); emit(0x7e, 0xb7); jnz('sw_range_bad')
    emit(0x0e, 0)
    label('sw_ov'); emit(0x79); at(BANK); get(SW_BANK); emit(0xbe); jnz('sw_ov_next')
    emit(0x79); at(XLAST); emit(0x46); get(SW_XB); emit(0xb8); jc('sw_ov_hi'); jz('sw_ov_hi'); jp('sw_ov_next')
    label('sw_ov_hi'); emit(0x79); at(XBASE); emit(0x46); get(SW_XL); emit(0xb8); jnc('sw_range_bad')
    label('sw_ov_next'); emit(0x0c, 0x79); cp(NDESC); jc('sw_ov'); emit(0xb7); ret()
    label('sw_range_bad'); emit(0x37); ret()
    # A = descriptor -> A = its record origin byte. Preserves SVBK.
    label('sw_origin'); emit(0x47); ldhget(0x70); emit(0xf5); ld(6); ldhput(0x70)
    emit(0x78); call('sw_recaddr'); de(ORIGIN); emit(0x19, 0x5e, 0xf1); ldhput(0x70); emit(0x7b); ret()

    # int proc_swap(0, mode, OP_POLICY): session root only; mode 0 or 1.
    # Returns the previous mode. Other SWAP_POLICY bits are kept, so images
    # already auto-suspended are still restored after the policy is disabled.
    label('sw_policy'); emit(0x7a, 0xb3); jnz('sw_einval')
    get(CURRENT_PID); cp(1); jnz('sw_eperm')
    get(SW_GEN + 1); emit(0xb7); jnz('sw_einval'); get(SW_GEN); cp(2); jnc('sw_einval')
    emit(0x0f, 0x4f)                                           # C = mode << 7
    hl(SWAP_POLICY); emit(0x7e, 0x07, 0xe6, 1, 0x5f, 0x16, 0)   # DE = previous mode
    emit(0x7e, 0xe6, 0xff ^ POL_ON, 0xb1, 0x77); jp('sw_exit')

    # ---- M3b admission: spawn found no extent for span SSPAN ----
    # Carry clear: exactly one victim was suspended (automatic origin) and
    # the span now provably fits. Carry set: nothing changed.
    label('service_swap_auto'); ldhget(0x70); emit(0xe6, 7); put(SW_SVBK)
    get(GROUP_ACTIVE); emit(0xb7); jz('sa_fail')
    get(SWAP_POLICY); emit(0x07); jnc('sa_fail')
    # Ordinary unstaged GBX5 only: no segment transaction or staged binding.
    get(SEG_N); emit(0xb7); jnz('sa_fail'); get(SEG_DIRECT); emit(0xb7); jnz('sa_fail')
    get(SPAWN_MODE); emit(0xe6, 2); jnz('sa_fail')
    get(JFAULT); emit(0xb7); jnz('sa_fail')
    call('sw_pick'); jc('sa_fail')
    put(SW_D); at2(GEN); emit(0x2a); put(SW_GEN); emit(0x7e); put(SW_GEN + 1)
    ld(1); put(SW_AUTO); put(SW_OP)
    call('sw_suspend'); emit(0x7a, 0xb3, 0xc8)                 # RET Z, carry clear
    label('sa_fail'); call('sw_restore'); emit(0x37); ret()

    # Carry clear, A = victim: the first eligible descriptor, blocked class
    # first, in rotating order after the last victim, whose removal lets
    # the span fit. At most 2 * (NDESC-1) candidates, each one fit test.
    label('sw_pick'); zero(); put(SW_PASS)
    label('sp_pass'); get(SWAP_POLICY); emit(0xe6, POL_CURSOR); put(SW_CAND); ld(NDESC - 1); put(SW_CNT)
    label('sp_next'); get(SW_CAND); emit(0x3c); cp(NDESC); jc('sp_cand'); ld(1)
    label('sp_cand'); put(SW_CAND); call('sw_eligible'); jc('sp_skip')
    get(SW_CAND); put(SW_SKIP); get(SSPAN); emit(0x4f); call('sw_fit'); jc('sp_skip')
    get(SW_CAND); emit(0xb7); ret()
    label('sp_skip'); get(SW_CNT); emit(0x3d); put(SW_CNT); jnz('sp_next')
    get(SW_PASS); emit(0x3c); put(SW_PASS); cp(2); jc('sp_pass'); emit(0x37); ret()

    # Carry unless descriptor SW_CAND may be auto-suspended in pass SW_PASS
    # (0: RECV/WAIT/SLEEP, 1: NEW/READY). Suspended, staged, pipe-blocked
    # and free descriptors match neither class.
    label('sw_eligible'); get(SW_CAND); emit(0x47, 0xb7); jz('se_no')
    get(CURRENT_PID); emit(0x3d, 0xb8); jz('se_no')
    emit(0x78); at(STATE); emit(0x7e)
    cp(S_NEW); jz('se_run'); cp(S_READY); jz('se_run')
    cp(S_RECV); jz('se_blk'); cp(S_WAIT); jz('se_blk'); cp(S_SLEEP); jnz('se_no')
    label('se_blk'); get(SW_PASS); emit(0xb7); jnz('se_no'); jp('se_common')
    label('se_run'); get(SW_PASS); emit(0xb7); jz('se_no')
    label('se_common'); emit(0x78); at(FLAGS); emit(0x7e, 0xe6, F_DYN | F_FG | 0xe0); cp(F_DYN); jnz('se_no')
    emit(0x78, 0x3c, 0x5f)                                     # E = descriptor+1
    get(TERMINAL_PID); emit(0x0e, NDESC)
    label('se_anc'); emit(0xb7); jz('se_anc_done'); emit(0xbb); jz('se_no')
    emit(0x3d); at(PARENTS); emit(0x7e, 0x0d); jnz('se_anc')
    label('se_anc_done'); hl(LEASES); emit(0x0e, len(POOL_BANKS))
    label('se_lease'); emit(0x2a, 0xe6, 0x7f, 0xbb); jz('se_no'); emit(0x0d); jnz('se_lease')
    hl(STREAM_BASE); emit(0x0e, 4)                             # WR, RD, IN, OUT owners
    label('se_stream'); emit(0x2a, 0xbb); jz('se_no'); emit(0x0d); jnz('se_stream')
    emit(0x0e, 0)
    label('se_waited'); emit(0x79); at(STATE); emit(0x7e); cp(S_WAIT); jnz('se_waited_next')
    emit(0x79); at(WAIT); emit(0x7e, 0xbb); jz('se_no')
    label('se_waited_next'); emit(0x0c, 0x79); cp(NDESC); jc('se_waited')
    emit(0x78); at(BANK); emit(0x7e); cp(P0); jc('se_no'); cp(PN + 1); jnc('se_no')
    emit(0xb7); ret()
    label('se_no'); emit(0x37); ret()

    # C = span (granules - 1). Carry clear if some unleased pool bank has
    # span+1 contiguous free granules when descriptor SW_SKIP's extent is
    # ignored. Same candidate starts and overlap test as ext_fit. XI/XS/XE
    # are extent scratch, not live during spawn's fit failure.
    label('sw_fit'); emit(0x06, P0)
    label('sf_bank'); emit(0x78, 0xd6, P0); at(LEASES); emit(0x7e, 0xb7); jnz('sf_next_bank')
    ld(NDESC); put(XI)
    label('sf_cand'); get(XI); cp(NDESC); jz('sf_s0')
    hl(SW_SKIP); emit(0xbe); jz('sf_cand_next')
    at(BANK); emit(0x7e, 0xb8); jnz('sf_cand_next')
    get(XI); at(XLAST); emit(0x7e, 0x3c); jz('sf_cand_next'); jp('sf_test')
    label('sf_s0'); zero()
    label('sf_test'); put(XS); emit(0x81); jc('sf_cand_next'); put(XE); emit(0x1e, 0)
    label('sf_k'); emit(0x7b); hl(SW_SKIP); emit(0xbe); jz('sf_k_next')
    emit(0x7b); at(BANK); emit(0x7e, 0xb8); jnz('sf_k_next')
    emit(0x7b); at(XBASE); get(XE); emit(0xbe); jc('sf_k_next')
    get(XS); emit(0x57, 0x7b); at(XLAST); emit(0x7e, 0xba); jc('sf_k_next')
    jp('sf_cand_next')
    label('sf_k_next'); emit(0x1c, 0x7b); cp(NDESC); jc('sf_k'); emit(0xb7); ret()
    label('sf_cand_next'); get(XI); emit(0xb7); jz('sf_next_bank'); emit(0x3d); put(XI); jp('sf_cand')
    label('sf_next_bank'); emit(0x04, 0x78); cp(PN + 1); jc('sf_bank'); emit(0x37); ret()

    # ---- M3b restore pass (from swap_boundary) ----
    # Clears the request, then restores at most ONE automatically suspended
    # process whose original bank and range are free (DE 0), or reports a
    # lost image (DE EREAD, SW_D: the resident caller terminates it with
    # 139). DE = 1 if nothing was restored. While an image is restored the
    # request stays set, so the next boundary continues; when no automatic
    # image remains, POL_AUTO is cleared and releases stop requesting passes.
    # Explicit (manual T) suspensions are never touched.
    label('service_swap_restore'); ldhget(0x70); emit(0xe6, 7); put(SW_SVBK); de(1)
    get(GROUP_ACTIVE); emit(0xb7); jz('sw_exit')
    get(JFAULT); emit(0xb7); jnz('sw_exit')
    hl(SWAP_POLICY); emit(0x7e, 0xe6, 0xff ^ (POL_PENDING | POL_WOKE), 0x77)
    zero(); put(SW_PASS); ld(1); put(SW_CAND)
    label('sr_loop'); get(SW_CAND); at(STATE); emit(0xcb, 0x7e); jz('sr_next')
    get(SW_CAND); call('sw_origin'); cp(1); jnz('sr_next')
    get(SW_PASS); emit(0x3c); put(SW_PASS)
    get(SW_CAND); put(SW_D); call('sw_load')
    # An invalid record is not skipped: the resume path fails it closed.
    get(SW_BANK); cp(P0); jc('sr_take'); cp(PN + 1); jnc('sr_take')
    get(SW_XB); emit(0x47); get(SW_XL); emit(0xb8); jc('sr_take')
    call('sw_range'); jc('sr_next')
    label('sr_take'); hl(SWAP_POLICY); emit(0xcb, 0xf6)
    get(SW_D); at2(GEN); emit(0x2a); put(SW_GEN); emit(0x7e); put(SW_GEN + 1)
    ld(OP_RESUME); put(SW_OP); jp('sw_resume_d')
    label('sr_next'); get(SW_CAND); emit(0x3c); put(SW_CAND); cp(NDESC); jc('sr_loop')
    get(SW_PASS); emit(0xb7); jnz('sr_keep'); hl(SWAP_POLICY); emit(0xcb, 0xae)
    label('sr_keep'); de(1); jp('sw_exit')

    for name, code in (('sw_einval', EINVAL), ('sw_esrch', ESRCH), ('sw_eperm', EPERM),
                       ('sw_eunsup', EUNSUP), ('sw_ebusy', EBUSY), ('sw_enospc', ENOSPC),
                       ('sw_eaddr', EADDR), ('sw_lost', EREAD)):
        label(name); de(code); jp('sw_exit')
    label('sw_exit'); call('sw_restore'); ret()
    label('sw_restore'); zero(); put(0x4000); get(SW_SVBK); ldhput(0x70); ret()
    label('sw_epoch'); hl(EPOCH); emit(0x34); emit(0xc0); emit(0x23, 0x34); ret()
    # A = descriptor -> HL = its bank-6 record. Preserves BC, DE.
    label('sw_recaddr'); emit(0xcb, 0x37, 0xc6, SWAPS & 255, 0x6f, 0x26, SWAPS >> 8); ret()

    # SW_XB/SW_XL -> SW_REM bytes, SW_N blocks. Carry if more than the record holds.
    label('sw_size'); get(SW_XB); emit(0x47); get(SW_XL); emit(0x90, 0x6f, 0x26, 0, 0x23, 0x29, 0x29, 0x29, 0x29)
    emit(0x7d); put(SW_REM); emit(0x7c); put(SW_REM + 1); emit(0x0e, 0)
    label('sw_size_loop'); emit(0x0c); de(0x10000 - PAYLOAD); emit(0x19); jnc('sw_size_done')
    emit(0x7c, 0xb5); jnz('sw_size_loop')
    label('sw_size_done'); emit(0x79); put(SW_N); cp(SWAP_MAX_BLOCKS + 1); emit(0x3f); ret()

    # Move the image through the listed blocks. SW_MODE 0: WRAM -> SRAM
    # payload; 1: compare SRAM with WRAM (and tags), summing; 2: SRAM ->
    # WRAM, checking tags, summing. The image bank stays mapped at D000 and
    # each block's SRAM bank at A000. Carry on any mismatch. Restores SRAM
    # bank 0 and the caller's SVBK.
    label('sw_xfer'); call('sw_size')
    get(SW_XB); emit(0x6f, 0x26, 0, 0x29, 0x29, 0x29, 0x29, 0x7c, 0xc6, 0xd0, 0x67)
    emit(0x7d); put(SW_PTR); emit(0x7c); put(SW_PTR + 1)
    get(SW_BANK); ldhput(0x70); zero(); put(SW_I)
    label('sw_blk'); get(SW_I); emit(0x47); get(SW_N); emit(0xb8); jz('sw_xfer_ok')
    get(SW_I); emit(0xc6, SW_LIST & 255, 0x6f, 0x26, SW_LIST >> 8, 0x7e)
    emit(0xb7); jz('sw_xfer_bad'); call('capcheck'); jnc('sw_xfer_bad')
    emit(0x4f); zero(); put(0x4000); emit(0x79); call('mapaddr'); emit(0x7e); cp(2); jnz('sw_xfer_bad')
    emit(0x79); call('blockaddr')
    get(SW_MODE); emit(0xb7); jz('sw_hdr_skip')
    ld(MAGIC); emit(0xbe); jnz('sw_xfer_bad'); emit(0x23)
    get(SW_D); emit(0x3c, 0xbe); jnz('sw_xfer_bad'); emit(0x23)
    get(SW_GEN); emit(0xbe); jnz('sw_xfer_bad'); emit(0x23)
    get(SW_GEN + 1); emit(0xbe); jnz('sw_xfer_bad'); emit(0x23)
    get(SW_I); emit(0xbe); jnz('sw_xfer_bad'); emit(0x23); jp('sw_payload')
    label('sw_hdr_skip'); de(HEADER); emit(0x19)
    label('sw_payload'); emit(0x54, 0x5d); ld(2); put(SW_K)
    label('sw_chunk'); get(SW_REM); emit(0x47); get(SW_REM + 1); emit(0xb0); jz('sw_blk_done')
    get(SW_REM + 1); emit(0xb7); jnz('sw_chunk_full'); get(SW_REM); cp(PAYLOAD // 2); jc('sw_chunk_set')
    label('sw_chunk_full'); ld(PAYLOAD // 2)
    label('sw_chunk_set'); emit(0x47); get(SW_REM); emit(0x90); put(SW_REM); get(SW_REM + 1); emit(0xde, 0); put(SW_REM + 1)
    get(SW_PTR); emit(0x6f); get(SW_PTR + 1); emit(0x67)
    get(SW_MODE); emit(0xb7); jz('sw_out_call'); emit(0x3d); jz('sw_ver_call')
    call('sw_in'); jp('sw_chunk_after')
    label('sw_ver_call'); call('sw_ver'); jc('sw_xfer_bad'); jp('sw_chunk_after')
    label('sw_out_call'); call('sw_out')
    label('sw_chunk_after'); emit(0x7d); put(SW_PTR); emit(0x7c); put(SW_PTR + 1)
    get(SW_K); emit(0x3d); put(SW_K); jnz('sw_chunk')
    label('sw_blk_done'); get(SW_I); emit(0x3c); put(SW_I); jp('sw_blk')
    label('sw_xfer_ok'); call('sw_restore'); emit(0xb7); ret()
    label('sw_xfer_bad'); call('sw_restore'); emit(0x37); ret()
    # B bytes. HL = WRAM, DE = SRAM; both advance.
    label('sw_out'); emit(0x2a, 0x12, 0x13, 0x05); jnz('sw_out'); ret()
    label('sw_ver'); emit(0x1a, 0xbe); jnz('sw_ver_bad')
    emit(0xe5); hl(SW_S1); emit(0x86, 0x22, 0x86, 0x77, 0xe1, 0x23, 0x13, 0x05); jnz('sw_ver'); emit(0xb7); ret()
    label('sw_ver_bad'); emit(0x37); ret()
    label('sw_in'); emit(0x1a, 0x22, 0x13)
    emit(0xe5); hl(SW_S1); emit(0x86, 0x22, 0x86, 0x77, 0xe1, 0x05); jnz('sw_in'); ret()

    # A = 0: free every tagged map-2 block (boot, group teardown).
    # A != 0: keep blocks listed by a suspended descriptor. Never while the
    # volume is write-blocked. Restores SRAM bank 0 and SVBK.
    label('service_swap_sweep'); label('sw_sweep')
    emit(0x47); get(JFAULT); emit(0xb7); emit(0xc0)
    ldhget(0x70); emit(0xf5); ld(6); ldhput(0x70); emit(0x0e, 1)
    label('sw_sw_loop'); get(CAPEND); emit(0xb9); jz('sw_sw_done'); jc('sw_sw_done')
    zero(); put(0x4000); emit(0x79); call('mapaddr'); emit(0x7e); cp(2); jnz('sw_sw_next')
    emit(0xe5, 0xc5, 0x79); call('blockaddr')
    emit(0x2a); cp(MAGIC); jnz('sw_sw_keep'); emit(0x7e, 0xb7); jz('sw_sw_keep'); cp(NDESC + 1); jnc('sw_sw_keep')
    emit(0xc1, 0xc5, 0x78, 0xb7); jz('sw_sw_free')
    call('sw_owned'); jc('sw_sw_keep')
    label('sw_sw_free'); emit(0xc1, 0xe1); zero(); put(0x4000); emit(0x36, 0); jp('sw_sw_next')
    label('sw_sw_keep'); emit(0xc1, 0xe1)
    label('sw_sw_next'); emit(0x0c); jp('sw_sw_loop')
    label('sw_sw_done'); zero(); put(0x4000); emit(0xf1); ldhput(0x70); ret()
    # C = block: carry if a suspended descriptor's record lists it. Bank 6 mapped.
    label('sw_owned'); emit(0x06, 0)
    label('sw_own_loop'); emit(0x78); at(STATE); emit(0xcb, 0x7e); jz('sw_own_next')
    emit(0x78); call('sw_recaddr'); emit(0x23, 0x23, 0x23, 0x7e); cp(SWAP_MAX_BLOCKS + 1); jnc('sw_own_next')
    emit(0xb7); jz('sw_own_next'); emit(0x5f, 0x23, 0x23, 0x23)
    label('sw_own_scan'); emit(0x2a, 0xb9); jz('sw_own_yes'); emit(0x1d); jnz('sw_own_scan')
    label('sw_own_next'); emit(0x04, 0x78); cp(NDESC); jc('sw_own_loop'); emit(0xb7); ret()
    label('sw_own_yes'); emit(0x37); ret()

    # proc_info helpers (called from kernel/monitor.py, same bank).
    # B = descriptor. A = backing blocks held (0 if resident).
    label('sw_info_blocks'); emit(0x78); at(STATE); emit(0xcb, 0x7e); jz('sw_info_zero')
    ldhget(0x70); emit(0xf5); ld(6); ldhput(0x70); emit(0x78); call('sw_recaddr'); emit(0x23, 0x23, 0x23, 0x5e)
    emit(0xf1); ldhput(0x70); emit(0x7b); ret()
    label('sw_info_zero'); zero(); ret()
    # B = descriptor. DE = suspended image bytes (0 if resident).
    label('sw_info_image'); de(0); emit(0x78); at(STATE); emit(0xcb, 0x7e); emit(0xc8)
    ldhget(0x70); emit(0xf5); ld(6); ldhput(0x70); emit(0x78); call('sw_recaddr'); emit(0x23, 0x2a, 0x4f, 0x7e)
    emit(0x91, 0x6f, 0x26, 0, 0x23, 0x29, 0x29, 0x29, 0x29, 0x54, 0x5d, 0xf1); ldhput(0x70); ret()
    # A = map-2 blocks below the capacity. SRAM bank 0 restored.
    label('sw_info_backing'); zero(); put(0x4000); hl(MAP); bc(0x0001)
    label('sw_ib_loop'); get(CAPEND); emit(0xb9); jz('sw_ib_done'); jc('sw_ib_done')
    emit(0x2a); cp(2); jnz('sw_ib_next'); emit(0x04)
    label('sw_ib_next'); emit(0x0c); jp('sw_ib_loop')
    label('sw_ib_done'); emit(0x78); ret()
    # A = suspended descriptors.
    label('sw_info_count'); hl(STATE); bc(NDESC << 8)
    label('sw_ic_loop'); emit(0x2a, 0xe6, 0x80); jz('sw_ic_next'); emit(0x0c)
    label('sw_ic_next'); emit(0x05); jnz('sw_ic_loop'); emit(0x79); ret()
