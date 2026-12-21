"""Interrupt-accurate extension of the tests/test.py harness for M2d.

tests/test.py treats DI/EI as no-ops and enters the timer ISR only at HALT.
IrqCPU adds what preemption proofs need:

* IME with the one-instruction EI delay, DI cancelling a pending EI, RETI
  setting IME, and the IF/IE interrupt check before every instruction
  (only the timer source is used by GB/UNIX);
* an optional periodic timer: every `period` instructions IF bit 2 is set,
  as TIMA overflow would;
* shadow_isr(): run the real ISR from the current instruction boundary,
  classify its outcome and then undo every write, so a workload can be
  probed at every IME-on boundary without being perturbed;
* expected(): an independent Python statement of the M2d predicate from
  machine state, compared with what the ROM's ISR decides.
"""
from tests import test as t
from kernel import proctable as T
from kernel.state import GROUP_ACTIVE, CURRENT_PID, STACK_FAULT
from kernel.stack import GUARD, IRQ

IF, IE = 0xff0f, 0xffff


class IrqCPU(t.CPU):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.ime = 0
        self.ei_delay = 0
        self.period = None
        self.tick_count = 0
        self.irqs = []          # interrupted PCs of every interrupt taken
        self.journal = None     # (kind, key, old) while shadowing
        self.on_irq = None
        self.in_isr = False     # between taking an interrupt and its RETI
        self.preempts = []      # interrupted PCs of ISR dispatches
        self.kicks = 0          # interrupts taken at sd_kick_pc
        self.ctx = t.sym['context_save']
        self.kick_pc = -1  # no synthetic timer IRQs in M2e

    # -- interrupts -------------------------------------------------------
    def take_irq(self):
        self.ime = 0
        self.ei_delay = 0
        self.m[IF] &= ~4 & 255
        self.irqs.append(self.pc)
        self.in_isr = True
        if self.pc == self.kick_pc:
            self.kicks += 1
        if self.on_irq:
            self.on_irq(self)
        self.push(self.pc)
        self.pc = 0x50

    def pending(self):
        return self.ime and self.m[IE] & self.m[IF] & 4

    def step(self):
        if self.period:
            self.tick_count += 1
            if self.tick_count >= self.period:
                self.tick_count = 0
                self.m[IF] |= 4
        if self.pending():
            self.take_irq()
            return
        if self.in_isr and self.pc == self.ctx:
            self.preempts.append(self.read(self.sp + 8) | self.read(self.sp + 9) << 8)
        o = self.read(self.pc)
        if o == 0x76:
            # HALT: GB/UNIX halts only as `EI; HALT` in the idle loop and is
            # woken by the timer. Complete a pending EI, then interrupt.
            if self.ei_delay:
                self.ime, self.ei_delay = 1, 0
            assert self.ime and self.m[IE] & 4 and self.m[0xff07] & 4, 'HALT without timer IRQ'
            self.pc = (self.pc + 1) & 0xffff
            self.take_irq()
            return
        delay = self.ei_delay
        t.CPU.step(self)
        if o == 0xf3:
            self.ime = self.ei_delay = 0
        elif o == 0xfb:
            self.ei_delay = 1
            # The ISR never executes EI. A preemptive dispatch to a NEW task
            # leaves interrupt context through proc_enter's `EI; RET`
            # instead of RETI (the idle path's `EI; HALT` likewise).
            self.in_isr = False
        elif o == 0xd9:
            self.ime = 1
            self.ei_delay = 0
            self.in_isr = False
        elif delay:
            self.ime, self.ei_delay = 1, 0

    # -- journalled writes for shadow runs --------------------------------
    def write(self, a, v):
        j = self.journal
        if j is not None:
            a &= 0xffff
            j.append(('map', None, (self.bank, self.rombank, self.wbank, self.vbank, self.enabled)))
            if 0xa000 <= a < 0xc000 and self.enabled:
                k = self.bank * 8192 + a - 0xa000
                j.append(('sram', k, self.sram[k]))
            elif 0xd000 <= a < 0xe000:
                j.append(('wram', (self.wbank, a - 0xd000), self.wram[self.wbank][a - 0xd000]))
            elif 0x8000 <= a < 0xa000 and self.vbank:
                j.append(('vram1', a - 0x8000, self.vram1[a - 0x8000]))
            else:
                j.append(('m', a, self.m[a]))
        super().write(a, v)

    def regs(self):
        return (tuple(self.r), self.z, self.n, self.h, self.c, self.pc, self.sp, self.bank, self.rombank,
                self.wbank, self.vbank, self.enabled, self.ime, self.ei_delay)

    def setregs(self, s):
        (r, self.z, self.n, self.h, self.c, self.pc, self.sp, self.bank, self.rombank, self.wbank, self.vbank,
         self.enabled, self.ime, self.ei_delay) = s
        self.r = list(r)

    def shadow_isr(self, force_due=True, limit=4000):
        """Take a timer interrupt here, run the ROM ISR, undo everything.

        Returns (outcome, info). outcome is 'preempt' (the ISR reached
        context_save with the full frame), 'decline' (RETI back to this
        exact boundary) or 'fault'. For 'decline', info says whether every
        register, flag, SP, mapper register and IME came back unchanged."""
        before = self.regs()
        saved_period, self.period = self.period, None
        saved = (self.irqs, self.on_irq, self.in_isr, self.preempts, self.kicks)
        self.irqs, self.on_irq, self.preempts = [], None, []
        self.journal = []
        if0 = self.m[IF]
        if force_due:
            self.write(T.QLEFT, 0)
            self.write(T.PREEMPT, 0)  # force an ordinary, not dispatch-credit, tick
        self.m[IF] |= 4
        self.take_irq()
        ctx, flt = t.sym['context_save'], (t.sym['stack_fault'], t.sym['stack_reset'], t.sym['scheduler_fault'])
        outcome, info = None, None
        minsp, calls = self.sp, 0
        for _ in range(limit):
            if self.pc == ctx:
                frame = [self.read(self.sp + i) for i in range(10)]
                outcome, info = 'preempt', {'frame': frame, 'ime': self.ime, 'sp': self.sp,
                                            'minsp': minsp, 'calls': calls}
                break
            if self.pc in flt:
                outcome = 'fault'
                break
            if self.pc == before[5] and self.sp == before[6]:
                outcome = 'decline'
                info = {'same': self.regs() == before, 'minsp': minsp, 'calls': calls}
                break
            if self.read(self.pc) in (0xcd, 0xc4, 0xcc, 0xd4, 0xdc) or self.read(self.pc) & 0xc7 == 0xc7:
                calls += 1
            self.step()
            minsp = min(minsp, self.sp)
        else:
            raise AssertionError('ISR did not finish at %04x' % before[5])
        j = self.journal
        self.journal = None
        for kind, key, old in reversed(j):
            if kind == 'map':
                self.bank, self.rombank, self.wbank, self.vbank, self.enabled = old
            elif kind == 'sram':
                self.sram[key] = old
            elif kind == 'wram':
                self.wram[key[0]][key[1]] = old
            elif kind == 'vram1':
                self.vram1[key] = old
            else:
                self.m[key] = old
        self.m[IF] = if0
        self.setregs(before)
        self.period = saved_period
        self.irqs, self.on_irq, self.in_isr, self.preempts, self.kicks = saved
        return outcome, info


