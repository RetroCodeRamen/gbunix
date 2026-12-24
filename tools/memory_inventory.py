#!/usr/bin/env python3
"""V11 M0: measured executable footprint inventory and resident-allocation simulation.

Rebuilds every factory executable with the real project toolchains, checks the
result is byte-identical to the committed apps/ image and the ROM manifest, and
reports, per executable:

* disk length (GBX file and payload) separately from runtime reservation;
* SDCC linker areas from the actual final ASlink map: startup bridge, code,
  initialized data (RAM copy), initializer shadow, uninitialized data/BSS,
  high water and zero tail that is not stored on disk;
* host C-subset / hand-assembled images from the emitter's own label and
  fixup tables (code, initialized data, zero data stored on disk, heap API);
* absolute relocation counts: SDCC by differentially relinking the same
  objects at shifted bases (never by opcode scanning); emitters from their
  symbolic fixup list; plus fixed-address literals the linker cannot relocate
  (startup bridge D010/D020/D030, kernel WRAM, syscall gate) counted in the
  compiler-emitted assembly of each linked module.

Values that the toolchain does not determine (dynamic stack depth, bump-heap
demand, hand-assembled code/data split) are reported as null with a reason,
never guessed. The simulation section models resident extent allocation with
explicitly stated assumptions; it is arithmetic over measured sizes, not a
timing or hardware measurement.

Usage: python -m tools.memory_inventory --sdcc /path/to/sdcc [--out file.json]
"""
from pathlib import Path
from collections import Counter
import argparse, contextlib, hashlib, json, math, random, re, sys, tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'c_sdk'))

ARENA = 0xD000
ARENA_END = 0xE000
BANK_BYTES = 4096
CODE_LOC = 0xD040
BRIDGE_BYTES = CODE_LOC - ARENA
# Byte ranges written by c_sdk/sdcc_build.link_image inside D000-D03F.
BRIDGE_USED = ((0x00, 0x05), (0x10, 0x1b), (0x20, 0x29), (0x30, 0x3e))
GBX_HEADER = 8
DATA_AREAS = ('_DATA', '_BSS', '_INITIALIZED')
V11_PAGE_PAYLOAD = 504
V11_PAGE_RAW = 512
# Proposed V11 data-page pools (ARCHITECTURE-V11.md section 3). Design
# candidates, not an implemented filesystem: used only for arithmetic.
V11_POOL_PAGES = {'8KiB': 10, '32KiB': 56, '64KiB': 118, '128KiB': 244}
SHIFTS = (0x10, 0x100)

# ---------------------------------------------------------------- recipes
# Mirrors c_sdk/build_sdcc_apps.py, tools/build_hwtest.py, c_sdk/build_apps.py,
# c_sdk/app_sdk.examples, c_sdk/banked_sdk.demo and banked_cc. Coverage and
# byte identity are verified at run time against apps/ and ROM-MANIFEST.json.
SDCC_PLAIN = {
    'sdhello': 'sdcc/hello.c', 'sddata': 'sdcc/initialized.c', 'termdemo': 'sdcc/termdemo.c',
    'sdstream': 'sdcc/streamtest.c', 'sdfmt': 'sdcc/formattest.c',
    'recovery': 'sdcc/recovery.c', 'desk': 'sdcc/desk.c', 'files': 'sdcc/files.c',
    'fileview': 'sdcc/fileview.c', 'fileops': 'sdcc/fileops.c', 'filecopy': 'sdcc/filecopy.c',
    'guidemo': 'sdcc/guidemo.c', 'paint': 'sdcc/paint.c', 'sort': 'sdcc/sort.c', 'sh': 'sdcc/sh.c',
    'ls': 'sdcc/ls.c', 'pwd': 'sdcc/pwd.c', 'cat': 'sdcc/cat.c', 'echo': 'sdcc/echo.c',
    'gsh': 'sdcc/gsh.c', 'gbtop': 'sdcc/gbtop.c', 'topworker': 'sdcc/gbtop_worker.c',
    'diagdisk': 'sdcc/diagdisk.c', 'diagpeer': 'sdcc/diagpeer.c', 'diagfs': 'sdcc/diagfs.c',
    'diagsram': 'sdcc/diagsram.c', 'hwtest': 'sdcc/hwtest.c', 'storcheck': 'sdcc/storcheck.c',
    'tracepool': 'sdcc/tracepool.c', 'procdemo': 'sdcc/procdemo.c',
    'notes': 'sdcc/notes.c', 'notesmenu': 'sdcc/notesmenu.c', 'pg': 'sdcc/pg.c',
    'reboot': 'sdcc/reboot.c', 'shutdown': 'sdcc/shutdown.c',
}
SDCC_ARGV = {
    'sdargs': 'sdcc/args.c', 'sdcp': 'sdcc/copy.c', 'sdwc': 'ports/wc.c', 'sdcmp': 'ports/cmp.c',
    'sum': 'sdcc/ports/sum.c', 'edit': 'sdcc/edit.c', 'sduniq': 'ports/uniq.c', 'install': 'sdcc/install.c',
}
LEADERS = {'gbtop', 'gsh', 'sh', 'desk', 'files', 'hwtest', 'storcheck', 'procdemo'}
SDCC_GROUP = {}
CC_SUBSET = {p.stem: p for p in sorted([*(ROOT / 'c_sdk' / 'examples').glob('*.c'),
                                         *(ROOT / 'c_sdk' / 'ports').glob('*.c')])}
CC_BANKED = {'cbank': ('banked_examples/main.c', 'banked_examples/second.c', 'banked_examples/third.c')}
ASM_EXAMPLES = ('hello', 'args', 'filedemo', 'allocdemo', 'bigdemo', 'bankdemo')
ASM_BANKED = ('fardemo',)
HOOKS = ('upper.gbh',)

# PROCESS-MEMORY-REVIEW.md section 6 audit categories (plus v0.7.4 additions).
CATEGORY = {}
for _cat, _names in {
    'shell-supervision': 'gsh sh recovery gbtop reboot shutdown',
    'desktop-editing': 'desk files fileview edit notes notesmenu paint fileops filecopy guidemo',
    'text-file-stream': 'basename capture cat cmp dirname grep head ls pg pwd sdcp sdcmp sduniq sdwc sort strings sum tail uniq wc',
    'small-startup': 'args chello echo false hello sdargs sddata sdhello true',
    'alloc-code-ipc': 'allocdemo bankdemo bigdemo cbank fardemo procdemo topworker',
    'io-runtime': 'cblock cfile filedemo fmtdemo readline sdfmt sdstream streamdemo termdemo',
    'diagnostics-install': 'diagdisk diagfs diagpeer diagsram hwtest install storcheck tracepool',
    'hook': 'upper.gbh',
}.items():
    for _n in _names.split():
        CATEGORY[_n] = _cat


def recipe_names():
    names = [*SDCC_PLAIN, *SDCC_ARGV, *SDCC_GROUP, *CC_SUBSET, *CC_BANKED, *ASM_EXAMPLES, *ASM_BANKED]
    dup = [n for n, c in Counter(names).items() if c > 1]
    if dup:
        raise ValueError('duplicate recipe names: ' + ', '.join(dup))
    return names


# ---------------------------------------------------------------- parsers
class MapError(ValueError):
    pass


