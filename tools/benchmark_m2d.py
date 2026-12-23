"""M2d timer preemption against exact M2c3 (84ac9a6), same GBX images.

    python -m tools.benchmark_m2d SDCC BASE_TREE [--out JSON] [--no-pyboy]

BASE_TREE is an independently rebuilt `git archive 84ac9a6` tree (its
dist/gbunix-0.7.4.gbc, symbols.txt and layouts). Every workload is
compiled once with this tree's SDK; the identical images run on both ROMs.

Cooperative workloads (ring, cycle, nap, nine) use tools/benchmark_m2c3's
span instrumentation on both kernels: instructions are SM83 instructions in
the tests/test.py harness, frames are real PyBoy CGB frames.

Preemptive workloads (pmix, pnap) cannot finish on M2c3: an infinite loop
holds the CPU. They run on this kernel in tests/preempt_harness.IrqCPU with
a timer interrupt every PERIOD instructions. Reported there:
  tick      ISR instructions for a tick that does not dispatch (PC push to RETI)
  dispatch  PC push of a dispatching tick to the next task's first instruction
            (its RETI, or EI; RET into a NEW task)
  kick      interrupts raised by the SDCC exit (sd_exit) and dispatches they made
  quantum   instructions from a task's resume to the tick that preempted it
            (ISR ticks in between included; intervals with a yield excluded)
  wake      sleeper made READY by the clock to its first resumed instruction,
            in instructions and in ticks, with an infinite loop runnable
  irq_stack bytes below the interrupted SP used by the ISR (6 tick, 10 dispatch)
  bank6     context bytes moved per preemptive save/restore, SVBK and ROM/SRAM
            mapper writes per dispatch
"""
from tools.version import VERSION as _TV, BANNER as _TB
import argparse, hashlib, json
from pathlib import Path
from tests import test as t
from tools import benchmark_m2c3 as B3
from tools.benchmark_m1b import use
from tools.save_tool import import_file
from kernel import proctable as T
from kernel.state import CURRENT_PID
ROOT = Path(__file__).resolve().parents[1]
PERIODS = (1499, 4999)


def stats(v):
    return B3.stats(list(v))


def preempt_run(images, name, period):
    from tests.preempt_harness import IrqCPU
    from tests.test_stack import start

    class Meter(IrqCPU):
        def __init__(self, *a):
            super().__init__(*a)
            self.steps = 0
            self.isr = None
            self.out = {k: [] for k in ('tick', 'dispatch', 'kick_dispatch', 'kick_decline', 'quantum',
                                        'wake_instructions', 'wake_ticks', 'irq_stack_tick',
                                        'irq_stack_dispatch', 'bank6_bytes', 'svbk_writes', 'mapper_writes')}
            self.resumed = None
            self.pop_reti = t.sym['proc_pop'] + 4
            self.enter_ret = t.sym['proc_enter'] + 1
            self.ysave = t.sym['yield_save']
            self.wakes = {}
            self.ticks = 0

        def take_irq(self):
            kick = self.pc == self.kick_pc
            if not kick:
                self.ticks += 1
            self.isr = {'start': self.steps, 'sp': self.sp, 'minsp': self.sp, 'kick': kick, 'disp': False,
                        'b6': 0, 'svbk': 0, 'map': 0, 'pc': self.pc}
            super().take_irq()

        def write(self, a, v):
            i = self.isr
            a &= 0xffff
            if i is not None:
                if a == 0xff70:
                    i['svbk'] += 1
                elif a < 0x6000:
                    i['map'] += 1
                if self.wbank == 6 and 0xd000 <= a < 0xe000:
                    i['b6'] += 1
            if T.STATE <= a < T.STATE + T.NDESC and self.m[a] == T.S_SLEEP and v == T.S_READY:
                self.wakes[a - T.STATE] = (self.steps, self.ticks)
            super().write(a, v)

        def read(self, a):
            i = self.isr
            if i is not None and self.wbank == 6 and 0xd000 <= a & 0xffff < 0xe000:
                i['b6'] += 1
            return super().read(a)

        def step(self):
            i = self.isr
            if i is not None:
                i['minsp'] = min(i['minsp'], self.sp)
                if self.pc == self.ctx and self.in_isr:
                    i['disp'] = True
                    i['ctxsp'] = self.sp
                    if self.resumed is not None:
                        self.out['quantum'].append(self.steps - self.resumed)
                        self.resumed = None
            # Quantum: from the task's resume (RETI at proc_pop+4 or EI;RET at
            # proc_enter) to the dispatching tick; a cooperative yield voids it.
            if self.pc in (self.pop_reti, self.enter_ret):
                self.resumed = self.steps
            elif self.pc == self.ysave:
                self.resumed = None
            o = self.read(self.pc) if i is not None else None
            # Wake latency: first application instruction of a woken sleeper.
            d = self.m[CURRENT_PID] - 1
            if d in self.wakes and 0xd000 <= self.pc < 0xe000 and not self.in_isr:
                s, k = self.wakes.pop(d)
                self.out['wake_instructions'].append(self.steps - s)
                self.out['wake_ticks'].append(self.ticks - k)
            self.steps += 1
            super().step()
            if i is not None and not self.in_isr and self.isr is i:
                n = self.steps - i['start']
                if i['kick']:
                    self.out['kick_dispatch' if i['disp'] else 'kick_decline'].append(n)
                if i['disp']:
                    self.out['dispatch'].append(n)
                    self.out['irq_stack_dispatch'].append(i['sp'] - i['ctxsp'])
                    self.out['bank6_bytes'].append(i['b6'])
                    self.out['svbk_writes'].append(i['svbk'])
                    self.out['mapper_writes'].append(i['map'])
                elif not i['kick']:
                    self.out['tick'].append(n)
                    self.out['irq_stack_tick'].append(i['sp'] - i['minsp'])
                self.isr = None

    s = Meter().boot().sram
    for n, d in images.items():
        s = import_file(s, n, d, 117)
    c = Meter(s).boot()
    c.period = period
    start(c, name)
    while c.pc != 0xff80:
        c.step()
        assert c.steps < 80_000_000
    assert c.text() == name + 'ok', c.text()
    r = {k: stats(v) for k, v in c.out.items()}
    r.update(instructions=c.steps, ticks=c.ticks, dispatches=len(c.preempts), kicks=c.kicks, period=period)
    return r


