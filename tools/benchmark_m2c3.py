"""M2c3 pinned contexts vs M2c2 packed contexts and M2b, same images.

    python -m tools.benchmark_m2c3 SDCC M2B_TREE M2C2_TREE [--out JSON]

Each *_TREE is a built tree (dist/gbunix-0.7.4.gbc, dist/symbols.txt,
dist/KERNEL-LAYOUT.json) whose kernel sources match the named commit. Every
workload is compiled once with this tree's SDK and the identical GBX5 images
run on every ROM. Counts are SM83 instructions in the tests/test.py harness
(not cycles); frames are real PyBoy CGB frames at 1-frame resolution.

Per-operation spans, delimited by labels present in all three kernels:
  save       save_state_kept -> first context_copy (bank-6 select, any
             resize/compaction, SP mirror, stack copy and checksum)
  restore    stack_restore -> restore_fds (bounds, header, copy, checksum)
  select     schedule_audited (M2b: schedule_after) -> switch_to
  dispatch   yield_save -> proc_resume (whole save + audit + select + restore);
             excluding_save_restore subtracts that switch's save/restore spans
Each span records instructions, bank-6 bytes read/written, stack-pool bytes
written and FF70 writes. `nine` holds every descriptor: a root leader plus
eight workers alternating shallow (bw) and deep (bd, ~150-byte frame).
"""
from tools.version import VERSION as _TV, BANNER as _TB
import argparse, hashlib, json, shutil, subprocess, time
from pathlib import Path
from tempfile import TemporaryDirectory
from tests import test as t
from tools.benchmark_m1b import SRC as M1B_SRC, COMMON, Bench, use, idle_isr
from tools.save_tool import import_file
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
ROOT = Path(__file__).resolve().parents[1]

SRC = dict(M1B_SRC)
SRC['nine'] = (True, COMMON + r'''
/* Static table. The stack-local version stopped after six spawns on M2b,
   M2c2 and M2c3: an SDCC 4.6.2 miscompile of p[i]=spawn(cond?a:b), root-
   caused in M2d (docs/M2D-PREEMPTION.md) and now refused at build time. */
static int p[8],i,s;
int main(void){
 for(i=0;i<8;++i){p[i]=spawn((i&1)?"/usr/bin/bd":"/usr/bin/bw");if(p[i]<0)return 1;}
 for(i=0;i<32;++i)if(yield())return 2;
 for(i=0;i<8;++i)s+=waitpid(p[i]);
 if(s!=4*7+4*6)return 3;gb_puts("nineok");return 0;}
''')
SRC['bd'] = (False, COMMON + r'''
static int deep(int n){volatile char b[150];int i;for(i=0;i<150;i+=30)b[i]=n;
 if(yield())return -1;return b[0]+b[120]-n;}
int main(void){int i;for(i=0;i<32;++i)if(deep(i)!=i)return 9;return 6;}
''')
WORKLOADS = ('ring', 'cycle', 'nap', 'nine')


def stats(v):
    return {'count': len(v), 'min': min(v), 'mean': round(sum(v) / len(v), 1), 'max': max(v)} if v else {'count': 0}


class OpBench(Bench):
    pool = (0, 0)
    starts = ends = aborts = {}

    def reset(self):
        super().reset()
        self.open = {}
        self.spans = {k: {'instructions': [], 'bank6_bytes': [], 'pool_writes': [], 'svbk': []}
                      for k in ('save', 'restore', 'select', 'dispatch')}
        self.pool_w = 0
        self.live = []
        self.noncopy = []

    def labels(self):
        s = t.sym
        sel = s.get('schedule_audited', s.get('schedule_after'))
        self.starts = {s['save_state_kept']: 'save', s['stack_restore']: 'restore', sel: 'select',
                       s['yield_save']: 'dispatch'}
        self.ends = {s['context_copy']: ('save',), s['restore_fds']: ('restore',), s['switch_to']: ('select',),
                     s['proc_resume']: ('dispatch',)}
        self.aborts = {s['schedule_idle']: ('select', 'dispatch'), s['proc_new']: ('dispatch',)}
        lay = json.loads(self.layout)
        base = int(lay['bank6']['stacks'], 16)
        self.pool = (base, base + lay.get('stack_pool_bytes', 256 * lay['descriptors']))

    def step(self):
        pc = self.pc
        for k in self.ends.get(pc, ()):
            if k in self.open:
                st, ctx, pw, sv = self.open.pop(k)
                sp = self.spans[k]
                sp['instructions'].append(self.steps - st)
                sp['bank6_bytes'].append(self.ctx - ctx)
                sp['pool_writes'].append(self.pool_w - pw)
                sp['svbk'].append(self.svbk - sv)
                if k == 'dispatch':
                    # Everything in the dispatch except this switch's own save
                    # and restore copies: preflight, guard, audit, selection,
                    # FD/CWD restore and mapper writes.
                    ns, nr = self.dmark
                    copy = sum(self.spans['save']['instructions'][ns:]) + sum(self.spans['restore']['instructions'][nr:])
                    self.noncopy.append(self.steps - st - copy)
        for k in self.aborts.get(pc, ()):
            self.open.pop(k, None)
        k = self.starts.get(pc)
        if k and k not in self.open:
            self.open[k] = (self.steps, self.ctx, self.pool_w, self.svbk)
            if k == 'save':
                self.live.append(256 - self.r[0])  # B = saved SP low
            if k == 'dispatch':
                self.dmark = (len(self.spans['save']['instructions']), len(self.spans['restore']['instructions']))
        super().step()

    def write(self, a, v):
        if self.wbank == 6 and self.pool[0] <= a < self.pool[1]:
            self.pool_w += 1
        super().write(a, v)

    def measure(self, fn):
        r = super().measure(fn)
        r['ops'] = {k: {m: stats(v) for m, v in sp.items()} for k, sp in self.spans.items()}
        r['ops']['save']['live_stack_bytes'] = stats(self.live)
        r['ops']['dispatch']['excluding_save_restore'] = stats(self.noncopy)
        return r


