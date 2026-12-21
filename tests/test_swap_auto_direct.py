"""V11 M3b: the actual emitted automatic-backing services, driven directly.

No SDCC. Runs the real kernel in the instruction harness (128 KiB profile
and the mirrored 32 KiB profile) with a hand-built process table, then calls
the emitted entry points exactly as the kernel does:

* swap_evict (bank 1, what spawn calls when no extent fits) and the
  swap_auto service: opt-in, root-only control, headroom/segment/staged/
  write-blocked refusals, every victim exclusion, blocked-first preference,
  rotation, the fit proof (a victim whose removal would not make the span
  fit is never taken), ENOSPC and verify-failure rollback with no backing
  leak;
* release_slot's restore request and the swap_restore service through
  swap_boundary: same-range conflict, restore to the exact original range
  with the image byte-identical, explicit (manual T) suspensions never
  resumed, lost image terminated with 139 and its backing freed;
* proc_swap op 3 through the real ABI entry (sd_swap).

Usage: python -m tests.test_swap_auto_direct"""
from tests.test import CPU
from tools.save_tool import capacity, inspect, addr
from kernel import proctable as T
from kernel.state import (GROUP_ACTIVE, CURRENT_PID, TERMINAL_PID, SPAWN_MODE, SWAP_POLICY,
                          STREAM_BASE)
from kernel.segments import SEG_N, SEG_DIRECT
from kernel.swap import (MAGIC, PAYLOAD, HEADER, EREAD, POL_ON, POL_PENDING, POL_AUTO, POL_WOKE,
                         ORIGIN, SW_D)

MAP = 0x1c10
JFAULT = 0xcb27
SPAN = 0x7f                  # request: 128 granules (2 KiB)
IMG_LAST = 0x9f              # default victim: 160 granules (2,560 B, 6 blocks)
NOTHING = 1                  # swap_restore: nothing restored
EINVAL, EPERM = 0xffff, 0xfffd
FG = T.F_USED | T.F_DYN | T.F_FG
S = T.S_READY


class Masked(CPU):
    def __init__(self, mask, sram=None):
        super().__init__(sram); self.mask = mask

    def write(self, a, v):
        if 0x4000 <= a < 0x6000:
            v &= self.mask
        return super().write(a, v)


class Flip:
    """Corrupt the n-th SRAM write (A000-BFFF) while armed."""
    def __init__(self, cpu):
        self.n, self.armed = 0, None
        orig = cpu.write

        def write(a, v):
            if self.armed and 0xa000 <= a < 0xc000:
                self.n += 1
                if self.n == self.armed:
                    v ^= 0x5a
            return orig(a, v)
        cpu.write = write


def size(p):
    return 16 * (p.get('last', IMG_LAST) - p.get('base', 0) + 1)


def pattern(d, n):
    return bytes(((i * 7) ^ (d * 29) ^ (i >> 8)) & 255 for i in range(n))


def free_count(c):
    return sum(1 for i in range(capacity(c.sram)) if not c.sram[MAP + i])


def map2(c):
    return [i + 1 for i in range(capacity(c.sram)) if c.sram[MAP + i] == 2]


def record(c, d):
    o = T.SWAPS - 0xd000 + 16 * d
    return bytes(c.wram[6][o:o + 16])


def call(c, name, sp=0xcff0, a=0, bc=0, de=0):
    c.sp = sp
    c.r[7] = a; c.setpair(0, bc); c.setpair(1, de)
    c.runfunc(name)
    return c


def abi(c, pid, gen, op):
    """proc_swap through the real ABI entry (SDCC --sdcccall 0 stack args)."""
    c.sp = 0xcff0
    for v in (op, gen, pid):
        c.push(v & 0xffff)
    c.runfunc('sd_swap')
    c.sp += 6
    return c.pair(1)


