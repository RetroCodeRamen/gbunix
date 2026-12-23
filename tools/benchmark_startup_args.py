"""M1a startup/argument contract: measured baseline (pre-M1a) vs current cost.

    python -m tools.benchmark_startup_args SDCC BASELINE_DIR [--out JSON]

BASELINE_DIR holds the pre-M1a dist/gbunix-0.7.4.gbc, dist/symbols.txt and
apps/ (the 0.7.4 checkpoint build). The current side is this tree's dist/
and apps/. Counts are SM83 instructions in the tests/test.py harness (not
cycles, not frames). SVBK counts FF70 writes. Nothing here is a timing claim.
"""
from tools.version import VERSION as _TV, BANNER as _TB
import argparse, hashlib, json, re, subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from tests import test as t
from tools.save_tool import import_file
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader, pack_group, unpack
from tests.test_startup_args import OLD_ARGV_START
ROOT = Path(__file__).resolve().parents[1]
SDK = ROOT / 'c_sdk'

LEADER = r'''
#include "process.h"
int main(void){int p=spawn_fg("/usr/bin/sdargs","alpha beta");return p<0?1:waitpid(p);}
'''
PING_ROOT = r'''
#include "process.h"
int main(void){int i;for(i=0;i<64;++i)if(yield())return 1;while(recv()<0)if(yield())return 2;return 0;}
'''
PING_PEER = r'''
#include "process.h"
int main(void){int i;for(i=0;i<64;++i)if(yield())return 1;send(1,1);return 0;}
'''


class Bench(t.CPU):
    def __init__(self, *a):
        super().__init__(*a)
        self.watch = set()
        self.reset()

    def reset(self):
        self.steps = self.svbk = 0
        self.minsp = 0xd000
        self.marks = {}

    def step(self):
        key = (self.pc, self.wbank)
        if key in self.watch and key not in self.marks:
            self.marks[key] = (self.steps, self.svbk)
        self.steps += 1
        super().step()
        if 0xc000 <= self.sp <= 0xd000:
            self.minsp = min(self.minsp, self.sp)

    def write(self, a, v):
        if a & 0xffff == 0xff70:
            self.svbk += 1
        super().write(a, v)

    def measure(self, fn):
        self.reset()
        fn()
        return {'instructions': self.steps, 'svbk_writes': self.svbk, 'stack_bytes': 0xd000 - self.minsp}


def use(rom, symbols):
    t.rom = rom
    t.sym = {n: int(a, 16) for a, n in (l.split() for l in symbols.splitlines())}


def user_main(image, source, compiler, old):
    """Rebuild image to read _gb_user_main from its map, asserting identity."""
    seen = {}
    with TemporaryDirectory() as td:
        if old:
            src = Path(td) / 'startup_old.c'
            src.write_text('#define main gb_user_main\n#include "' + str(source) + '"\n#undef main\n' + OLD_ARGV_START)
            got = build(src, compiler, inspect=lambda d: seen.update(d))
        else:
            got = build(source, compiler, argv=True, inspect=lambda d: seen.update(d))
    assert got == image, 'rebuilt image differs from shipped ' + source.name
    hits = re.findall(r'(?m)^\s*([0-9A-Fa-f]{4,8})\s+_gb_user_main\b', seen['map'])
    assert len(set(hits)) == 1
    return int(hits[0], 16)


def gsh_submit(c, cmd):
    b = cmd.encode()
    c.m[0xc020:0xc020 + len(b) + 1] = b + b'\0'
    c.m[0xc000] = len(b)
    c.pc = t.sym['stdin_submit']
    c.until(t.sym['stdin_poll'], maxsteps=15000000)


def gsh_start(c):
    c.m[0xc020:0xc024] = b'gsh\0'
    c.m[0xc000] = 3
    c.pc = t.sym['key_start']
    c.until(t.sym['stdin_poll'], maxsteps=15000000)


