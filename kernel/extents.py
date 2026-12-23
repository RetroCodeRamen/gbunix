"""V11 M2: GBX5 relocation, executable extents and owned-range checks.

An executable extent is granules XBASE[d]..XLAST[d] (inclusive, GRANULE
bytes each, from D000) of bank BANK[d]. Occupancy is derived from the live
descriptors themselves, so there is no second allocation map that could
disagree with them; LEASES holds only workspace leases, and a leased bank
never holds an extent. Extents are pinned for the lifetime of the image.

* ext_fit (resident): first fit, lowest pool bank then lowest address,
  among unleased banks. Candidate starts are granule 0 and the granule
  after every extent in the bank; a candidate fits if no extent in that
  bank overlaps it. At most (NDESC+1) * NDESC probes per bank.
* ext_free (fixed): free granules in unleased pool banks (16-bit).
* ext_largest (service): the largest contiguous free span, in bytes.
* own_range (fixed leaf): is [HL, HL+max(BC,1)) inside the caller's extent?
  Replaces the old D000-DFFF high-byte checks, which accepted a pointer into
  a co-resident neighbour.
* gbx_relocate (resident): validate and apply every GBX5 relocation record
  while streaming them from the open file; any invalid record fails the
  launch before anything is published.
"""
from c_sdk.syscalls import SYSCALL_ABI
from kernel.state import GROUP_ACTIVE, CURRENT_PID, NATIVE_ACTIVE
from kernel import proctable as T
from kernel.proctable import (NDESC, BANK, XBASE, XLAST, LEASES, POOL_BANKS, XI, XS, XE, XBEST,
                              XFOUND, LHDR, LBASE, LPAY, LNEXT)
P0, PN = POOL_BANKS[0], POOL_BANKS[-1]
assert T.GRANULE == 16 and T.GRANULES == 256


