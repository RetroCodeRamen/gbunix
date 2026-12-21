"""V11 M4a: generation-checked signals, driven through the real emitted kernel.

No SDCC. The actual ROM in the instruction harness, 128 KiB and mirrored
32 KiB profiles, hand-built process tables (M3b helpers). Every call goes
through the real ABI entry (sd_signal, slot 313B), the real scheduler-side
interrupt rule (interrupt_service -> sig_chord) or proc_info (sd_info).

* Argument and identity checks in their documented order: EINVAL (unknown
  signal, high byte, outside a group), ESRCH (unknown PID, either generation
  byte stale, a reused descriptor), EXITED (zombie), EPERM (root, self,
  child -> parent, unrelated job; the probe obeys the same policy). A refused
  call changes nothing.
* Probe (0): no effect on state, exit byte, signal byte or memory.
* Default actions: SIGINT 130, SIGTERM 143, SIGKILL 137, through the ordinary
  lifecycle: zombie keeps PID/generation/status, executable extent and
  workspace lease released, the waiting parent woken, a dynamic child of
  the victim orphan-terminated (143) with its identity ended.
* Catching: caught SIGINT/SIGTERM only set a pending bit in every live state
  (new, ready, mailbox/child/pipe wait, sleep, staged, SRAM-suspended);
  state, wait target, sleep count, extent and backing are untouched;
  a repeat while pending escalates to the default action; SIGKILL is never
  caught; a caught-and-suspended process terminated by escalation releases
  its backing; an explicit resume keeps the pending bit.
* Caller operations: catch mask set/previous, invalid masks/ops, pending
  read-and-clear.
* Start+Select (interrupt_service): caught SIGINT is recorded, a second
  chord or an uncaught owner ends it with 130 as before M4a; SVBK restored.
* proc_info(pid, PROC_SIGNALS).

Usage: python -m tests.test_signals"""
from tests.test_swap_auto_direct import (Masked, CPU, table, call, suspended, map2, free_count,
                                         abi as swap, S, IMG_LAST, pattern, size)
from tools.save_tool import inspect
from kernel import proctable as T
from kernel.state import GROUP_ACTIVE, CURRENT_PID, TERMINAL_PID
from kernel.monitor import F_SIGNALS, F_EXIT, F_STATE
from kernel.signals import (SIGINT, SIGKILL, SIGTERM, STATUS, P_INT, P_TERM, CAUGHT, OP_CATCH,
                            OP_PENDING, EINVAL, ESRCH, EPERM, EEXITED)

LIVE = (T.S_NEW, T.S_READY, T.S_RECV, T.S_WAIT, T.S_SLEEP, T.S_READ, T.S_WRITE, T.S_STAGED)
OWNED = T.F_USED | T.F_DYN | T.F_OWNED


def gen(d):
    return 0x110 + d          # table(): GEN[d] = 0x10+d, high byte 1


def sigbyte(c, d):
    return c.wram[6][T.SIGS - 0xd000 + d]


def setsig(c, d, v):
    c.wram[6][T.SIGS - 0xd000 + d] = v


def as_caller(c, d):
    c.m[CURRENT_PID] = d + 1
    c.wbank = c.m[T.BANK + d] or 1


def sig(c, pid, generation, s, caller=0):
    """proc_signal through the real ABI entry, as descriptor `caller`."""
    as_caller(c, caller)
    w = c.wbank
    c.sp = 0xcff0
    for v in (s, generation, pid):
        c.push(v & 0xffff)
    c.runfunc('sd_signal')
    c.sp += 6
    assert c.wbank == w, ('SVBK not restored', c.wbank, w)
    r = c.pair(1)
    as_caller(c, 0)
    return r


def info(c, pid, field):
    c.sp = 0xcff0
    for v in (field, pid):
        c.push(v)
    c.runfunc('sd_info')
    c.sp += 4
    return c.pair(1)


def snapshot(c):
    arrays = ('STATE', 'SLEEP', 'EXIT', 'MAIL', 'FULL', 'PARENTS', 'WAIT', 'BANK', 'FLAGS',
              'XBASE', 'XLAST')
    return ({a: bytes(c.m[getattr(T, a):getattr(T, a) + T.NDESC]) for a in arrays},
            bytes(c.wram[6][T.SIGS - 0xd000:T.SIGS - 0xd000 + T.NDESC]),
            bytes(c.m[T.LEASES:T.LEASES + len(T.POOL_BANKS)]),
            [bytes(c.wram[b]) for b in T.POOL_BANKS])


