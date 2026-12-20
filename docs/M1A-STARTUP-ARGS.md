# V11 M1a — stable startup/argument contract

**Status:** for supervisor review. **Uncommitted** on the isolated branch `v11-memory-implementation`, on top of the M0 commit `2ddae4a`. Not pushed, tagged or released; no firmware change.
**Scope:** the prerequisite M0 identified ([MEMORY-M0-RESULTS.md](MEMORY-M0-RESULTS.md) §8, §12.1). Shipped SDK startup code read kernel WRAM and assumed "PID > 1 means a spawned child". M1a replaces that with one documented call. It adds no process ceiling, PID/bank decoupling, swap, relocation or co-residence; M1b covers PID/bank decoupling.
**Raw data:** [benchmarks/startup-args-m1a-0.7.4.json](benchmarks/startup-args-m1a-0.7.4.json) (instruction harness), [benchmarks/memory-m1a-0.7.4.json](benchmarks/memory-m1a-0.7.4.json) (inventory after the rebuild), [benchmarks/regressions-m1a-0.7.4.json](benchmarks/regressions-m1a-0.7.4.json).

All counts are SM83 instructions in the `tests/test.py` harness, FF70 (SVBK) writes or bytes. **No cycle, frame or wall-time performance is claimed.**

## 1. Problem

Before M1a, `argv_start.h` (8 `--argv` images) and `shell_args.h` (10 images) chose their argument source by reading kernel state directly:

```c
if (*(u8*)0xC680 /*GROUP_ACTIVE*/ && *(u8*)0xC681 /*CURRENT_PID*/ > 1 && *(u8*)0xC6EB /*first dispatch*/)
    name = 0xC6A8, args = 0xC9B0;      /* LAUNCH_ARGS: shared spawn scratch */
else name = 0xC020 /*CMD*/, args = 0xCC40 /*ARGS*/;
```

This caused two defects:
1. **ABI coupling.** User code encoded the WRAM layout, the PID==slot+1 identity and "PID 1 is never a dynamic child". This accounts for all 74 kernel-WRAM literal sites in 18 shipped images that M0 measured. Any change to PIDs, slots or banks (M1b) would silently change argument delivery.
2. **Transient source (latent bug).** C6EB is set at each *dynamic* first dispatch, cleared at every first dispatch, and left unchanged on resume. `spawn_writer`/`spawn_fg` overwrite LAUNCH_ARGS immediately. A child that yields before calling `shell_args()` while its parent spawns a sibling therefore reads the **sibling's** arguments. This is reproduced natively in §5: the old header returns `two two` to the child launched with `one`.

## 2. Contract

| Item | Value |
|---|---|
| Jump slot | **312F** (`sd_startup`), the 102nd slot, appended in the existing 312F–313F gap. ABI byte stays 4 and the table stays append-only. |
| SDK | `gb_startup_arg(which, buf)` in `gbunix.h`; `GB_START_NAME 0`, `GB_START_ARGS 1`, `GB_START_MAX 37` |
| Result | Length 0–37 in DE. At most 37 bytes are copied, then a NUL. |
| Rejected (−1, nothing written) | `which` other than 0/1 (the 16-bit value is checked); a buffer not wholly inside D000–DFFF, i.e. outside D000–DFDA. This rejects kernel WRAM, the CF00 stack (SDCC locals), ROM, SRAM, VRAM and HRAM. |
| Stability | For the process lifetime. Yields and sibling spawns do not change it. |
| Side effects | No yield, block, ROM/SRAM bank change or interrupt change. SVBK is returned to the caller's bank. |

Source selection (kernel side only, `kernel/procview.py` `service_sd_startup`):

| Caller | Source | Same bytes as the old header? |
|---|---|---|
| Dynamically spawned group child (`spawn`, `spawn_fg`, `spawn_writer`): GROUP_ACTIVE, 2 ≤ CURRENT_PID ≤ 4 and its C6A5 dynamic bit set | Bank-6 `path(pid−1)` / `args(pid−1)`, copied there by `spawn` and never rewritten while the PID lives | Yes at entry: first dispatch copies exactly these bytes to C6A8/C9B0. Unlike the old header, the value also stays correct later. |
| Everything else: standalone/recovery launch, init-selected shell, session root, prelinked peer (C6A5 bit clear), foreground attached to persistent recovery (PID 1), out-of-range PID | CMD (C020) / ARGS (CC40) | Yes: the old predicate is false in all these states |

The PID→slot→bank mapping is now confined to the kernel, in this routine. M1b changes it in one place instead of in 18 binaries. The raw `HL` entry argument is unchanged and documented as shared scratch.

## 3. What changed

