"""System-call ABI 6 through independently compiled SDCC programs.

Real ROM, real timer IRQs (tests/preempt_harness.IrqCPU, period 1499) and
actual GBX images (tests/abi_sources.py) imported into GBUFS, on the
128 KiB and mirrored 32 KiB profiles. Only public SDK names are used
(gbsys.h IDs, the generated sys_abi/sig_wait stubs, process.h):

* sys_abi fields and its -1 error, from the session root;
* ten invalid/gate/reserved/out-of-range IDs through a raw JP to the gate:
  DE = -38, A = FF, carry, BC kept, SP balanced;
* sig_wait blocked at depth (150-byte frame, canaries, SVBK) woken by a
  caught SIGTERM (42, not the 200-tick timeout 40) after an M3
  suspend/resume of the sleeper kept its wait; timeout (30);
  argument/no-catch errors (31);
* a CPU-bound worker that never yields calls the gate 1,200 times (sys_abi
  and ENOSYS) with the M2d register probe beside a spinner: it is
  dispatched by real timer preemption only, results, registers, flags and
  SVBK stay exact;
* Start+Select wakes a foreground sig_wait catcher at once (41).

Usage: python -m tests.test_abi_gate_native <sdcc>"""
import sys
from tests.preempt_harness import IrqCPU
from tests.preempt_sources import compile_all
from tests.abi_sources import NAMES
from tests.test_stack import start
from tools.save_tool import import_file
from kernel import proctable as T
from kernel.state import TERMINAL_PID, STACK_FAULT


class Irq32(IrqCPU):
    def write(self, a, v):
        if 0x4000 <= a < 0x6000:
            v &= 3
        return super().write(a, v)


def sigbyte(c, d):
    return c.wram[6][T.SIGS - 0xd000 + d]


def until(c, pred, limit=30000000):
    for _ in range(limit):
        if pred():
            return
        c.step()
    raise AssertionError(('timeout', hex(c.pc), c.text(), c.r[7], c.m[STACK_FAULT]))


def owner(c):
    d = c.m[TERMINAL_PID] - 1
    return d if 1 <= d < T.NDESC and c.m[T.STATE + d] else None


def run(cls, imgs, label):
    s = cls().boot().sram
    for n, img in imgs.items():
        s = import_file(s, n, img, 117)
    c = cls(bytearray(s)).boot()
    c.period = 1499
    start(c, 'abilead')
    until(c, lambda: owner(c) is not None and sigbyte(c, owner(c)) == 0x90
          and c.m[T.STATE + owner(c)] == T.S_SLEEP)
    d = owner(c)
    t0 = len(c.irqs)
    c.buttons = 0xc0
    until(c, lambda: c.m[T.STATE + d] == 0)
    c.buttons = 0
    assert c.m[T.EXIT + d] == 41, c.m[T.EXIT + d]
    woke = len(c.irqs) - t0
    until(c, lambda: c.pc == 0xff80)
    assert c.text() == 'abileadok' and c.m[STACK_FAULT] == 0, (c.text(), c.r[7], c.m[STACK_FAULT])
    app = sum(1 for p in c.preempts if 0xd000 <= p < 0xe000)
    assert app > 0
    print(f'PASS {label}: sys_abi, 10 ENOSYS IDs, sig_wait woken by SIGTERM at depth (42) and '
          f'after suspend/resume, timeout 30, errors 31, 1,200 gate calls under '
          f'preemption ({app} application preemptions in the run), Start+Select wake 41 '
          f'after {woke} timer IRQs', flush=True)


if __name__ == '__main__':
    imgs = compile_all(sys.argv[1] if len(sys.argv) > 1 else 'sdcc', names=NAMES)
    run(IrqCPU, imgs, '128K')
    run(Irq32, imgs, '32K')
    print('PASS: system-call ABI 6 native programs on both profiles.')
