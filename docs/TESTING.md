# Tiered validation

Owner direction (2026-12-21): iterate faster without weakening any test.
Choose the smallest tier that covers the change. Run the full suite once
per candidate at a boundary, not after every edit. Run everything serially.

| Tier | When | Command |
|---|---|---|
| Quick | After every rebuild during development | `python -m tools.test_profiles` (verify_reference, ABI gate, state, compact; ~3 s, no SDCC) |
| Focused (changed area) | While developing a slice | `python -m tools.test_profiles <area> --sdcc PATH`, where area is `abi`, `signals`, `supervision`, `scheduler`, `swap`, `storage`, `gbui`, `install`, `sdk`, `contract` (the platform-contract parity rows, `docs/contract/CONTRACT.md` C-030d), `cat` (C-041), `hostc` (C-019: `test_open_flags_pyboy`, the host-C `open` flags and the shared ports on both profiles, plus every suite that runs host-C programs), `title` (C-052: `test_gsh_title_pyboy`, the G-Shell title follows `cd`, plus the shell suites), `jobs` (C-017f: `test_gsh_started_pyboy`, `N started` in one console write, plus the shell, signal, swap, stream and power suites), `keyboard` (C-012 / C-042: the `gb_key_char` stub and `gbui_text_type` in `test_key_char`, plus every text-entry suite with no keyboard present), `splash` (owner navy splash: `test_splash_navy_pyboy` pins the splash colours as literals and checks the ROM bytes, PyBoy palette RAM on both profiles and contrast on cream; plus `test_splash` and `test_splash_pyboy`) or `tokens` (C-043 palette tokens: `test_palette_tokens_pyboy` checks the `gfx.h`/`ui.h` tokens, their GBC renderings against the GUI guide values, and the live Desk palette RAM and attributes on both profiles; plus the Desk, Files, Paint, GBUI, graphics and splash suites) or `area` (C-051 content area: `test_content_area_pyboy` checks `gfx_area` in `gfx.h`, the pointer clamp and centre that use it, and the exact edges of Desk's About and Tasks hit boxes on both profiles; `test_gbui_area_pyboy` runs the GBUI library in a 20 × 18 and a 30 × 24 area and checks `guidemo`'s Close and dialog edges on both profiles; `test_desk_panels_pyboy` runs Desk in a 20 × 18 and a 26 × 20 area and `curses.h` at two screen sizes, and checks the `1/1` page counter on both profiles; plus the graphics, Desk controls, GBUI, GUI, input and palette suites) |
| Integration | Risky changes that cross subsystems (scheduler, signals, swap, ABI, shell) | `python -m tools.test_profiles integration --sdcc PATH` |
| Full + reproducibility | Major section boundaries, release or publication gates, cross-cutting changes (ABI, image format, scheduler contract), and the final candidate of such a change | `python -m tools.test_profiles full --sdcc PATH --prepare --progress P.json --budget 330 --record docs/benchmarks/<name>.json`, then an independent clean rebuild of all tracked artifacts |

`--list PROFILE` prints a profile's exact modules. Modules that need the
compiler are marked `[sdcc]`.

## Runner rules (tools/test_profiles.py)

* One module at a time, each as its own subprocess, with
  `OPENBLAS_NUM_THREADS=1` (the Bash sandbox allows only 32 processes).
  There is no compiler concurrency until it is shown to be safe.
* `FULL` lists every `tests/test_*.py` module explicitly. If a module on
  disk is missing from the list, or a listed module is missing on disk, the
  runner stops. A module that needs SDCC makes the run fail when `--sdcc` is
  absent. Nothing is skipped silently.
* Output goes to one log file per module (`--logs`, never a pipe). The
  runner records each module's return code, duration and last lines.
* `--progress` and `--budget` split a long run into foreground calls under
  10 minutes each. Finished modules are kept, so call it again to continue.
* `--prepare` first rebuilds the ROM, the demo/full saves and the QA saves.
  The full suite depends on these untracked artifacts.

## Reusing evidence

A result can stand for a later candidate only if the ROM, saves and
factory executables are byte-identical (same SHA-256) and the module's own
sources and inputs are unchanged. Record the hashes with the result.
Documentation-only commits reuse the last full result. Any kernel, SDK,
tool or test change gets at least the focused tier. A change that touches
the ABI, the image or save format, or the scheduler contract gets the full
tier again.

## Recorded durations

M4a full suite (117 modules, 2026-12-21): 36.5 min serial. The longest
modules were `test_relocation` (250 s), `test_preemption` (198 s),
`test_swap_auto` (118 s), `test_scheduler` (89 s) and `test_gsh_swap_pyboy`
(73 s).

ABI 6 final candidate (120 modules, 2026-12-21): 34.6 min serial, run as
six budgeted calls. Longest: `test_relocation` 224 s, `test_preemption`
180 s, `test_swap_auto` 96 s, `test_scheduler` 80 s, `test_gsh_swap_pyboy`
68 s. Per-module durations are in
[abi6-full-regressions.json](benchmarks/abi6-full-regressions.json). The
quick tier takes about 3 s. The `abi` profile is about 8 min, mostly
`test_preemption`.

M4b (2026-12-21, userspace only): the `supervision` profile (9 modules) took
4.7 min and the `signals` profile 3.6 min. `test_gsh_signals_pyboy` takes
about 119 s for both profiles; set `GBUNIX_SDCC_CACHE` to reuse its compiled
workers. The full suite was not rerun: no kernel, ABI, format or scheduler
contract changed, and 62 of 64 executables are byte-identical.
The `supervision` profile now has 10 modules: `test_contract_gsh` (the
instruction-harness contract parity rows, C-030d) was added after M4b and has
no recorded timing yet.
