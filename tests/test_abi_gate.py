"""System-call ABI 6: direct table, numbered gate and extended IDs (no SDCC).

The real emitted ROM in the instruction harness, 128 KiB and mirrored
32 KiB profiles. Covers:

* the registry (c_sdk/syscalls.py) against the compiled bytes: every direct
  slot is JP <its label> at $3000+3*ID, the gate sits at $313E, every
  extended table word names its handler (bank-15 flag only for services),
  and the generated SDK header and stubs are current;
* invalid, gate, reserved and out-of-range IDs (0, 50, 105, 106, 109, 200,
  234, 235, 254, 255): DE = -38, A = FF, carry set, BC and the caller's
  stack unchanged, ROM bank 1 / SVBK / VBK / SRAM mapping unchanged;
* the first and last assigned extended IDs: sys_abi (107, bank-15 service)
  for every field and two invalid ones, with carry/A/DE and restored ROM
  bank 1; sig_wait (108, resident) argument and state errors, the immediate
  return when a caught signal is already pending (bit 7 and the sleep count
  cleared afterwards), and its SDCC stack (arguments at SP+2 exactly as a
  direct call);
* signal_op (proc_signal) waking a sig_wait sleeper (SIGS bit 7) and not an
  ordinary sleeper;
* a timer IRQ shadow-taken at every instruction boundary of the gate and
  the bank-15 service path, standalone and with a due dispatch in a task
  group: the ISR always declines and restores every register, flag and
  mapping (the gate is kernel code and never preempted).

Usage: python -m tests.test_abi_gate"""
from c_sdk import syscalls as S
from tests import test as t
from tests.preempt_harness import IrqCPU
from tests.test_swap_auto_direct import table
from kernel import proctable as T
from kernel.state import GROUP_ACTIVE, CURRENT_PID

sym = t.sym
ENOSYS = S.ENOSYS & 0xffff
RET = 0xff80


class Mask(t.CPU):
    mask = 0xff

    def write(self, a, v):
        if 0x4000 <= a < 0x6000:
            v &= self.mask
        return super().write(a, v)


class Mask32(Mask):
    mask = 3


def state(c):
    return (c.rombank, c.wbank, c.vbank, c.bank, c.enabled)


def gate(c, ident, args=(), bc=0x1234, de=0x5678, hl=0x9abc, sp=0xcff0, limit=400000):
    """JP to the gate with A = ident, as an SDK stub does after CALL."""
    c.sp = sp
    for v in reversed(args):
        c.push(v & 0xffff)
    c.push(RET)
    c.r[7] = ident
    c.setpair(0, bc); c.setpair(1, de); c.setpair(2, hl)
    c.pc = S.GATE
    c.until(RET, limit)
    assert c.sp == sp - 2 * len(args), ('stack', hex(c.sp))
    for i, v in enumerate(args):
        assert c.read(c.sp + 2 * i) | c.read(c.sp + 2 * i + 1) << 8 == v & 0xffff, 'argument clobbered'
    return c


def check_rom():
    rom = t.rom
    for i, label, name, cls in S.DIRECT:
        a = S.address(i)
        assert rom[a] == 0xc3 and rom[a + 1] | rom[a + 2] << 8 == sym[label], (i, label)
    assert sym['abi_table'] == 0x3000 and sym['sys_gate'] == S.GATE == 0x313e
    assert rom[S.GATE:S.GATE + 3] == bytes([0xd6, S.FIRST_EXT, 0xfe]) and rom[S.GATE + 3] == len(S.EXTENDED)
    tab = sym['sys_ext_table']
    assert tab < 0x4000, 'extended table must be in fixed ROM'
    for k, (i, name, kind, target, _) in enumerate(S.EXTENDED):
        w = rom[tab + 2 * k] | rom[tab + 2 * k + 1] << 8
        if kind == 'service':
            assert w & 0x8000 and 0x4000 <= w & 0x7fff < 0x8000, (name, hex(w))
        else:
            assert w == sym[target] and w < 0x8000, (name, hex(w))
    assert not S.stale(), S.stale()
    print('PASS ROM: %d direct slots, gate at %04X, %d extended IDs, SDK generated files current'
          % (len(S.DIRECT), S.GATE, len(S.EXTENDED)))


def check_errors(c, label):
    base = state(c)
    for ident in (0, 50, 105, S.GATE_ID, S.ext_limit(), 200, 234, 235, 254, S.INVALID_ID):
        gate(c, ident, args=(0x1111, 0x2222))
        assert c.pair(1) == ENOSYS and c.r[7] == 0xff and c.c, (ident, hex(c.pair(1)), c.r[7], c.c)
        assert c.pair(0) == 0x1234 and state(c) == base, ident
    print('PASS %s: invalid/gate/reserved/out-of-range IDs -> ENOSYS, carry, BC/stack/mapping kept' % label)