def main():
    p = argparse.ArgumentParser()
    p.add_argument('sdcc')
    p.add_argument('base', type=Path)
    p.add_argument('--out', type=Path, default=ROOT / 'docs/benchmarks/m2d-preemption.json')
    p.add_argument('--images', type=Path, default=Path('/tmp/gbunix-m2d-images'))
    p.add_argument('--no-pyboy', action='store_true')
    a = p.parse_args()
    from tests.preempt_sources import compile_all
    images = compile_all(a.sdcc, cache=a.images)
    # Cooperative images: the exact M2c3 benchmark sources, compiled here.
    from c_sdk.sdcc_build import build
    from c_sdk.process_sdk import pack_leader
    from tempfile import TemporaryDirectory
    coop = {}
    with TemporaryDirectory() as td:
        for name, (leader, text) in B3.SRC.items():
            key = hashlib.sha256(text.encode()).hexdigest()[:16]
            cached = a.images / f'm2c3-{name}-{key}.gbx'
            if not cached.exists():
                f = Path(td) / (name + '.c')
                f.write_text(text)
                b = build(f, a.sdcc)
                cached.write_bytes(pack_leader(b) if leader else b)
            coop[name] = cached.read_bytes()
    report = {'note': __doc__.split('\n\n')[2].replace('\n', ' '),
              'image_sha256': {n: hashlib.sha256(d).hexdigest() for n, d in {**coop, **images}.items()},
              'image_bytes': {n: len(d) for n, d in {**coop, **images}.items()}}
    for key, tree in (('m2c3', a.base.resolve()), ('m2d', ROOT)):
        if a.no_pyboy:
            B3.frames = lambda tree, sram, names: {}
        report[key] = B3.side(tree, coop)
        report[key]['rom_sha256'] = hashlib.sha256((tree / ('dist/gbunix-'+_TV+'.gbc')).read_bytes()).hexdigest()
        report[key]['layout'] = json.loads((tree / 'dist/KERNEL-LAYOUT.json').read_text())
        report[key]['fixed_wram_table_bytes'] = json.loads((tree / 'dist/PROCESS-LAYOUT.json').read_text())['fixed_wram_table_bytes']
        a.out.write_text(json.dumps(report, indent=1) + '\n')
        print(key, 'done', flush=True)
    use(ROOT)
    report['m2d_preemptive'] = {}
    for name in ('pmix', 'pnap'):
        for period in PERIODS:
            r = preempt_run(images, name, period)
            report['m2d_preemptive']['%s_%d' % (name, period)] = r
            a.out.write_text(json.dumps(report, indent=1) + '\n')
            print(name, period, {k: r[k] for k in ('instructions', 'ticks', 'dispatches', 'kicks')},
                  'tick', r['tick'], 'dispatch', r['dispatch'], 'quantum', r['quantum'], 'wake', r['wake_ticks'], flush=True)
    if not a.no_pyboy:
        from tests.test_preemption_pyboy import session
        spin = images['spin']
        report['pyboy_spin'] = {}
        for key, tree in (('m2c3', a.base.resolve()), ('m2d', ROOT)):
            for suffix in ('', '-32k'):
                r = session(tree / ('dist/gbunix-'+_TV), suffix, spin)
                report['pyboy_spin']['%s%s' % (key, suffix or '-128k')] = r
                a.out.write_text(json.dumps(report, indent=1) + '\n')
                print('pyboy', key, suffix, r, flush=True)
                if key == 'm2c3':
                    assert r.get('frozen') and r.get('current_pid') == 2 and r.get('live_pids') == [1, 2], r
                else:
                    assert r.get('passed'), r


if __name__ == '__main__':
    main()
