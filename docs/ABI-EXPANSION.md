# V11 ABI expansion: system-call ABI 6

**Status:** development, software-qualified on the instruction harness and
PyBoy (both cartridge profiles). Physical GBC validation is deferred until
after the desktop GUI, as for M2d–M4a. Base: qualified M4a `c5c32b9`.

## Problem

The direct jump table at `$3000` had 106 three-byte `JP` slots ending at
`$313B`. The next slot would overlap the extensions block that started at
`$3140`, so M4a had to multiplex caller operations into `proc_signal`
(`pid == 0`). M4b and later services had no room.

## What was in place (inspected)

| Item | Finding |
|---|---|
| Fixed ROM bank 0 | 1,205 B free: 1,078 below `$3000`, 125 at the end |
| Resident bank 1 | 121 B free |
| Service bank 15 | 5,357 B free |
| Direct table | 106 slots, `$3000 + 3*n`. The extensions block was pinned at `$3140` only for historical reasons; nothing referenced that address |
| Bank-15 services | Each needs a 9-byte fixed thunk plus a 3-byte slot, so 12 B of bank 0 per service |
| SDK bridges | Function-pointer casts to literal slot addresses in the headers (`process.h` and others), `crt0.s` (3015/3018/3042), `app_sdk.py`, `cc.py`. 72 SDCC macros, all matching the slot labels |
| GBX5 loader | `gbx_header2` requires header bytes 14–15 to be zero; the native and spawn paths both use it |
| `verify_reference` | Compared the 106 rows in ABI.md with ROM bytes and symbols |
| Prior benchmark | 0.7.2: numbered RST dispatch for all 93 IDs gave +41% instructions and +20% frames on a trivial call, and saved 70 B only if every slot was retired. Not adopted |

## Options compared

| Option | Fixed-ROM cost per new service | Hot path | ABI churn | Verdict |
|---|---|---|---|---|
| A. Expand or relocate the direct table (move extensions, reserve N slots) | 3 B slot + 9 B thunk (bank-15 service) = 12 B, and every reserved empty slot (3 B) is paid now | Unchanged | Low: addresses kept | Spends the scarcest bank (0) at 12 B per service, on space reserved up front. ~100 services would exhaust bank 0 |
| B. Fully numbered dispatch for every ID (RST or gate) | 2 B | +41% instructions on every call, including hot raw-register paths (0.7.2 measurement). Raw register ABIs need A for the number | All callers change | Rejected: makes the hot path slower to save 70 B |
| **C. Keep the direct tier and add a numbered gate for new IDs (chosen)** | **2 B** (table word); 0 B thunk, because the gate maps bank 15 itself | Direct tier unchanged; only new IDs pay +16/+17 instructions | Additive: every existing address and convention kept | Least costly and sustainable |

C is not multiplexing to hide exhaustion. Each extended ID is its own
service with its own handler, bounds check and documented contract, and
the gate does not interpret arguments. The capacity comes from the ID
width, not from a table that fills up. The saving is real and measured: a
new bank-15 service costs 2 B of bank 0 instead of 12.

## Design

* **Logical IDs** (`c_sdk/syscalls.py`, the single source). 0–105 are the
  direct tier: ID = `(address − $3000) / 3`, unchanged. 106 is the gate and
  never a service. 107–234 is the extended tier (128 IDs). 235–254 are
  reserved. 255 is permanently invalid. The kernel's direct table, the
  extended table, `verify_reference`, the generated header
  `c_sdk/sdcc/gbsys.h` (`GB_SYS_*` for all 108 IDs) and the SDK stubs all
  come from this registry. A test fails if the generated files are stale.
* **Gate** at `$313E`, the address slot 106 would have had, so there is no
  new magic address. The SDK stub is `LD A,#id ; JP $313E` (5 B, linked from
  `gb.lib` only when used). Because the stub jumps rather than calls, a
  resident handler sees exactly the stack a direct `CALL` gives it.
  ```
  SUB 107 ; CP count ; JR NC,enosys        ; IDs < 107 wrap to >= 149
  ADD A,A ; ADD A,lo(T) ; LD L,A ; LD A,hi(T) ; ADC A,0 ; LD H,A
  LD A,(HL+) ; LD H,(HL) ; LD L,A ; BIT 7,H ; JR NZ,service ; JP (HL)
  service: RES 7,H ; CALL service_enter ; CALL jp_hl ; JP service_return
  enosys:  LD DE,-38 ; LD A,FF ; SCF ; RET
  ```
  The gate is 42 B. The extensions block now follows it directly at
  `$3168` and is not part of the ABI.
