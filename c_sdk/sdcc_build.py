#!/usr/bin/env python3
"""SDCC SM83 adapter: independently linked, relocatable GBX5 images.

The SDK startup module (sdcc/crt0.s) is linked first at D000, so the image
entry is offset 0. Code and data are linked contiguously from D000; the
zero-filled data tail is not stored on disk but is part of the image's memory
length. Relocation records come from the objects' own ASxxxx relocation
entries (c_sdk/rellink.py) after the object-level link has been proven
byte-identical to ASlink's output. No heap. --argv adds main(argc, argv).
"""
from pathlib import Path
import argparse, re, shutil, subprocess, tempfile
try:
    from . import rellink, gbx, sdcc_hlcheck
except ImportError:
    import rellink, gbx, sdcc_hlcheck
ROOT = Path(__file__).resolve().parent
BASE = 0xd000
END = 0xe000
DATA_AREAS = ('_DATA', '_BSS', '_INITIALIZED')
FORBIDDEN = ('_GSINIT', '_GSFINAL', '_HOME', '_HEADER', '_BSEG', '_HEAP', '_HRAM')


SPAWN_RETRIES = 8


def run(args, cwd):
    """Run one toolchain step. Retries only when the OS refused to start a
    process (EAGAIN from fork/posix_spawn under a task limit); any other
    failure, including every compiler diagnostic, is raised at once. Output
    bytes do not depend on retries."""
    import sys, time
    for attempt in range(SPAWN_RETRIES + 1):
        try:
            r = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
        except BlockingIOError:
            r = None
        out = (r.stdout + r.stderr) if r else ''
        transient = r is None or (r.returncode and 'Resource temporarily unavailable' in out)
        if not transient or attempt == SPAWN_RETRIES:
            break
        sys.stderr.write('toolchain: process limit, retry %d: %s\n' % (attempt + 1, Path(args[0]).name))
        time.sleep(0.5 * (attempt + 1))
    if r is None:
        raise OSError('could not start ' + str(args[0]))
    sys.stderr.write(out)
    if r.returncode:
        raise subprocess.CalledProcessError(r.returncode, args, r.stdout, r.stderr)
    return r


def map_areas(maptext):
    return {n: (int(a, 16), int(sz, 16)) for n, a, sz in re.findall(
        r'(?m)^\s*(_[A-Za-z][A-Za-z0-9_]*)\s+([0-9A-Fa-f]{4,8})\s+([0-9A-Fa-f]{4,8})(?:\s|$)', maptext)}


class Linked:
    """A packaged link: memory image from ``base`` plus relocation records."""
    def __init__(self, base, memory, payload_len, relocs, areas):
        self.base, self.memory, self.payload_len = base, memory, payload_len
        self.relocs, self.areas = relocs, areas

    def gbx(self, kind=1):
        return gbx.pack(self.memory[:self.payload_len], len(self.memory),
                        [(a - self.base, k, t - self.base + BASE) for a, (k, t) in sorted(self.relocs.items())],
                        kind=kind, reloc=True)