def build_extents_fixed(g):
    globals().update(g)
    def at(b): T.at(emit, b)
    # HL=pointer, BC=length: carry if [HL, HL+max(BC,1)) is not wholly inside
    # the running descriptor's extent (D000-DFFF outside a group). Granule
    # arithmetic: extents start and end on GRANULE boundaries.
    # Preserves BC, DE and HL. No mapper access; safe from bank-15 services.
    label('own_range'); emit(0xc5, 0xd5, 0xe5, 0x50, 0x59, 0x7a, 0xb3); jnz('own_len'); emit(0x1c)
    label('own_len'); emit(0x1b, 0x7d, 0x83, 0x5f, 0x7c, 0x8a, 0x57); jc('own_bad')   # DE = last byte
    emit(0x7c, 0xe6, 0xf0); cp(0xd0); jnz('own_bad'); emit(0x7a, 0xe6, 0xf0); cp(0xd0); jnz('own_bad')
    emit(0x7b, 0xcb, 0x37, 0xe6, 0x0f, 0x5f, 0x7a, 0xcb, 0x37, 0xe6, 0xf0, 0xb3, 0x5f)  # E = granule(last)
    emit(0x7d, 0xcb, 0x37, 0xe6, 0x0f, 0x57, 0x7c, 0xcb, 0x37, 0xe6, 0xf0, 0xb2, 0x57)  # D = granule(first)
    get(GROUP_ACTIVE); emit(0xb7); jz('own_ok'); get(CURRENT_PID); emit(0xb7); jz('own_ok')
    cp(NDESC+1); jnc('own_bad'); emit(0x3d, 0x4f); at(XBASE); emit(0x7a, 0xbe); jc('own_bad')
    emit(0x79); at(XLAST); emit(0x7e, 0xbb); jc('own_bad')
    label('own_ok'); emit(0xe1, 0xd1, 0xc1, 0xb7); ret()
    label('own_bad'); emit(0xe1, 0xd1, 0xc1, 0x37); ret()
    # Validate a live descriptor C and all overlapping same-bank neighbours.
    # The scheduler already has IME disabled. Extent scratch is not live here.
    # Tail-jump back to check_slots; do not consume any extra stack.
    # Preserve DE, restore descriptor C from XI. B is scratch.
    label('audit_extent');emit(0x79);put(XI);at(BANK);emit(0x46,0x79,0xb7);jnz('audit_child')
    emit(0x78);cp(1);jnz('scheduler_fault');emit(0x79);at(XBASE);emit(0x7e,0xb7);jnz('scheduler_fault')
    emit(0x79);at(XLAST);emit(0x7e);cp(255);jnz('scheduler_fault');jp('audit_done')
    label('audit_child');emit(0x78);cp(P0);jc('scheduler_fault');cp(PN+1);jnc('scheduler_fault')
    emit(0xd6,P0);at(LEASES);emit(0x7e,0xb7);jnz('scheduler_fault')
    get(XI);at(XBASE);emit(0x7e);put(XS);get(XI);at(XLAST);emit(0x7e);put(XE);hl(XS);emit(0xbe);jc('scheduler_fault')
    emit(0x0e,1)
    label('audit_loop');get(XI);emit(0xb9);jz('audit_next');emit(0x79);at(BANK);emit(0x7e,0xb8);jnz('audit_next')
    emit(0x79);at(XBASE);get(XE);emit(0xbe);jc('audit_next')
    emit(0x79);at(XLAST);get(XS);emit(0xbe);jnc('audit_compare');jp('scheduler_fault')
    label('audit_compare');jz('scheduler_fault')
    label('audit_next');emit(0x0c,0x79);cp(NDESC);jc('audit_loop')
    label('audit_done');get(XI);emit(0x4f);jp('chk_after_extent')
    # HL = free granules in unleased pool banks. Uses A, BC, DE, XS.
    label('ext_free'); de(0); emit(0x06, P0)
    label('xr_bank'); emit(0x78, 0xd6, P0); at(LEASES); emit(0x7e, 0xb7); jnz('xr_next'); emit(0x14, 0x0e, 0)
    label('xr_k'); emit(0x79); at(BANK); emit(0x7e, 0xb8); jnz('xr_k_next')
    emit(0x79); at(XBASE); emit(0x7e); put(XS); emit(0x79); at(XLAST); emit(0x7e); hl(XS); emit(0x96)
    emit(0x2f, 0x6f, 0x26, 0xff, 0x19, 0x54, 0x5d)            # DE -= (XLAST - XBASE + 1)
    label('xr_k_next'); emit(0x0c, 0x79); cp(NDESC); jc('xr_k')
    label('xr_next'); emit(0x04, 0x78); cp(PN + 1); jc('xr_bank'); emit(0x62, 0x6b); ret()


