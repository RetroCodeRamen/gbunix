"""V11 M1b process table layout: one generated source for every consumer.

Identity, descriptor storage and physical banks are independent:

* A *logical PID* is a 15-bit number (1 = session root, children 2..PID_MAX,
  wrapping to 2 and skipping every PID still held by a descriptor). It is
  what userspace sees. PIDs never imply an address or a bank.
* A *descriptor* d (0..NDESC-1) is kernel-internal storage: hot fields in
  fixed WRAM arrays and one context record in WRAM bank 6. Kernel fields
  that name a process (CURRENT, TERMINAL, PARENT, WAIT, stream endpoints,
  bank owners) store d+1, with 0 meaning none. Descriptor 0 is the session
  root role; no other code infers authority from a PID value.
* A *bank* is physical WRAM. Banks 2..5 form one pool shared by child
  executables and workspace leases (bank 5 is no longer workspace-only).
  Bank 1 is the root's executable bank. A finished-but-uncollected child
  keeps its descriptor (PID, generation, exit status, name) and no bank.
* An *extent* (V11 M2) is the part of a bank an executable occupies:
  granules XBASE[d]..XLAST[d] (inclusive) of GRANULE bytes from D000. A
  relocatable GBX5 image gets exactly ceil(memory length / GRANULE)
  granules anywhere they fit; several independently linked images share a
  bank. A fixed image (and the root) owns granules 0..255, the whole bank.
  Extents are pinned: a live image never moves. Bank occupancy is derived
  from BANK/XBASE/XLAST of live descriptors; LEASES records only workspace
  leases, and a leased bank holds no extent.

NDESC is not a process policy. It is the number of context records that
fit in bank 6 with the worst-case 349-byte admission reservation and
verified fixed WRAM placement. Shell history moved to bank 7 after the
legacy hook page; see context_capacity().
M2c3 stores each saved stack in its descriptor's pinned 256-byte page
(STACKS + 256*d), so saving or restoring one task never depends on any
other task's stack size and no dispatch path compacts or moves records.
The arrays are sized from NDESC; enlarging them requires verification of
layout constraints.
"""

BANK_BYTES = 4096
CTX_BANK = 6
STACK_PAGE = 256          # pinned context page per descriptor
STACK_HEADER = 2          # page[0] SP mirror, page[1] checksum
STACK_MIN_SP = 10
STACK_MAX_SP = 246         # 254 - REGS (kernel/stack.py)
FD_BYTES = 16
CWD_BYTES = 1
NAME_BYTES = 38
ARG_BYTES = 38
HIST_BYTES = 32 * 38 + 38  # 32 entries plus draft (kernel/console_history)
CONTEXT_BYTES = STACK_PAGE + FD_BYTES + CWD_BYTES + NAME_BYTES + ARG_BYTES
POOL_BANKS = (2, 3, 4, 5)  # child executables or workspace leases
ROOT_BANK = 1
PID_MAX = 32767
GEN_MAX = 32767
LEASE = 0x80               # LEASES bit: set on every lease entry (with descriptor+1)
GRANULE = 16               # extent allocation unit, bytes
GRANULES = BANK_BYTES // GRANULE

# Process states (STATE array). Wait reason and target are separate.
S_FREE, S_NEW, S_READY, S_RECV, S_WAIT, S_SLEEP = 0, 1, 2, 3, 4, 8
S_STAGED = 5              # loaded, not eligible until stream binding commits
S_READ, S_WRITE = 10, 11   # kernel/streams READ_WAIT / WRITE_WAIT
STATES = (S_FREE, S_NEW, S_READY, S_RECV, S_WAIT, S_SLEEP, S_READ, S_WRITE, S_STAGED)
# V11 M3: bit 7 of STATE marks a live process whose image is held in SRAM
# backing (kernel/swap.py). The low bits keep its wait reason. Every
# runnable test (STATE-1 < 2) and every exact wake comparison therefore
# skips it with no added scheduler or ISR work.
S_SUSPENDED = 0x80
SUSPENDABLE = (S_NEW, S_READY, S_RECV, S_WAIT, S_SLEEP, S_READ, S_WRITE)

# FLAGS bits.
F_USED, F_DYN, F_OWNED, F_FG = 1, 2, 4, 8
F_HEAP = 16  # ordinary native image; may grow its pinned primary extent