def package(modules, maptext, ihxtext, base=BASE):
    """Turn one reproduced link into a memory image and relocation list.

    The object-level link must equal ASlink's HEX output exactly (raises
    otherwise). The dead _INITIALIZER source is copied to its _INITIALIZED
    destination (with its relocation sites) and dropped.
    """
    res = rellink.link(modules, maptext, ihxtext)
    areas = {n: r for n, r in res.area_ranges.items() if n != rellink.ABS}
    if '_CODE' not in areas or areas['_CODE'][0] != base:
        raise ValueError('_CODE must start at the image base')
    start = res.symbols.get('_gb_start')
    if not start or start[0] != base:
        raise ValueError('crt0 _gb_start must be the first code byte')
    if '_main' not in res.symbols:
        raise ValueError('no _main')
    for name, (addr, size) in areas.items():
        if not size:
            continue
        if name in FORBIDDEN or name.startswith('_CABS') or name.startswith('_DABS'):
            raise ValueError('unsupported startup/data area ' + name)
        # The _INITIALIZER source is dead after packaging (copied to
        # _INITIALIZED below), so only its 16-bit address range matters.
        limit = 0x10000 if name == '_INITIALIZER' else END
        if not base <= addr or addr + size > limit:
            raise ValueError('area outside application bank: ' + name)
    occupied = sorted((a, a + n, k) for k, (a, n) in areas.items() if n)
    for x, y in zip(occupied, occupied[1:]):
        if x[1] > y[0]:
            raise ValueError('overlapping linker areas')
    src, n = areas.get('_INITIALIZER', (0, 0))
    dst, m = areas.get('_INITIALIZED', (0, 0))
    if n != m:
        raise ValueError('initializer length mismatch')
    live = [(a, b, k) for a, b, k in occupied if k != '_INITIALIZER']
    end = max(b for a, b, k in live)
    if n and src < end:
        raise ValueError('initializer source must follow the live image')
    mem = bytearray(end - base)
    for addr, value in res.image.items():
        if src <= addr < src + n:
            continue
        if not any(a <= addr < b and k not in DATA_AREAS for a, b, k in live):
            raise ValueError('linked byte outside code areas at %#x' % addr)
        mem[addr - base] = value
    for i in range(n):
        if src + i not in res.image:
            raise ValueError('missing initializer bytes')
        mem[dst - base + i] = res.image[src + i]
    relocs = {}
    for site, (kind, target) in res.relocs.items():
        if src <= site < src + n:
            site = site - src + dst
        if not base <= site < end:
            raise ValueError('relocation site outside image')
        if not base <= target <= end:
            raise ValueError('relocation target %#x outside image' % target)
        relocs[site] = (kind, target)
    stored = len(bytes(mem).rstrip(b'\0'))
    for site, (kind, _) in relocs.items():
        stored = max(stored, site - base + (2 if kind == rellink.W else 1))
    return Linked(base, bytes(mem), max(stored, 1), relocs, areas)


class MiscompileError(ValueError):
    """SDCC emitted code with a known code-generation defect."""


_HL_CHECKED = {}


def check_unit(flags, source, cwd, cache=False):
    """Compile one unit again without the peephole pass and refuse code
    showing the SDCC 4.6.2 dead-HL clobber (c_sdk/sdcc_hlcheck.py). Results
    for library units are cached per process (cache=True); an application
    unit is always rechecked, since its text can include other files."""
    source = Path(source)
    key = (tuple(flags), str(source), source.read_bytes())
    if not cache or key not in _HL_CHECKED:
        out = Path(cwd) / (source.stem + '.nopeep.asm')
        run(flags + ['--no-peep', '-S', str(source), '-o', str(out)], cwd)
        _HL_CHECKED[key] = sdcc_hlcheck.scan(out.read_text())
        out.unlink()
    found = _HL_CHECKED[key]
    if found:
        fn, line, d, c = found[0]
        raise MiscompileError(
            '%s: SDCC code-generation defect in %s: HL computed by "%s" is overwritten by "%s" '
            'before use (unoptimised assembly line %d). Hoist the conditional or call argument '
            'into a local variable. See c_sdk/sdcc_hlcheck.py.' % (source.name, fn, d, c, line))


class Toolchain:
    """One compiled program: objects plus the ability to link at any base."""
    def __init__(self, directory, compiler, flags):
        self.p, self.exe, self.flags = directory, compiler, flags
        self.objects = []

    def run(self, args):
        run(args, self.p)

    def modules(self):
        mods = {}
        for obj in [*self.objects, *self.libobjs]:
            m = rellink.parse_rel((self.p / obj).read_text(), obj)
            if m.name in mods:
                raise ValueError('duplicate module ' + m.name)
            mods[m.name] = m
        # Library members are named by file in the map; module names match stems.
        for obj in self.libobjs:
            stem = obj[:-4]
            if stem not in mods:
                raise ValueError('library member %s has a different module name' % obj)
        return mods

    def link(self, code_loc, data_loc, stem='app'):
        out = self.p / (stem + '.ihx')
        self.run(self.flags + ['--no-std-crt0', '--code-loc', hex(code_loc), '--data-loc', hex(data_loc),
                               '--out-fmt-ihx', *self.objects, 'gb.lib', '-o', str(out)])
        return out.read_text(), out.with_suffix('.map').read_text()

    def package_at(self, code_loc, data_loc, stem='app'):
        ihx, mt = self.link(code_loc, data_loc, stem)
        return package(self.modules(), mt, ihx, code_loc), mt, ihx