_AREA = re.compile(r'^(_[A-Za-z0-9_]+)\s+([0-9A-Fa-f]{8})\s+([0-9A-Fa-f]{8})\s+=\s+(\d+)\.\s+bytes\s+\(([A-Z,]+)\)\s*$')
_SYM_LEN = re.compile(r'^\s+([0-9A-Fa-f]{8})\s+([ls])__([A-Za-z0-9_]+)\s*$')


def parse_map(text):
    """Parse an ASlink (SDLD) map: area table, area length symbols, linked modules.

    Fails closed on anything inconsistent: no linker banner, malformed area
    rows, hex/decimal size mismatch, duplicate areas, l__/s__ symbols that
    contradict the area table, address overflow, or a missing _CODE area."""
    if not text.lstrip().startswith('ASxxxx Linker'):
        raise MapError('not an ASlink map')
    areas, syms, modules, libraries = {}, {}, [], []
    section = None
    in_area_table = False
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith('Area') and 'Addr' in line:
            in_area_table = True
            continue
        if line.startswith('Files Linked'):
            section = 'files'; continue
        if line.startswith('Libraries Linked'):
            section = 'libs'; continue
        if line.startswith('User Base Address') or line.startswith('ASxxxx Linker'):
            section = None
        if section in ('files', 'libs'):
            m = re.match(r'^(\S+)\s+\[\s*(\S+)\s*\]$', line)
            if m:
                (modules if section == 'files' else libraries).append((m[1], m[2]))
            elif line.strip():
                raise MapError('malformed linked-module row: ' + line.strip())
            continue
        if in_area_table and line.startswith('_'):
            m = _AREA.match(line)
            if not m:
                raise MapError('malformed area row: ' + line.strip())
            name, addr, size, dec = m[1], int(m[2], 16), int(m[3], 16), int(m[4])
            if size != dec:
                raise MapError(f'area {name} hex size {size} != decimal {dec}')
            if addr + size > 0x10000:
                raise MapError(f'area {name} overflows the 16-bit address space')
            if name in areas:
                raise MapError('duplicate area ' + name)
            areas[name] = (addr, size)
            in_area_table = False
            continue
        m = _SYM_LEN.match(line)
        if m:
            key = (m[2], '_' + m[3])
            value = int(m[1], 16)
            if key in syms and syms[key] != value:
                raise MapError('conflicting symbol ' + m[2] + '__' + m[3])
            syms[key] = value
    if '_CODE' not in areas:
        raise MapError('missing _CODE area')
    for name, (addr, size) in areas.items():
        if ('l', name) in syms and syms[('l', name)] != size:
            raise MapError(f'l_{name} contradicts area size')
        if ('s', name) in syms and size and syms[('s', name)] != addr:
            raise MapError(f's_{name} contradicts area address')
    # Areas absent from the table but sized by symbols are recorded too.
    for (kind, name), value in syms.items():
        if kind == 'l' and name not in areas and value:
            if ('s', name) not in syms:
                raise MapError(f'nonempty area {name} has no start symbol')
            if syms[('s', name)] + value > 0x10000:
                raise MapError(f'symbol-derived area {name} overflows the 16-bit address space')
            areas[name] = (syms[('s', name)], value)
    nonempty = sorted((a, a + s, n) for n, (a, s) in areas.items() if s)
    for x, y in zip(nonempty, nonempty[1:]):
        if x[1] > y[0]:
            raise MapError(f'overlapping areas {x[2]} and {y[2]}')
    if not modules:
        raise MapError('map has no Files Linked section')
    return {'areas': areas, 'modules': modules, 'libraries': libraries}


def parse_ihx(text, with_entry=False):
    """Intel HEX to {address: byte} over the full 16-bit space (no arena check).

    Fails closed on: bad checksum or length, non-hex, data after EOF, missing
    EOF, EOF with length/address, extended (2/4) or start (3/5) records with
    the wrong length or a nonzero address field, a second start record, an
    unknown record type, overlapping bytes and addresses beyond 0xFFFF."""
    data, base, eof, entry = {}, 0, False, None
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        if eof or not line.startswith(':'):
            raise ValueError(f'line {n}: invalid record or data after EOF')
        try:
            raw = bytes.fromhex(line[1:])
        except ValueError:
            raise ValueError(f'line {n}: non-hex record') from None
        if len(raw) < 5 or len(raw) != raw[0] + 5 or sum(raw) & 255:
            raise ValueError(f'line {n}: length/checksum error')
        count, addr, kind, payload = raw[0], int.from_bytes(raw[1:3], 'big'), raw[3], raw[4:-1]
        if kind == 0:
            for i, v in enumerate(payload):
                a = base + addr + i
                if a in data or a > 0xffff:
                    raise ValueError(f'line {n}: overlapping or out-of-range address {a:#x}')
                data[a] = v
        elif kind == 1:
            if count or addr:
                raise ValueError(f'line {n}: malformed EOF record')
            eof = True
        elif kind in (2, 4):
            if count != 2 or addr:
                raise ValueError(f'line {n}: malformed extended address record')
            base = int.from_bytes(payload, 'big') << (4 if kind == 2 else 16)
        elif kind in (3, 5):
            if count != 4 or addr:
                raise ValueError(f'line {n}: malformed start address record')
            if entry is not None:
                raise ValueError(f'line {n}: duplicate start address record')
            entry = ((int.from_bytes(payload[:2], 'big') << 4) + int.from_bytes(payload[2:], 'big')
                     if kind == 3 else int.from_bytes(payload, 'big'))
        else:
            raise ValueError(f'line {n}: unknown record type {kind}')
    if not eof:
        raise ValueError('missing EOF record')
    return (data, entry) if with_entry else data


def classify_relocations(base, shifted, sites=False):
    """Compare one link with links whose every area moved by delta.

    base: {addr: byte}; shifted: {delta: {addr: byte}}. Returns counts of
    16-bit absolute words, low-byte-only and high-byte-only references and
    any unexplained differences. A layout change (different address set)
    is reported, not guessed around."""
    for d, img in shifted.items():
        if {a + d for a in base} != set(img):
            return {'layout_stable': False, 'word': None, 'low_byte': None, 'high_byte': None,
                    'unclassified': None}
    word, low, high, bad = [], [], [], []
    skip = set()
    for x in sorted(base):
        if x in skip:
            continue
        diffs = {d: (img[x + d] - base[x]) & 255 for d, img in shifted.items()}
        if not any(diffs.values()):
            continue
        if x + 1 in base and all(
                ((img[x + d] | img[x + 1 + d] << 8) - (base[x] | base[x + 1] << 8)) & 0xffff == d
                for d, img in shifted.items()):
            word.append(x); skip.add(x + 1); continue
        if all(v == d & 255 for d, v in diffs.items()):
            low.append(x); continue
        if all(v in ((d >> 8) & 255, ((d >> 8) + 1) & 255) for d, v in diffs.items()):
            high.append(x); continue
        bad.append(x)
    out = {'layout_stable': True, 'word': len(word), 'low_byte': len(low), 'high_byte': len(high),
           'unclassified': len(bad), 'unclassified_addresses': [hex(a) for a in bad[:16]]}
    if sites:
        out['sites'] = {'word': word, 'low_byte': low, 'high_byte': high}
    return out


