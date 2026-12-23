"""V11 M1b process table: measured M1a baseline vs current cost.

    python -m tools.benchmark_m1b SDCC BASELINE_DIR [--out JSON]

BASELINE_DIR is a `git archive dd3d0fb` (M1a) tree with its kernel built
(`python -m kernel.build`), so it holds dist/gbunix-0.7.4.gbc, dist/symbols.txt
and dist/KERNEL-LAYOUT.json. The current side is this tree.

Every workload is compiled once, with this tree's SDK, from sources that use
only ABI slots present in both kernels. The identical images then run on both
ROMs. Counts are SM83 instructions in the tests/test.py harness (not cycles).
Kernel = instructions with PC below 0x8000. Context traffic = bytes read or
written in WRAM bank 6. SVBK = writes to FF70. Frames are real PyBoy CGB
frames at 1-frame resolution.
"""
from tools.version import VERSION as _TV, BANNER as _TB
import argparse, json, shutil
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from tests import test as t
from tools.save_tool import import_file
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
ROOT = Path(__file__).resolve().parents[1]

COMMON = '#include "process.h"\n#include "gbunix.h"\n'
SRC = {
    # Leader plus two workers yielding in a ring (three resident processes).
    'ring': (True, COMMON + r'''
int main(void){int p[2],i,s=0;
 p[0]=spawn("/usr/bin/bw");p[1]=spawn("/usr/bin/bw");
 if(p[0]<0||p[1]<0)return 1;
 for(i=0;i<32;++i)if(yield())return 2;
 for(i=0;i<2;++i)s+=waitpid(p[i]);
 if(s!=14)return 3;gb_puts("ringok");return 0;}
'''),
    'bw': (False, COMMON + r'''
int main(void){int i;for(i=0;i<32;++i)if(yield())return 9;return 7;}
'''),
    # Spawn/collect cycles of a trivial child.
    'cycle': (True, COMMON + r'''
int main(void){int i,p;for(i=0;i<8;++i){p=spawn("/usr/bin/bz");if(p<0||waitpid(p))return 1;}gb_puts("cycleok");return 0;}
'''),
    'bz': (False, COMMON + 'int main(void){return 0;}\n'),
    # A sleeper beside a waiting leader: HALT idle path and ISR sleep scan.
    'nap': (True, COMMON + r'''
int main(void){int p=spawn("/usr/bin/bs");if(p<0||waitpid(p)!=5)return 1;gb_puts("napok");return 0;}
'''),
    'bs': (False, COMMON + 'int main(void){if(sleep_ticks(4))return 9;return 5;}\n'),
}


class Bench(t.CPU):
    def __init__(self, *a):
        super().__init__(*a)
        self.reset()

    def reset(self):
        self.steps = self.kernel = self.svbk = self.ctx = 0
        self.yields = 0
        self.minsp = 0xd000
        self.isr = None
        self.in_yield = None
        self.yield_cost = []

    def step(self):
        if self.in_yield is not None and 0xd000 <= self.pc < 0xe000:
            self.yield_cost.append(self.steps - self.in_yield)
            self.in_yield = None
        if self.pc == t.sym['proc_yield']:
            self.yields += 1
            self.in_yield = self.steps
            if self.isr is None and self.yields == 4:
                self.isr = self.timer_isr()
        self.steps += 1
        if self.pc < 0x8000:
            self.kernel += 1
        super().step()
        if 0xc000 <= self.sp <= 0xd000:
            self.minsp = min(self.minsp, self.sp)

    def timer_isr(self):
        """Instructions for one timer IRQ taken here, on a copy of the machine."""
        d = deepcopy(self)
        d.__class__ = t.CPU
        pc = d.pc
        d.push(pc)
        d.pc = 0x50
        n = 0
        while d.pc != pc:
            t.CPU.step(d)
            n += 1
        return n

    def read(self, a):
        if 0xd000 <= a < 0xe000 and self.wbank == 6:
            self.ctx += 1
        return super().read(a)

    def write(self, a, v):
        if a & 0xffff == 0xff70:
            self.svbk += 1
        if 0xd000 <= a < 0xe000 and self.wbank == 6:
            self.ctx += 1
        super().write(a, v)

    def measure(self, fn):
        self.reset()
        fn()
        return {'instructions': self.steps, 'kernel_instructions': self.kernel,
                'svbk_writes': self.svbk, 'context_bank_bytes': self.ctx,
                'proc_yield_calls': self.yields, 'stack_bytes': 0xd000 - self.minsp,
                'timer_isr_instructions_at_4th_yield': self.isr,
                # proc_yield entry to the next user instruction (any process).
                'yield_round_trip': {'count': len(self.yield_cost),
                                     'mean': round(sum(self.yield_cost) / len(self.yield_cost), 1) if self.yield_cost else None,
                                     'min': min(self.yield_cost, default=None), 'max': max(self.yield_cost, default=None)}}