def build(source, compiler, argv=False, inspect=None, kind=1):
    """Return the packed GBX5. If inspect is given it is called once, after
    the packaged image is complete, with the build directory, final map,
    final IHX text, the Linked package and helpers to link the same objects
    at other bases. The hook is measurement-only."""
    exe = shutil.which(compiler)
    if not exe:
        raise SystemExit('SDCC not found. Install SDCC with SM83 support and retry.')
    source = Path(source).resolve()
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        if argv:
            wrapper = p / 'startup.c'
            wrapper.write_text('#define main gb_user_main\n#include "' + str(source).replace('\\', '/') +
                               '"\n#undef main\n#include "argv_start.h"\n')
            source = wrapper
        flags = [exe, '-msm83', '--sdcccall', '0', '--nostdlib', '--no-std-crt0', '-I' + str(ROOT / 'sdcc')]
        inc = Path(exe).resolve().parent.parent / 'include'
        if (inc / 'stdarg.h').exists():
            flags += ['-I' + str(inc)]
        tc = Toolchain(p, exe, flags)
        asm = Path(exe).resolve().with_name('sdasgb')
        if not asm.exists():
            raise ValueError('SDCC sdasgb required')
        shutil.copy(ROOT / 'sdcc' / 'crt0.s', p / 'crt0.s')
        tc.run([str(asm), '-g', '-o', 'crt0.rel', 'crt0.s'])
        tc.run(flags + ['-c', str(source), '-o', 'app.rel'])
        check_unit(flags, source, p)
        tc.objects = ['crt0.rel', 'app.rel']
        lib = []
        for unit in sorted((ROOT / 'sdcc' / 'lib').glob('*.c')):
            obj = unit.stem + '.rel'
            tc.run(flags + ['-c', str(unit), '-o', obj])
            check_unit(flags, unit, p, cache=True)
            lib.append(obj)
        tc.libobjs = lib
        ar = Path(exe).resolve().with_name('sdar')
        if not ar.exists():
            ar = shutil.which('sdar')
        if not ar:
            raise ValueError('SDCC sdar required')
        tc.run([str(ar), '-rc', 'gb.lib', *lib])
        # Probe: data out of the arena (never packaged) to find the code end.
        probe = map_areas(tc.link(BASE, END)[1])
        code_end = max(a + n for k, (a, n) in probe.items() if n and k not in DATA_AREAS + ('_INITIALIZER',))
        if not BASE < code_end < END:
            raise ValueError('code exceeds application bank: %d bytes' % (code_end - BASE))
        linked, mt, ihx = tc.package_at(BASE, code_end)
        result = linked.gbx(kind)
        if inspect is not None:
            def relink(code_loc, data_loc, stem):
                return tc.link(code_loc, data_loc, stem)

            def image_at(base, stem='at'):
                """Independent ASlink link of the same objects at base."""
                return tc.package_at(base, code_end - BASE + base, stem)[0]
            inspect(dict(directory=p, map=mt, ihx=ihx, data_base=code_end, relink=relink, argv=argv,
                         source=source, linked=linked, image_at=image_at, modules=tc.modules))
        return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--sdcc', default='sdcc')
    p.add_argument('--argv', action='store_true')
    a = p.parse_args()
    a.output.write_bytes(build(a.source, a.sdcc, a.argv))
    print(a.output)


if __name__ == '__main__':
    main()