* **Classes.** A resident entry (fixed or bank 1) gets a `JP (HL)`; it may
  block, yield and resume like any direct entry. A service entry (bit 15
  set) is a bank-15 leaf. It runs under the existing
  `service_enter`/`service_return` rules and sees its arguments at SP+4.
* **Error contract.** For an ID the gate does not dispatch (0–106, unassigned
  107–234, 235–254, 255): DE = −38 (`GB_ENOSYS`), A = FF, carry set, then RET
  to the caller. BC and the caller's stack are unchanged. No other state
  changes. A, HL and F belong to the gate on every path. BC is never
  touched by the gate (the handler's own contract applies).
* **Why 128 extended IDs.** Doubling the 0-based index stays within 8 bits,
  which saves 3 instructions on every gate call compared with 16-bit
  doubling. The wrap trick then needs only one compare. 128 is more than
  every service GB/UNIX has gained in its history (106). IDs 235–254 stay
  reserved so a later revision can open them, or use them for platform
  services, without renumbering.
* **Versioning.** GBX5 header byte 14 is now the system-call ABI the image
  was built for. Two checks apply it the same way: the kernel loader
  (`gbx_header2`) and the factory `install` program, which validates a
  staged GBX before publishing it. The SDK stamps 6; an ABI-5 image (0) still loads, because
  the direct tier is unchanged. Other values are refused. ABI-5 kernels
  refuse 6 (they required the whole word to be zero), so a new image cannot
  run on an old kernel by accident. The GBX format byte stays 5. ROM
  texts: `/lib/abi` and `/boot/kernel.info` say ABI 6.
* **Portability.** The contract is the ID, the name and the C prototype. A
  native x86 SDK would bind the same IDs, for example through a C function
  table indexed by ID. It would never run SM83 GBX images; the raw
  register entries (class `raw`) are GBC-only.

## New extended services

| ID | Name | Class | Contract |
|---|---|---|---|
| 107 | `sys_abi(field)` | service | 0: ABI 6, 1: 106 direct IDs, 2: first extended ID 107, 3: one past the highest dispatched ID (109), 4: one past the last assignable extended ID (235); else −1 with carry |
| 108 | `sig_wait(ticks)` | resident | Sleeps until a caught signal is pending or `ticks` (1–255) pass. Returns the pending mask (not cleared) or 0 on timeout; −1 outside a group, for bad ticks, or if nothing is caught. SIGS bit 7 marks the wait; `proc_signal` and Start+Select wake the sleeper at once (READY, SLEEP 0, as the scheduler audit requires). M3 suspend/resume keeps the wait. Each wake is a swap boundary |

`sig_wait` is the first M4-family blocking primitive. Before it, polled
catchers had to busy-poll `sig_pending()` with `yield()`. It also exercises
blocking, yield, resume and preemption through the gate.

## Measurements

Real ROM, `tools/benchmark_abi_expansion.py`, raw results in
[abi-expansion.json](benchmarks/abi-expansion.json).

| Path (instruction harness) | To handler | Handler → caller | Stack below caller SP |
|---|---:|---:|---:|
| Direct resident (`getpid`, 3090) | 1 | 0 | 4 B |
| Direct bank-15 thunk (`proc_info`, 309C) | 10 | 8 | 6 B |
| Gate, service (`sys_abi`, stub included) | 27 | 8 | 6 B |
| Gate, resident (`sig_wait`, stub included) | 17 | 0 | 2 B |
| Gate ENOSYS, whole call | 9 | – | 2 B |

The gate adds 16 instructions per call to a resident handler and 17 to a
bank-15 service. It uses no more stack than a direct thunk. Some kernel
paths (preflight, guards) depend on stack depth; they see no difference.

| 8,192 calls, compiled SDCC loop, standalone | Instructions per call over empty loop | PyBoy frames (3 trials) |
|---|---:|---|
| empty loop | – | 9, 9, 9 |
| `getpid()` direct | 16.08 | 36, 36, 36 |
| `proc_info(0,10)` direct, bank-15 thunk | 34.18 | 65, 65, 65 |
| `sys_abi(3)` gate, bank 15 | 64.24 | 87, 87, 87 |
| ENOSYS through the gate | 14.14 | 30, 30, 30 |

The loop rows include the handler bodies, which differ (`sys_abi` reads a
table; the `proc_info` system field is shorter). The path table isolates
the dispatch cost.

| Resource | c5c32b9 | ABI 6 | Delta |
|---|---:|---:|---:|
| Fixed ROM free | 1,205 | 992 | −213: gate 42, table 4 (2/ID), `sig_wait` 140, wake paths and loader check 27 |
| Resident bank 1 free | 121 | 113 | −8 (longer `/lib/abi` text) |
| Bank 15 free | 5,357 | 5,287 | −70 (`sys_abi` and the `proc_signal` wake) |
| Fixed WRAM, bank 6 | – | – | 0 (bit 7 of the existing `SIGS` byte) |
| Factory executables | 64 | 64 | Rebuilt. 63 differ from c5c32b9 only in the ABI header byte (`tools/rebuild_factory --compare`); `install` grew 2,617 → 2,621 B for its header check (see below) |

Remaining headroom: 126 extended IDs at 2 B of bank 0 each (252 B at full
use), against 992 B of fixed ROM free.

## Remaining constraints

* The direct tier is frozen at 106 IDs. A new raw-register or hot-path
  entry would have to move the gate, which is an ABI 7 change.
* Extended services use the SDCC stack ABI. A, HL and F are consumed by the
  gate, so there are no raw register arguments except BC and DE, which
  pass through unchanged (no service uses them yet).
* Bank-15 extended services follow the leaf rules: no yield, no bank
  switch, no fixed helpers except the whitelist. Blocking services must be
  resident, and fixed ROM is now the limiting resource for those
  (`sig_wait` took 140 B).
* `sig_wait` has tick granularity for timeouts. Signal wakes are
  immediate, but dispatch still waits for the scheduler.
* ABI-5 images (byte 14 = 0) still load. A future ABI may refuse them.

## Tests

| Module | Coverage | Result |
|---|---|---|
| `tests.test_abi_gate` (new, no SDCC) | Registry vs ROM bytes (every direct slot, the gate bytes, table words and class flag), generated files current; 10 invalid/gate/reserved/out-of-range IDs → ENOSYS with BC, stack and mapping kept; `sys_abi` every field and the invalid ones (carry, A, ROM bank 1 restored); `sig_wait` errors, immediate return with a pending signal; `proc_signal` waking only `sig_wait` sleepers; a timer IRQ shadow-taken at every IME-on boundary of the gate and service paths, standalone and with a dispatch due in a group: always declined, state exact. 128K and 32K | PASS |
| `tests.test_abi_gate_native <sdcc>` (new) | Independently compiled programs, real timer IRQs, both profiles: `sys_abi`; raw gate probe register and flag checks; `sig_wait` at depth (150-byte frame, canaries, SVBK) woken by SIGTERM (42, not the timeout's 40) after an M3 suspend/resume; timeout 30; errors 31; 1,200 gate calls with the M2d register probe in a never-yielding worker beside a spinner (331 application preemptions in the run); Start+Select wakes a foreground `sig_wait` catcher (41) | PASS 128K, PASS 32K |
| `tests.test_abi_gate_pyboy <sdcc>` (new) | The same programs on PyBoy from the ROM shell (session root), real timer, joypad and MBC5; real Start+Select | PASS 128K, PASS 32K |
| `tools.verify_reference` | Uses the registry: direct rows, gate bytes, extended rows in ABI.md and table words; ABI byte 6 in every factory executable (and in each GBX6 member) | PASS |

The first native run found a real defect before any commit. The signal
wake set READY but left the sleep count, and the scheduler audit
(`chk_awake`: awake ⇒ SLEEP 0) stopped the group. The wake now clears
SLEEP. See the work log.

Full suite on the final candidate: **120/120 modules pass** (117 existing
plus the 3 new ones). That took 34.6 min serial, in an isolated copy of the
tree, through `tools/test_profiles.py full --prepare`. The ROMs, saves and
QA saves rebuilt there are byte-identical to the committed and working-tree
artifacts (231 files compared). `test_memory_inventory` recompiles all 64
factory programs with SDCC and matches the committed hashes, which shows
the apps rebuild reproducibly. Per-module durations and artifact hashes:
[abi6-full-regressions.json](benchmarks/abi6-full-regressions.json).

The `install` fix changed only a factory file, not kernel code: the
kernel and service layouts are unchanged, so the benchmark figures above
still hold.

## Work log

1. Read the roadmap, ABI, V11 architecture, M4a work log and the
   CONSOLIDATION dispatch benchmark. Inspected `kernel/build.py` layout,
   `kernel/services.py` thunks, `extensions.py` (why `$3140`), the GBX5
   header path (`native.py`, `spawn.py`, `extents.py gbx_header2`),
   `c_sdk/gbx.py`, `sdcc_build.py` (library linked as an archive, so
   per-ID stubs cost nothing unless used), the SDK headers, `crt0.s`,
   `verify_reference`, `memory_inventory` and the native/PyBoy harnesses.
2. Compared the options (table above) and chose C.
3. Wrote `c_sdk/syscalls.py`. Its direct table was transcribed from ABI.md
   and cross-checked against the 72 SDCC header macros (one
   misclassification, 3081 raw `proc_send`, fixed before use). The
   generator writes `gbsys.h` and `lib/sysx_*.c`.
4. `kernel/abi.py`: direct table from the registry, gate at `$313E` (byte
   offsets asserted at build time), extended table with a flagged-word
   fixup (`word_flag`, `fixor`) and a build-time class/bank check,
   `sys_abi` service. `build.py`: extensions follow the gate.
5. `kernel/signals.py`: `sig_wait`, plus the wake in `signal_op` and
   `sig_chord`. The first version was 167 B; one shared bank-6 helper
   brought it to 140 B.
6. Loader: header byte 14 accepts 0 or 6. `gbx.pack` stamps 6 and
   `gbx.parse` mirrors the kernel.
7. `tests.test_abi_gate`. One test bug: a shadow IRQ was forced after
   `DI`, which hardware cannot do. Shadows are now limited to IME-on
   boundaries, as in the M2d tests.
8. `tests.test_abi_gate_native`, first run: scheduler fault. Traced it
   with a cached-image harness script. The sleeper had been woken to READY
   with SLEEP 188, and `chk_awake` refused it. Fixed the wake, rebuilt, and
   both profiles pass. Also found that M3 resume keeps `S_SLEEP`, so the
   "early wake" case cannot come from M3. The doc and the test now state
   what happens instead: the wait survives suspend/resume.
9. `tests.test_abi_gate_pyboy` passed first time. `abilead` must be the
   session root because `spawn` is root-only, so the test leaves G-Shell
   for the ROM shell.
10. Rebuilt all 64 factory executables with `tools/rebuild_factory`
    (resumable, serial). One transient "Cannot fork" came from my own
    concurrent shell command; the rerun resumed cleanly. All 64 differ
    from c5c32b9 only in the ABI byte. Rebuilt the ROM, the demo/full saves
    and the QA saves. Regenerated `tests/native/spin.gbx` (same change).
    Updated `test_compact` for the new ROM ABI texts.
11. The full run on the first candidate found 3 failures, all from the
    header change. `install` validates staged images itself and still
    required byte 14 to be zero, so `install stage /usr/bin/sdhello` said
    "Invalid GBX" (`test_overlay_foundation`, `test_overlay_pyboy`). It now
    accepts 0 or `GB_SYSCALL_ABI` from `gbsys.h`. I had missed this
    validator in step 1 because it lives in an application, not the kernel
    or tools. The committed memory inventory recorded the old app hashes
    (`test_memory_inventory`), so `memory-abi6-0.7.4.json` is now current
    and `memory-m3c` is a frozen baseline. After rebuilding `install`, the
    ROM, the saves and the inventory, the full suite was rerun from the
    start on the new candidate, because the ROM changed.
12. Final candidate: 120/120 in 34.6 min (above).
13. Benchmarks (above). Added `tools/test_profiles.py` and
    [TESTING.md](TESTING.md) (tiered validation, owner request during this
    slice).