def frames(tree, sram, names):
    from pyboy import PyBoy
    from tools.capture_screenshots import tiles, type_command, shell_has, boot_recovery
    import tools.capture_screenshots as cs
    out = {}
    with TemporaryDirectory() as td:
        rom = Path(td) / 'b.gbc'
        shutil.copyfile(tree / ('dist/gbunix-'+_TV+'.gbc'), rom)
        Path(str(rom) + '.ram').write_bytes(sram)
        g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
        try:
            g.set_emulation_speed(0)
            boot_recovery(g)
            g.tick(30, False)
            for cmd in names:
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
                    if k >= 6000:
                        k = None
                        break
                out[cmd + '_frames_start_to_output'] = k
                g.tick(30, False)
        finally:
            g.stop(save=False)
    return out


def side(tree, images):
    use(tree)
    layout = (tree / 'dist/PROCESS-LAYOUT.json').read_text()
    OpBench.layout = layout
    s = OpBench().boot().sram
    for name, data in images.items():
        s = import_file(s, name, data, 117)
    out = {'descriptors': json.loads(layout)['descriptors'],
           'idle_prompt_timer_isr_instructions': idle_isr()}
    ok = []
    for name in WORKLOADS:
        c = OpBench(bytearray(s)).boot()
        c.labels()
        r = c.measure(lambda: c.command(name))
        r['output'] = c.text()
        r['passed'] = c.text() == name + 'ok'
        if r['passed']:
            ok.append(name)
        out[name] = r
    out['frames'] = frames(tree, bytes(s), ok)
    lay = json.loads((tree / 'dist/KERNEL-LAYOUT.json').read_text())
    out['rom'] = {k: {'used': v['emitted_bytes'], 'free': v['free_bytes']} for k, v in lay.items()
                  if isinstance(v, dict) and 'free_bytes' in v}
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument('sdcc')
    p.add_argument('m2b', type=Path)
    p.add_argument('m2c2', type=Path)
    p.add_argument('--out', type=Path, default=ROOT / 'docs/benchmarks/m2c3-pinned-contexts.json')
    p.add_argument('--images', type=Path, default=Path('/tmp/gbunix-m2c3-images'))
    a = p.parse_args()
    images = {}
    # Compiled images are cached (keyed by source text) so a rerun after a
    # transient failure needs no compiler; every ROM gets the same bytes.
    a.images.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as td:
        for name, (leader, text) in SRC.items():
            key = hashlib.sha256(text.encode()).hexdigest()[:16]
            cached = a.images / f'{name}-{key}.gbx'
            if not cached.exists():
                f = Path(td) / (name + '.c')
                f.write_text(text)
                for attempt in range(3):
                    try:
                        b = build(f, a.sdcc)
                        break
                    except subprocess.CalledProcessError:
                        if attempt == 2:
                            raise
                        time.sleep(5)
                cached.write_bytes(pack_leader(b) if leader else b)
            images[name] = cached.read_bytes()
    report_images = {n: hashlib.sha256(d).hexdigest() for n, d in images.items()}
    report = {'note': ' '.join(__doc__.split('\n\n')[1:3]).replace('\n', ' '), 'image_sha256': report_images}
    for key, tree in (('m2b', a.m2b.resolve()), ('m2c2_packed', a.m2c2.resolve()), ('m2c3_pinned', ROOT)):
        report[key] = side(tree, images)
        a.out.write_text(json.dumps(report, indent=1) + '\n')
        r = report[key]
        print(key, {w: (r[w]['passed'], r[w]['instructions'], r[w]['yield_round_trip'],
                        {k: v['instructions'] for k, v in r[w]['ops'].items()}) for w in WORKLOADS},
              r['frames'], r['rom'], flush=True)


if __name__ == '__main__':
    main()
