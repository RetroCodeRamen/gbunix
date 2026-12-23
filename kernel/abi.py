"""System-call ABI 6: direct jump table, numbered gate and extended table.

The registry is c_sdk/syscalls.py (stable logical IDs, both tiers).

Direct tier (IDs 0..105): the historical three-byte JP slots at
$3000 + 3*ID, emitted from the registry in ID order. Unchanged addresses.

Gate (ID 106's address, $313E), entered by JP with A = ID:

* A - FIRST_EXT is the 0-based extended index; IDs below FIRST_EXT wrap to
  >= 149, so one unsigned compare against the assigned count rejects them,
  every reserved ID and 255 alike: DE = ENOSYS (-38), A = FF, carry set,
  RET straight to the caller (the stub did not push anything). BC is
  never touched on any gate path; A, HL and flags are consumed.
* resident entries: JP (HL). The handler sees the caller's stack exactly
  as after a direct CALL (return address at SP, arguments at SP+2), so it
  may block, yield, be preempted around and resume like any direct entry.
* service entries (bit 15 of the table word): map bank 15 through the
  ordinary service_enter/service_return (kernel/services.py), CALL the
  leaf, restore ROM bank 1. One gate frame: arguments at SP+4. No thunk
  is needed, so a bank-15 service costs two table bytes of fixed ROM.

The extended table is two bytes per assigned ID in fixed ROM (bank 0, so
it is readable with any bank mapped). The gate never changes IME, SVBK or
VBK; the timer ISR never preempts it (fixed ROM is not application code).
"""
from c_sdk.syscalls import DIRECT, EXTENDED, GATE, FIRST_EXT, EXT_CAPACITY, ENOSYS, abi_values

SERVICE_FLAG = 0x8000
# Byte layout of the gate (offsets used for the hand-computed JRs).
GATE_BYTES = 42


def build_direct_table(g):
    globals().update(g)
    label('abi_table')
    for _, name, _, _ in DIRECT:
        jp(name)


def build_gate(g):
    """Emitted at GATE. Size is fixed (GATE_BYTES) so extensions can follow."""
    globals().update(g)
    assert len(EXTENDED) <= EXT_CAPACITY
    label('sys_gate')
    emit(0xd6, FIRST_EXT)                     # SUB FIRST_EXT
    emit(0xfe, len(EXTENDED))                 # CP count
    emit(0x30, 29)                            # JR NC, gate_enosys
    emit(0x87)                                # ADD A,A (index < 128)
    label('gate_lo'); emit(0xc6, 0)          # ADD A,low(T)
    emit(0x6f)                                # LD L,A
    label('gate_hi'); emit(0x3e, 0)          # LD A,high(T) (flags kept)
    emit(0xce, 0, 0x67)                       # ADC A,0 ; LD H,A
    emit(0x2a, 0x66, 0x6f)                    # LD A,(HL+) ; LD H,(HL) ; LD L,A
    emit(0xcb, 0x7c, 0x20, 1)                 # BIT 7,H ; JR NZ, gate_service
    emit(0xe9)                                # JP (HL)
    label('gate_service')
    emit(0xcb, 0xbc)                          # RES 7,H
    call('service_enter'); call('gate_jphl'); jp('service_return')
    label('gate_jphl'); emit(0xe9)
    label('gate_enosys')
    de(ENOSYS & 0xffff); ld(0xff); emit(0x37); ret()
    label('gate_end')
    fix8.append((labels['gate_lo'] + 1, 'sys_ext_table', 0))
    fix8.append((labels['gate_hi'] + 1, 'sys_ext_table', 1))
    assert labels['sys_gate'] == GATE, hex(labels['sys_gate'])
    assert labels['gate_end'] - GATE == GATE_BYTES, labels['gate_end'] - GATE
    assert sizing or labels['gate_enosys'] - (labels['sys_gate'] + 6) == 29
    assert sizing or labels['gate_service'] - (labels['sys_gate'] + 22) == 1


def build_ext_table(g):
    """Fixed ROM, any placement. Word = handler CPU address | SERVICE_FLAG."""
    globals().update(g)
    label('sys_ext_table')
    for i, name, kind, target, _ in EXTENDED:
        word_flag(target, SERVICE_FLAG if kind == 'service' else 0)


def check_ext_table(labels, cpuaddr, service_start, service_end):
    """Build-time proof: service entries point into bank 15, resident ones
    into fixed ROM or resident bank 1, never into the service bank."""
    for i, name, kind, target, _ in EXTENDED:
        a = labels[target]
        in_service = service_start <= a < service_end
        assert in_service == (kind == 'service'), (name, hex(a))
        assert in_service or a < 0x8000, (name, hex(a))
        assert cpuaddr(a) < 0x8000


def build_abi_service(g):
    """Bank-15 leaf sys_abi(field), reached through the gate (SP+4 = field)."""
    globals().update(g)
    values = abi_values()
    label('service_sys_abi')
    hl(4); emit(0x39, 0x2a, 0x66, 0x6f)       # HL = field
    emit(0x7c, 0xb7); jnz('sys_abi_bad')
    emit(0x7d); cp(len(values)); jnc('sys_abi_bad')
    hl('sys_abi_values'); emit(0x85, 0x6f, 0x3e, 0, 0x8c, 0x67)   # HL += A
    emit(0x5e, 0x16, 0, 0xaf); ret()          # DE = value, A = 0, carry clear
    label('sys_abi_bad'); de(0xffff); ld(0xff); emit(0x37); ret()
    label('sys_abi_values'); emit(*values)