def frame_regs(c):
    """The unified context frame the ISR must build: DE, BC, HL, AF, PC."""
    f = (int(c.z) << 7) | (int(c.n) << 6) | (int(c.h) << 5) | (int(c.c) << 4)
    w = lambda v: [v & 255, v >> 8]
    return w(c.pair(1)) + w(c.pair(0)) + w(c.pair(2)) + [f, c.r[7]] + w(c.pc)


def expected(c):
    """Independent statement of the M2d preemption predicate (quantum due)."""
    m = c.m
    if not m[GROUP_ACTIVE]:
        return False
    d = m[CURRENT_PID] - 1
    if not 0 <= d < T.NDESC:
        return False
    if not any(m[T.STATE + k] in (T.S_NEW, T.S_READY) for k in range(T.NDESC) if k != d):
        return False
    pc = c.pc
    if not 0xd000 <= pc < 0xe000:
        return False
    g = (pc - 0xd000) >> 4
    if not m[T.XBASE + d] <= g <= m[T.XLAST + d]:
        return False
    if m[T.STATE + d] not in (T.S_NEW, T.S_READY):
        return False
    if c.wbank != m[T.BANK + d] or not 1 <= m[T.BANK + d] <= 5:
        return False
    if c.vbank or c.rombank != 1:
        return False
    # After the hardware PC push and the ISR's AF/HL push (6 bytes), BC/DE
    # must still leave GUARD+IRQ bytes: low byte of SP-6 at least 14.
    return 0xcf00 + GUARD + IRQ + 4 <= c.sp - 6