THREE = {1: dict(bank=2), 2: dict(bank=3), 3: dict(bank=4)}


def fresh(c, procs=THREE, **kw):
    table(c, procs, **kw)
    for d in range(T.NDESC):
        setsig(c, d, 0)
    c.m[TERMINAL_PID] = 1


def refusals(c):
    fresh(c)
    before = snapshot(c)
    for s in (1, 3, 8, 13, 16, 0x40, 0x102, 0x202):
        assert sig(c, 2, gen(1), s) == EINVAL, s
    assert sig(c, 9, 0x100, SIGTERM) == ESRCH                       # no held PID 9 with that gen
    assert sig(c, 30, gen(1), SIGKILL) == ESRCH                     # unknown PID
    assert sig(c, 2, gen(1) ^ 1, SIGKILL) == ESRCH                  # stale low byte
    assert sig(c, 2, gen(1) ^ 0x100, SIGKILL) == ESRCH              # stale high byte
    assert sig(c, -1, gen(1), SIGKILL) == ESRCH
    assert sig(c, 1, 0x110, SIGKILL) == EPERM                       # PID 1 (root) protected
    assert sig(c, 1, 0x110, 0) == EPERM
    assert sig(c, 3, gen(2), SIGKILL, caller=2) == EPERM            # self
    c.m[T.PARENTS + 3] = 3                                          # PID 4 is PID 3's child
    assert sig(c, 3, gen(2), SIGTERM, caller=3) == EPERM            # child -> parent
    assert sig(c, 2, gen(1), SIGTERM, caller=3) == EPERM            # unrelated job
    assert sig(c, 2, gen(1), 0, caller=3) == EPERM                  # probe: same policy
    c.m[T.PARENTS + 3] = 1
    c.m[GROUP_ACTIVE] = 0
    assert sig(c, 2, gen(1), SIGKILL) == EINVAL
    c.m[GROUP_ACTIVE] = 1
    assert snapshot(c) == before, 'a refused signal changed state'
    # A zombie still holds its identity but nothing can be delivered.
    c.m[T.STATE + 2] = 0; c.m[T.EXIT + 2] = 7; c.m[T.BANK + 2] = 0
    assert sig(c, 3, gen(2), SIGKILL) == EEXITED and c.m[T.EXIT + 2] == 7
    assert sig(c, 3, gen(2), 0) == EEXITED
    # A reused descriptor answers only to its new generation.
    c.m[T.GEN + 4] = 0x55
    c.m[T.STATE + 2] = S; c.m[T.BANK + 2] = 3
    assert sig(c, 3, gen(2), SIGKILL) == ESRCH and c.m[T.STATE + 2] == S
    # Probe: success and no effect, even on a catching process.
    fresh(c)
    setsig(c, 1, (P_INT | P_TERM) << CAUGHT)
    before = snapshot(c)
    assert sig(c, 2, gen(1), 0) == 0 and snapshot(c) == before


def defaults(c):
    for s in (SIGINT, SIGTERM, SIGKILL):
        # PID 2 (d1) with a workspace lease of bank 5 and a dynamic child
        # PID 4 (d3); the root waits for PID 2.
        fresh(c)
        c.m[T.LEASES + 3] = T.LEASE | 2
        c.m[T.PARENTS + 3] = 2
        c.m[T.STATE] = T.S_WAIT; c.m[T.WAIT] = 2
        img3 = bytes(c.wram[3])
        assert info(c, 2, F_SIGNALS) == 0
        assert sig(c, 2, gen(1), s) == 0, s
        assert c.m[T.STATE + 1] == 0 and c.m[T.EXIT + 1] == STATUS[s], (s, c.m[T.EXIT + 1])
        assert c.m[T.FLAGS + 1] & T.F_USED and (c.m[T.PID + 2], c.m[T.GEN + 2]) == (2, 0x11)
        assert c.m[T.BANK + 1] == c.m[T.XBASE + 1] == c.m[T.XLAST + 1] == 0
        assert c.m[T.LEASES + 3] == 0                                  # lease reclaimed
        assert c.m[T.STATE] == S and c.m[T.WAIT] == 0                  # parent woken
        assert c.m[T.FLAGS + 3] == 0 and c.m[T.EXIT + 3] == 143        # orphan ended
        assert c.m[T.STATE + 2] == S and bytes(c.wram[3]) == img3      # unrelated job untouched
        assert info(c, 2, F_STATE) == 0 and info(c, 2, F_EXIT) == STATUS[s]
        assert info(c, 2, F_SIGNALS) == 0
        assert sig(c, 2, gen(1), s) == EEXITED


