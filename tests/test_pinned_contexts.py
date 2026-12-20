"""M2c3 pinned context pages: the emitted save/restore/release code itself.

Replaces the packed-allocator test (test_packed_contexts) with the same
adversarial intent for the pinned layout: worst-case alternating
shallow/deep contexts in all nine descriptors, first/last descriptors,
unchanged/grow/shrink saves, the legal SP boundary, corrupted SPL, header,
checksum and descriptor bounds (rejected before any copy, or for the
checksum before any resumed instruction), stale-context clearing on release
and group clear, untouched neighbour pages, and that every save/restore
step runs with IME off, never CALLs and maps only bank 6 and then the
resumed task's recorded bank.
"""
import random
from tests.test import CPU, sym
from kernel import proctable as T
from kernel.state import CURRENT_PID, GROUP_ACTIVE
from kernel.stack import GUARD, IRQ, REGS

PAGE = T.STACK_PAGE
POOL = (T.STACKS - 0xd000, T.SAVED_FDS - 0xd000)
CALLS = {0xcd, 0xc4, 0xcc, 0xd4, 0xdc} | {0xc7 + 8 * i for i in range(8)}


class TraceCPU(CPU):
    steps = 0
    trace = None

    def step(self):
        self.steps += 1
        if self.trace is not None:
            self.trace.append((self.pc, self.read(self.pc)))
        super().step()

    def write(self, a, v):
        if self.trace is not None and a & 0xffff == 0xff70:
            self.trace.append(('svbk', v & 7))
        super().write(a, v)


def fresh():
    c = TraceCPU().boot()
    c.wbank = 6; c.sp = 0xfffe
    c.m[T.SPL:T.SPL + T.NDESC] = bytes(T.NDESC)
    return c


def checksum(data):
    x = 0
    for b in data:
        x ^= b
        x = ((x << 1) | (x >> 7)) & 255
    return x


def save(c, d, sp, live=None, rng=None):
    """Run stack_save for descriptor d with live bytes at CF00+sp."""
    live = live if live is not None else rng.randbytes(256 - sp)
    c.sp = 0xfffe
    c.m[0xcf00 + sp:0xd000] = live
    c.wbank = 6
    c.r[0] = sp; c.r[1] = d
    c.trace = []; c.steps = 0
    c.runfunc('stack_save')
    tr = c.trace; c.trace = None
    assert not any(op == 0xfb for pc, op in tr if pc != 'svbk'), 'EI in save'
    assert not any(op in CALLS for pc, op in tr[1:] if pc != 'svbk'), 'save CALLs'
    assert not any(pc == 'svbk' for pc, _ in tr), 'save remaps WRAM'
    return c.steps, live


def restore(c, d, bank=1):
    """Dispatch descriptor d through the real stack_restore path."""
    c.m[CURRENT_PID] = d + 1
    c.m[T.BANK + d] = bank
    c.trace = []; c.steps = 0
    c.pc = sym['stack_restore']
    c.until(sym['proc_resume'])
    tr = c.trace; c.trace = None
    assert not any(op == 0xfb for pc, op in tr if pc != 'svbk'), 'EI before resume'
    assert not any(op in CALLS for pc, op in tr if pc != 'svbk'), 'restore CALLs'
    assert [v for pc, v in tr if pc == 'svbk'] == [6, bank]
    return c.steps


def expect_fault(c, label, mutate_ok=False):
    before_pool = bytes(c.wram[6]); before_stack = bytes(c.m[0xcf00:0xd000])
    before_spl = bytes(c.m[T.SPL:T.SPL + T.NDESC])
    c.trace = []
    c.until(sym[label])
    c.trace = None
    assert bytes(c.wram[6]) == before_pool, 'context bank written before fault'
    assert bytes(c.m[T.SPL:T.SPL + T.NDESC]) == before_spl
    if not mutate_ok:
        assert bytes(c.m[0xcf00:0xd000]) == before_stack, 'live stack written before fault'


def check_pages(c, sps, lives):
    pool = c.wram[6]
    for d in range(T.NDESC):
        page = pool[d * PAGE:(d + 1) * PAGE]
        if sps[d]:
            assert page[0] == sps[d] and page[1] == checksum(lives[d])
            assert page[sps[d]:] == lives[d]
        assert c.m[T.SPL + d] == sps[d]