def use(tree):
    t.rom = (tree / ('dist/gbunix-'+_TV+'.gbc')).read_bytes()
    t.sym = {n: int(a, 16) for a, n in (l.split() for l in (tree / 'dist/symbols.txt').read_text().splitlines())}


def idle_isr():
    """Timer IRQ at the idle persistent-shell prompt (root only)."""
    c = t.CPU().boot()
    pc = c.pc
    c.push(pc)
    c.pc = 0x50
    n = 0
    while c.pc != pc:
        c.step()
        n += 1
    return n


def frames(tree, sram):
    from pyboy import PyBoy
    from tools.capture_screenshots import tiles, type_command, shell_has, boot_recovery
    out = {}
    with TemporaryDirectory() as td:
        rom = Path(td) / 'b.gbc'
        shutil.copyfile(tree / ('dist/gbunix-'+_TV+'.gbc'), rom)
        Path(str(rom) + '.ram').write_bytes(sram)
        g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
        try:
            g.set_emulation_speed(0)
            n = 0
            while b'G-Shell ready.' not in tiles(g):
                g.tick(1, False)
                n += 1
                assert n < 3000
            out['boot_to_gsh_prompt'] = n
            g.stop(save=False)
            # spawn() is root-only, so each leader runs from ROM recovery,
            # where it is the session root (as in the instruction harness).
            g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
            g.set_emulation_speed(0)
            boot_recovery(g)
            g.tick(30, False)

            def timed(cmd):
                # Type the line, then count frames from the START press.
                import tools.capture_screenshots as cs
                real = cs.tap
                cs.tap = lambda gg, name: gg.button(name, 8) if name == 'start' else real(gg, name)
                try:
                    type_command(g, cmd)
                finally:
                    cs.tap = real
                k = 0
                while not shell_has(g, cmd + 'ok'):
                    g.tick(1, False)
                    k += 1
                    assert k < 6000, (cmd, tiles(g))
                return k
            for w in ('ring', 'cycle', 'nap'):
                out[w + '_frames_start_to_output'] = timed(w)
                g.tick(30, False)
        finally:
            g.stop(save=False)
    return out


def side(tree, images):
    use(tree)
    s = Bench().boot().sram
    for name, data in images.items():
        s = import_file(s, name, data, 117)
    out = {'idle_prompt_timer_isr_instructions': idle_isr()}
    for name in ('ring', 'cycle', 'nap'):
        c = Bench(bytearray(s)).boot()
        r = c.measure(lambda: c.command(name))
        assert c.text() == name + 'ok', (name, c.text())
        out[name] = r
    out['frames'] = frames(tree, bytes(s))
    lay = json.loads((tree / 'dist/KERNEL-LAYOUT.json').read_text())
    out['rom'] = {k: {'used': v['emitted_bytes'], 'free': v['free_bytes']} for k, v in lay.items()
                  if isinstance(v, dict) and 'free_bytes' in v}
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument('sdcc')
    p.add_argument('baseline', type=Path)
    p.add_argument('--out', type=Path, default=ROOT / 'docs/benchmarks/m1b-process-table.json')
    a = p.parse_args()
    images = {}
    with TemporaryDirectory() as td:
        for name, (leader, text) in SRC.items():
            f = Path(td) / (name + '.c')
            f.write_text(text)
            b = build(f, a.sdcc)
            images[name] = pack_leader(b) if leader else b
    report = {'note': __doc__.split('\n\n')[2].replace('\n', ' '),
              'baseline_m1a': side(a.baseline.resolve(), images),
              'current_m1b': side(ROOT, images)}
    a.out.write_text(json.dumps(report, indent=1) + '\n')
    for k in ('baseline_m1a', 'current_m1b'):
        r = report[k]
        print(k, 'idleISR', r['idle_prompt_timer_isr_instructions'],
              {w: (r[w]['instructions'], r[w]['kernel_instructions'], r[w]['context_bank_bytes'], r[w]['svbk_writes'], r[w]['proc_yield_calls'], r[w]['stack_bytes'], r[w]['timer_isr_instructions_at_4th_yield'], r[w]['yield_round_trip']) for w in ('ring', 'cycle', 'nap')},
              r['frames'], r['rom'])


if __name__ == '__main__':
    main()