def predict_shift(base, sites, delta):
    """Apply classified relocation sites to base for a new delta.

    Exact for words and low bytes; high-byte-only sites are exact only when
    delta is a multiple of 0x100 (the paired low byte is not known)."""
    if delta & 0xff and sites['high_byte']:
        raise ValueError('high-byte sites need a 0x100-multiple delta for exact prediction')
    img = {a + delta: v for a, v in base.items()}
    for x in sites['word']:
        w = ((base[x] | base[x + 1] << 8) + delta) & 0xffff
        img[x + delta], img[x + 1 + delta] = w & 255, w >> 8
    for x in sites['low_byte']:
        img[x + delta] = (base[x] + delta) & 255
    for x in sites['high_byte']:
        img[x + delta] = (base[x] + (delta >> 8)) & 255
    return img


_LIT = re.compile(r'(?<![\w.])#?0x([0-9A-Fa-f]{4})\b')


def scan_asm_literals(text):
    """Count fixed 16-bit address literals in compiler-emitted assembly lines.

    Classifies operands only; comments and assembler directives other than
    .dw are ignored. These references are NOT linker relocations and would
    need explicit treatment in any relocatable format."""
    counts = Counter()
    for line in text.splitlines():
        code = line.split(';', 1)[0].strip()
        if not code or (code.startswith('.') and not code.startswith('.dw')):
            continue
        for m in _LIT.finditer(code):
            v = int(m[1], 16)
            if ARENA <= v < CODE_LOC:
                counts['bridge'] += 1
            elif CODE_LOC <= v < ARENA_END:
                counts['arena_absolute'] += 1
            elif 0xC000 <= v < ARENA:
                counts['kernel_wram'] += 1
            elif 0x3000 <= v < 0x4000:
                counts['syscall_gate'] += 1
            elif 0xA000 <= v < 0xC000:
                counts['sram'] += 1
            elif 0x8000 <= v < 0xA000:
                counts['vram'] += 1
    return dict(sorted(counts.items()))


def sdcc_footprint(areas, payload_len):
    """Derive the memory footprint from the final SDCC area table.

    payload_len is the GBX payload (file minus 8-byte header)."""
    nonempty = {n: v for n, v in areas.items() if v[1]}
    code = sum(s for n, (a, s) in nonempty.items() if n not in DATA_AREAS and n != '_INITIALIZER')
    init_ram = nonempty.get('_INITIALIZED', (0, 0))[1]
    init_src = nonempty.get('_INITIALIZER', (0, 0))[1]
    bss = sum(nonempty.get(n, (0, 0))[1] for n in ('_DATA', '_BSS'))
    ends = [a + s for a, s in nonempty.values()]
    loaded_ends = [a + s for n, (a, s) in nonempty.items() if n != '_INITIALIZER']
    high = max(ends) - ARENA
    loaded_high = max(loaded_ends) - ARENA
    code_end = max(a + s for n, (a, s) in nonempty.items() if n not in DATA_AREAS and n != '_INITIALIZER')
    data_start = min((a for n, (a, s) in nonempty.items() if n in DATA_AREAS), default=None)
    bridge_used = sum(b - a for a, b in BRIDGE_USED)
    return {
        'bridge_reserved_bytes': BRIDGE_BYTES,
        'bridge_used_bytes': bridge_used,
        'code_bytes': code,
        'initialized_data_bytes': init_ram,
        'initializer_shadow_bytes': init_src,
        'uninitialized_data_bytes': bss,
        'alignment_gap_bytes': (data_start - code_end) if data_start is not None and data_start >= code_end else 0,
        'linked_high_water_bytes': high,
        'loaded_high_water_bytes': loaded_high,
        'disk_payload_bytes': payload_len,
        'zero_tail_not_on_disk_bytes': max(0, loaded_high - payload_len),
        'arena_tail_free_bytes': BANK_BYTES - high,
    }


MAX_PAYLOAD = 0x6000   # kernel/native.py: length high byte < 0x60, or exactly 0x6000
MAX_CHILD_PAYLOAD = 0x1000  # kernel/spawn.py: one bank


def gbx_header(blob):
    """Validate a GBX/4 file against the v0.7.4 loader and packer rules.

    Mirrors kernel/native.py app_load (magic, flag < 4, flag 1/3 single bank,
    flag 2 exactly one extra bank, extra banks < 6, 1..0x6000 payload,
    extra == (length-1) >> 12, no bytes after the payload) and records the
    stricter kernel/spawn.py child rules separately."""
    if blob[:4] == b'GBX\x06':
        from c_sdk import gbx,segmented
        members=[gbx.parse(m) for m in segmented.parse(blob)]
        return {'payload_bytes':sum(len(m.payload) for m in members),'extra_banks':len(members)-1,
                'flag':0,'mem_len':members[0].mem_len,'relocatable':True,
                'segment_memory_bytes':[m.mem_len for m in members],
                'relocation_count':sum(len(m.relocs) for m in members),
                'spawnable_child':True,'spawnable_foreground':True}
    if blob[:4] == b'GBX\x05':
        from c_sdk import gbx
        img = gbx.parse(blob)
        return {'payload_bytes': len(img.payload), 'extra_banks': img.extra_banks,
                'flag': img.kind, 'mem_len': img.mem_len, 'relocatable': img.reloc,
                'relocation_count': len(img.relocs),
                'spawnable_child': not img.extra_banks and img.kind in (0,1),
                'spawnable_foreground': not img.extra_banks and img.kind in (0,1,3)}
    if len(blob) < GBX_HEADER or blob[:4] != b'GBX\x04':
        raise ValueError('not a GBX/4 image')
    length = int.from_bytes(blob[4:6], 'little')
    extra, flag = blob[6], blob[7]
    if length != len(blob) - GBX_HEADER:
        raise ValueError('GBX length field does not match file')
    if not 1 <= length <= MAX_PAYLOAD:
        raise ValueError('GBX payload must be 1..24576 bytes')
    if flag > 3:
        raise ValueError(f'unknown GBX flag {flag}')
    if extra > 5:
        raise ValueError('more than five extra code banks')
    if (length - 1) >> 12 != extra:
        raise ValueError('extra bank count does not match payload length')
    if flag in (1, 3) and extra:
        raise ValueError(f'flag {flag} image must be a single bank')
    if flag == 2 and extra != 1:
        raise ValueError('flag 2 group must have exactly one extra bank')
    return {'payload_bytes': length, 'extra_banks': extra, 'flag': flag,
            'spawnable_child': extra == 0 and flag in (0, 1) and length <= MAX_CHILD_PAYLOAD,
            'spawnable_foreground': extra == 0 and flag in (0, 1, 3) and length <= MAX_CHILD_PAYLOAD}


FLAG_NAMES = {0: 'native (bump heap to bank end)', 1: 'compact SDCC (no heap)',
              2: 'cooperative two-task group', 3: 'group leader'}


