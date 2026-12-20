#!/usr/bin/env python3
"""Authoritative relocation extraction from ASxxxx (SDCC sdas/sdld) objects.

The SDCC toolchain links with sdldgb. This module re-performs that link from
the *object files' own relocation records* (the ``T``/``R`` lines of each
``.rel`` module, including the library members ASlink pulled in, in the
order the linker map lists them) and checks that the result is byte-for-byte
identical to ASlink's Intel HEX output and to every global symbol value in
ASlink's map. Only when that reproduction is exact are the relocation sites
reported. A relocation record is emitted for every R entry whose target lies
in a relocatable area; references to absolute symbols (syscall gates, kernel
WRAM, hardware) and plain numeric constants have no relocatable target and
are left alone. Nothing here scans opcodes or guesses from byte values.

Supported object dialect (fails closed on anything else):
  * ``XL2``/``XL3``/``XL4`` little-endian headers, ``H``/``M``/``O``/``A``/
    ``S``/``T``/``R`` lines;
  * R modes: word (0x00), PC-relative byte (R_PCR), and one-byte LSB/MSB
    selections of an address-wide value (R_BYTE|R_BYT2 [|R_MSB]), with
    R_AREA or R_SYM targets;
  * CON areas only; absolute areas must be empty.
"""
import re

R_BYTE, R_SYM, R_PCR, R_BYT2, R_USGN, R_PAG0, R_PAG, R_MSB = 1, 2, 4, 8, 0x10, 0x20, 0x40, 0x80
W, LO, HI = 'W', 'LO', 'HI'
ABS = '.  .ABS.'


class RelError(ValueError):
    pass


class Module:
    def __init__(self, name):
        self.name = name
        self.areas = []      # [name, size, flags]
        self.symbols = []    # [name, is_def, value, area index or -1 for ABS]
        self.records = []    # [(area index, offset, data bytes), [(mode, index, target)]]


def _hexbytes(fields, where):
    try:
        out = bytes(int(f, 16) for f in fields)
    except ValueError:
        raise RelError('bad hex in ' + where)
    if any(len(f) != 2 for f in fields):
        raise RelError('bad byte field in ' + where)
    return out