def table(c, procs, policy=POL_ON, patch=None):
    """procs: {d: dict(bank, state, base, last, flags, wait, parent, fill)}."""
    for arr in ('STATE', 'SLEEP', 'BANK', 'FLAGS', 'XBASE', 'XLAST', 'WAIT', 'PARENTS', 'MAIL',
                'FULL', 'EXIT', 'SPL'):
        for d in range(T.NDESC):
            c.m[getattr(T, arr) + d] = 0
    for i in range(len(T.POOL_BANKS)):
        c.m[T.LEASES + i] = 0
    for i in range(4):
        c.m[STREAM_BASE + i] = 0
    c.m[GROUP_ACTIVE] = 1; c.m[CURRENT_PID] = 1; c.m[TERMINAL_PID] = 1
    c.m[SEG_N] = c.m[SEG_DIRECT] = c.m[SPAWN_MODE] = c.m[JFAULT] = c.m[T.INTERRUPT] = 0
    # Group teardown semantics for leftovers of the previous scenario.
    call(c, 'swap_sweep', a=0)
    assert not map2(c)
    c.m[SWAP_POLICY] = policy
    c.m[T.STATE] = S; c.m[T.BANK] = 1; c.m[T.XLAST] = 255; c.m[T.FLAGS] = T.F_USED
    for d in range(T.NDESC):
        c.m[T.PID + 2 * d] = d + 1; c.m[T.PID + 2 * d + 1] = 0
        c.m[T.GEN + 2 * d] = 0x10 + d; c.m[T.GEN + 2 * d + 1] = 1
    for d, p in procs.items():
        st = p.get('state', S)
        c.m[T.STATE + d] = st
        c.m[T.FLAGS + d] = p.get('flags', T.F_USED | T.F_DYN | T.F_OWNED)
        c.m[T.BANK + d] = p['bank']
        c.m[T.XBASE + d] = p.get('base', 0) if p['bank'] else 0
        c.m[T.XLAST + d] = p.get('last', IMG_LAST) if p['bank'] else 0
        c.m[T.SLEEP + d] = 10 if st == T.S_SLEEP else 0
        c.m[T.WAIT + d] = p.get('wait', 0)
        c.m[T.PARENTS + d] = p.get('parent', 1)
        if p['bank']:
            b = 16 * p.get('base', 0)
            c.wram[p['bank']][b:b + size(p)] = pattern(d, size(p))
    for k, v in (patch or {}).items():
        c.m[k] = v


FOUR = {1: dict(bank=2), 2: dict(bank=3), 3: dict(bank=4), 4: dict(bank=5)}


def evict(c, sp=0xcff0):
    """What spawn does on a failed fit: true iff exactly one victim was suspended."""
    c.m[T.LTGT] = SPAN
    w = c.wbank
    call(c, 'swap_evict', sp=sp)
    assert c.wbank == w, (c.wbank, w)                      # caller's SVBK restored
    return not c.c


def suspended(c):
    return [d for d in range(T.NDESC) if c.m[T.STATE + d] & T.S_SUSPENDED]


def fits(c, span=SPAN):
    call(c, 'ext_fit', bc=span)
    return not c.c


def refused(c, procs, policy=POL_ON, sp=0xcff0, patch=None):
    table(c, procs, policy, patch)
    was = suspended(c)
    assert not evict(c, sp), patch
    assert suspended(c) == was and not map2(c), (suspended(c), map2(c))
    assert c.m[SWAP_POLICY] == policy, hex(c.m[SWAP_POLICY])
    for d, p in procs.items():
        assert c.m[T.BANK + d] == p['bank'], d
        if p['bank']:
            b = 16 * p.get('base', 0)
            assert bytes(c.wram[p['bank']][b:b + size(p)]) == pattern(d, size(p))


