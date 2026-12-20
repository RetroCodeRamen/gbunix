"""GBX6 segmented image container and reference extent-loader.

Each member is an independently relocatable GBX5 kind-0 or kind-1 image.
Its byte length bounds reads and relocation read-ahead. The logical bank
number is its one-based position, independent of mapper bank or base.
The GBX6 kernel loader is not implemented yet; never publish these as
factory programs until it is. This module is the format and allocator oracle.
"""
from dataclasses import dataclass
import struct
from c_sdk import gbx

MAGIC = b'GBX\x06'
HEADER = 8
MAX_SEGMENTS = 6
GRANULE = 16
POOL = (2, 3, 4, 5)
DESCRIPTORS = 9

def pack(members):
    members = tuple(bytes(m) for m in members)
    if not 2 <= len(members) <= MAX_SEGMENTS:
        raise gbx.GBXError('segment count')
    out = MAGIC + bytes((len(members), 0, 0, 0))
    for member in members:
        if len(member) > 65535:
            raise gbx.GBXError('segment file too large')
        out += struct.pack('<H', len(member)) + member
    parse(out)
    return out

def parse(data):
    data = bytes(data)
    if len(data) < HEADER or data[:4] != MAGIC:
        raise gbx.GBXError('not a GBX6 segmented image')
    count = data[4]
    if not 2 <= count <= MAX_SEGMENTS or data[5:8] != bytes(3):
        raise gbx.GBXError('invalid segment header')
    pos = HEADER
    members = []
    for _ in range(count):
        if pos + 2 > len(data):
            raise gbx.GBXError('truncated segment size')
        size, = struct.unpack_from('<H', data, pos)
        pos += 2
        if size < gbx.HEADER or pos + size > len(data):
            raise gbx.GBXError('invalid segment size')
        blob = data[pos:pos+size]
        m = gbx.parse(blob)
        if not m.reloc or m.extra_banks or m.kind not in (0, 1):
            raise gbx.GBXError('segment requires independent relocatable native image')
        members.append(blob)
        pos += size
    if pos != len(data):
        raise gbx.GBXError('trailing segment data')
    return tuple(members)

@dataclass(frozen=True)
class Extent:
    bank: int
    start: int
    granules: int
    @property
    def address(self):
        return gbx.BASE + self.start * GRANULE
    @property
    def end(self):
        return self.start + self.granules

class AdmissionError(ValueError):
    pass

def plan(data, occupied=(), leases=(), slots=DESCRIPTORS, root=False):
    """Return pinned logical-segment extents, or fail without side effects.

    Each segment consumes an extent descriptor. Segment 1 is the sole
    schedulable process descriptor. Others are resource-only slots. Root
    entry ABI keeps the full bank-1 reservation. A child uses banks 2..5.
    Distinct physical banks are preferred, then sharing within a bank is
    allowed. Caller-owned extents and leased banks are never overwritten.
    A bounded backtracking search across free intervals avoids false
    exhaustion from choosing one badly shaped gap first.
    """
    members = parse(data)
    if slots < len(members):
        raise AdmissionError('no descriptor')
    blocked = set(leases)
    if not blocked <= set(POOL):
        raise AdmissionError('invalid lease')
    used = list(occupied)
    for i, e in enumerate(used):
        if e.bank not in (1,*POOL) or not 0 <= e.start < e.end <= 256 or e.bank in blocked:
            raise AdmissionError('invalid occupied extent')
        if any(x.bank == e.bank and x.start < e.end and e.start < x.end for x in used[:i]):
            raise AdmissionError('overlapping occupied extents')
    need = [(gbx.parse(m).mem_len + GRANULE - 1)//GRANULE for m in members]
    placed = []
    if root:
        if any(e.bank == 1 for e in used):
            raise AdmissionError('root bank occupied')
        placed.append(Extent(1,0,256))
    def place(i):
        if i == len(need):
            return tuple(placed)
        banks = sorted((b for b in POOL if b not in blocked),
                       key=lambda b: (any(e.bank == b for e in placed), b))
        for b in banks:
            ext = sorted((e for e in used+placed if e.bank == b),key=lambda e:e.start)
            starts = (0, *(e.end for e in ext))
            for start in starts:
                e = Extent(b,start,need[i])
                if e.end > 256 or any(x.start < e.end and e.start < x.end for x in ext):
                    continue
                placed.append(e)
                result = place(i+1)
                if result is not None:
                    return result
                placed.pop()
        return None
    result = place(len(placed))
    if result is None:
        raise AdmissionError('no simultaneous extent placement')
    return result

def load(data, **kwargs):
    """Reference transaction: all extents are admitted before any load."""
    members = parse(data)
    extents = plan(data, **kwargs)
    return tuple((e, gbx.load(m,e.address).ljust(e.granules*GRANULE,b'\0'))
                 for e,m in zip(extents,members))

def target(data, extents, logical, address):
    """Translate raw FAR_CALL's D000-based logical entry to the active extent.

    Offsets must be in actual stored bytes; BSS/rounded pad aren't entries.
    This bounds ownership, not instruction decoding (native code is trusted).
    """
    members = parse(data)
    if not 1 <= logical <= len(members) or len(extents) != len(members):
        raise gbx.GBXError('invalid logical segment')
    i = logical - 1
    off = address - gbx.BASE
    if not 0 <= off < len(gbx.parse(members[i]).payload):
        raise gbx.GBXError('far target outside payload')
    e = extents[i]
    return e.bank, e.address+off
