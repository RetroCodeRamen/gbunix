"""V11 M3 stage 1: actual emitted backing sweep, ownership and cold-boot reclaim.

Runs the real kernel in the instruction harness on the 128 KiB profile and
on the mirrored 32 KiB profile (48 blocks). No SDCC needed. The suspend /
resume roundtrip itself is tests.test_swap (native SDCC workloads)."""
from tests.test import CPU, sym


class Masked(CPU):
    # Mirrored cartridge: MBC5 RAM bank lines above the mask are not wired.
    def __init__(self, mask, sram=None):
        super().__init__(sram); self.mask = mask

    def write(self, a, v):
        if 0x4000 <= a < 0x6000:
            v &= self.mask
        return super().write(a, v)
from tools.save_tool import inspect, capacity, addr, import_file
from kernel import proctable as T
from kernel.swap import MAGIC, SWAP_MAX_BLOCKS

MAP = 0x1c10            # SRAM offset of the allocation map (0xBC10, bank 0)
JFAULT = 0xcb27


def record(c, d):
    o = T.SWAPS - 0xd000 + 16 * d
    return c.wram[6], o


def tag(s, block, d, gen=0x0102, seq=0):
    a = addr(block)
    s[a:a + 5] = bytes((MAGIC, d + 1, gen & 255, gen >> 8, seq))


def sweep(c, mode):
    c.r[7] = mode          # A
    c.runfunc('swap_sweep')
    assert (c.bank, c.wbank) == (0, 1), (c.bank, c.wbank)


def free_blocks(s):
    return [i for i in range(1, capacity(s) + 1) if not s[MAP + i - 1]]


def case(make, label):
    c = make().boot()
    cap = capacity(c.sram)
    assert c.m[0xcb7e] == cap + 1 and not inspect(c.sram)[2]
    # A small file so the pool is not empty, then pick backing candidates.
    assert c.command('write keep hello world') == 'Saved.'
    free = free_blocks(c.sram)
    a, b, x, y = free[0], free[1], free[2], free[-1]
    # a, b: tagged backing listed by suspended descriptor 3; x: tagged for
    # descriptor 4 (not suspended: a leak); y: map 2 with a bad tag.
    for blk, d in ((a, 3), (b, 3), (x, 4)):
        tag(c.sram, blk, d, seq=0 if blk != b else 1)
        c.sram[MAP + blk - 1] = 2
    c.sram[MAP + y - 1] = 2
    c.sram[addr(y):addr(y) + 2] = b'\x00\x00'
    # Even a malformed file link pointing into backing cannot read, free
    # or reclassify a backing block through ordinary filesystem helpers.
    before = bytes(c.sram)
    for helper in ('chain_free', 'chain_mark'):
        c.r[7] = a
        c.runfunc(helper)
        assert bytes(c.sram) == before, helper
    c.r[7] = a
    c.runfunc('loadblock')
    assert c.m[0xcb01] == 0  # SLOT
    keep_file = bytes(c.sram)
    w, o = record(c, 3)
    w[o:o + 16] = bytes((2, 0, 31, 2, 0, 0, a, b) + (0,) * 8)
    c.m[T.STATE + 3] = T.S_SUSPENDED | T.S_READY
    c.m[T.FLAGS + 3] = T.F_USED | T.F_DYN
    # Write-blocked volume: the sweep must not touch the map at all.
    c.m[JFAULT] = 1
    before = bytes(c.sram)
    sweep(c, 1); sweep(c, 0)
    assert bytes(c.sram) == before
    c.m[JFAULT] = 0
    # Mode 1: listed blocks of a suspended process stay; the leak goes.
    sweep(c, 1)
    assert [c.sram[MAP + i - 1] for i in (a, b, x, y)] == [2, 2, 0, 2]
    # Data outside the map is never written by the sweep.
    after = bytearray(c.sram); after[MAP + x - 1] = 2
    assert bytes(after) == keep_file
    files, claimed, errors = inspect(c.sram)
    assert errors == ['block %d: untagged process backing' % y], errors
    # The descriptor is released (kill/orphan): its record no longer counts.
    c.m[T.STATE + 3] = 0
    sweep(c, 1)
    assert [c.sram[MAP + i - 1] for i in (a, b, x, y)] == [0, 0, 0, 2]
    # Untagged map-2 entries are never freed by the kernel: it cannot prove
    # ownership. The offline checker reports them.
    c.sram[MAP + y - 1] = 0
    assert not inspect(c.sram)[2]
    # Mode 0 (group teardown / boot) frees every tagged block regardless.
    for blk in (a, b):
        tag(c.sram, blk, 3); c.sram[MAP + blk - 1] = 2
    c.m[T.STATE + 3] = T.S_SUSPENDED | T.S_READY
    sweep(c, 0)
    assert c.sram[MAP + a - 1] == 0 and c.sram[MAP + b - 1] == 0
    c.m[T.STATE + 3] = 0; c.m[T.FLAGS + 3] = 0
    # Cold boot: power lost with backing allocated (e.g. mid-reservation,
    # after tag+claim but before the record). Boot reclaims every tagged
    # block; the user's file survives byte for byte.
    s = bytearray(c.sram)
    for k, blk in enumerate(free_blocks(s)[:SWAP_MAX_BLOCKS]):
        tag(s, blk, k % 9, seq=k); s[MAP + blk - 1] = 2
    assert not inspect(s)[2] and len(free_blocks(s)) == len(free) - SWAP_MAX_BLOCKS
    r = make(s).boot()
    assert len(free_blocks(r.sram)) == len(free) and not inspect(r.sram)[2]
    assert r.command('cat keep') == 'hello world'
    # The checker refuses a file that reaches a backing block.
    s = bytearray(import_file(r.sram, 'big', bytes(range(256)) * 3, 4))
    files, claimed, _ = inspect(s)
    blk = sorted(claimed)[0]
    s[MAP + blk - 1] = 2
    assert any('reachable from a file' in e for e in inspect(s)[2])
    print('PASS', label, 'capacity', cap, 'sweep keeps listed backing, frees leaks and released '
          'records, never frees untagged entries, never runs write-blocked; cold boot reclaims')


if __name__ == '__main__':
    case(lambda s=None: CPU(s), '128K')
    case(lambda s=None: Masked(3, s), '32K')
    print('PASS: V11 M3 backing ownership sweep on both profiles.')