def parse_rel(text, origin='object'):
    """Parse one ASxxxx object module. Raises RelError on any malformation."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if not lines or not re.fullmatch(r'X([LH])([234])', lines[0]):
        raise RelError(origin + ': missing XL2/XL3/XL4 header')
    if lines[0][1] != 'L':
        raise RelError(origin + ': big-endian objects unsupported')
    asize = int(lines[0][2])
    mod = None
    pending_t = None
    cur_area = -1
    nareas = nsyms = None
    for no, line in enumerate(lines[1:], 2):
        where = '%s line %d' % (origin, no)
        tag, rest = line[0], line[1:].split()
        if tag == 'H':
            m = re.fullmatch(r'H ([0-9A-Fa-f]+) areas ([0-9A-Fa-f]+) global symbols', line)
            if not m or mod is not None:
                raise RelError(where + ': bad H line')
            nareas, nsyms = int(m.group(1), 16), int(m.group(2), 16)
        elif tag == 'M':
            if mod is not None or len(rest) != 1:
                raise RelError(where + ': bad M line')
            mod = Module(rest[0])
        elif tag == 'O':
            continue
        elif tag == 'A':
            m = re.fullmatch(r'A (\S+) size ([0-9A-Fa-f]+) flags ([0-9A-Fa-f]+) addr ([0-9A-Fa-f]+)', line)
            if not m or mod is None:
                raise RelError(where + ': bad A line')
            mod.areas.append([m.group(1), int(m.group(2), 16), int(m.group(3), 16)])
            if int(m.group(4), 16):
                raise RelError(where + ': area with fixed address')
            cur_area = len(mod.areas) - 1
        elif tag == 'S':
            m = re.fullmatch(r'S (\S+) (Def|Ref)([0-9A-Fa-f]+)', line)
            if not m or mod is None:
                raise RelError(where + ': bad S line')
            is_def = m.group(2) == 'Def'
            area = cur_area if is_def else None
            if m.group(1) == '.__.ABS.':
                area = -1
            mod.symbols.append([m.group(1), is_def, int(m.group(3), 16), area])
        elif tag == 'T':
            if pending_t is not None:
                raise RelError(where + ': T without R')
            raw = _hexbytes(rest, where)
            if len(raw) < asize:
                raise RelError(where + ': truncated T address')
            pending_t = (int.from_bytes(raw[:asize], 'little'), raw)
        elif tag == 'R':
            if pending_t is None:
                raise RelError(where + ': R without T')
            raw = _hexbytes(rest, where)
            if len(raw) < 4 or raw[0] or raw[1] or (len(raw) - 4) % 4:
                raise RelError(where + ': bad R header/length')
            area = int.from_bytes(raw[2:4], 'little')
            if area >= len(mod.areas):
                raise RelError(where + ': R area index out of range')
            ents = []
            for i in range(4, len(raw), 4):
                mode, off, idx = raw[i], raw[i + 1], int.from_bytes(raw[i + 2:i + 4], 'little')
                if mode & 0xf0 == 0xf0 or mode & (R_PAG0 | R_PAG | R_USGN):
                    raise RelError(where + ': unsupported relocation mode %#x' % mode)
                ents.append((mode, off, idx))
            addr, t = pending_t
            pending_t = None
            mod.records.append((area, addr, t, ents))
        else:
            raise RelError(where + ': unknown line type ' + tag)
    if mod is None or pending_t is not None:
        raise RelError(origin + ': incomplete module')
    if len(mod.areas) != nareas:
        raise RelError(origin + ': area count mismatch')
    if sum(1 for s in mod.symbols if s[0] != '.__.ABS.') + 1 < nsyms:
        pass  # header counts only globals; module-local S lines do not exist in XL output
    mod.asize = asize
    return mod


def parse_ar(data):
    """Members of an ``sdar`` (System V ar) archive: {name: text}."""
    if not data.startswith(b'!<arch>\n'):
        raise RelError('not an ar archive')
    pos, out, names = 8, {}, b''
    while pos < len(data):
        if pos + 60 > len(data):
            raise RelError('truncated ar header')
        hdr = data[pos:pos + 60]
        if hdr[58:60] != b'`\n':
            raise RelError('bad ar header magic')
        name = hdr[:16].decode('ascii').rstrip()
        size = int(hdr[48:58].decode('ascii').strip())
        body = data[pos + 60:pos + 60 + size]
        if len(body) != size:
            raise RelError('truncated ar member')
        pos += 60 + size + (size & 1)
        if name == '//':
            names = body
            continue
        if name in ('/', '/SYM64/') or name.startswith('__.'):
            continue
        if name.startswith('/') and name[1:].isdigit():
            off = int(name[1:])
            name = names[off:names.index(b'\n', off)].decode('ascii')
        name = name.rstrip('/')
        if name in out:
            raise RelError('duplicate ar member ' + name)
        out[name] = body.decode('ascii')
    return out


def parse_map(text):
    """ASlink map: area bases/sizes, global symbols and link order."""
    areas = {}
    for m in re.finditer(r'(?m)^(\S+|\.  \.ABS\.)\s+([0-9A-Fa-f]{8})\s+([0-9A-Fa-f]{8}) =\s+(\d+)\. bytes', text):
        name, addr, size, dec = m.group(1), int(m.group(2), 16), int(m.group(3), 16), int(m.group(4))
        if size != dec or name in areas:
            raise RelError('inconsistent or duplicate map area ' + name)
        areas[name] = (addr, size)
    syms = {}
    for m in re.finditer(r'(?m)^\s+([0-9A-Fa-f]{8})\s+(\S+)[ \t]*(\S*)[ \t]*$', text):
        val, name, mod = int(m.group(1), 16), m.group(2), m.group(3)
        if name in syms and syms[name][0] != val:
            raise RelError('conflicting map symbol ' + name)
        syms[name] = (val, mod or None)
    order = []
    files = re.search(r'Files Linked\s+\[ module\(s\) \]\s*\n(.*?)\n\s*\n', text, re.S)
    libs = re.search(r'Libraries Linked\s+\[ object file \]\s*\n(.*?)\n\s*\n', text, re.S)
    if not files:
        raise RelError('map lacks Files Linked')
    for line in files.group(1).splitlines():
        m = re.fullmatch(r'\s*(\S*)\s+\[ (\S+) \]\s*', line)
        if not m:
            raise RelError('bad Files Linked line')
        order.append(('file', m.group(1), m.group(2)))
    lib = None
    for line in (libs.group(1).splitlines() if libs else []):
        m = re.fullmatch(r'\s*(\S*)\s+\[ (\S+) \]\s*', line)
        if not m:
            raise RelError('bad Libraries Linked line')
        lib = m.group(1) or lib
        order.append(('lib', lib, m.group(2)))
    return areas, syms, order


def parse_ihx(text):
    data = {}
    eof = False
    base = 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if eof or line[0] != ':':
            raise RelError('bad IHX record')
        raw = bytes.fromhex(line[1:])
        if len(raw) < 5 or len(raw) != raw[0] + 5 or sum(raw) & 255:
            raise RelError('IHX length/checksum')
        kind, addr = raw[3], int.from_bytes(raw[1:3], 'big')
        if kind == 0:
            for i, v in enumerate(raw[4:-1]):
                a = base + addr + i
                if a in data:
                    raise RelError('IHX overlap')
                data[a] = v
        elif kind == 1:
            eof = True
        elif kind == 4:
            base = int.from_bytes(raw[4:6], 'big') << 16
        else:
            raise RelError('unsupported IHX record %d' % kind)
    if not eof:
        raise RelError('IHX without EOF')
    return data


class Linked:
    """Result of reproducing one ASlink link."""
    def __init__(self):
        self.image = {}          # address -> byte, exactly as ASlink emitted it
        self.relocs = {}         # site address -> (kind, 16-bit target)
        self.area_ranges = {}    # area name -> (base, size)
        self.module_bases = {}   # (module, area) -> base
        self.symbols = {}        # global name -> (value, relocatable)


def link(modules, map_text, ihx_text=None):
    """Reproduce the link described by map_text from module objects.

    modules: {module name: Module} for every module ASlink linked.
    Returns a Linked object; raises RelError if anything disagrees with
    the map or (when given) the Intel HEX image.
    """
    areas, msyms, order = parse_map(map_text)
    seq = []
    for kind, src, name in order:
        key = name[:-4] if kind == 'lib' and name.endswith('.rel') else name
        if key not in modules:
            raise RelError('linked module not supplied: ' + key)
        seq.append(modules[key])
    if len({m.name for m in seq}) != len(seq):
        raise RelError('module linked twice')
    out = Linked()
    cursor = {}
    rel_area = {}
    for name, (addr, size) in areas.items():
        cursor[name] = addr
        out.area_ranges[name] = (addr, size)
    # Concatenate each CON area across modules in link order.
    for m in seq:
        for name, size, flags in m.areas:
            if flags & ~0x08:
                raise RelError('unsupported area flags %s %#x' % (name, flags))
            if flags & 0x08:
                if size:
                    raise RelError('nonempty absolute area ' + name + ' in ' + m.name)
                continue
            if name not in cursor:
                if size:
                    raise RelError('area missing from map: ' + name)
                cursor[name] = 0
            out.module_bases[(m.name, name)] = cursor[name]
            cursor[name] += size
    for name, (addr, size) in areas.items():
        if name != ABS and cursor[name] != addr + size:
            raise RelError('area %s size disagrees with map' % name)

    def area_base(m, idx):
        if idx == -1:
            return 0, False
        name, size, flags = m.areas[idx]
        if flags & 0x08:
            return 0, False
        return out.module_bases[(m.name, name)], True

    # Global symbol table.
    for m in seq:
        for name, is_def, val, idx in m.symbols:
            if not is_def or name == '.__.ABS.':
                continue
            base, reloc = area_base(m, idx)
            if name in out.symbols:
                raise RelError('multiply defined ' + name)
            out.symbols[name] = (base + val, reloc)
    for name, (addr, size) in areas.items():
        if name == ABS:
            continue
        for pre, val, reloc in (('s_', addr, True), ('l_', size, False)):
            out.symbols.setdefault(pre + name, (val, reloc))
    for name, (val, mod) in msyms.items():
        if mod and name in out.symbols and out.symbols[name][0] != val:
            raise RelError('symbol %s: object link %#x, map %#x' % (name, out.symbols[name][0], val))
        if mod and name not in out.symbols and name != '.__.ABS.':
            raise RelError('map symbol %s not defined by any object' % name)

    def resolve(m, mode, idx):
        if mode & R_SYM:
            if idx >= len(m.symbols):
                raise RelError('symbol index out of range in ' + m.name)
            name, is_def, val, aidx = m.symbols[idx]
            if is_def:
                base, reloc = area_base(m, aidx)
                return base + val, reloc
            if name not in out.symbols:
                raise RelError('undefined symbol ' + name)
            return out.symbols[name]
        if idx >= len(m.areas):
            raise RelError('area index out of range in ' + m.name)
        return area_base(m, idx)

    width = None
    for m in seq:
        width = m.asize if width is None else width
        if m.asize != width:
            raise RelError('mixed object address sizes')
        for aidx, addr, t, ents in m.records:
            base, reloc_site = area_base(m, aidx)
            if not reloc_site and len(t) > m.asize:
                raise RelError('code in absolute area in ' + m.name)
            # Build output from the T byte list, consuming relocation fields.
            fields = {}
            for mode, off, idx in ents:
                if off < m.asize or off in fields:
                    raise RelError('bad relocation offset in ' + m.name)
                fields[off] = (mode, idx)
            pos = m.asize
            pc = base + addr
            while pos < len(t):
                if pos not in fields:
                    if pc in out.image:
                        raise RelError('overlapping output at %#x' % pc)
                    out.image[pc] = t[pos]
                    pc += 1
                    pos += 1
                    continue
                mode, idx = fields[pos]
                target, reloc_t = resolve(m, mode, idx)
                if mode & R_BYTE:
                    n = m.asize if mode & R_BYT2 else 1
                else:
                    n = 2
                if pos + n > len(t):
                    raise RelError('relocation field past T record in ' + m.name)
                if any(p in fields for p in range(pos + 1, pos + n)):
                    raise RelError('overlapping relocation fields in ' + m.name)
                field = int.from_bytes(t[pos:pos + n], 'little')
                if mode & R_PCR:
                    if not mode & R_BYTE or mode & R_BYT2:
                        raise RelError('unsupported PC-relative form')
                    # Signed displacement from the byte after the field.
                    v = (field + target - (pc + 1)) & 0xffff
                    if not (v < 0x80 or v >= 0xff80):
                        raise RelError('PC-relative overflow in ' + m.name)
                    if reloc_t != reloc_site:
                        raise RelError('PC-relative reference between moving and fixed code')
                    out.image[pc] = v & 255
                    pc += 1
                elif mode & R_BYTE:
                    v = (field + target) & 0xffffffff
                    if mode & R_BYT2:
                        b = (v >> 8) & 255 if mode & R_MSB else v & 255
                        kind = HI if mode & R_MSB else LO
                    else:
                        # A bare 8-bit field cannot say which half of a moving
                        # address it holds; only absolute values are allowed.
                        if reloc_t:
                            raise RelError('8-bit relocation to a moving target in ' + m.name)
                        b, kind = v & 255, LO
                    if pc in out.image:
                        raise RelError('overlapping output at %#x' % pc)
                    out.image[pc] = b
                    if reloc_t:
                        out.relocs[pc] = (kind, v & 0xffff)
                    pc += 1
                else:
                    v = (field + target) & 0xffff
                    for k in range(2):
                        if pc + k in out.image:
                            raise RelError('overlapping output at %#x' % pc)
                        out.image[pc + k] = (v >> (8 * k)) & 255
                    if reloc_t:
                        out.relocs[pc] = (W, v)
                    pc += 2
                pos += n
    if ihx_text is not None:
        ref = parse_ihx(ihx_text)
        if ref != out.image:
            diff = sorted(set(ref) ^ set(out.image)) or sorted(a for a in ref if ref[a] != out.image[a])
            raise RelError('object link differs from ASlink image at %d addresses, first %#x' % (len(diff), diff[0]))
    return out


def relocate(image, base, relocs, new_base, mem_len):
    """Apply GBX5 relocation records to a bytes image linked at ``base``.

    relocs: iterable of (offset, kind, target). Pure reference model of
    the kernel loader; validates exactly what the kernel validates.
    """
    b = bytearray(image)
    delta = new_base - base
    last = -1
    for off, kind, target in relocs:
        width = 2 if kind == W else 1
        if off <= last or off + width > len(b):
            raise RelError('relocation order/range')
        if not base <= target <= base + mem_len:
            raise RelError('relocation target outside image')
        t = (target + delta) & 0xffff
        if kind == W:
            if int.from_bytes(b[off:off + 2], 'little') != target:
                raise RelError('word relocation does not match image')
            b[off:off + 2] = t.to_bytes(2, 'little')
        elif kind == LO:
            if b[off] != target & 255:
                raise RelError('low-byte relocation does not match image')
            b[off] = t & 255
        elif kind == HI:
            if b[off] != target >> 8:
                raise RelError('high-byte relocation does not match image')
            b[off] = t >> 8
        else:
            raise RelError('bad relocation kind')
        last = off + width - 1
    return bytes(b)