def side(rom, symbols, apps, compiler, old, leader, ping):
    use(rom, symbols)
    main = user_main((apps / 'sdargs').read_bytes(), SDK / 'sdcc' / 'args.c', compiler, old)
    s = Bench().boot().sram
    for name, data in (('leader', leader), ('ping', ping), ('sample', b'one\ntwo\n')):
        s = import_file(s, name, data, 117 if name != 'sample' else 4)
    out = {'sdargs_gb_user_main': hex(main)}

    def startup(c, bank):
        a, b = c.marks.get((0xd000, bank)), c.marks.get((main, bank))
        assert a and b, (c.marks, bank)
        return {'instructions': b[0] - a[0], 'svbk_writes': b[1] - a[1]}

    c = Bench(bytearray(s)).boot()
    c.watch = {(0xd000, 1), (main, 1)}
    r = c.measure(lambda: c.command('sdargs alpha beta'))
    assert 'alpha' in c.text() and 'beta' in c.text(), c.text()
    out['recovery_standalone_sdargs'] = dict(r, startup=startup(c, 1))

    c = Bench(bytearray(s)).boot()
    c.watch = {(0xd000, 2), (main, 2)}
    r = c.measure(lambda: c.command('leader'))
    assert c.m[0xcb6a] == 0, c.m[0xcb6a]  # leader returns sdargs' status
    out['leader_spawn_fg_sdargs'] = dict(r, startup=startup(c, 2))

    c = Bench(bytearray(s)).boot()
    r = c.measure(lambda: c.command('/usr/bin/cat /home/sample'))
    assert 'two' in c.text(), c.text()
    out['recovery_standalone_cat_shell_args'] = r

    c = Bench(bytearray(s)).boot()
    gsh_start(c)
    c.watch = {(0xd000, 2), (main, 2)}
    r = c.measure(lambda: gsh_submit(c, 'sdargs alpha beta'))
    assert 'alpha' in c.text() and 'beta' in c.text(), c.text()
    out['gsh_foreground_sdargs'] = dict(r, startup=startup(c, 2))
    c.watch = set()
    r = c.measure(lambda: gsh_submit(c, 'cat sample'))
    out['gsh_builtin_cat'] = r
    r = c.measure(lambda: gsh_submit(c, '/usr/bin/cat sample'))
    assert 'two' in c.text(), c.text()
    out['gsh_foreground_cat_shell_args'] = r

    c = Bench(bytearray(s)).boot()
    r = c.measure(lambda: c.command('ping'))
    assert c.m[0xcb6a] == 0, c.m[0xcb6a]
    out['prelinked_pair_64_yields_each'] = r
    return out


def layout(text):
    d = json.loads(text)
    return {k: {'emitted_bytes': d[k]['emitted_bytes'], 'free_bytes': d[k]['free_bytes']} for k in ('fixed', 'mapped')}


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('sdcc')
    p.add_argument('baseline', type=Path)
    p.add_argument('--out', type=Path, default=ROOT / 'docs' / 'benchmarks' / 'startup-args-m1a-0.7.4.json')
    a = p.parse_args()
    with TemporaryDirectory() as td:
        d = Path(td)
        def make(name, text):
            q = d / (name + '.c'); q.write_text(text); return build(q, a.sdcc)
        leader = pack_leader(make('leader', LEADER))
        ping = pack_group(unpack(make('pingroot', PING_ROOT)), unpack(make('pingpeer', PING_PEER)))
    base = a.baseline
    brom = (base / ('gbunix-'+_TV+'.gbc')).read_bytes()
    crom = (ROOT / 'dist' / ('gbunix-'+_TV+'.gbc')).read_bytes()
    report = {
        'schema': 'gbunix-startup-m1a/1',
        'harness': 'tests/test.py instruction harness; instructions, not cycles or frames',
        'rom_sha256': {'baseline': hashlib.sha256(brom).hexdigest(), 'current': hashlib.sha256(crom).hexdigest()},
        'kernel_layout': {'baseline': layout((base / 'KERNEL-LAYOUT.json').read_text()),
                          'current': layout((ROOT / 'dist' / 'KERNEL-LAYOUT.json').read_text())},
        'service_bank': {k: {f: json.loads(v.read_text())[f] for f in ('emitted_bytes', 'free_bytes')}
                         for k, v in (('baseline', base / 'SERVICE-LAYOUT.json'), ('current', ROOT / 'dist' / 'SERVICE-LAYOUT.json'))},
        'apps_changed': {n.name: {'baseline_bytes': len((base / 'apps' / n.name).read_bytes()), 'current_bytes': len(n.read_bytes())}
                         for n in sorted((ROOT / 'apps').iterdir())
                         if (base / 'apps' / n.name).read_bytes() != n.read_bytes()},
        'scenarios': {
            'baseline': side(brom, (base / 'symbols.txt').read_text(), base / 'apps', a.sdcc, True, leader, ping),
            'current': side(crom, (ROOT / 'dist' / 'symbols.txt').read_text(), ROOT / 'apps', a.sdcc, False, leader, ping),
        },
    }
    a.out.write_text(json.dumps(report, indent=1) + '\n')
    print(json.dumps(report['scenarios'], indent=1))


if __name__ == '__main__':
    main()