def catching(c):
    # The target sets its own mask through the ABI.
    fresh(c)
    assert sig(c, 0, P_TERM, OP_CATCH, caller=1) == 0
    assert sig(c, 0, P_INT | P_TERM, OP_CATCH, caller=1) == P_TERM     # previous mask
    assert sigbyte(c, 1) == (P_INT | P_TERM) << CAUGHT
    for bad in ((0, 4, OP_CATCH), (0, 0x101, OP_CATCH), (0, 0, 0x42), (0, 0, 0x140)):
        assert sig(c, *bad, caller=1) == EINVAL, bad
    assert sigbyte(c, 1) == (P_INT | P_TERM) << CAUGHT
    assert info(c, 2, F_SIGNALS) == (P_INT | P_TERM) << CAUGHT
    before = snapshot(c)
    assert sig(c, 2, gen(1), SIGTERM) == 0                           # recorded only
    assert sigbyte(c, 1) == ((P_INT | P_TERM) << CAUGHT) | P_TERM
    assert snapshot(c)[0] == before[0] and snapshot(c)[3] == before[3]
    assert sig(c, 2, gen(1), SIGINT) == 0
    assert info(c, 2, F_SIGNALS) == ((P_INT | P_TERM) << CAUGHT) | P_INT | P_TERM
    # Read-and-clear by the target; the mask stays.
    assert sig(c, 0, 0, OP_PENDING, caller=1) == P_INT | P_TERM
    assert sig(c, 0, 0, OP_PENDING, caller=1) == 0
    assert sigbyte(c, 1) == (P_INT | P_TERM) << CAUGHT
    # Escalation: a repeat while pending takes the default action.
    assert sig(c, 2, gen(1), SIGINT) == 0 and c.m[T.STATE + 1] == S
    assert sig(c, 2, gen(1), SIGINT) == 0 and c.m[T.STATE + 1] == 0
    assert c.m[T.EXIT + 1] == 130
    # SIGKILL is never caught.
    fresh(c)
    setsig(c, 2, (P_INT | P_TERM) << CAUGHT)
    assert sig(c, 3, gen(2), SIGKILL) == 0 and c.m[T.EXIT + 2] == 137 and c.m[T.STATE + 2] == 0
    # Uncaught TERM while INT is caught: default.
    fresh(c)
    setsig(c, 2, P_INT << CAUGHT)
    assert sig(c, 3, gen(2), SIGTERM) == 0 and c.m[T.EXIT + 2] == 143
    # Dropping the catch: the pending bit stays reported, the next one is default.
    fresh(c)
    setsig(c, 1, P_TERM << CAUGHT)
    assert sig(c, 2, gen(1), SIGTERM) == 0 and sigbyte(c, 1) == (P_TERM << CAUGHT) | P_TERM
    assert sig(c, 0, 0, OP_CATCH, caller=1) == P_TERM and sigbyte(c, 1) == P_TERM
    assert sig(c, 2, gen(1), SIGTERM) == 0 and c.m[T.EXIT + 1] == 143


def states(c):
    """Caught signals leave every live state, wait target and image alone."""
    for st in LIVE:
        fresh(c, {1: dict(bank=2, state=st, wait=3 if st == T.S_WAIT else 0), 2: dict(bank=3)})
        setsig(c, 1, P_TERM << CAUGHT)
        sleep = c.m[T.SLEEP + 1]
        before = snapshot(c)
        assert sig(c, 2, gen(1), SIGTERM) == 0, st
        after = snapshot(c)
        assert after[0] == before[0] and after[3] == before[3], st
        assert c.m[T.SLEEP + 1] == sleep and sigbyte(c, 1) == (P_TERM << CAUGHT) | P_TERM
        assert sig(c, 2, gen(1), SIGTERM) == 0 and c.m[T.STATE + 1] == 0, st   # escalation
        assert c.m[T.EXIT + 1] == 143 and c.m[T.BANK + 1] == 0


