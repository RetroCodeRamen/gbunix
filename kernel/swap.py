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
from kernel.state import GROUP_ACTIVE, TERMINAL_PID
from kernel import proctable as T
from kernel.proctable import (NDESC, STATE, BANK, XBASE, XLAST, FLAGS, GEN, PARENTS, WAIT, LEASES,
    EPOCH, POOL_BANKS, SWAPS, SWAP_MAX_BLOCKS, S_SUSPENDED, F_DYN, F_USED, S_NEW, S_READY, S_SLEEP,
    S_STAGED, S_RECV, S_WAIT, S_READ, S_WRITE)

P0, PN = POOL_BANKS[0], POOL_BANKS[-1]
MAGIC = 0x53
HEADER = 5
PAYLOAD = 504
FLOOR = 4            # free GBUFS blocks that must remain after a reservation
EXIT_LOST = 139      # status of a process whose backing failed verification
OP_SUSPEND, OP_RESUME = 1, 2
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
RECORD = 15                          # SW_BANK..SW_LIST+8 == bank-6 record bytes 0..14
assert SW_LIST + SWAP_MAX_BLOCKS == SW_REM and SW_BANK + RECORD == SW_REM


def build_swap_resident(g):
    """Mapped ROM bank 1: the ABI entry and the lost-image termination."""
    globals().update(g)
    label('sd_swap'); call('swap_op')
    emit(0x7b); cp(EREAD & 255); emit(0xc0, 0x7a, 0x3c, 0xc0)          # RET unless DE == EREAD
    emit(0xf3); get(SW_D); emit(0x3c, 0x47); ld(EXIT_LOST); call('stop_child')
    de(EREAD); emit(0xfb); ret()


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
    get(SW_OP); cp(OP_SUSPEND); jz('sw_op_ok'); cp(OP_RESUME); jnz('sw_einval')
    label('sw_op_ok'); call('pid_lookup'); jc('sw_esrch'); put(SW_D)
    at2(GEN); emit(0x2a, 0x4f, 0x46)                           # BC = generation
    get(SW_GEN); emit(0xb9); jnz('sw_esrch'); get(SW_GEN + 1); emit(0xb8); jnz('sw_esrch')
    get(SW_D); emit(0x47); call('kill_check'); jc('sw_eperm')
    get(SW_OP); cp(OP_RESUME); jz('sw_resume')

    # ---- suspend: every check before the first SRAM write ----
    get(SW_D); at(STATE); emit(0x7e, 0xcb, 0x7f); jnz('sw_ebusy')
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
    get(SW_SVBK); ldhput(0x70)
    get(SW_D); at(STATE); emit(0xcb, 0xfe)
    for arr in (BANK, XBASE, XLAST):
        get(SW_D); at(arr); emit(0x36, 0)
    call('sw_epoch'); emit(0xfb); de(0); jp('sw_exit')
    label('sw_write_fail'); ld(1); call('sw_sweep'); de(EWRITE); jp('sw_exit')
    label('sw_enospc_undo'); ld(1); call('sw_sweep'); jp('sw_enospc')

    # ---- resume ----
    label('sw_resume'); get(SW_D); at(STATE); emit(0x7e, 0xcb, 0x7f); jz('sw_ebusy')
    ld(6); ldhput(0x70); get(SW_D); call('sw_recaddr'); de(SW_BANK); emit(0x06, RECORD)
    label('sw_rec_in'); emit(0x2a, 0x12, 0x13, 0x05); jnz('sw_rec_in')
    get(SW_SVBK); ldhput(0x70)
    get(SW_S1); put(SW_E1); get(SW_S2); put(SW_E2); zero(); put(SW_S1); put(SW_S2)
    get(SW_BANK); cp(P0); jc('sw_lost'); cp(PN + 1); jnc('sw_lost')
    get(SW_XB); emit(0x47); get(SW_XL); emit(0xb8); jc('sw_lost')
    get(SW_N); put(SW_K); call('sw_size'); jc('sw_lost'); get(SW_K); emit(0x47); get(SW_N); emit(0xb8); jnz('sw_lost')
    # The original range must be free: unleased bank, no overlapping extent
    # (live process, segment slot or another resident image).
    get(SW_BANK); emit(0xd6, P0); at(LEASES); emit(0x7e, 0xb7); jnz('sw_eaddr')
    emit(0x0e, 0)
    label('sw_ov'); emit(0x79); at(BANK); get(SW_BANK); emit(0xbe); jnz('sw_ov_next')
    emit(0x79); at(XLAST); emit(0x46); get(SW_XB); emit(0xb8); jc('sw_ov_hi'); jz('sw_ov_hi'); jp('sw_ov_next')
    label('sw_ov_hi'); emit(0x79); at(XBASE); emit(0x46); get(SW_XL); emit(0xb8); jnc('sw_eaddr')
    label('sw_ov_next'); emit(0x0c, 0x79); cp(NDESC); jc('sw_ov')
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
    de(0); jp('sw_exit')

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