| File | Change |
|---|---|
| `kernel/procview.py` | New bank-15 service (162 bytes). Validates the selector and the 38-byte range; selects the source; copies from bank 6 by toggling SVBK per byte (bank 6 hides the caller's D000–DFFF buffer), so no fixed WRAM staging buffer is needed. Only `sd_result`/`sd_fail` fixed leaves are used, which `validate_references` checks. |
| `kernel/services.py`, `kernel/build.py` | `sd_startup` thunk (9 fixed bytes), jump slot 312F (3 bytes). The `/lib/abi` ROM text now says 102 entry points (same length). |
| `kernel/state.py` | Named the two existing addresses: `START_ARGS` (CC40) and `DYNAMIC_SLOTS` (C6A5). No new WRAM. |
| `c_sdk/sdcc/gbunix.h` | `gb_startup_arg` and its constants, documented. |
| `c_sdk/sdcc/argv_start.h` | Two `gb_startup_arg` calls into the existing static buffers; argv splitting is unchanged. |
| `c_sdk/sdcc/shell_args.h` | Returns a private static 38-byte copy, refreshed per call (all 10 users call it once in `main`). |
| `apps/` (18 files) | Rebuilt: cat echo edit filecopy fileops files fileview install ls paint sdargs sdcmp sdcp sduniq sdwc sh sort sum. The other 46 GBX and `upper.gbh` are byte-identical. |
| `docs/ABI.md`, `docs/KERNEL-SERVICES.md`, `c_sdk/README.md`, `docs/PROGRAM-CATALOG.md`, `tests/README.md` | Contract, 102 slots, 32 thunks, new sizes, test instructions. |
| `tools/verify_reference.py`, `tests/test_compact.py` | 101 → 102 slot expectations. `test_compact` also lists the 18 rebuilt programs as intentional recompiles in its cross-release archive check (§6). |
| `tools/memory_inventory.py`, `tests/test_memory_inventory.py` | Versioned report path (`CURRENT_REPORT = memory-m1a-0.7.4.json`). The M0 JSON stays as the frozen baseline, checked for consistency only. |
| `tests/test_startup_args.py`, `tests/test_startup_args_pyboy.py`, `tools/benchmark_startup_args.py` (new) | §5 and §4. |
| Generated | `dist/KERNEL-LAYOUT.json`, `SERVICE-LAYOUT.json`, `ROM-MANIFEST.json`, `symbols.txt`; `docs/benchmarks/memory-m1a-0.7.4.json`, `startup-args-m1a-0.7.4.json`, `regressions-m1a-0.7.4.json`. The 0.7.4 ROM files in `dist/` are untracked build outputs, as before. |

## 4. Measured cost (nothing hidden)

### ROM and kernel WRAM

| Region | Before | After | Δ |
|---|---:|---:|---:|
| Fixed ROM emitted / free | 14,435 / 1,613 | 14,447 / 1,601 | **+12** (thunk 9 + jump slot 3) |
| Mapped bank 1 emitted / free | 15,454 / 930 | 15,454 / 930 | 0 |
| Service bank 15 emitted / free | 6,984 / 9,400 | 7,146 / 9,238 | **+162** |
| Fixed kernel WRAM | — | — | **0** (no new variables) |
| Stack | — | — | 6 bytes below the caller's call frame (return + thunk + service), measured |

ROM SHA-256: before `bfe82ad3…e413bf`, after `6539ae90…956bab` (32 KiB profile `74f8af50…42f7a1`).

### Executables (18 rebuilt; from the two inventory reports)

| Group | Disk Δ | Code Δ | BSS Δ | Loaded high water Δ |
|---|---|---|---|---|
| `--argv` users: sdargs sdcmp sdcp sduniq sdwc install | −139 each | −139 | 0 | −128 to −144 |
| edit, sum | −144, −128 | −139 | 0 | −144, −128 |
| `shell_args` users: cat filecopy ls | −11 each | −11 | **+38** | **+22** |
| `shell_args` users: files fileview sort | −11 each | −11 | **+38** | **+38** (16-byte data alignment) |
| echo | −11 | −11 | **+38** | **+41** (alignment) |
| fileops, paint, sh | **+38, +22, +22** | −11 | **+38** | **+38, +22, +22** (the buffer precedes initialized data, so its zeros are stored in the file) |

Catalog totals: disk 137,060 → 135,959 (−1,101). Summed single-bank loaded high water 121,017 → 120,216 (−801). Kernel-WRAM literal sites 74 in 18 images → **0 in 0**. Syscall-gate literals +1 or +2 per rebuilt image. Relocation candidates −3 per `--argv` image and +1 per `shell_args` image.

**Watch item:** `files` is now 4,057 bytes loaded and has **39 bytes** of arena tail left (77 before). gbtop (80) and hwtest (77) are unchanged.

### Launch and context traffic (baseline ROM+apps vs current ROM+apps)

| Scenario | Instructions before → after | SVBK writes | Stack bytes |
|---|---|---|---|
| Startup only, D000 → `gb_user_main` (sdargs, standalone) | 930 → **515** | 0 → 0 | — |
| Startup only, group child (sdargs `alpha beta` under G-Shell or a leader) | 1,196 → **790** | 0 → **54** (2 per byte copied from bank 6, including each NUL) | — |
| Recovery `sdargs alpha beta`, whole command | 35,340 → 33,065 | 3 → 3 | 45 → 44 |
| Leader `spawn_fg` sdargs + `waitpid`, whole command | 55,699 → 53,438 | 21 → 75 | 47 → 46 |
| G-Shell `sdargs alpha beta`, whole command | 48,554 → 46,293 | 13 → 67 | 55 → 55 |
| Recovery `/usr/bin/cat /home/sample` (`shell_args`) | 38,397 → 38,455 (+58) | 3 → 3 | 35 → 35 |
| G-Shell `/usr/bin/cat sample` (`shell_args`) | 46,114 → 46,191 (+77) | 13 → 27 | 51 → 51 |
| G-Shell builtin `cat sample` (control) | 11,951 → 11,951 | 2 → 2 | 43 → 43 |
| Prelinked pair, 64 yields each (context switches) | 492,785 → **492,785** | 401 → 401 | 24 → 24 |

Per call (direct measurement, 14-byte name / 10-byte text): 155 / 128 instructions from CMD/ARGS, 270 / 219 from bank 6. Of the 2,261–2,275-instruction whole-launch saving, 406–415 is the measured startup segment. The remaining ~1,850 falls outside it, consistent with loading a 139-byte-smaller image. That split is inferred, not separately measured. The context-switch path is unchanged (identical counts). The dynamic-child copy costs 2 SVBK writes per byte. These are mapper register writes, not SRAM or VRAM traffic.

## 5. Tests

**`tests/test_startup_args.py`, direct part (no compiler):**
- Selectors 2, 3, 0x80, 0x100, 0x101, 0x8000 and 0xFFFF are rejected with no write.
- 20 rejected buffers: 0000, 3000, 4000, 8000, A000, C000, CMD, ARGS, C680, CF00, CF7E, CFDA, CFFF, DFDB, DFE0, DFFF, E000, FE00, FF80, FFFF. Every WRAM bank and the kernel page are compared byte for byte before and after.
- Valid edges D000, DF00 and DFDA, with bytes past the 38-byte buffer checked untouched.
- Lengths: 0, exactly 37, and an unterminated 60-byte source cut to 37.
- PIDs 2–4 with their own bank-6 slot, at first dispatch and after it. The buffer lands in the caller bank and never in bank 6. Other slots marked dynamic are ignored. A full 37-byte slot and a corrupted 38-byte slot with no NUL are both handled.
- PIDs 0, 1, 5, 8 and 255 and the prelinked peer fall back to CMD/ARGS.
- Every call returns with SVBK = caller and ROM bank 1, and leaves the caller's arguments for the caller to pop.
- 13 reachable entry states equal the old predicate byte for byte.
- The divergent resumed-child state, where only the new contract is correct.

**Same module, native part (SDCC):** programs built with the **old** and the **new** startup headers run in the same save and the same contexts.
- Recovery standalone (`probe rho  sigma`), prelinked peer vs root (`pair kappa lambda`), sh script, recovery bg job (exit status hashes argv), attached foreground: output and exit status are identical.
- The leader's foreground child gets the same argv hash.
- Yield-then-sibling-spawn: new `102 120` (own `one`, own `two two`); old `120 120` (sibling's text).
- Application code (PC in D000–DFFF) made **0** reads of C020/CC40/C6A8/C9B0/C680/C681/C6EB/C6A5 under the new SDK, against **150** under the old one.

**`tests/test_startup_args_pyboy.py` (real CGB emulator, one boot):**
- Init-started G-Shell: argv child, `shell_args` child with a double space preserved, sh redirect stage, pipeline writer (`spawn_writer` with args) into a foreground reader, sh script, G-Shell `&` job with `wait`/`status`.
- `exit` to ROM recovery: standalone argv app, persistent-recovery `bg` job, attached foreground, `bgstop`.

**Preserved behaviour (four tasks, stack, interrupts, mapper, FS):** §6 lists the full suite. The kernel source change is one bank-15 leaf, its fixed thunk and jump slot, two named constants and the `/lib/abi` text. The scheduler, spawn, context-copy, IRQ, mapper and filesystem paths are assembled from unchanged source (only addresses after the new thunk move), and the measured context-switch counts above are identical.

## 6. Regressions and reproducibility

**Reproducibility (clean tree).** `git archive` of `2ddae4a` with the M1a sources overlaid. Every factory program, the ROM and the demo/full/QA saves were rebuilt there from scratch:
- 65/65 `apps/` files are byte-identical to the worktree. Exactly the 18 startup-header users differ from the pre-M1a baseline; the other 46 GBX and the hook are unchanged.
- `gbunix-0.7.4.gbc` `6539ae9041a159e2cb1029c55d85210c7936f8e1b31fb5d4b906ebee42956bab` and `gbunix-0.7.4-32k.gbc` `74f8af5086a5f58127d020307e5e9a70c4015164655d9b540166b7250142f7a1` are identical.
- `KERNEL-LAYOUT.json`, `SERVICE-LAYOUT.json`, `ROM-MANIFEST.json` and `symbols.txt` are identical.
- Every tested code file equals the worktree; only `tests/README.md` and this report were written afterwards.

**Full suite, one serial pass** (a superset of the focused changed-contract set). All 93 modules ran: 91 existing, `test_startup_args` with SDCC (39.8 s) and `test_startup_args_pyboy` (23.6 s). The run used SDCC 4.6.2 and `OPENBLAS_NUM_THREADS=1`, and took 1,037 s. **92/93 passed**, and `tools.verify_reference` passed (102 compiled ABI slots, 64 cataloged executables). With single-thread BLAS, every PyBoy module ran; none was interrupted as in M0.

| Module | Single pass | Cause | After fix |
|---|---|---|---|
| test_compact | FAIL (`AssertionError: b'sdargs'`, 1.2 s) | Cross-release archive check. Each of the first 55 factory entries must equal the 0.6.5.9 archive unless it is on an explicit list of intentional recompiles, which must equal the current `apps/` file. M1a intentionally recompiled 18 programs. | The M1a list (`M1A_STARTUP`, the 18 names) was added, keeping the stronger equality to the independently built `apps/` file. **PASS** (2.5 s), rerun alone in the same clean tree. |

The record is in [benchmarks/regressions-m1a-0.7.4.json](benchmarks/regressions-m1a-0.7.4.json). These modules cover the preserved behaviour:
- the four-task runtime: test_four, test_processes, test_scheduler(+pyboy), test_supervision, test_lifecycle, test_blocking, test_spawn, test_background, test_resources;
- stack: test_stack(+pyboy);
- interrupts and mapper: test_scheduler_pyboy, test_services(+pyboy), test_rombank, test_compact;
- FS: test_durability, test_blockredo(+pyboy), test_coverredo(+pyboy), test_overlay*, test_replace*, test_inline_*;
- the rebuilt programs: test_sdcc_*, test_gsh(+pyboy), test_streams(+pyboy), test_editor(+pyboy), test_gbui*, test_paint_storage, test_qualification;
- init: test_init(+pyboy).

## 7. Remaining coupling and notes for M1b

- **Inside the kernel only:** the service maps PID→slot as `CURRENT_PID − 1` and uses the C6A5 dynamic mask and fixed bank-6 `path/args` offsets. M1b must keep this routine's contract while changing the mapping. A stored per-process argument copy fits naturally with stored-size contexts.
- The raw `HL` entry convention still points at CMD/ARGS or LAUNCH_ARGS. It is documented as shared scratch; host-C-subset and assembly programs that use it are unchanged.
- No shipped SDK header reads kernel WRAM any longer (source check plus the inventory's literal scan, 0 sites). The scan is limited to recognized patterns (see M0 §1).
- GBTop, `proc_namechar`, `PROC_MAX` and the 52 test lines that encode slot addresses (M0 §8) are untouched; they are M1b's work.
- C6EB is still used by the kernel itself (`proc_first` entry HL and `bg_childcwd`); the SDK no longer reads it.

## 8. Commands

```sh
SDCC=…/gbdk/bin/sdcc; export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python c_sdk/app_sdk.py examples apps && python c_sdk/build_apps.py && python c_sdk/build_sdcc_apps.py --sdcc $SDCC
python -m kernel.build && python -m tools.verify_reference
python -m tests.test_startup_args $SDCC && python -m tests.test_startup_args_pyboy
python -m tools.memory_inventory --sdcc $SDCC                          # docs/benchmarks/memory-m1a-0.7.4.json
python -m tools.benchmark_startup_args $SDCC BASELINE_DIR              # BASELINE_DIR: pre-M1a ROM, symbols, layouts, apps/
```
