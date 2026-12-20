"""Pinned stack context pages in bank 6. Scheduler-only, DI, no nested calls.

Descriptor d owns the fixed 256-byte page STACKS + 256*d. Byte 0 is the
saved-SP mirror, byte 1 the rolling checksum, and the live stack bytes
[CF00+SP, D000) are stored at the same page offsets [SP, 256). Because
every legal saved SP is at least GUARD+IRQ (10), the header never overlaps
live bytes. The page address is derived from the descriptor alone, so a
save or restore copies exactly 256-SP bytes and never reads or moves
another descriptor's record: its cost is independent of every other
task's stack depth. The whole page is reserved at admission (NDESC pages
are always present), so a save cannot fail for lack of space.
"""
from kernel import proctable as T
from kernel.stack import GUARD, IRQ, REGS

assert T.STACKS & 255 == 0 and T.STACK_PAGE == 256
assert (T.STACKS >> 8) + T.NDESC <= 0xe0
assert GUARD + IRQ >= T.STACK_HEADER and T.STACK_MIN_SP == GUARD + IRQ
assert T.STACK_MAX_SP == 254 - REGS
assert REGS == 8  # [AF][HL][BC][DE] above the saved PC (unified frame)


def build_contexts(g):
    globals().update(g)
    def valid():
        # A = saved SP low. Legal range [GUARD+IRQ, 255-REGS).
        cp(GUARD+IRQ); jc('stack_fault'); cp(255-REGS); jnc('stack_fault')
    # C = descriptor, bank 6 mapped. Clears SPL[d] and the page header so
    # a stale context can never be restored. Preserves BC and DE.
    label('stack_release'); emit(0x79); cp(T.NDESC); jnc('stack_fault')
    T.at(emit, T.SPL); emit(0x36, 0)
    emit(0x79, 0xc6, T.STACKS >> 8, 0x67, 0x2e, 0); zero(); emit(0x22, 0x77); ret()