def check_sys_abi(c, label):
    base = state(c)
    want = dict(enumerate(S.abi_values()))
    want.update({5: None, 0x100: None, 0xffff: None})
    for field, v in want.items():
        gate(c, 107, args=(field,), bc=0x4321)
        if v is None:
            assert c.pair(1) == 0xffff and c.r[7] == 0xff and c.c, field
        else:
            assert c.pair(1) == v and c.r[7] == 0 and not c.c, (field, c.pair(1))
        assert c.pair(0) == 0x4321 and state(c) == base, (field, state(c))
    assert S.abi_values() == (6, 106, 107, 109, 235)
    print('PASS %s: sys_abi fields %s, invalid fields -1/carry, bank 1 restored' % (label, S.abi_values()))


def sigs(c, d):
    return c.wram[6][T.SIGS - 0xd000 + d]


def setsigs(c, d, v):
    c.wram[6][T.SIGS - 0xd000 + d] = v


def check_sig_wait(c, label):
    # Outside a group.
    c.m[GROUP_ACTIVE] = 0
    gate(c, 108, args=(5,))
    assert c.pair(1) == 0xffff, 'outside a group'
    table(c, {})
    setsigs(c, 0, 0)
    for ticks in (0, 256, 0x8001):
        gate(c, 108, args=(ticks,))
        assert c.pair(1) == 0xffff, ticks
    gate(c, 108, args=(5,))
    assert c.pair(1) == 0xffff and c.m[T.SLEEP] == 0, 'catches nothing'
    # A caught signal already pending: immediate return, nothing cleared but
    # the wait mark and the sleep count, no state change.
    for pend, caught in ((2, 0x20), (1, 0x10), (3, 0x30)):
        setsigs(c, 0, caught | pend)
        st = c.m[T.STATE]
        gate(c, 108, args=(40,))
        assert c.pair(1) == pend and not c.c, (pend, c.pair(1))
        assert sigs(c, 0) == caught | pend and c.m[T.SLEEP] == 0 and c.m[T.STATE] == st
        assert state(c)[:3] == (1, 1, 0)
    setsigs(c, 0, 0)
    print('PASS %s: sig_wait -1 outside a group / bad ticks / nothing caught; pending mask returned '
          'at once and left set' % label)


def check_wake(c, label):
    for waiting in (True, False):
        table(c, {1: dict(bank=2, state=T.S_SLEEP, base=0, last=3, parent=1)})
        c.m[T.PARENTS + 1] = 1
        c.m[T.SLEEP + 1] = 50
        setsigs(c, 1, 0x20 | (0x80 if waiting else 0))
        c.sp = 0xcff0
        for v in (15, 0x111, 2):
            c.push(v)
        c.runfunc('sd_signal')
        c.sp += 6
        assert c.pair(1) == 0, hex(c.pair(1))
        assert sigs(c, 1) == 0x22 | (0x80 if waiting else 0)
        assert c.m[T.STATE + 1] == (T.S_READY if waiting else T.S_SLEEP), (waiting, c.m[T.STATE + 1])
        assert c.m[T.SLEEP + 1] == (0 if waiting else 50)
    print('PASS %s: caught SIGTERM wakes a sig_wait sleeper (bit 7; READY, SLEEP 0) and not an '
          'ordinary sleeper' % label)


def shadow_path(c, ident, args, label):
    """Shadow a timer IRQ at every IME-on instruction boundary from the gate
    to the return; every one must decline and restore the exact state."""
    c.sp = 0xcff0
    for v in reversed(args):
        c.push(v)
    c.push(RET)
    c.r[7] = ident
    c.pc = S.GATE
    c.ime = 1
    n = 0
    while c.pc != RET:
        if c.ime and not c.ei_delay:     # a real IRQ needs IME on
            out, info = c.shadow_isr()
            assert out == 'decline' and info['same'], (hex(c.pc), out, info)
            n += 1
        c.step()
        assert n < 4000
    return n


def check_irq(label):
    c = IrqCPU().boot()
    a = shadow_path(c, 107, (3,), label)
    b = shadow_path(c, 0xff, (), label)
    assert c.pair(1) == ENOSYS
    # Inside a group with a runnable peer and the quantum due.
    table(c, {1: dict(bank=2, state=T.S_READY, base=0, last=3, parent=1)})
    c.m[T.PARENTS + 1] = 1
    setsigs(c, 0, 0x22)
    d = shadow_path(c, 107, (1,), label) + shadow_path(c, 108, (9,), label)
    assert c.m[CURRENT_PID] == 1
    print('PASS %s: IRQ at each of %d gate/service and %d ENOSYS boundaries (standalone) and %d in a '
          'group with dispatch due: always declined, state exact' % (label, a, b, d))


if __name__ == '__main__':
    check_rom()
    for cls, label in ((Mask, '128K'), (Mask32, '32K')):
        c = cls().boot()
        check_errors(c, label)
        check_sys_abi(c, label)
        check_sig_wait(c, label)
        check_wake(c, label)
    check_irq('128K')
    print('PASS: system-call ABI 6 gate and extended IDs.')
