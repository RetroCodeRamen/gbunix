# GBX6 segmented native images — development checkpoint

Development candidate on v11-multisegment-development, integrating software-qualified M2d.1. The kernel loader and factory GBX6 images are implemented; all 105 regression modules and 76 independent clean-built artifacts passed. Not a published release.

## Format and executable migration prototypes

A GBX6 file begins with GBX / 06, then a one-byte segment count (2..6),
three reserved zero bytes, then each member's LE u16 file size followed
by its complete independently relocatable GBX5 member. All members
must be kind 0 or 1, single-segment and RELOC. Each member's own GBX5
header bounds its payload, memory and relocation records; no trailing
bytes. Logical bank numbering starts at 1 and is independent of
physical mapper numbers and extent offsets. Raw FAR_CALL takes the
logical segment number in B and a D000-based target in HL. The target must be D000 (the independently linked segment entry). GBX5 retains its separate arbitrary-address physical-bank ABI. Pointer sharing between
different active segments is not part of the ABI.

The legacy packers remain available for regression fixtures. Factory cbank and fardemo now build as GBX6. To build independent candidates:

    python -m c_sdk.banked_cc --segmented /tmp/cbank.gbx c_sdk/banked_examples/{main,second,third}.c
    python -c 'from pathlib import Path; from c_sdk.banked_sdk import demo; Path("/tmp/fardemo.gbx").write_bytes(demo(True))'

| Application | Existing GBX5 file | GBX6 candidate | Logical member memory bytes | Rounded child extent bytes |
|---|---:|---:|---|---:|
| fardemo | 8225 | 211 | 56, 59, 17 | 160 |
| cbank | 9400 | 2527 | 825, 199, 1192 | 2240 |

Legacy multi-bank code reserves three 4096-byte banks per example.
The child reservations were verified using actual kernel PROC_BYTES and free-pool accounting. Direct ROM-shell launches use a child of a temporary or existing scheduler root. The assembly demo no longer requires workspace bank 4;
it requires successful allocation and release regardless of physical
bank. Its legacy build still tests the old fixed-bank contract.

## Reference model and tests

The reference loader parses and admits all segments before producing
memory. It prefers distinct physical banks and can pack disjoint
segments into the same bank when needed. It respects current extents,
exclusive workspace leases, descriptor capacity, alignment and
fragmentation. Each segment uses the existing GBX5 relocation rules,
with zero-filled tail and granule padding. Nested logical calls resolve
to the chosen bank and extent base.

`tests.test_segmented_format` passed for both independently generated
images: all truncated prefixes, malformed headers, invalid logical
targets, overlapping reservations, slot exhaustion, bank pressure,
root placement, shared-bank extents, and nonzero-base relocation.
The same test executes the actual SM83 overlay code via the existing
ROM CPU harness with a **host-intercepted** FAR_CALL trampoline;
it exercises nested physical bank 1 -> 2 -> 3 -> 2 -> 1 mapping,
the real native console and filesystem paths, and verifies adjacent
sentinels. This is not a kernel loader or interrupt-safety proof.

## Runtime integration and qualification

Only eight bytes are unallocated in the existing fixed process-table
regions at the M2d baseline. Avoid a separate large hot table. Evaluate
resource-only extent descriptors which share the already-audited
BANK/XBASE/XLAST arrays but are never runnable, visible as PIDs or given
a scheduler context. Reserve all required descriptors atomically.
The process stays one logical PID, with one active segment mapping;
dormant segments remain pinned. Candidate approach: use the spare
high FLAGS bits for the active logical segment, and resource slots
for the inactive segment triples and owner links, swapping the active
triple only inside a validated, interrupt-masked transition. This representation is implemented: eight audited fixed-WRAM scratch bytes and existing descriptor arrays. Kernel admission is greedy first fit with preference for the next physical bank, then fallback; reference-model backtracking is not a kernel guarantee.

Implemented in the candidate; full qualification gates:

1. Implement bounded member streaming in the kernel with record reads
   constrained to the member length, rather than reading ahead into
   the next member. Reject every malformed header at launch.
2. Integrate segment descriptors into admission, occupied-range scans,
   GBTop/process accounting, PID/generation lookup and root reservation.
   Resource-only slots cannot be reaped or treated as runnable processes;
   all segments are released on exit, kill, teardown or failed admission.
3. Implement nested FAR_CALL entry/return with validated stack headroom
   and atomic active mapper/base transition. Timer ISR, context restore,
   own_range and workspace services must use the active segment. Do
   not mask interrupts across the user code.
4. Validate actual PyBoy and instruction-level launches in background
   groups, nested return and same-bank/displaced extents, blocking and
   preemption inside an overlay, kill/reset/reclaim, fragmented memory,
   invalid target, lease collisions, and no changes to neighbor bytes.
5. Rebuild the factory applications and full suite, compare resource
   and timing benchmarks, rebuild clean artifacts, and review before push.

AJ specified physical Game Boy Color acceptance after the desktop
portion of the GUI is completed. Software regression and emulator
gates still apply to every development checkpoint; do not mark
physical tests passed before they are run.

The native runtime tests cover real nested far calls, timer ISR preemption inside a physical secondary bank, exit/kill reclamation, aggregate accounting, malformed member rollback, resource exhaustion and installer validation. GBX6 requires one descriptor slot per member, one PID per image, and has no bump heap or cross-segment pointer sharing.