def current_reservation(hdr):
    """Bytes of switchable WRAM the v0.7.4 kernel reserves for one launch.

    kernel/native.py and kernel/spawn.py clear and own whole 4 KiB banks:
    one per code bank, two for a flag-2 group."""
    banks = 2 if hdr['flag'] == 2 else 1 + hdr['extra_banks']
    if 'segment_memory_bytes' in hdr:
        return banks,sum((n+15)//16*16 for n in hdr['segment_memory_bytes'])
    if hdr.get('relocatable') and banks==1:
        return banks, (hdr['mem_len']+15)//16*16
    return banks, banks * BANK_BYTES


# ---------------------------------------------------------------- builders
@contextlib.contextmanager
def capture_apps():
    """Record every app_sdk.App at finalization (raw) without changing bytes."""
    from c_sdk import app_sdk
    seen, original = [], app_sdk.App.raw

    def raw(self):
        out = original(self)
        if not any(a['app'] is self for a in seen):
            seen.append({'bytes': len(out), 'fixups': len(self.fix), 'app': self})
        return out
    app_sdk.App.raw = raw
    try:
        yield seen
    finally:
        app_sdk.App.raw = original


def build_sdcc(source, compiler, argv):
    from c_sdk.sdcc_build import build
    info = {}

    def inspect(ctx):
        mp = parse_map(ctx['map'])
        base = parse_ihx(ctx['ihx'])
        from c_sdk import gbx
        linked=ctx['linked']; img=gbx.parse(linked.gbx())
        # GBX5 relocs are extracted from object metadata, not inferred by
        # diffing address-looking bytes. Verify independent shifted links.
        stable=all(gbx.load(linked.gbx(),ARENA+d)==ctx['image_at'](ARENA+d,f'shift{d:x}').memory
                   for d in sorted({min(x,BANK_BYTES-img.mem_len) for x in SHIFTS}))
        if not stable:
            raise ValueError('relocation does not match independent link')
        rel={'word':sum(k==gbx.W for _,k,_ in img.relocs),
             'low_byte':sum(k==gbx.LO for _,k,_ in img.relocs),
             'high_byte':sum(k==gbx.HI for _,k,_ in img.relocs),
             'bridge_entry_word':0,'layout_stable':stable,'unclassified':0,
             'method':'ASxxxx object relocation records, independently relinked'}
        lits, mods = Counter(), []
        for _, mod in mp['modules']:
            mods.append(mod)
        asm_files = [ctx['directory'] / 'app.asm'] + [ctx['directory'] / (obj[:-4] + '.asm') for _, obj in mp['libraries']]
        for f in asm_files:
            if not f.exists():
                raise FileNotFoundError(f'missing compiler assembly for linked module {f.name}')
            lits.update(scan_asm_literals(f.read_text()))
        info.update(map=mp, relocations=rel, literals=dict(sorted(lits.items())),
                    modules=mods + [obj for _, obj in mp['libraries']])
    data = build(ROOT / 'c_sdk' / source, compiler, argv, inspect=inspect)
    return data, info


def sdcc_record(data, info):
    hdr = gbx_header(data)
    fp = sdcc_footprint(info['map']['areas'], hdr['payload_bytes'])
    if 'mem_len' in hdr:
        fp.update(bridge_reserved_bytes=0, bridge_used_bytes=0, loaded_high_water_bytes=hdr['mem_len'],
                  zero_tail_not_on_disk_bytes=hdr['mem_len']-hdr['payload_bytes'], arena_tail_free_bytes=BANK_BYTES-hdr['mem_len'])
    rel = info['relocations']
    lit = info['literals']
    total = None
    if rel['layout_stable'] and not rel['unclassified']:
        total = rel['word'] + rel['low_byte'] + rel['high_byte'] + rel['bridge_entry_word']
    return {
        'footprint': fp,
        'areas': {n: [hex(a), s] for n, (a, s) in sorted(info['map']['areas'].items()) if s},
        'linked_modules': info['modules'],
        'relocations': dict(rel, linker_relocatable_total=total,
                            fixed_bridge_literals=lit.get('bridge', 0),
                            fixed_arena_literals=lit.get('arena_absolute', 0)),
        'fixed_literals': lit,
        'heap': {'available': False, 'reason': 'flag 1 compact image: sys_alloc heap disabled'},
    }


def build_cc(paths, overlay_from=None):
    """Compile with the real host C-subset compiler and keep its tables."""
    import subprocess
    from pycparser import c_parser
    from c_sdk import cc
    out = []
    for i, path in enumerate(paths):
        overlay = overlay_from is not None and i >= overlay_from
        inc = str(cc.ROOT / 'include')
        src = subprocess.run(['cpp', '-P', '-nostdinc', '-I', inc, str(path)], check=True, capture_output=True, text=True).stdout
        rt = subprocess.run(['cpp', '-P', '-nostdinc', '-I', inc, str(cc.ROOT / 'runtime.c')], check=True, capture_output=True, text=True).stdout
        comp = cc.Compiler(cc.lower(c_parser.CParser().parse(rt + '\n' + src, filename=str(path))))
        used = Counter()
        for name, (count, fn) in list(comp.builtins.items()):
            def wrapped(fn=fn, name=name):
                used[name] += 1
                return fn()
            comp.builtins[name] = (count, wrapped)
        blob = comp.finish(path.stem, overlay, True)
        labels = comp.a.labels
        data_labels = [l for l in comp.data if l in labels]
        start = min((labels[l] for l in data_labels), default=ARENA + gbx_header(blob).get('mem_len',gbx_header(blob)['payload_bytes']))
        zero = sum(len(comp.data[l]) for l in data_labels if not any(comp.data[l]))
        nonzero = sum(len(comp.data[l]) for l in data_labels if any(comp.data[l]))
        payload = gbx_header(blob).get('mem_len',gbx_header(blob)['payload_bytes'])
        if start - ARENA + zero + nonzero != payload:
            raise ValueError(f'{path.name}: emitted data is not one trailing block')
        out.append((blob, {
            'code_bytes': start - ARENA, 'initialized_data_bytes': nonzero,
            'zero_data_on_disk_bytes': zero, 'image_bytes': payload,
            'relocations': len(comp.a.fix), 'kalloc_sites': used['kalloc'], 'far_call_sites': used['kfar']}))
    return out


def cc_record(data, parts):
    hdr = gbx_header(data)
    segs = [p for _, p in parts]
    heap_sites = sum(s['kalloc_sites'] for s in segs)
    first = segs[0]
    return {
        'footprint': {
            'code_bytes': sum(s['code_bytes'] for s in segs),
            'initialized_data_bytes': sum(s['initialized_data_bytes'] for s in segs),
            'zero_data_on_disk_bytes': sum(s['zero_data_on_disk_bytes'] for s in segs),
            'linked_high_water_bytes': first['image_bytes'],
            'loaded_high_water_bytes': first['image_bytes'],
            'disk_payload_bytes': hdr['payload_bytes'],
            'zero_tail_not_on_disk_bytes': max(0,first['image_bytes']-hdr['payload_bytes']),
            'arena_tail_free_bytes': BANK_BYTES - first['image_bytes'],
        },
        'segments': segs,
        'relocations': {'emitter_symbolic_fixups': sum(s['relocations'] for s in segs),
                        'linker_relocatable_total': sum(s['relocations'] for s in segs),
                        'method': 'host C-subset fixup table after branch relaxation'},
        'heap': {'available': hdr['flag'] == 0 and hdr['extra_banks'] == 0,
                 'kalloc_sites': heap_sites,
                 'demand_bytes': None if heap_sites else 0,
                 'reason': ('bump heap from image end to DFFF; demand is data dependent and unmeasured'
                            if heap_sites else 'no reachable kalloc call emitted')},
    }


def asm_record(data, apps, note):
    hdr = gbx_header(data)
    segs = [{'image_bytes': a['bytes'], 'relocations': a['fixups']} for a in apps]
    return {
        'footprint': {
            'code_bytes': None, 'initialized_data_bytes': None,
            'linked_high_water_bytes': segs[0]['image_bytes'],
            'loaded_high_water_bytes': segs[0]['image_bytes'],
            'disk_payload_bytes': hdr['payload_bytes'], 'zero_tail_not_on_disk_bytes': max(0,segs[0]['image_bytes']-hdr['payload_bytes']),
            'arena_tail_free_bytes': BANK_BYTES - segs[0]['image_bytes'],
            'unknown': 'hand-assembled App stream has no code/data distinction: ' + note,
        },
        'segments': segs,
        'relocations': {'emitter_symbolic_fixups': sum(s['relocations'] for s in segs),
                        'linker_relocatable_total': sum(s['relocations'] for s in segs),
                        'method': 'app_sdk.App symbolic fixup list'},
        'heap': {'available': hdr['flag'] == 0 and hdr['extra_banks'] == 0, 'demand_bytes': None,
                 'reason': 'hand-assembled; sys_alloc use is not tracked by the emitter'},
    }


def build_all(compiler):
    """Return {name: (gbx_bytes, family, details)} for every recipe."""
    from c_sdk.process_sdk import pack_leader, pack_group, unpack
    from c_sdk import app_sdk, banked_sdk
    res = {}
    for name, src in SDCC_PLAIN.items():
        data, info = build_sdcc(src, compiler, False)
        if name in LEADERS:
            data = pack_leader(data)
        res[name] = (data, 'sdcc-leader' if name in LEADERS else 'sdcc', sdcc_record(data, info))
    for name, src in SDCC_ARGV.items():
        data, info = build_sdcc(src, compiler, True)
        res[name] = (data, 'sdcc-argv', sdcc_record(data, info))
    for name, (rsrc, psrc) in SDCC_GROUP.items():
        (r, ri), (p, pi) = build_sdcc(rsrc, compiler, False), build_sdcc(psrc, compiler, False)
        data = pack_group(unpack(r), unpack(p))
        rr, pr = sdcc_record(r, ri), sdcc_record(p, pi)
        rec = {'footprint': {k: rr['footprint'][k] for k in ('code_bytes', 'linked_high_water_bytes', 'loaded_high_water_bytes', 'disk_payload_bytes')},
               'members': {'root': rr, 'peer': pr},
               'relocations': {'linker_relocatable_total': rr['relocations']['linker_relocatable_total'] + pr['relocations']['linker_relocatable_total']},
               'heap': rr['heap']}
        rec['footprint']['disk_payload_bytes'] = gbx_header(data)['payload_bytes']
        rec['footprint']['padding_on_disk_bytes'] = BANK_BYTES - len(unpack(r))
        res[name] = (data, 'sdcc-group', rec)
    for name, path in CC_SUBSET.items():
        (data, part), = build_cc([path])
        res[name] = (data, 'cc-subset', cc_record(data, [(data, part)]))
    for name, srcs in CC_BANKED.items():
        parts = build_cc([ROOT / 'c_sdk' / s for s in srcs], overlay_from=1)
        from c_sdk import gbx
        from c_sdk.segmented import pack
        data = pack([b for b, _ in parts])
        res[name] = (data, 'cc-banked', cc_record(data, parts))
    with capture_apps() as seen:
        examples = app_sdk.examples()
    if len(seen) != len(examples):
        raise ValueError('example emitter count mismatch')
    for (name, data), app in zip(examples.items(), seen):
        res[name] = (data, 'asm-app_sdk', asm_record(data, [app], 'app_sdk.examples'))
    with capture_apps() as seen:
        data = banked_sdk.demo(True)
    res['fardemo'] = (data, 'asm-banked', asm_record(data, seen, 'banked_sdk.demo'))
    return res


# ---------------------------------------------------------------- simulation
class ExtentPool:
    """Bank-aware first/best-fit extent allocator (simulation only).

    Extents never span banks (a C pointer cannot cross a 4 KiB window).
    Free extents coalesce within a bank. Probes count holes examined."""

    def __init__(self, banks, bank_bytes=BANK_BYTES, granularity=16, policy='first'):
        if policy not in ('first', 'best'):
            raise ValueError('policy must be first or best')
        self.bank_bytes, self.g, self.policy = bank_bytes, granularity, policy
        self.free = {b: [(0, bank_bytes)] for b in banks}
        self.used = {}
        self.probes = 0
        self.next_id = 0

    def round(self, n):
        return -(-n // self.g) * self.g

    def alloc(self, n):
        need = self.round(n)
        if not 0 < need <= self.bank_bytes:
            return None
        best = None
        for b, holes in self.free.items():
            for i, (start, size) in enumerate(holes):
                self.probes += 1
                if size >= need and (best is None or size < best[3]):
                    best = (b, i, start, size)
                    if self.policy == 'first':
                        break
            if best and self.policy == 'first':
                break
        if best is None:
            return None
        b, i, start, size = best
        if size == need:
            del self.free[b][i]
        else:
            self.free[b][i] = (start + need, size - need)
        self.next_id += 1
        self.used[self.next_id] = (b, start, need)
        return self.next_id

    def release(self, handle):
        b, start, size = self.used.pop(handle)
        holes = sorted(self.free[b] + [(start, size)])
        merged = []
        for s, n in holes:
            if merged and merged[-1][0] + merged[-1][1] == s:
                merged[-1] = (merged[-1][0], merged[-1][1] + n)
            else:
                if merged and merged[-1][0] + merged[-1][1] > s:
                    raise AssertionError('double free or overlap')
                merged.append((s, n))
        self.free[b] = merged

    def total_free(self):
        return sum(n for h in self.free.values() for _, n in h)

    def largest_hole(self):
        return max((n for h in self.free.values() for _, n in h), default=0)


def resident_need(rec):
    """Bytes one single-bank instance must keep resident under the V11 model.

    Assumption (explicit): loaded high water (bridge+code+data+BSS, dead
    SDCC initializer shadow excluded) plus known heap demand. Unknown heap
    demand returns None so callers must choose and state a policy."""
    fp = rec['footprint']
    need = fp['loaded_high_water_bytes']
    demand = rec['heap'].get('demand_bytes', 0)
    if demand is None:
        return need, False
    return need + demand, True


def count_bounds(sizes, banks, granularity):
    """(achievable, upper_bound) for the number of co-resident extents."""
    g = lambda n: -(-n // granularity) * granularity
    ordered = sorted(g(s) for s in sizes)
    pool = ExtentPool(banks, granularity=granularity)
    achievable = 0
    for s in ordered:
        if not pool.alloc(s):
            break
        achievable += 1
    capacity, upper, used = len(banks) * BANK_BYTES, 0, 0
    for s in ordered:
        if used + s > capacity:
            break
        used += s; upper += 1
    return {'achievable_smallest_first': achievable, 'upper_bound_by_bytes': upper}


WORKLOADS = {
    # Desk/Files flow from ARCHITECTURE-V11 section 5 plus a v0.7.4 helper.
    'desktop': ['gsh', 'desk', 'files', 'fileview', 'fileops'],
    'desktop+edit+gbtop': ['gsh', 'desk', 'files', 'fileview', 'edit', 'gbtop', 'topworker', 'filecopy'],
    'shell-pipelines-8': ['gsh', 'sh', 'cat', 'grep', 'sort', 'sdwc', 'gbtop', 'topworker'],
    'shell-pipelines-16': ['gsh', 'sh', 'cat', 'grep', 'sort', 'sdwc', 'gbtop', 'topworker',
                           'head', 'tail', 'uniq', 'strings', 'ls', 'pwd', 'echo', 'sum'],
    'workers-16': ['gsh', 'gbtop'] + ['topworker'] * 14,
    'small-16': ['gsh'] + ['echo', 'true', 'false', 'sdhello', 'pwd'] * 3,
}


def simulate(records, pool_banks=(1, 2, 3, 4, 5), seed=74, churn_ops=4000):
    single = {n: r for n, r in records.items() if r['family'] not in ('hook',) and r['current_banks'] == 1}
    needs = {n: resident_need(r) for n, r in single.items()}
    out = {'assumptions': [
        'Pool = WRAM banks 1-5 (current reservations kept: bank 0 kernel/stack, 6 contexts, 7 hook/history).',
        'An extent never spans banks; no compaction of live extents; free extents coalesce per bank.',
        'Per-instance resident bytes = loaded high water (bridge+code+initialized+BSS; SDCC dead initializer shadow excluded) rounded to granularity.',
        'Images with unmeasured bump-heap demand are simulated with heap 0 and flagged; their true need may be larger.',
        'Segmented images (fardemo, cbank) are excluded from single-extent simulation; actual member reservations are reported separately.',
        'Context storage is accounted separately (bank 6), not from this pool.',
        'Arithmetic over measured sizes only; no timing, SRAM traffic or hardware behaviour is implied.'],
        'unknown_heap_images': sorted(n for n, (_, known) in needs.items() if not known)}
    out['current_model'] = {
        'rule': 'historical fixed-bank comparison, not current M2c admission',
        'max_live_native_processes': 4, 'max_resident_single_bank_images_by_banks': len(pool_banks)}
    rows = {}
    for wname, apps in WORKLOADS.items():
        row = {'apps': apps}
        for g in (16, 64, 256):
            for pol in ('first', 'best'):
                pool = ExtentPool(pool_banks, granularity=g, policy=pol)
                admitted, failed = [], []
                for a in apps:
                    h = pool.alloc(needs[a][0])
                    (admitted if h else failed).append(a)
                row[f'g{g}_{pol}'] = {
                    'admitted': len(admitted), 'failed': failed,
                    'resident_bytes': sum(pool.round(needs[a][0]) for a in admitted),
                    'free_bytes': pool.total_free(), 'largest_hole': pool.largest_hole(),
                    'probes': pool.probes}
        # Offline bounds on how many of these images could be co-resident in
        # any order (an online kernel cannot reorder launches): achievable
        # count by smallest-first placement, and an upper bound because any
        # k co-resident images need at least the bytes of the k smallest.
        row['g16_offline_count_bounds'] = count_bounds([needs[a][0] for a in apps], pool_banks, 16)
        total = sum(needs[a][0] for a in apps)
        row['sum_need_bytes'] = total
        row['pool_bytes'] = len(pool_banks) * BANK_BYTES
        row['current_model_fits'] = len(apps) <= 4
        row['current_model_banks_needed'] = len(apps)
        rows[wname] = row
    out['workloads'] = rows
    # Sensitivity: one currently reserved bank (7 hook, or 6 if contexts
    # and history moved) reclaimed for executables. Hypothetical layout.
    six = tuple(pool_banks) + (max(pool_banks) + 1,)
    sens = {}
    for wname, apps in WORKLOADS.items():
        pool = ExtentPool(six, granularity=16)
        sens[wname] = {'online_first_fit_admitted': sum(1 for a in apps if pool.alloc(needs[a][0])),
                       **count_bounds([needs[a][0] for a in apps], six, 16)}
    out['sensitivity_one_more_bank_g16'] = {'pool_banks': len(six), 'workloads': sens,
                                            'assumption': 'hypothetical: one reserved bank reclaimed; not a proposal to drop the hook or context bank'}
    # Maximum independent copies of each image (plus resident gsh) at g=16.
    gsh = needs['gsh'][0]
    copies = {}
    for n, (need, known) in sorted(needs.items()):
        pool = ExtentPool(pool_banks, granularity=16)
        pool.alloc(gsh)
        k = 0
        while pool.alloc(need):
            k += 1
        copies[n] = {'need_bytes': need, 'heap_known': known, 'copies_with_gsh': k}
    out['max_copies_g16'] = copies
    # Deterministic churn: random spawn/exit from all single-bank images.
    names = sorted(needs)
    churn = {}
    for g in (16, 64):
        for pol in ('first', 'best'):
            pool = ExtentPool(pool_banks, granularity=g, policy=pol)
            pool.alloc(gsh)
            live, fails, frag_fails, peak, lives = [], 0, 0, 0, []
            r = random.Random(seed)
            for _ in range(churn_ops):
                if live and r.random() < 0.45:
                    pool.release(live.pop(r.randrange(len(live))))
                else:
                    a = r.choice(names)
                    h = pool.alloc(needs[a][0])
                    if h:
                        live.append(h)
                    else:
                        fails += 1
                        if pool.total_free() >= pool.round(needs[a][0]):
                            frag_fails += 1
                peak = max(peak, len(live) + 1)
                lives.append(len(live) + 1)
            churn[f'g{g}_{pol}'] = {'ops': churn_ops, 'seed': seed, 'admission_failures': fails,
                                    'failures_despite_enough_total_free': frag_fails,
                                    'peak_live_including_gsh': peak,
                                    'mean_live_including_gsh': round(sum(lives) / len(lives), 2),
                                    'probes': pool.probes}
    out['churn'] = churn
    return out


def context_budget():
    """Bank-6 arithmetic from the generated process table (kernel/proctable.py)."""
    from kernel import proctable as T
    from kernel.proctable import fds, cwd, path, args
    from kernel.state import HIST_BASE, HIST_DRAFT
    per_task = T.CONTEXT_BYTES
    assert per_task == 256 + 16 + 1 + 38 + 38
    hist = HIST_DRAFT + 38 - HIST_BASE
    n = T.NDESC
    layout = {'stack_snapshots': [hex(T.STACKS), hex(T.SAVED_FDS)], 'fds': [hex(fds(0)), hex(fds(n - 1) + 16)],
              'cwd': [hex(cwd(0)), hex(cwd(n - 1) + 1)], 'paths': [hex(path(0)), hex(path(n - 1) + 38)],
              'args': [hex(args(0)), hex(args(n - 1) + 38)]}
    return {
        'layout_bank6': layout,
        'layout_bank7_history': [hex(HIST_BASE),hex(HIST_DRAFT+38)],
        'per_task_reserved_bytes': per_task,
        'history_bytes': hist,
        'current_slots': n,
        'descriptor_storage_limit': n,
        'descriptor_limit_basis': 'verified fixed WRAM placement; bank 6 reserves maximum context bytes',
        'current_used_bytes': n * per_task,
        'bank6_free_bytes': BANK_BYTES - n * per_task,
        'fixed_wram_table_bytes': T.TABLE_BYTES,
        'contexts_349_fit_with_history': (BANK_BYTES - hist) // per_task,
        'contexts_349_fit_without_history': BANK_BYTES // per_task,
        'eight_contexts_bytes': 8 * per_task, 'sixteen_contexts_bytes': 16 * per_task,
        'note': 'Reserved maxima. Actual snapshot bytes are the live stack depth at the switch (measured 33-85 bytes in 0.7.4 desktop/procdemo benchmarks), which is workload dependent.'}


def swap_arithmetic(records):
    """Backing pages for whole-image suspension under the proposed V11 page."""
    rows = {}
    for n, r in sorted(records.items()):
        if r['family'] == 'hook':
            continue
        need = r['footprint'].get('loaded_high_water_bytes')
        if need is None:
            continue
        if r['current_banks'] > 1:
            continue
        rows[n] = {'resident_bytes': need, 'pages_504': math.ceil(need / V11_PAGE_PAYLOAD),
                   'raw_sram_bytes': math.ceil(need / V11_PAGE_PAYLOAD) * V11_PAGE_RAW,
                   'full_bank_pages': math.ceil(BANK_BYTES / V11_PAGE_PAYLOAD)}
    work = {}
    for wname, apps in WORKLOADS.items():
        pool = ExtentPool((1, 2, 3, 4, 5), granularity=16)
        evicted = [a for a in apps if not pool.alloc(records[a]['footprint']['loaded_high_water_bytes'])]
        pages = sum(rows[a]['pages_504'] for a in evicted)
        work[wname] = {
            'nonresident_images': evicted, 'backing_pages_504': pages,
            'backing_raw_sram_bytes': pages * V11_PAGE_RAW,
            'whole_bank_alternative_pages': len(evicted) * math.ceil(BANK_BYTES / V11_PAGE_PAYLOAD),
            'largest_single_swap_out_plus_in_image_bytes': 2 * max((rows[a]['resident_bytes'] for a in evicted), default=0),
            'fits_proposed_pool': {k: pages <= v for k, v in V11_POOL_PAGES.items()}}
    return {'per_image': rows, 'workloads_online_first_fit_g16': work, 'proposed_v11_pool_pages': V11_POOL_PAGES,
            'note': 'V11 geometry is a draft; image bytes only, excluding context, metadata, leases, staging, existing files and filesystem floor. "fits" compares with the whole empty data pool; it is an upper bound, not a support claim.'}


# ---------------------------------------------------------------- downstream audit
def downstream_audit():
    hits = {}

    def grep(label, paths, pattern):
        rx = re.compile(pattern)
        found = []
        for p in paths:
            for i, line in enumerate(p.read_text(errors='replace').splitlines(), 1):
                if rx.search(line):
                    found.append(f'{p.relative_to(ROOT)}:{i}')
        hits[label] = {'count': len(found), 'locations': found}
    kernel = sorted((ROOT / 'kernel').glob('*.py'))
    sdk = sorted([*(ROOT / 'c_sdk' / 'sdcc').glob('*.[ch]'), *(ROOT / 'c_sdk' / 'sdcc' / 'lib').glob('*.c')])
    tests = sorted((ROOT / 'tests').glob('test_*.py'))
    grep('kernel_arena_pointer_checks_D0_E0', kernel, r'cp\(0x[dD]0\)|cp\(0x[eE]0\)')
    grep('kernel_pid_equals_bank_svbk_writes_of_pid', kernel, r'get\(CURRENT_PID\);\s*ldhput\(0x70\)|get\(0xc6a7\);\s*ldhput\(0x70\)')
    grep('kernel_four_slot_loops', kernel, r'enumerate\(NAMES|enumerate\(SLOTS|range\(1,\s*4\)|range\(4\)')
    grep('sdk_proc_max_or_fixed_5_arrays', sdk, r'PROC_MAX|\[5\]|\[4\]=\{1,2,3,4\}')
    grep('sdk_kernel_wram_literals', sdk, r'0x[cC][0-9a-fA-F]{3}u?\b')
    grep('sdk_bridge_literals', sdk, r'0x[dD]0[123]0u?\b')
    grep('tests_hardcoded_pid_or_slot', tests, r'PROC_MAX|range\(1,\s*5\)|four (task|slot|process)')
    # Fixed per-slot state addresses from kernel/processes.SLOTS and USED.
    grep('tests_slot_state_addresses', tests, r'0xc68[5-9a-fA-F]|0xc69[0-4]|0xc6[eE][2-9]|0xc6[fF][0-9a-cA-C]|0xc9a6|\bSLOTS\b')
    grep('kernel_proc_generation_15bit_fixed4', kernel, r'PROC_GENERATION\s*\+|PROC_UNREAPED')
    return hits


# ---------------------------------------------------------------- driver
def toolchain(compiler):
    """Version strings only; host paths are deliberately not recorded."""
    import platform, shutil, subprocess
    exe = shutil.which(compiler)
    first = subprocess.run([exe, '--version'], capture_output=True, text=True).stdout.splitlines()
    return {'sdcc': first[0] if first else None, 'python': platform.python_version()}


def inventory(compiler, label=None):
    built = build_all(compiler)
    manifest = json.loads((ROOT / 'dist' / 'ROM-MANIFEST.json').read_text())
    shas = {f['name']: f['sha256'] for f in manifest['files']}
    present = sorted(p.name for p in (ROOT / 'apps').iterdir() if p.is_file())
    gbx = [n for n in present if (ROOT / 'apps' / n).read_bytes()[:3] == b'GBX']
    missing = sorted(set(gbx) - set(built))
    extra = sorted(set(built) - set(gbx))
    if missing or extra:
        raise SystemExit(f'recipe coverage mismatch: missing={missing} extra={extra}')
    records = {}
    for name in sorted(built):
        data, family, rec = built[name]
        committed = (ROOT / 'apps' / name).read_bytes()
        hdr = gbx_header(data)
        banks, reserve = current_reservation(hdr)
        sha = hashlib.sha256(data).hexdigest()
        records[name] = dict(
            family=family, category=CATEGORY.get(name), gbx_file_bytes=len(data),
            header=dict(hdr, flag_name=FLAG_NAMES.get(hdr['flag'])),
            current_banks=banks, current_runtime_reservation_bytes=reserve,
            sha256=sha, matches_committed=data == committed, matches_rom_manifest=shas.get(name) == sha,
            stack={'peak_bytes': None, 'reason': 'dynamic depth not derivable from link output; shared 256-byte active stack (246 ordinary budget) at CF00; see tools/stack_audit for per-function frames'},
            **rec)
    for hook in HOOKS:
        blob = (ROOT / 'apps' / hook).read_bytes()
        from c_sdk.app_sdk import upper_hook
        rebuilt = upper_hook()
        records[hook] = dict(
            family='hook', category='hook', gbx_file_bytes=len(blob), header={'magic': blob[:4].decode('latin1')},
            current_banks=1, current_runtime_reservation_bytes=BANK_BYTES,
            sha256=hashlib.sha256(blob).hexdigest(), matches_committed=rebuilt == blob,
            matches_rom_manifest=None, in_rom_archive=hook in shas,
            note='SDK example hook in apps/; kernel/rompack.py packs only GBX files, so it is not a factory ROM entry. The kernel keeps bank 7 reserved for putc.hook execution.',
            footprint={'code_bytes': len(blob) - 4, 'loaded_high_water_bytes': len(blob) - 4,
                       'disk_payload_bytes': len(blob) - 4},
            relocations={'linker_relocatable_total': None,
                         'reason': 'raw bytes from app_sdk.upper_hook; executes only at bank 7 D000 per putc'},
            heap={'available': False}, stack={'peak_bytes': None, 'reason': 'runs on caller stack'})
    totals = {
        'gbx_executables': len(gbx), 'hooks': len(HOOKS),
        'all_match_committed': all(r['matches_committed'] for r in records.values()),
        'all_match_rom_manifest': all(r['matches_rom_manifest'] for r in records.values() if r['family'] != 'hook'),
        'rom_manifest_entries': len(shas),
        'disk_bytes_gbx': sum(r['gbx_file_bytes'] for n, r in records.items() if r['family'] != 'hook'),
        'current_reservation_bytes_if_each_launched_once': sum(r['current_runtime_reservation_bytes'] for n, r in records.items() if r['family'] != 'hook'),
        'loaded_high_water_bytes_sum_single_bank': sum(r['footprint']['loaded_high_water_bytes'] for r in records.values() if r['family'] not in ('hook',) and r['current_banks'] == 1),
        'by_family': dict(sorted(Counter(r['family'] for r in records.values()).items())),
        'unknown_fields': sorted({f'{n}:heap' for n, r in records.items() if r['heap'].get('demand_bytes', 0) is None} |
                                 {f'{n}:code_data_split' for n, r in records.items() if r['footprint'].get('code_bytes', 0) is None}),
    }
    return {
        'schema': 'gbunix-memory-m0/1',
        'baseline': label or M0_LABEL,
        'toolchain': toolchain(compiler),
        'totals': totals,
        'executables': records,
        'contexts': context_budget(),
        'simulation': simulate(records),
        'swap_arithmetic': swap_arithmetic(records),
        'downstream_audit': downstream_audit(),
    }


def markdown_table(report):
    rows = ['| App | Family | Flag | Disk B | Banks | Reserved B | Code | Init | BSS/zero | High water | Tail free | Relocs | Bridge lit | Kernel WRAM lit | Heap |',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for n, r in sorted(report['executables'].items()):
        fp = r['footprint']
        rel = r['relocations']
        lit = r.get('fixed_literals', {})

        def v(x):
            return '?' if x is None else str(x)
        zero = fp.get('uninitialized_data_bytes', fp.get('zero_data_on_disk_bytes'))
        heap = r['heap']
        hs = 'none' if not heap.get('available') else ('0' if heap.get('demand_bytes') == 0 else 'unknown')
        rows.append(f"| {n} | {r['family']} | {r['header'].get('flag', '-')} | {r['gbx_file_bytes']} | {r['current_banks']} | "
                    f"{r['current_runtime_reservation_bytes']} | {v(fp.get('code_bytes'))} | {v(fp.get('initialized_data_bytes'))} | "
                    f"{v(zero) if 'members' not in r else '-'} | {v(fp.get('loaded_high_water_bytes'))} | {v(fp.get('arena_tail_free_bytes'))} | "
                    f"{v(rel.get('linker_relocatable_total'))} | {lit.get('bridge', '-') if lit else '-'} | {lit.get('kernel_wram', '-') if lit else '-'} | {hs} |")
    return '\n'.join(rows)


M0_LABEL = 'v0.7.4 local checkpoint (GBX 4 / GBUFS 10), apps/ and dist/ROM-MANIFEST.json'
# The report that must match today's apps/; earlier ones are frozen baselines.
# M2d rebuilt diagsram and storcheck (IME off around their raw SRAM mapper use).
# M3c rebuilt gsh (swap [on|off] built-in, jobs shows swapped).
# ABI 6 rebuilt all 64 (GBX5 header byte 14 = 6; install accepts it).
# M4b rebuilt gsh (kill, jobs status, table dispatch) and gbtop (signal column).
# Desktop round trip rebuilt edit (exit 3 = not saved) and files (Not saved notice).
# Desktop round trip 2 rebuilt desk (Apps > Notes status: saved / not saved).
# Files save feedback rebuilt files (successful edit feedback).
# Controls audit rebuilt files (ui_notice: the title-bar Close dismisses it).
# Desktop round trip 5 rebuilt desk (Apps > Paint status: saved / not saved).
# Desktop round trip 6 rebuilt files (Saved after a Paint save from the preview).
# Desktop round trip 7 rebuilt fileops (File tools > New picture: blank GBP1 icon).
# Notes (0.7.5 graphical editor) adds the 65th and 66th factory programs,
# notes and its File-menu helper notesmenu, and rebuilt desk (Apps > Notes
# runs notes), files and fileview (Open offers Notes and Edit for text).
# Baselines before it hold 64 programs.
# G-Shell cat (C-041) rebuilt gsh (the cat name runs /usr/bin/cat -v, with a
# console-sized recovery fallback) and cat (-v display mode).
# Later steps regenerate this report in place: G-Shell title (C-052), ls
# columns (C-053), and the shared pager pg (C-054), the 67th factory
# program, then reboot and shutdown (C-055), the 68th and 69th; earlier
# reports keep their own counts below.
CURRENT_REPORT = 'memory-cat-0.7.4.json'
CURRENT_PROGRAMS = 69
BASELINE_PROGRAMS = 64
# Baselines taken after Notes landed hold 66 programs.
BASELINE_PROGRAMS_BY_REPORT = {'memory-notes-0.7.4.json': 66}
BASELINE_REPORTS = ('memory-m0-0.7.4.json', 'memory-m1a-0.7.4.json', 'memory-m1b-0.7.4.json',
                    'memory-m2c2-0.7.4.json', 'memory-m2d-0.7.4.json', 'memory-m2d1-0.7.4.json', 'memory-m3a-0.7.4.json',
                    'memory-m3b-0.7.4.json', 'memory-m3c-0.7.4.json', 'memory-abi6-0.7.4.json',
                    'memory-m4b-0.7.4.json', 'memory-desk1-0.7.4.json', 'memory-desk2-0.7.4.json',
                    'memory-desk3-0.7.4.json', 'memory-controls-0.7.4.json',
                    'memory-desk5-0.7.4.json', 'memory-desk6-0.7.4.json', 'memory-desk7-0.7.4.json',
                    'memory-notes-0.7.4.json')


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('--sdcc', default='sdcc')
    p.add_argument('--out', type=Path, default=ROOT / 'docs' / 'benchmarks' / CURRENT_REPORT)
    p.add_argument('--label', default='v0.7.4 V11 M4b + desktop round trips 1-2 + Files save feedback + controls audit + Desk and Files Paint status + File tools New picture + Notes graphical editor + G-Shell cat whole file, ABI 6 (GBX 5/6 / GBUFS 10), apps/ and dist/ROM-MANIFEST.json')
    p.add_argument('--markdown', action='store_true', help='print the per-executable table')
    a = p.parse_args()
    report = inventory(a.sdcc, a.label)
    a.out.write_text(json.dumps(report, indent=1, sort_keys=False) + '\n')
    t = report['totals']
    print(f"{t['gbx_executables']} GBX + {t['hooks']} hook; committed match {t['all_match_committed']}; manifest match {t['all_match_rom_manifest']}")
    if a.markdown:
        print(markdown_table(report))


if __name__ == '__main__':
    main()