def victim(c, procs, expect, policy=POL_ON, patch=None):
    table(c, procs, policy, patch)
    assert not fits(c)
    assert evict(c), ('no victim', expect)
    assert suspended(c) == [expect], (suspended(c), expect)
    d, p = expect, procs[expect]
    assert c.m[T.BANK + d] == c.m[T.XBASE + d] == c.m[T.XLAST + d] == 0
    rec = record(c, d)
    assert rec[0:3] == bytes((p['bank'], p.get('base', 0), p.get('last', IMG_LAST))), rec
    assert rec[ORIGIN] == 1, rec                                  # automatic origin
    blocks = list(rec[6:6 + rec[3]])
    assert rec[3] == -(-size(p) // PAYLOAD) and sorted(blocks) == map2(c), (blocks, map2(c))
    out = b''
    for k, blk in enumerate(blocks):
        a = addr(blk)
        assert bytes(c.sram[a:a + HEADER]) == bytes((MAGIC, d + 1, 0x10 + d, 1, k)), k
        out += bytes(c.sram[a + HEADER:a + HEADER + PAYLOAD])
    assert out[:size(p)] == pattern(d, size(p))
    want = (policy & 0xf0) | POL_PENDING | POL_AUTO | d
    assert c.m[SWAP_POLICY] == want, (hex(c.m[SWAP_POLICY]), hex(want))
    assert fits(c), 'the span must fit after the eviction'
    for k, q in procs.items():
        if k != d:
            assert c.m[T.BANK + k] == q['bank'] and not c.m[T.STATE + k] & T.S_SUSPENDED, k
    return pattern(d, size(p))


def restore(c):
    call(c, 'swap_restore')
    return c.pair(1)


def occupy(c, d, bank, base, last, flags=T.F_USED | T.F_DYN | T.F_OWNED):
    for k, v in dict(STATE=S, FLAGS=flags, BANK=bank, XBASE=base, XLAST=last, PARENTS=1).items():
        c.m[getattr(T, k) + d] = v


def case(make, label):
    c = make().boot()
    cap = capacity(c.sram)
    free0 = free_count(c)

    # ---- opt-in control through the real ABI entry ----
    table(c, FOUR, policy=0)
    assert abi(c, 0, 1, 3) == 0 and c.m[SWAP_POLICY] == POL_ON          # previous: off
    assert abi(c, 0, 1, 3) == 1 and abi(c, 0, 0, 3) == 1 and c.m[SWAP_POLICY] == 0
    for args in ((0, 2, 3), (2, 1, 3), (0, 0x101, 3), (0, 1, 0x103)):
        assert abi(c, *args) == EINVAL, args
    c.m[CURRENT_PID] = 2
    assert abi(c, 0, 1, 3) == EPERM and c.m[SWAP_POLICY] == 0            # root only
    c.m[CURRENT_PID] = 1
    c.m[SWAP_POLICY] = POL_PENDING | POL_AUTO | 3                        # other bits kept
    assert abi(c, 0, 1, 3) == 0 and c.m[SWAP_POLICY] == POL_ON | POL_PENDING | POL_AUTO | 3
    assert abi(c, 0, 0, 3) == 1 and c.m[SWAP_POLICY] == POL_PENDING | POL_AUTO | 3
    c.m[GROUP_ACTIVE] = 0
    assert abi(c, 0, 1, 3) == EINVAL                                     # outside a group
    assert abi(c, 2, 0x111, 4) == EINVAL

    # ---- refusals: nothing changes ----
    refused(c, FOUR, policy=0)                                           # default: off
    refused(c, FOUR, sp=0xcf30)                                          # stack headroom
    refused(c, FOUR, sp=0xc7f0)                                          # not the shared stack
    for patch in ({SEG_N: 1}, {SEG_DIRECT: 1}, {SPAWN_MODE: 2}, {SPAWN_MODE: 3}, {JFAULT: 1},
                  {GROUP_ACTIVE: 0}):
        refused(c, FOUR, patch=patch)
    # Every exclusion applied to all four candidates at once.
    refused(c, FOUR, patch={STREAM_BASE + i: d + 1 for i, d in enumerate((1, 2, 3, 4))})
    for flags in (FG, T.F_USED, T.F_USED | T.F_DYN | 0x20):             # foreground, prelinked, GBX6
        refused(c, {d: dict(p, flags=flags) for d, p in FOUR.items()})
    for st in (T.S_STAGED, T.S_READ, T.S_WRITE, T.S_SUSPENDED | S, 0):
        refused(c, {d: dict(p, state=st) for d, p in FOUR.items()})
    chain = {d: dict(bank=b, parent=d) for d, b in zip((1, 2, 3, 4), T.POOL_BANKS)}
    refused(c, chain, patch={TERMINAL_PID: 5})                           # owner 4, ancestors 3..1
    waited = {**FOUR, **{d + 4: dict(bank=0, state=T.S_WAIT, wait=d + 1) for d in range(1, 5)}}
    refused(c, waited)                                                   # a live parent waits on each
    refused(c, {1: dict(bank=2), 2: dict(bank=3), 3: dict(bank=4)},      # the bank-5 lease holder
            patch={T.LEASES + 3: T.LEASE | 2, CURRENT_PID: 3, TERMINAL_PID: 4})
    # No single removal makes 128 granules fit: every bank holds a 127-granule
    # candidate and a 129-granule foreground image.
    split = {}
    for i, bank in enumerate(T.POOL_BANKS):
        split[1 + i] = dict(bank=bank, base=0, last=0x7e)
        split[5 + i] = dict(bank=bank, base=0x7f, last=0xff, flags=FG)
    refused(c, split)

    # ---- choice ----
    victim(c, FOUR, 1)
    victim(c, {**FOUR, 3: dict(bank=4, state=T.S_SLEEP)}, 3)                 # blocked first
    victim(c, {**FOUR, 4: dict(bank=5, state=T.S_RECV)}, 4)
    victim(c, {**FOUR, 2: dict(bank=3, state=T.S_WAIT, wait=1)}, 2)
    victim(c, FOUR, 4, policy=POL_ON | 3)                                     # rotation
    victim(c, FOUR, 1, policy=POL_ON | 4)                                     # wraps past 8
    victim(c, FOUR, 2, patch={CURRENT_PID: 2})                                # never the caller
    victim(c, {**FOUR, 1: dict(bank=2, state=T.S_NEW)}, 1)
    victim(c, chain, 4, patch={TERMINAL_PID: 4})                              # 1..3 are ancestors
    victim(c, FOUR, 4, patch={STREAM_BASE + i: d + 1 for i, d in enumerate((1, 2, 3))})
    victim(c, {1: dict(bank=2), 2: dict(bank=3), 3: dict(bank=4)}, 2,
           patch={T.LEASES + 3: T.LEASE | 2})                                 # 1 holds bank 5
    proof = {1: dict(bank=2, base=0, last=0x3f), 5: dict(bank=2, base=0x40, last=0xff, flags=FG),
             2: dict(bank=3, last=0xff), 3: dict(bank=4, last=0xff), 4: dict(bank=5, last=0xff)}
    victim(c, proof, 2)                                                       # 1 would free 64 only

    # ---- automatic restore: same-range conflict, then exact restore ----
    image = victim(c, {**FOUR, 2: dict(bank=3, state=T.S_RECV)}, 2)
    c.m[T.MAIL + 2] = 42; c.m[T.FULL + 2] = 1                            # mail kept while suspended
    occupy(c, 5, 3, 0, SPAN)                                             # the admitted image
    c.wram[3][0:16 * (SPAN + 1)] = bytes([0xee]) * (16 * (SPAN + 1))
    assert restore(c) == NOTHING and suspended(c) == [2] and len(map2(c)) == 6
    assert c.m[SWAP_POLICY] & (POL_PENDING | POL_AUTO) == POL_AUTO       # pass done, image kept
    call(c, 'swap_boundary')                                             # nothing pending: no-op
    assert suspended(c) == [2]
    call(c, 'release_slot', a=6)                                         # the admitted image exits
    assert c.m[SWAP_POLICY] & POL_PENDING and c.m[T.BANK + 5] == 0
    call(c, 'swap_boundary', sp=0xcf30)                                  # too little headroom: later
    assert suspended(c) == [2] and c.m[SWAP_POLICY] & POL_PENDING
    call(c, 'swap_boundary')
    assert not suspended(c) and not map2(c)
    assert (c.m[T.BANK + 2], c.m[T.XBASE + 2], c.m[T.XLAST + 2]) == (3, 0, IMG_LAST)
    assert bytes(c.wram[3][0:len(image)]) == image
    assert c.m[T.STATE + 2] == S and c.m[T.WAIT + 2] == 0                # receive re-tests
    assert c.m[T.MAIL + 2] == 42 and c.m[T.FULL + 2] == 1
    assert record(c, 2)[ORIGIN] == 0 and record(c, 2)[3] == 0
    assert c.m[SWAP_POLICY] & POL_PENDING                                # next boundary continues
    assert restore(c) == NOTHING and c.m[SWAP_POLICY] & (POL_PENDING | POL_AUTO) == 0

    # ---- idle: everyone blocked while a restore is pending ----
    victim(c, FOUR, 1)
    c.m[T.STATE] = T.S_RECV                                              # root waits for mail
    for d in (2, 3, 4):
        c.m[T.STATE + d] = T.S_WAIT if d == 3 else T.S_SLEEP; c.m[T.SLEEP + d] = 5 if d != 3 else 0
    c.m[T.WAIT + 3] = 1
    c.m[SWAP_POLICY] &= ~POL_PENDING
    call(c, 'swap_idle_wake')
    assert c.c and c.m[T.STATE] == T.S_RECV                              # nothing pending: deadlock rule
    c.m[SWAP_POLICY] |= POL_PENDING
    call(c, 'swap_idle_wake')
    assert not c.c and c.r[7] == 0 and c.m[T.STATE] == S                 # root woken once
    assert c.m[SWAP_POLICY] & POL_WOKE
    c.m[T.STATE] = T.S_RECV
    call(c, 'swap_idle_wake')
    assert c.c and c.m[T.STATE] == T.S_RECV                              # second time: deadlock rule
    assert restore(c) == 0 and not suspended(c)                          # the root's boundary
    assert not c.m[SWAP_POLICY] & POL_WOKE
    c.m[T.STATE] = S
    for d in (2, 3, 4):
        c.m[T.STATE + d] = S; c.m[T.SLEEP + d] = 0; c.m[T.WAIT + d] = 0
    c.m[SWAP_POLICY] = POL_ON | POL_PENDING | POL_AUTO
    c.m[T.STATE] = T.S_SLEEP; c.m[T.SLEEP] = 3                           # only sleepers: never woken
    call(c, 'swap_idle_wake')
    assert c.c and c.m[T.STATE] == T.S_SLEEP

    # ---- explicit (manual T) suspension is never resumed automatically ----
    table(c, FOUR)
    assert abi(c, 3, 0x112, 1) == 0 and suspended(c) == [2]
    assert record(c, 2)[ORIGIN] == 0 and c.m[SWAP_POLICY] == POL_ON
    c.m[SWAP_POLICY] = POL_ON | POL_PENDING | POL_AUTO
    assert restore(c) == NOTHING and suspended(c) == [2] and c.m[SWAP_POLICY] == POL_ON
    occupy(c, 6, 3, 0, 0xff, flags=FG)                                   # fill bank 3 again
    assert not fits(c)
    assert evict(c) and suspended(c) == [1, 2] and record(c, 1)[ORIGIN] == 1
    for k in ('STATE', 'FLAGS', 'BANK', 'XBASE', 'XLAST'):
        c.m[getattr(T, k) + 6] = 0
    c.m[SWAP_POLICY] |= POL_PENDING
    assert restore(c) == 0 and suspended(c) == [2]                       # only the automatic one
    assert bytes(c.wram[2][0:16 * (IMG_LAST + 1)]) == pattern(1, 16 * (IMG_LAST + 1))
    assert abi(c, 3, 0x112, 2) == 0 and not suspended(c) and not map2(c)  # explicit resume

    # ---- explicit resume of an automatic victim; kill while auto-suspended ----
    victim(c, FOUR, 1)
    assert abi(c, 2, 0x111, 2) == 0 and not suspended(c) and record(c, 1)[ORIGIN] == 0
    victim(c, FOUR, 1)
    c.m[T.EXIT + 1] = 143
    call(c, 'release_slot', a=2)                                         # kill path, IME off
    assert not suspended(c) and not map2(c) and c.m[SWAP_POLICY] & POL_PENDING
    assert restore(c) == NOTHING and c.m[SWAP_POLICY] & (POL_PENDING | POL_AUTO) == 0

    # ---- lost image: never runs; terminated with 139, backing freed ----
    victim(c, FOUR, 1)
    c.sram[addr(record(c, 1)[6]) + HEADER + 17] ^= 0xff
    assert restore(c) == EREAD and c.m[SW_D] == 1
    victim(c, FOUR, 1)
    c.sram[addr(record(c, 1)[6]) + HEADER + 17] ^= 0xff
    call(c, 'swap_boundary')
    assert c.m[T.STATE + 1] == 0 and c.m[T.EXIT + 1] == 139 and not map2(c)

    # ---- rollback: ENOSPC and a failed verify leave nothing behind ----
    table(c, FOUR)
    taken = []
    for i in range(cap):
        if free_count(c) <= 9:
            break
        if not c.sram[MAP + i]:
            c.sram[MAP + i] = 1; taken.append(i)
    assert free_count(c) == 9                                            # < 6 + FLOOR
    refused(c, FOUR)
    for i in taken:
        c.sram[MAP + i] = 0
    f = Flip(c)
    table(c, FOUR)
    f.n, f.armed = 0, 40                       # 6 blocks x (5 tag + 1 map) writes, then payload
    assert not evict(c)
    f.armed = None
    assert not suspended(c) and not map2(c) and c.m[SWAP_POLICY] == POL_ON
    assert bytes(c.wram[2][0:16 * (IMG_LAST + 1)]) == pattern(1, 16 * (IMG_LAST + 1))

    c.m[GROUP_ACTIVE] = 0
    assert not inspect(c.sram)[2], inspect(c.sram)[2]
    assert free_count(c) == free0
    print('PASS', label, 'capacity', cap, ': opt-in root control, refusals, every exclusion,'
          ' blocked-first, rotation, fit proof, same-range conflict, exact restore, manual T'
          ' never auto-resumed, kill, lost image 139, ENOSPC and verify rollback')


if __name__ == '__main__':
    case(lambda s=None: CPU(s), '128K')
    case(lambda s=None: Masked(3, s), '32K')
    print('PASS: V11 M3b automatic backing services on both profiles.')
