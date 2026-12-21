"""V11 M3c: freeing a workspace lease requests the automatic restore pass.

No SDCC. Real emitted kernel in the instruction harness, 128 KiB and mirrored
32 KiB profiles, with the M3b hand-built table helpers:

* an auto victim's bank is leased by another process; the restore pass
  refuses it (sw_range: leased bank) and clears its request;
* the lessee frees the bank through the real sys_bank_free path (no exit):
  the lease entry is cleared, the restore request is raised, and the
  return contract is unchanged (A=0, Z, NC; SVBK unchanged);
* the next syscall boundary restores the victim to its exact range with its
  image intact; no backing remains;
* with no auto-suspended image (POL_AUTO clear) or the policy off, freeing a
  lease raises nothing; a manual (explicit) suspension is never resumed.

Usage: python -m tests.test_swap_lease_release"""
from tests.test_swap_auto_direct import (Masked, CPU, table, victim, restore, call, suspended, map2,
                                         record, free_count, FOUR, NOTHING, IMG_LAST, S, abi)
from tools.save_tool import inspect
from kernel import proctable as T
from kernel.state import SWAP_POLICY, CURRENT_PID, NATIVE_ACTIVE
from kernel.swap import POL_ON, POL_PENDING, POL_AUTO, ORIGIN

LEASED_BANK = 0xcb71


def lease(c, bank, d):
    c.m[T.LEASES + bank - T.POOL_BANKS[0]] = T.LEASE | (d + 1)


def bank_free(c, d, bank):
    """sys_bank_free as descriptor d (its own bank mapped), B = leased bank."""
    c.m[CURRENT_PID] = d + 1; c.m[NATIVE_ACTIVE] = 1
    c.wbank = c.m[T.BANK + d]
    call(c, 'sys_bank_free', bc=bank << 8)
    res = (c.r[7], c.z, c.c, c.wbank)
    c.m[CURRENT_PID] = 1; c.wbank = 1
    return res


def case(make, label):
    c = make().boot()
    free0 = free_count(c)

    # Auto victim 4 (bank 5); then descriptor 2 leases the emptied bank 5.
    image = victim(c, FOUR, 4, policy=POL_ON | 3)
    c.m[SWAP_POLICY] &= ~POL_PENDING          # the admitted image already came and went
    lease(c, 5, 2)
    c.m[SWAP_POLICY] |= POL_PENDING
    assert restore(c) == NOTHING and suspended(c) == [4]        # leased: refused
    assert c.m[SWAP_POLICY] & (POL_PENDING | POL_AUTO) == POL_AUTO
    call(c, 'swap_boundary')
    assert suspended(c) == [4]                                   # nothing pending: no-op

    # The lessee frees the lease while it keeps running.
    assert bank_free(c, 2, 5) == (0, 1, 0, 3)                   # A=0, Z, NC, own bank mapped
    assert c.m[T.LEASES + 3] == 0 and c.m[T.STATE + 2] == S
    assert c.m[SWAP_POLICY] & POL_PENDING                       # restore requested
    call(c, 'swap_boundary')
    assert not suspended(c) and not map2(c)
    assert (c.m[T.BANK + 4], c.m[T.XBASE + 4], c.m[T.XLAST + 4]) == (5, 0, IMG_LAST)
    assert bytes(c.wram[5][0:len(image)]) == image
    assert record(c, 4)[ORIGIN] == 0
    assert restore(c) == NOTHING and c.m[SWAP_POLICY] & (POL_PENDING | POL_AUTO) == 0

    # No automatic image: freeing a lease requests nothing.
    for policy in (POL_ON, 0):
        table(c, {1: dict(bank=2), 2: dict(bank=3), 3: dict(bank=4)}, policy=policy)
        lease(c, 5, 2)
        assert bank_free(c, 2, 5) == (0, 1, 0, 3)
        assert c.m[T.LEASES + 3] == 0 and c.m[SWAP_POLICY] == policy

    # Manual T beside a lease release: never resumed automatically.
    table(c, {1: dict(bank=2), 2: dict(bank=3), 3: dict(bank=4)})
    assert abi(c, 2, 0x111, 1) == 0 and suspended(c) == [1]       # explicit suspend of PID 2
    assert record(c, 1)[ORIGIN] == 0
    lease(c, 2, 3)
    assert bank_free(c, 3, 2) == (0, 1, 0, 4)
    assert not c.m[SWAP_POLICY] & POL_PENDING                    # no auto image: no request
    c.m[SWAP_POLICY] |= POL_PENDING | POL_AUTO                   # even if one is requested
    call(c, 'swap_boundary')
    assert suspended(c) == [1] and c.m[T.BANK + 1] == 0
    assert abi(c, 2, 0x111, 2) == 0 and not suspended(c)          # explicit resume still works

    table(c, {})
    assert not map2(c) and free_count(c) == free0 and not inspect(c.sram)[2]
    print(f'PASS {label}: lease release requests one restore pass; exact restore at the next boundary; '
          f'unchanged A/Z/C/SVBK contract; no request without an auto image; manual T untouched', flush=True)


if __name__ == '__main__':
    case(lambda: CPU(), '128K')
    case(lambda: Masked(3), '32K')
    print('PASS: V11 M3c workspace-release restore notification on both profiles.')
