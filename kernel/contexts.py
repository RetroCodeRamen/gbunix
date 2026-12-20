"""Packed stack records in bank 6. Scheduler-only, DI, no nested calls.

Record order is descriptor order, with no allocation for SPL=0. The
worst-case capacity is reserved at admission, so saving cannot fail for
lack of space even if every admitted process grows its native stack.
"""
from kernel import proctable as T
from kernel.stack import GUARD, IRQ, REGS


def build_contexts(g):
    globals().update(g)
    def save(a):
        emit(0x7d); put(a); emit(0x7c); put(a+1)
    def load(a):
        get(a); emit(0x6f); get(a+1); emit(0x67)
    def valid():
        cp(GUARD+IRQ); jc('stack_fault'); cp(255-REGS); jnc('stack_fault')
    # Input: C=descriptor, A=new SPL (zero deletes). Return HL=record,
    # B=new SPL, C=descriptor. Locate returns same for existing record.
    # Reuses extent/loader scratch only while scheduler owns the kernel.
    label('stack_resize'); put(T.XS); emit(0x79); cp(T.NDESC); jnc('stack_fault')
    T.at(emit,T.SPL); get(T.XS); emit(0xb7); jz('packed_resize_slow'); emit(0xbe); jz('stack_locate')
    label('packed_resize_slow'); zero(); put(T.XE); emit(0x79); put(T.XI)
    hl(T.STACKS); save(T.LBASE); emit(0x0e,0)
    label('packed_scan'); emit(0x79); T.at(emit,T.SPL); emit(0x46)
    load(T.LBASE); get(T.XI); emit(0xb9); jnz('packed_scan_size'); save(T.LHDR)
    label('packed_scan_size'); emit(0x78,0xb7); jz('packed_scan_end'); valid()
    emit(0x7e,0xb8); jnz('stack_fault')
    # 258-SP fits in one byte for every legal SP.
    ld(2); emit(0x90,0x5f,0x16,0,0x19)
    label('packed_scan_end'); save(T.LBASE)
    get(T.XI); emit(0xb9); jnz('packed_scan_next'); save(T.LHDR+2)
    label('packed_scan_next'); emit(0x0c,0x79); cp(T.NDESC); jc('packed_scan')
    load(T.LHDR); get(T.XS); emit(0xb7); jz('stack_new_end'); valid()
    emit(0x47); ld(2); emit(0x90,0x5f,0x16,0,0x19)
    label('stack_new_end'); save(T.LHDR+4)
    # DE=old end, HL=new end. No movement for unchanged record size.
    get(T.LHDR+2); emit(0x5f); get(T.LHDR+3); emit(0x57)
    emit(0x7c,0xba); jnz('stack_direction'); emit(0x7d,0xbb); jz('stack_resize_done')
    label('stack_direction'); ld(0); emit(0x17); put(T.XE) # 1 if shrinking
    # Compute tail count BC=total end-old end.
    load(T.LBASE); emit(0x7d,0x93,0x4f,0x7c,0x9a,0x47,0xb1); jz('stack_resize_done')
    get(T.XE); emit(0xb7); jnz('stack_move_forward')
    # Grow: copy backwards, starting just beyond both tail ends.
    load(T.LHDR+4); emit(0x09,0x54,0x5d); load(T.LBASE)
    label('stack_move_back'); emit(0x2b,0x1b,0x7e,0x12,0x0b,0x78,0xb1); jnz('stack_move_back'); jp('stack_resize_done')
    # Shrink: copy forwards, starting at the beginning of the tail.
    label('stack_move_forward'); load(T.LHDR+4); emit(0x54,0x5d); load(T.LHDR+2)
    label('stack_move_next'); emit(0x2a,0x12,0x13,0x0b,0x78,0xb1); jnz('stack_move_next')
    label('stack_resize_done'); get(T.XI); emit(0x4f); T.at(emit,T.SPL); get(T.XS); emit(0x77,0x47); load(T.LHDR); ret()
    # Fast locate and unchanged-size save: walk only the prefix, keeping
    # both pointers in registers. Validate every traversed mirror, including
    # target, without persistent offsets that could alias another task.
    label('stack_locate'); emit(0x79); cp(T.NDESC); jnc('stack_fault'); put(T.XI)
    hl(T.SPL); de(T.STACKS)
    label('packed_prefix'); emit(0x79,0xb7); jz('packed_target')
    emit(0x2a,0xb7); jz('packed_prefix_next'); valid(); emit(0x47,0x1a,0xb8); jnz('stack_fault')
    ld(2); emit(0x90,0x83,0x5f); jnc('packed_prefix_next'); emit(0x14)
    label('packed_prefix_next'); emit(0x0d); jp('packed_prefix')
    label('packed_target'); emit(0x7e); valid(); emit(0x47,0x1a,0xb8); jnz('stack_fault')
    emit(0x62,0x6b); save(T.LHDR); get(T.XI); emit(0x4f); ret()