def build_extents_resident(g):
    globals().update(g)
    def at(b): T.at(emit, b)
    # C = span (granules - 1). Carry clear: B = bank, A = first granule.
    # Carry set: no unleased pool bank has span+1 contiguous free granules.
    label('ext_fit'); emit(0x06, P0)
    label('ext_fit_start'); label('xf_bank'); emit(0x78, 0xd6, P0); at(LEASES); emit(0x7e, 0xb7); jnz('xf_next_bank')
    zero(); put(XFOUND); ld(NDESC); put(XI)
    label('xf_cand'); get(XI); cp(NDESC); jz('xf_s0')
    at(BANK); emit(0x7e, 0xb8); jnz('xf_cand_next')
    get(XI); at(XLAST); emit(0x7e, 0x3c); jz('xf_cand_next'); jp('xf_test')   # after an extent
    label('xf_s0'); zero()
    label('xf_test'); put(XS); emit(0x81); jc('xf_cand_next'); put(XE); emit(0x1e, 0)
    label('xf_k'); emit(0x7b); at(BANK); emit(0x7e, 0xb8); jnz('xf_k_next')
    emit(0x7b); at(XBASE); get(XE); emit(0xbe); jc('xf_k_next')            # end < XBASE[k]
    get(XS); emit(0x57, 0x7b); at(XLAST); emit(0x7e, 0xba); jc('xf_k_next')  # XLAST[k] < start
    jp('xf_cand_next')                                                      # overlap
    label('xf_k_next'); emit(0x1c, 0x7b); cp(NDESC); jc('xf_k')
    get(XFOUND); emit(0xb7); jz('xf_take'); get(XS); emit(0x57); get(XBEST); emit(0xba); jc('xf_cand_next')
    label('xf_take'); get(XS); put(XBEST); ld(1); put(XFOUND)
    label('xf_cand_next'); get(XI); emit(0xb7); jz('xf_bank_done'); emit(0x3d); put(XI); jp('xf_cand')
    label('xf_bank_done'); get(XFOUND); emit(0xb7); jz('xf_next_bank'); get(XBEST); emit(0xb7); ret()
    label('xf_next_bank'); emit(0x04, 0x78); cp(PN + 1); jc('xf_bank'); emit(0x37); ret()
    # HL = base, B = granules (0 = 256): zero the extent in the mapped bank.
    label('ext_clear'); zero()
    label('ext_clear_loop'); emit(*([0x22] * 16), 0x05); jnz('ext_clear_loop'); ret()

    # BC=request, HL=base, A=0/carry clear on success; failure HL=0/carry.
    # Child heap is a pinned, monotonically growing extent. Round to 16 bytes
    # and clear the complete new allocation before publishing XLAST. No
    # relocation, no whole-bank lease, no per-task pointer in shared scratch.
    # Kernel code is non-preemptible; the timer cannot switch while this runs.
    label('extent_heap_alloc'); get(NATIVE_ACTIVE);emit(0xb7);jz('app_alloc_fail');emit(0x78,0xb1); jz('app_alloc_fail')
    emit(0x78); cp(0x10); jnc('app_alloc_fail')  # impossible to append 4096+ bytes
    emit(0x60,0x69); de(15); emit(0x19,0x7d,0xcb,0x37,0xe6,0x0f,0x47,0x7c,0xcb,0x37,0xe6,0xf0,0xb0)
    put(XFOUND)  # requested granules (1..256; 256 overflows -> refuse)
    emit(0xb7); jz('app_alloc_fail')
    get(CURRENT_PID); emit(0x3d); cp(NDESC); jnc('app_alloc_fail'); emit(0xb7); jz('app_alloc_fail'); put(XI)
    at(T.FLAGS); emit(0x7e,0xe6,T.F_HEAP); jz('app_alloc_fail')
    get(XI); at(T.STATE); emit(0x7e,0x3d); cp(2); jnc('app_alloc_fail')  # NEW or READY
    get(XI); at(XLAST); emit(0x7e,0x3c); jz('app_alloc_fail'); put(XS); emit(0x47)
    get(XFOUND); emit(0x3d,0x80); jc('app_alloc_fail'); put(XE)
    get(XI); at(BANK); emit(0x46,0x78); cp(P0); jc('app_alloc_fail'); cp(PN+1); jnc('app_alloc_fail')
    ldhget(0x70); emit(0xe6,7,0xb8); jnz('app_alloc_fail')
    emit(0x78,0xd6,P0); at(LEASES); emit(0x7e,0xb7); jnz('app_alloc_fail')
    # Check both ends against every descriptor in this bank (including own
    # existing extent, which ends immediately before the growth range).
    emit(0x1e,1)
    label('heap_neighbour'); emit(0x7b); at(BANK); emit(0x7e,0xb8); jnz('heap_next')
    emit(0x7b); at(XBASE); get(XE); emit(0xbe); jc('heap_next')
    get(XS); emit(0x57,0x7b); at(XLAST); emit(0x7e,0xba); jc('heap_next')
    jp('app_alloc_fail')
    label('heap_next'); emit(0x1c,0x7b); cp(NDESC); jc('heap_neighbour')
    get(XS); emit(0x6f,0x26,0,0x29,0x29,0x29,0x29,0x3e,0xd0,0x84,0x67,0xe5)
    get(XFOUND); emit(0x47); call('ext_clear')
    get(XI); at(XLAST); get(XE); emit(0x77,0xe1); zero(); ret()

    # A = open GBX5 fd. LBASE = load address, LPAY = payload bytes (already
    # loaded at LBASE), LHDR+0/1 = memory length, LHDR+4/5 = record count.
    # Streams every record: kind, ascending non-overlapping sites inside
    # the payload, target in [D000, D000 + memory], then adds LBASE - D000.
    # Carry on any invalid record or read failure. The image bank is mapped.
    label('gbx_relocate'); put(LHDR + 2); zero(); put(LNEXT); put(LNEXT + 1); put(XS)
    label('rel_loop'); get(LHDR + 4); emit(0x47); get(LHDR + 5); emit(0xb0); jz('rel_end')    # remaining records
    get(LHDR + 4); emit(0xd6, 1); put(LHDR + 4); get(LHDR + 5); emit(0xde, 0); put(LHDR + 5)
    call('rel_get'); jc('rel_bad'); put(LHDR + 6); call('rel_get'); jc('rel_bad'); put(LHDR + 7)
    get(LHDR + 7); emit(0x57, 0xe6, 0xc0, 0x0e, 0); jz('rel_kset'); emit(0x0c); cp(0x40); jz('rel_kset')
    emit(0x0c); cp(0x80); jnz('rel_bad')
    label('rel_kset'); emit(0x7a, 0xe6, 0x3f, 0x57); get(LHDR + 6); emit(0x5f)      # DE = site offset, C = kind
    get(LNEXT); emit(0x6f); get(LNEXT + 1); emit(0x67, 0x7b, 0x95, 0x7a, 0x9c); jc('rel_bad')   # site >= next
    emit(0x62, 0x6b, 0x23, 0x79, 0xb7); jnz('rel_w1'); emit(0x23)                        # HL = site end
    label('rel_w1'); get(LPAY); emit(0x95); get(LPAY + 1); emit(0x9c); jc('rel_bad')     # end <= payload
    emit(0x7d); put(LNEXT); emit(0x7c); put(LNEXT + 1)
    get(LBASE); emit(0x83, 0x6f); get(LBASE + 1); emit(0x8a, 0x67)                      # HL = site
    emit(0x79, 0xb7); jnz('rel_half'); emit(0x5e, 0x23, 0x56, 0x2b); jp('rel_check')   # DE = word
    label('rel_half'); call('rel_get'); jc('rel_bad'); put(LHDR + 3)
    emit(0x79); cp(1); jnz('rel_hi'); get(LHDR + 3); emit(0x57, 0x5e); jp('rel_check')   # LO: aux = high
    label('rel_hi'); get(LHDR + 3); emit(0x5f, 0x56)                                    # HI: aux = low
    label('rel_check'); emit(0x7a); cp(0xd0); jc('rel_bad'); emit(0xd6, 0xd0, 0x57)     # DE = target - D000
    get(LHDR); emit(0x93); get(LHDR + 1); emit(0x9a); jc('rel_bad')                     # <= memory length
    get(LBASE); emit(0x83, 0x5f); get(LBASE + 1); emit(0x8a, 0x57)                      # DE = relocated
    emit(0x79, 0xb7); jnz('rel_wr_half'); emit(0x73, 0x23, 0x72); jp('rel_loop')
    label('rel_wr_half'); emit(0x79); cp(1); jnz('rel_wr_hi'); emit(0x73); jp('rel_loop')
    label('rel_wr_hi'); emit(0x72); jp('rel_loop')
    # Buffer relocation bytes in the existing fixed 256-byte IOBUF. A tiny
    # read per record repeatedly traversed/checksummed SRAM file chains.
    # Read ahead only here; after the final record, reject buffered extras
    # and let the caller's usual EOF read catch any subsequent bytes.
    assert IOBUF == 0xc700
    label('rel_get'); emit(0xe5); get(XS); emit(0xb7); jnz('rel_cached')
    emit(0xc5,0xd5); get(LHDR+2); emit(0x47); hl(IOBUF); emit(0x0e,255); call('seg_prefetch')
    call('segment_read'); emit(0xd1,0xc1); jc('rel_get_bad'); emit(0xb7); jz('rel_get_bad')
    put(XS); zero(); put(XI)
    label('rel_cached'); get(XS); emit(0x3d); put(XS); get(XI); emit(0x6f,0x3c); put(XI)
    emit(0x26,IOBUF>>8,0x7e,0xe1,0xb7); ret()
    label('rel_get_bad'); emit(0xe1)
    label('rel_bad'); emit(0x37); ret()
    label('rel_end'); get(XS); emit(0xb7); jnz('rel_bad'); ret()

    # Second header half (8 bytes) -> LHDR, validated against the first.
    # A = fd, B = flags byte, DE = payload length. Carry if invalid.
    # Relocatable: payload <= memory <= 4096. Fixed: memory = whole bank
    # (or the payload length for multi-bank images), no records.
    # Entry offset and byte 15 must be zero. Byte 14 is the system-call ABI
    # the image was built for (c_sdk/syscalls.py): 0 (ABI 5, direct tier
    # only, still valid) or 6. Anything else is refused; ABI 5 kernels
    # refuse 6, because they required the whole word to be zero.
    label('gbx_header2'); emit(0xc5, 0xd5); emit(0x47); hl(LHDR); emit(0x0e, 8); call('segment_read')
    emit(0xd1, 0xc1); jc('rel_bad'); cp(8); jnz('rel_bad')
    emit(0x7b); put(LPAY); emit(0x7a); put(LPAY + 1)
    for a in (LHDR + 2, LHDR + 3, LHDR + 7):
        get(a); emit(0xb7); jnz('rel_bad')
    get(LHDR + 6); emit(0xb7); jz('hdr_abi_ok'); cp(SYSCALL_ABI); jnz('rel_bad')
    label('hdr_abi_ok')
    emit(0x78, 0xe6, 0x7c); jnz('rel_bad')
    # memory length M: min(P, 4096) <= M <= 4096
    get(LHDR + 1); cp(0x10); jc('hdr_m_le'); jnz('rel_bad'); get(LHDR); emit(0xb7); jnz('rel_bad')
    label('hdr_m_le'); emit(0x7a); cp(0x10); jc('hdr_p_small'); de(0x1000)
    label('hdr_p_small'); get(LHDR); emit(0x93); get(LHDR + 1); emit(0x9a); jc('rel_bad')
    emit(0x78, 0xe6, 0x80); emit(0xc0)                                                   # RET NZ: relocatable
    get(LHDR + 4); emit(0x47); get(LHDR + 5); emit(0xb0); jnz('rel_bad'); ret()


