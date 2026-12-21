#!/usr/bin/env python3
"""GBX5: the V11 native executable format (relocatable extents).

Header, 16 bytes, little endian:
  0  'GBX' 0x05
  4  u16 payload bytes P stored after the header (1..24576)
  6  u8  extra code banks E (0..5); each extra bank is a whole 4 KiB D000 segment
  7  u8  flags: bits 0-1 launch kind (0 normal/heap, 1 compact, 2 cooperative
         group, 3 foreground leader); bit 7 RELOC; bits 2-6 reserved, zero
  8  u16 memory bytes M of the primary segment from its base: stored bytes
         plus zero-filled data/BSS. A RELOC image occupies exactly M bytes.
  10 u16 entry offset from the base (must be zero)
  12 u16 relocation record count R (0 unless RELOC)
  14 u8  system-call ABI the image was built for (c_sdk/syscalls.py):
         6, or 0 for an ABI-5 image (direct tier only, still loadable)
  15 u8  reserved, zero
  16 P payload bytes, then R relocation records.

The primary segment is linked at D000. A RELOC image may be loaded at any
base b with b + M <= E000; every record then adds b - D000. Records are in
strictly ascending, non-overlapping site order. Each starts with a u16 LE
word: bits 0-13 site offset (< P), bits 14-15 kind:
  0 W   16-bit address at site                          2 bytes
  1 LO  low byte at site; next byte = target high byte  3 bytes
  2 HI  high byte at site; next byte = target low byte  3 bytes
  3 invalid
Every target (the 16-bit address before relocation) must lie in
[D000, D000 + M]; one-past-the-end is a valid pointer value. Images that are
not RELOC (multi-bank, cooperative groups, raw images without fixups) load
only at D000 in a whole bank of their own.
"""
import struct
try:
    from .syscalls import SYSCALL_ABI, LEGACY_ABI
except ImportError:
    from syscalls import SYSCALL_ABI, LEGACY_ABI

MAGIC = b'GBX\x05'
HEADER = 16
BASE = 0xD000
BANK = 4096
RELOC = 0x80
KIND_MASK = 0x03
W, LO, HI = 'W', 'LO', 'HI'
_KIND = {W: 0, LO: 1, HI: 2}
_NAME = {0: W, 1: LO, 2: HI}


class GBXError(ValueError):
    pass


def encode_relocs(relocs):
    out = bytearray()
    for off, kind, target in relocs:
        if not 0 <= off < 0x4000:
            raise GBXError('relocation offset out of range')
        out += struct.pack('<H', off | _KIND[kind] << 14)
        if kind == LO:
            out.append(target >> 8)
        elif kind == HI:
            out.append(target & 255)
    return bytes(out)


def pack(payload, mem_len=None, relocs=None, kind=0, extra_banks=0, entry=0, reloc=None, abi=SYSCALL_ABI):
    """Build a GBX5 file. relocs: [(offset, kind, target)] sorted by offset.

    reloc defaults to True for single-bank images given a relocation list
    and False when relocs is None (raw bytes whose addresses are unknown).
    """
    payload = bytes(payload)
    if reloc is None:
        # A relocation list (even an empty one) is a complete, linker-derived
        # statement about the image; None means "addresses unknown".
        reloc = relocs is not None and extra_banks == 0 and kind != 2
    relocs = sorted(relocs or [])
    if mem_len is None:
        mem_len = min(len(payload), BANK) if not extra_banks else BANK
    flags = kind | (RELOC if reloc else 0)
    body = encode_relocs(relocs) if reloc else b''
    if not reloc and relocs:
        raise GBXError('relocations on a fixed image')
    data = MAGIC + struct.pack('<HBBHHHH', len(payload), extra_banks, flags, mem_len, entry,
                               len(relocs) if reloc else 0, abi) + payload + body
    parse(data)
    return data


class Image:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def parse(data):
    """Validate a GBX5 file exactly as the kernel loaders do. Returns Image."""
    if len(data) < HEADER or data[:4] != MAGIC:
        raise GBXError('not a GBX5 image')
    plen, extra, flags, mem_len, entry, count, resv = struct.unpack('<HBBHHHH', data[4:16])
    if resv >> 8 or flags & 0x7c:
        raise GBXError('reserved header bits set')
    if resv not in (LEGACY_ABI, SYSCALL_ABI):
        raise GBXError('unsupported system-call ABI %d' % resv)
    kind, reloc = flags & KIND_MASK, bool(flags & RELOC)
    if not 1 <= plen <= 6 * BANK:
        raise GBXError('payload length')
    if extra > 5 or extra != (plen - 1) >> 12:
        raise GBXError('extra bank count does not match payload')
    if kind == 2 and extra != 1:
        raise GBXError('cooperative group needs exactly two banks')
    if kind in (1, 3) and extra:
        raise GBXError('compact/leader images are single bank')
    if reloc and (extra or kind == 2):
        raise GBXError('only single-bank images are relocatable')
    if not reloc and count:
        raise GBXError('relocation records on a fixed image')
    if not min(plen, BANK) <= mem_len <= BANK:
        raise GBXError('memory length')
    if entry != 0:
        raise GBXError('nonzero entry offset')
    payload = data[HEADER:HEADER + plen]
    if len(payload) != plen:
        raise GBXError('truncated payload')
    pos, relocs, last = HEADER + plen, [], -1
    for _ in range(count):
        if pos + 2 > len(data):
            raise GBXError('truncated relocation table')
        word = data[pos] | data[pos + 1] << 8
        off, k = word & 0x3fff, word >> 14
        if k == 3:
            raise GBXError('invalid relocation kind')
        name = _NAME[k]
        width = 2 if name == W else 1
        if off <= last:
            raise GBXError('relocations not ascending or overlapping')
        if off + width > plen:
            raise GBXError('relocation site outside payload')
        if name == W:
            target = payload[off] | payload[off + 1] << 8
            pos += 2
        else:
            if pos + 3 > len(data):
                raise GBXError('truncated relocation table')
            aux = data[pos + 2]
            target = (aux << 8 | payload[off]) if name == LO else (payload[off] << 8 | aux)
            pos += 3
        if not BASE <= target <= BASE + mem_len:
            raise GBXError('relocation target outside image')
        relocs.append((off, name, target))
        last = off + width - 1
    if pos != len(data):
        raise GBXError('trailing bytes after image')
    return Image(payload=payload, extra_banks=extra, kind=kind, reloc=reloc, mem_len=mem_len,
                 entry=entry, relocs=relocs, size=len(data), abi=resv)


def load(data, base=BASE):
    """Reference loader: the M bytes a RELOC image occupies at ``base``."""
    img = parse(data)
    if base != BASE and not img.reloc:
        raise GBXError('fixed image must load at D000')
    if not BASE <= base or base + img.mem_len > BASE + BANK:
        raise GBXError('extent outside bank')
    mem = bytearray(img.payload[:BANK].ljust(img.mem_len, b'\0'))
    delta = base - BASE
    for off, name, target in img.relocs:
        t = (target + delta) & 0xffff
        if name == W:
            mem[off:off + 2] = t.to_bytes(2, 'little')
        elif name == LO:
            mem[off] = t & 255
        else:
            mem[off] = t >> 8
    return bytes(mem)


def kind_of(data):
    """Launch kind of a GBX5 file (low two flag bits)."""
    return parse(data).kind


def set_kind(data, kind):
    img = parse(data)
    if img.reloc and kind == 2:
        raise GBXError('group images are fixed')
    b = bytearray(data)
    b[7] = (b[7] & ~KIND_MASK) | kind
    parse(bytes(b))
    return bytes(b)