def context_capacity(hist=0):
    """Descriptors whose worst-case contexts fit in bank 6 with history."""
    n = (BANK_BYTES - hist) // CONTEXT_BYTES
    return min(n, BANK_BYTES // STACK_PAGE)


NDESC = 9  # verified fixed-WRAM placement limit, not a PID or bank limit
assert NDESC <= context_capacity()

# Bank 6: pinned stack pages, then descriptor arrays.
# Bank 7: hook payload D000-D0FA, shell history D100-D5E5.
STACKS = 0xd000
SAVED_FDS = STACKS + STACK_PAGE * NDESC
CWDS = SAVED_FDS + FD_BYTES * NDESC
PATHS = CWDS + CWD_BYTES * NDESC
ARGS = PATHS + NAME_BYTES * NDESC
CTX_END = ARGS + ARG_BYTES * NDESC
# V11 M3: one 16-byte suspension record per descriptor, also in bank 6,
# after the descriptor arrays (kernel/swap.py). Only meaningful while the
# descriptor's STATE has S_SUSPENDED set.
SWAP_REC = 16
SWAP_MAX_BLOCKS = 9        # ceil(4096 / 504): a whole-bank image
SWAPS = (CTX_END + 15) & ~15
SWAPS_END = SWAPS + SWAP_REC * NDESC
assert SWAPS_END <= 0xd000 + BANK_BYTES and SWAPS // 256 == (SWAPS_END - 1) // 256
# V11 M4a: one signal byte per descriptor (kernel/signals.py), bank 6, after
# the suspension records: bits 0-1 pending SIGINT/SIGTERM, bits 4-5 caught.
# Cleared for all descriptors at group start and for each spawned descriptor.
SIGS = SWAPS_END
SIGS_END = SIGS + NDESC
assert SIGS_END <= 0xd000 + BANK_BYTES and SIGS // 256 == (SIGS_END - 1) // 256
HIST_BANK = 7
HIST_BASE = 0xd100
HIST_DRAFT = HIST_BASE + 32 * 38
assert HIST_DRAFT + 38 <= 0xe000
assert CTX_END <= 0xd000 + BANK_BYTES, hex(CTX_END)
assert SAVED_FDS % 256 + FD_BYTES * NDESC <= 256  # fds(d) needs no carry
assert CWDS // 256 == (CWDS + NDESC - 1) // 256


assert STACK_HEADER <= STACK_MIN_SP  # header bytes are never live stack


def stack_page(d):
    """Bank-6 address of descriptor d's pinned context page."""
    if not 0 <= d < NDESC:
        raise ValueError('invalid descriptor')
    return STACKS + STACK_PAGE * d


def stack_copy_bytes(sp):
    """Live bytes copied by one save or restore of saved SP low sp."""
    if not STACK_MIN_SP <= sp <= STACK_MAX_SP:
        raise ValueError('invalid saved SP')
    return 256 - sp
def fds(d): return SAVED_FDS + FD_BYTES * d
def cwd(d): return CWDS + d
def path(d): return PATHS + NAME_BYTES * d
def args(d): return ARGS + ARG_BYTES * d


# Fixed WRAM placement. Regions were verified free by a static operand scan
# of the M1a ROM and a dynamic read/write trace of 25 regression modules on
# the M1a kernel (docs/M1B-PROCESS-TABLE.md section 3), or were freed by this change
# (old four-slot generation/unreaped/workspace-owner bytes at C9E4-C9EF).
# CAF2-CAF3 belong to factory recovery (factory_rec_range), so the CAD0
# region stops at CAF2.
FREE_REGIONS = ((0xcc00, 0xcc40), (0xcc9c, 0xcd00), (0xcad0, 0xcaf2), (0xc9e4, 0xca00))

ARRAYS = (  # name, bytes per descriptor; every array stays inside one page
    ('STATE', 1), ('SLEEP', 1), ('SPL', 1), ('EXIT', 1), ('MAIL', 1),
    ('FULL', 1), ('PARENTS', 1), ('WAIT', 1), ('BANK', 1), ('FLAGS', 1),
    ('XBASE', 1), ('XLAST', 1),
    ('TURN', 2), ('TICK', 2), ('PID', 2), ('GEN', 2),
)
# YSAVE: BC/HL across the yield pre-check, which runs before the stack
# preflight and so may not push.
# XI/XS/XE/XBEST/XFOUND: extent-fit scratch (kernel/extents.py), IME-safe
# because only spawn and bank-15 queries use it and neither is reentrant.
# LHDR..LTGT: GBX5 loader scratch (second header half, base, payload length,
# next legal relocation site, record word).
# QLEFT: timer ticks left in the running task's quantum (M2d), PREEMPT: a
# due dispatch (1), or a real timer IRQ observed pending at dispatch (2). ISCR:
# interrupt-private scratch (the ISR is not reentrant).
GLOBALS = (('NEXT_PID', 2), ('BIRTH', 2), ('EPOCH', 2), ('LEASES', len(POOL_BANKS)), ('YSAVE', 4),
           ('XI', 1), ('XS', 1), ('XE', 1), ('XBEST', 1), ('XFOUND', 1),
           ('LHDR', 8), ('LBASE', 2), ('LPAY', 2), ('LNEXT', 2), ('LTGT', 2),
           ('QLEFT', 1), ('PREEMPT', 1), ('ISCR', 1), ('SEGLOAD', 8))


def _place():
    cursor = [list(r) for r in FREE_REGIONS]
    out = {}
    items = [(n, w * NDESC) for n, w in ARRAYS] + list(GLOBALS)
    # Largest first keeps every array page-local and packed.
    for name, size in sorted(items, key=lambda x: -x[1]):
        for r in cursor:
            if r[1] - r[0] >= size and r[0] // 256 == (r[0] + size - 1) // 256:
                out[name] = r[0]
                r[0] += size
                break
        else:
            raise ValueError('process table does not fit: ' + name)
    return out


ADDR = _place()
globals().update(ADDR)
# Byte 7 of segment-loader reservation is not used by the loader.
INTERRUPT = SEGLOAD + 7  # bit 7: chord held; low nibble: pending terminal descriptor+1
TABLE_BYTES = sum(w * NDESC for _, w in ARRAYS) + sum(s for _, s in GLOBALS)
REGIONS = tuple(sorted(
    (('process table ' + n.lower(), ADDR[n], ADDR[n] + w * NDESC) for n, w in ARRAYS)
)) + tuple(('process table ' + n.lower(), ADDR[n], ADDR[n] + s) for n, s in GLOBALS)


def layout():
    """Machine-readable layout for dist/PROCESS-LAYOUT.json and tests."""
    return {
        'descriptors': NDESC,
        'stack_pool_bytes': STACK_PAGE * NDESC,
        'stack_record_header_bytes': STACK_HEADER,
        'stack_storage': 'pinned 256-byte page per descriptor; header [0] SP mirror, [1] checksum; live bytes at offsets SP..255',
        'stack_saved_sp_range': [STACK_MIN_SP, STACK_MAX_SP],
        'descriptor_limit_source': 'verified fixed-WRAM table placement; bank 6 admits up to %d worst-case contexts' % context_capacity(),
        'context_bytes_per_descriptor': CONTEXT_BYTES,
        'fixed_wram_table_bytes': TABLE_BYTES,
        'fixed_wram_per_descriptor': sum(w for _, w in ARRAYS),
        'pool_banks': list(POOL_BANKS),
        'root_bank': ROOT_BANK,
        'pid_max': PID_MAX,
        'generation_max': GEN_MAX,
        'states': {'free': S_FREE, 'new': S_NEW, 'staged': S_STAGED, 'ready': S_READY, 'recv': S_RECV,
                   'wait_child': S_WAIT, 'sleep': S_SLEEP, 'pipe_read': S_READ,
                   'pipe_write': S_WRITE, 'suspended_bit': S_SUSPENDED},
        'flags': {'used': F_USED, 'dynamic': F_DYN, 'owned_exit': F_OWNED, 'foreground': F_FG, 'heap': F_HEAP},
        'lease_bit': LEASE,
        'extent_granule_bytes': GRANULE,
        'extent_granules_per_bank': GRANULES,
        'fixed_wram': {n: '%04x' % a for n, a in sorted(ADDR.items())},
        'array_bytes_per_descriptor': dict(ARRAYS),
        'bank6': {'stacks': '%04x' % STACKS, 'fds': '%04x' % SAVED_FDS, 'cwds': '%04x' % CWDS,
                  'paths': '%04x' % PATHS, 'args': '%04x' % ARGS,
                  'end': '%04x' % CTX_END,
                  'swap_records': '%04x' % SWAPS,
                  'swap_record_bytes': SWAP_REC,
                  'signals': '%04x' % SIGS,
                  'free_bytes': 0xe000 - SIGS_END},
        'bank7': {'hook': 'd000', 'history': '%04x' % HIST_BASE, 'history_end': '%04x' % (HIST_BASE+HIST_BYTES)},
    }


# ---- emitter helpers (need the kernel builder's emit) ----------------------

def at(emit, base):
    """HL = &base[A] for a one-byte array. Preserves BC and DE."""
    emit(0xc6, base & 255, 0x6f, 0x26, base >> 8)


def at2(emit, base):
    """HL = &base[2*A] for a two-byte array. Preserves BC and DE."""
    emit(0x87, 0xc6, base & 255, 0x6f, 0x26, base >> 8)