def build_extents_service(g):
    globals().update(g)
    def at(b): T.at(emit, b)
    # DE = largest contiguous free span in an unleased pool bank, bytes.
    label('service_ext_largest'); zero(); put(XFOUND); put(XBEST); emit(0x06, P0)
    label('xl_bank'); emit(0x78, 0xd6, P0); at(LEASES); emit(0x7e, 0xb7); jnz('xl_next_bank')
    ld(NDESC); put(XI)
    label('xl_cand'); get(XI); cp(NDESC); jz('xl_s0')
    at(BANK); emit(0x7e, 0xb8); jnz('xl_cand_next'); get(XI); at(XLAST); emit(0x7e, 0x3c); jz('xl_cand_next')
    jp('xl_test')
    label('xl_s0'); zero()
    label('xl_test'); put(XS); emit(0x1e, 0xff, 0x0e, 0)
    label('xl_k'); emit(0x79); at(BANK); emit(0x7e, 0xb8); jnz('xl_k_next')
    emit(0x79); at(XBASE); emit(0x7e, 0x57); get(XS); emit(0xba); jc('xl_before')
    emit(0x57, 0x79); at(XLAST); emit(0x7e, 0xba); jnc('xl_cand_next'); jp('xl_k_next')   # covered
    label('xl_before'); emit(0x7a, 0x3d, 0xbb); jnc('xl_k_next'); emit(0x5f)
    label('xl_k_next'); emit(0x0c, 0x79); cp(NDESC); jc('xl_k')
    get(XS); emit(0x57, 0x7b, 0x92, 0x57); get(XFOUND); emit(0xb7); jz('xl_take')
    get(XBEST); emit(0xba); jnc('xl_cand_next')
    label('xl_take'); emit(0x7a); put(XBEST); ld(1); put(XFOUND)
    label('xl_cand_next'); get(XI); emit(0xb7); jz('xl_next_bank'); emit(0x3d); put(XI); jp('xl_cand')
    label('xl_next_bank'); emit(0x04, 0x78); cp(PN + 1); jc('xl_bank')
    de(0); get(XFOUND); emit(0xb7); jz('xl_done')
    get(XBEST); emit(0x6f, 0x26, 0, 0x23, 0x29, 0x29, 0x29, 0x29, 0x54, 0x5d)
    label('xl_done'); emit(0xb7); ret()
