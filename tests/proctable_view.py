"""Semantic view of the generated process table for harness tests.

Tests address descriptors, PIDs and bank owners through kernel.proctable,
never through literal slot addresses, so the table may be re-laid out.
"""
from kernel import proctable as T
from kernel import state as S

class Table:
    NDESC = T.NDESC

    def __init__(self, cpu):
        self.c = cpu
        self.m = cpu.m

    def _w(self, base, d):
        return self.m[base + 2*d] | self.m[base + 2*d + 1] << 8

    def _sw(self, base, d, v):
        self.m[base + 2*d] = v & 255
        self.m[base + 2*d + 1] = v >> 8

    # group / scheduler
    def group_active(self): return bool(self.m[S.GROUP_ACTIVE])
    def set_group(self, on): self.m[S.GROUP_ACTIVE] = 1 if on else 0
    def current(self):
        v = self.m[S.CURRENT_PID]
        return v - 1 if v else None
    def set_current(self, d): self.m[S.CURRENT_PID] = d + 1
    def terminal(self):
        v = self.m[S.TERMINAL_PID]
        return v - 1 if v else None

    # descriptor fields
    def used(self, d): return bool(self.m[T.FLAGS + d] & T.F_USED)
    def flags(self, d): return self.m[T.FLAGS + d]
    def state(self, d): return self.m[T.STATE + d]
    def pid(self, d): return self._w(T.PID, d)
    def gen(self, d): return self._w(T.GEN, d)
    def ticks(self, d): return self._w(T.TICK, d)
    def set_ticks(self, d, v): self._sw(T.TICK, d, v)
    def turns(self, d): return self._w(T.TURN, d)
    def bank(self, d): return self.m[T.BANK + d]
    def exit(self, d): return self.m[T.EXIT + d]
    def parent(self, d):
        v = self.m[T.PARENTS + d]
        return v - 1 if v else None
    def waits_on(self, d):
        v = self.m[T.WAIT + d]
        return v - 1 if v else None
    def zombie(self, d):
        return self.used(d) and self.state(d) == 0 and bool(self.flags(d) & T.F_OWNED)

    def descriptors(self):
        return [d for d in range(T.NDESC) if self.used(d)]
    def live(self):
        return [d for d in self.descriptors() if self.state(d)]
    def by_pid(self, pid):
        for d in self.descriptors():
            if self.pid(d) == pid:
                return d
        return None
    def pids(self):
        return sorted(self.pid(d) for d in self.descriptors())

    # physical memory
    def bank_owner(self, bank):
        """(descriptor, is_lease) or None for a pool bank."""
        v = self.m[T.LEASES + bank - T.POOL_BANKS[0]]
        if v: return (v & 0x7f) - 1, True
        owners = self.extent_owners(bank)
        return (owners[0], False) if owners else None

    def extent_owners(self, bank):
        return [d for d in self.live() if self.bank(d) == bank]

    def extent(self, d):
        return (self.m[T.XBASE+d]*T.GRANULE, (self.m[T.XLAST+d]+1)*T.GRANULE)
    def bank_owners(self):
        return {b: self.bank_owner(b) for b in T.POOL_BANKS}
    def free_banks(self):
        return [b for b in T.POOL_BANKS if not self.bank_owner(b)]

    # bank-6 saved descriptor snapshots
    def saved_fds(self, d):
        b = self.c.wram[6]
        off = T.fds(d) - 0xd000
        return bytes(b[off:off + 16])
    def any_saved_fds(self):
        """True if any task FD (live fd table or bank-6 snapshots) is open."""
        if any(self.m[0xc090:0xc0a0]): return True
        for d in range(T.NDESC):
            s = self.saved_fds(d)
            if s and any(s[i] for i in range(0, 16, 4)): return True
        return False


class PyBoyMachine:
    """Adapter so Table reads a running PyBoy CGB: fixed WRAM and bank 6."""
    class _Fixed:
        def __init__(self, g): self.g = g
        def __getitem__(self, a):
            if isinstance(a, slice):
                return bytes(self.g.memory[a.start:a.stop])
            return self.g.memory[a]
        def __setitem__(self, a, v): raise TypeError('read-only PyBoy view')

    class _Banks:
        def __init__(self, g): self.g = g
        def __getitem__(self, bank):
            return bytes(self.g.memory[bank, 0xd000:0xe000])

    def __init__(self, g):
        self.m = self._Fixed(g)
        self.wram = self._Banks(g)


def pyboy_table(g):
    return Table(PyBoyMachine(g))