def suspended_target(c):
    free0 = free_count(c)
    # Explicitly suspended to SRAM, catching TERM: recorded, image stays in backing.
    fresh(c, {1: dict(bank=2, state=T.S_RECV), 2: dict(bank=3)})
    setsig(c, 1, P_TERM << CAUGHT)
    assert swap(c, 2, gen(1), 1) == 0 and suspended(c) == [1]
    blocks = map2(c)
    assert blocks and c.m[T.BANK + 1] == 0
    assert sig(c, 2, gen(1), SIGTERM) == 0
    assert suspended(c) == [1] and map2(c) == blocks and sigbyte(c, 1) & P_TERM
    assert sig(c, 2, gen(1), 0) == 0                                 # probe a suspended process
    assert swap(c, 2, gen(1), 2) == 0 and not suspended(c) and not map2(c)
    assert bytes(c.wram[2][:size({})]) == pattern(1, size({}))
    # M3 resume wakes a blocked process (receive re-tests); the pending bit survives.
    assert c.m[T.STATE + 1] == S and sigbyte(c, 1) == (P_TERM << CAUGHT) | P_TERM
    # Suspended, default action: terminated, backing freed, parent can collect.
    for s, caught in ((SIGKILL, 0), (SIGTERM, 0), (SIGINT, P_INT << CAUGHT | P_INT)):
        fresh(c, {1: dict(bank=2, state=T.S_SLEEP), 2: dict(bank=3)})
        setsig(c, 1, caught)
        assert swap(c, 2, gen(1), 1) == 0 and map2(c)
        assert sig(c, 2, gen(1), s) == 0, s
        assert not suspended(c) and not map2(c) and c.m[T.STATE + 1] == 0
        assert c.m[T.EXIT + 1] == STATUS[s] and c.m[T.FLAGS + 1] & T.F_USED
    table(c, {})
    assert free_count(c) == free0 and not inspect(c.sram)[2]


def chord(c):
    """Start+Select latch, as the scheduler services it (IME off, new stack)."""
    def press(d):
        c.m[T.INTERRUPT] = 0x80 | (d + 1)
        c.m[TERMINAL_PID] = d + 1
        c.wbank = 6                                                  # after context_save
        live = c.m[T.STATE + d]
        call(c, 'interrupt_service')
        assert c.m[T.INTERRUPT] == 0x80
        if c.m[T.STATE + d] == live:                                 # recorded only
            assert c.wbank == 6, c.wbank

    fresh(c, {1: dict(bank=2, state=T.S_SLEEP, flags=OWNED | T.F_FG), 2: dict(bank=3)})
    c.m[T.STATE] = T.S_WAIT; c.m[T.WAIT] = 2
    setsig(c, 1, P_INT << CAUGHT)
    press(1)
    assert c.m[T.STATE + 1] == T.S_SLEEP and sigbyte(c, 1) == (P_INT << CAUGHT) | P_INT
    assert c.m[T.STATE] == T.S_WAIT                                  # root still waits
    press(1)                                                         # second chord
    assert c.m[T.STATE + 1] == 0 and c.m[T.EXIT + 1] == 130 and c.m[T.STATE] == S
    # Uncaught: unchanged M2e behaviour.
    fresh(c, {1: dict(bank=2, flags=OWNED | T.F_FG), 2: dict(bank=3)})
    press(1)
    assert c.m[T.STATE + 1] == 0 and c.m[T.EXIT + 1] == 130 and c.m[T.STATE + 2] == S
    # Pending bit taken in between: the next chord is recorded again.
    fresh(c, {1: dict(bank=2, flags=OWNED | T.F_FG)})
    setsig(c, 1, P_INT << CAUGHT)
    press(1)
    assert sig(c, 0, 0, OP_PENDING, caller=1) == P_INT
    press(1)
    assert c.m[T.STATE + 1] == S and sigbyte(c, 1) == (P_INT << CAUGHT) | P_INT
    # Root is never interrupted (unchanged).
    fresh(c)
    c.m[T.INTERRUPT] = 0x81; c.m[TERMINAL_PID] = 1
    call(c, 'interrupt_service')
    assert c.m[T.STATE] == S


def case(make, label):
    c = make().boot()
    free0 = free_count(c)
    refusals(c)
    defaults(c)
    catching(c)
    states(c)
    suspended_target(c)
    chord(c)
    table(c, {})
    assert not map2(c) and free_count(c) == free0 and not inspect(c.sram)[2]
    print(f'PASS {label}: checks in order, probe, default 130/143/137 with exact reclamation and '
          f'orphan ending, catch/pending/escalation in every live and suspended state, '
          f'SIGKILL uncatchable, Start+Select as SIGINT, PROC_SIGNALS', flush=True)


if __name__ == '__main__':
    case(lambda: CPU(), '128K')
    case(lambda: Masked(3), '32K')
    print('PASS: V11 M4a signals on both profiles.')