def main():
    rng = random.Random(0x4d32)
    c = fresh()
    tail = bytes(c.wram[6][POOL[1]:])
    assert T.stack_page(0) == T.STACKS and T.stack_page(T.NDESC - 1) == T.STACKS + 256 * (T.NDESC - 1)
    assert T.STACKS + 256 * T.NDESC == T.SAVED_FDS
    lo, hi = T.STACK_MIN_SP, T.STACK_MAX_SP
    assert (lo, hi) == (GUARD + IRQ, 254 - REGS)

    # Worst case: alternating deepest/shallowest contexts in all nine
    # descriptors. A save costs exactly the same whatever the neighbours hold.
    sps = [0] * T.NDESC; lives = [b''] * T.NDESC
    save_cost = {}
    for pattern in ((lo, hi), (hi, lo)):
        for d in range(T.NDESC):
            sp = pattern[d % 2]
            n, live = save(c, d, sp, rng=rng)
            sps[d] = sp; lives[d] = live
            save_cost.setdefault(sp, set()).add(n)
            check_pages(c, sps, lives)
            assert bytes(c.wram[6][POOL[1]:]) == tail
    assert all(len(v) == 1 for v in save_cost.values()), save_cost
    save_deep, save_shallow = save_cost[lo].pop(), save_cost[hi].pop()

    # Restore every descriptor in a rotation that alternates shallow/deep
    # neighbours, including first and last; bytes and SP must round-trip.
    restore_cost = {}
    for d in [0, T.NDESC - 1, 1, T.NDESC - 2] + list(range(2, T.NDESC - 2)):
        c.m[0xcf00:0xd000] = rng.randbytes(256)
        n = restore(c, d, bank=1 + d % 5)
        assert c.sp == 0xcf00 + sps[d] and c.m[0xcf00 + sps[d]:0xd000] == lives[d]
        assert c.wbank == 1 + d % 5
        restore_cost.setdefault(sps[d], set()).add(n)
        c.wbank = 6
        check_pages(c, sps, lives)
    assert all(len(v) == 1 for v in restore_cost.values()), restore_cost
    restore_deep, restore_shallow = restore_cost[lo].pop(), restore_cost[hi].pop()
    # Linear in this task's live bytes only: (instr per byte) * (256-SP) + k.
    assert (save_deep - save_shallow) % (hi - lo) == 0
    assert (restore_deep - restore_shallow) % (hi - lo) == 0

    # Unchanged, grow and shrink re-saves of the first and last descriptor:
    # neighbours untouched; the cost depends on the new SP alone.
    for d in (0, T.NDESC - 1):
        for sp in (sps[d], lo + 7, hi - 3, sps[d]):
            others = [bytes(c.wram[6][k * PAGE:(k + 1) * PAGE]) for k in range(T.NDESC) if k != d]
            n, live = save(c, d, sp, rng=rng)
            assert n == save_deep + (sp - lo) * (save_shallow - save_deep) // (hi - lo)
            sps[d] = sp; lives[d] = live
            assert others == [bytes(c.wram[6][k * PAGE:(k + 1) * PAGE]) for k in range(T.NDESC) if k != d]
            check_pages(c, sps, lives)
    # 200 seeded random saves interleaved with restores.
    for _ in range(200):
        d = rng.randrange(T.NDESC)
        if rng.random() < 0.6:
            sps[d] = rng.randint(lo, hi); _, lives[d] = save(c, d, sps[d], rng=rng)
        else:
            restore(c, d); assert c.m[0xcf00 + sps[d]:0xd000] == lives[d]; c.wbank = 6
        check_pages(c, sps, lives)
    assert bytes(c.wram[6][POOL[1]:]) == tail

    # Illegal saved SP or descriptor: fault before the first context write.
    for sp, d, label in ((lo - 1, 3, 'stack_fault'), (hi + 1, 3, 'stack_fault'), (0, 3, 'stack_fault'),
                         (255, 3, 'stack_fault'), (100, T.NDESC, 'scheduler_fault'), (100, 255, 'scheduler_fault')):
        k = fresh(); k.wram[6][:] = c.wram[6]; k.m[T.SPL:T.SPL + T.NDESC] = c.m[T.SPL:T.SPL + T.NDESC]
        k.r[0] = sp; k.r[1] = d; k.push(0xff80); k.pc = sym['stack_save']
        expect_fault(k, label)

    # Corrupt restore inputs: rejected before any byte is copied to CF00.
    def corrupted(mut, label='stack_fault', d=4):
        k = fresh(); k.wram[6][:] = c.wram[6]; k.m[T.SPL:T.SPL + T.NDESC] = bytes(sps)
        k.m[CURRENT_PID] = d + 1; k.m[T.BANK + min(d, T.NDESC - 1)] = 2
        k.m[0xcf00:0xd000] = bytes(256)
        mut(k); k.pc = sym['stack_restore']
        expect_fault(k, label)
    for bad in (0, lo - 1, hi + 1, 255):
        corrupted(lambda k, bad=bad: k.m.__setitem__(T.SPL + 4, bad))
    # SPL legal but disagreeing with the page mirror (either direction).
    corrupted(lambda k: k.m.__setitem__(T.SPL + 4, sps[4] + 1 if sps[4] < hi else sps[4] - 1))
    corrupted(lambda k: k.wram[6].__setitem__(4 * PAGE, k.wram[6][4 * PAGE] ^ 1))
    # Descriptor beyond the table (CURRENT_PID = NDESC+1).
    corrupted(lambda k: None, 'scheduler_fault', d=T.NDESC)
    # Checksum byte or one live byte (first/last): the copy runs, but the
    # fault is taken before proc_resume, and no other page changes.
    for where in (1, sps[4], 255):
        k = fresh(); k.wram[6][:] = c.wram[6]; k.m[T.SPL:T.SPL + T.NDESC] = bytes(sps)
        k.m[CURRENT_PID] = 5; k.m[T.BANK + 4] = 2
        k.wram[6][4 * PAGE + where] ^= 0x10
        pool = bytes(k.wram[6]); k.pc = sym['stack_restore']
        k.until(sym['stack_fault'])
        assert bytes(k.wram[6]) == pool
        k.trace = []
        k.until(sym['stack_abort'])
        assert sym['proc_resume'] not in [pc for pc, _ in k.trace]

    # Release (every lifecycle path): SPL and page header cleared, neighbours
    # untouched; the stale page can no longer be restored.
    for d in (0, 4, T.NDESC - 1):
        others = [bytes(c.wram[6][k * PAGE:(k + 1) * PAGE]) for k in range(T.NDESC) if k != d]
        c.wbank = 6; c.r[1] = d; c.trace = []; c.runfunc('stack_release'); c.trace = None
        sps[d] = 0; lives[d] = b''
        assert c.m[T.SPL + d] == 0 and c.wram[6][d * PAGE:d * PAGE + 2] == b'\0\0'
        assert others == [bytes(c.wram[6][k * PAGE:(k + 1) * PAGE]) for k in range(T.NDESC) if k != d]
        k = fresh(); k.wram[6][:] = c.wram[6]; k.m[T.SPL:T.SPL + T.NDESC] = bytes(sps)
        k.m[CURRENT_PID] = d + 1; k.m[T.BANK + d] = 1; k.pc = sym['stack_restore']
        expect_fault(k, 'stack_fault')
        # Even a stale SPL restored by corruption cannot match the cleared mirror.
        k = fresh(); k.wram[6][:] = c.wram[6]; k.m[T.SPL:T.SPL + T.NDESC] = bytes(sps)
        k.m[T.SPL + d] = 100; k.m[CURRENT_PID] = d + 1; k.m[T.BANK + d] = 1; k.pc = sym['stack_restore']
        expect_fault(k, 'stack_fault')
    k = fresh(); before = bytes(k.wram[6]); k.r[1] = T.NDESC; k.push(0xff80); k.pc = sym['stack_release']
    k.until(sym['stack_fault']); assert bytes(k.wram[6]) == before

    # Group clear invalidates every page header and SPL.
    c.m[GROUP_ACTIVE] = 1
    c.runfunc('group_clear')
    assert not any(c.m[T.SPL:T.SPL + T.NDESC])
    assert all(c.wram[6][d * PAGE:d * PAGE + 2] == b'\0\0' for d in range(T.NDESC))
    assert c.wbank == 1

    print(f'Pinned save instructions: SP {lo} (246 live bytes) = {save_deep}, SP {hi} (8 bytes) = {save_shallow}')
    print(f'Pinned restore instructions: SP {lo} = {restore_deep}, SP {hi} = {restore_shallow}')
    print('PASS: nine alternating shallow/deep pages, first/last, unchanged/grow/shrink, 200 seeded save/restore,'
          ' SP/descriptor/header/checksum corruption, release and group clear, neighbours unchanged, IME off, no CALLs')


if __name__ == '__main__':
    main()
