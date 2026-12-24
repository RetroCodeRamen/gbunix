# TanuX boot splash (Game Boy Color, V11 development line)

Branch `v11-tanux-splash-development`, based on qualified ABI 6 plus TanuX branding (40a6f4b). Not a release. M4b integration and full qualification are still pending (see the end of this page).

![TanuX splash, actual PyBoy LCD frame](screenshots/tanux/splash.png)

The screenshot above is an actual 160 × 144 LCD frame from PyBoy (128 KiB profile), captured by `tests.test_splash_pyboy`. It is not a mockup.

## What the user sees

After Nintendo hardware startup and the kernel's safe initialization, a cream screen shows the copper leaf inside a navy double ring, the forward-leaning navy TanuX wordmark and PRESS A TO START in a darker navy. (Until 2026-12-23 the ring and wordmark were forest green; the owner moved them to the GUI guide's mountain navy to match the new logo master.) It waits with no timeout and no animation. Pressing and releasing A continues to the normal boot (G-Shell, or whatever init selects). A held at power-on does not count: release it, then press it again. The press is consumed by the splash and never reaches the shell.

## Where it runs

`kernel_boot` calls `splash` immediately after `boot_guard`, the last safe-initialization step:

```
fsready: boot_begin, history_boot, publish_replay, swap_sweep, app_boot, factory_init, boot_guard
         splash                      <- new
         screen setup, render, LCD on, boot_success, init_start
```

At that point the LCD is still off from boot, IE is 0, VBK is 0, ROM bank 1 is mapped, the 9800h attribute map is zero and nothing has been launched. The startup marker (A004 = A5) is armed only when init launches the shell, so turning the power off at the splash is an ordinary power-off; the next boot is not treated as an interrupted start.

The splash returns immediately, exactly as before it existed, when:

| Condition at power-on | Behavior |
|---|---|
| SAFE already set (Start + Select factory chord, invalid journal, reset or interrupted-start marker) | No splash; verified native recovery as before |
| B held (one-boot recovery chord) | No splash; init_start sees B and enters ROM recovery as before |
| Mismatched or old signed save | Unchanged: the save message appears before `fsready`, never the splash |

Blank saves initialize the filesystem first and then show the splash. Configured recovery (`shell=recovery`), a missing or invalid shell and restart-limit recovery are init decisions taken after the splash; they behave as before once A is pressed. `restart` and `restart PATH` go through init handoff, not `boot`, so they never show the splash. The recovery `reboot yes` and `reset erase` re-enter `boot` like a power-on, so the splash appears again there.

## Hardware use

| Resource | Use |
|---|---|
| Tile data | VRAM bank 0, 9000h upward (signed indices). The 8000h–8FFFh font and the graphics area (VBK 1 8000h, map 9C00h) are not touched. |
| Map | 9800h, 18 rows × 32. Columns 20–31 are tile 0 (blank). Attributes stay 0: BG palette 0, VRAM bank 0. |
| LCDC | 81h during the splash (LCD, BG on; signed tile data). This value occurs nowhere else; tests use it to detect the splash. |
| Palette | BG palette 0 only: cream F4ECD4, copper AD673B, navy 0B3F56 (ring and wordmark), deep navy 06222F (prompt). The CGB stores 15-bit colour, so these quantise to BGR555 6BBE, 1D95, 28E1, 1480, which render as F7EFD6, AD6339, 083952, 002129. Before 2026-12-23 colours 2 and 3 were forest 23463A and deep green 12261F (1D04, 0C82). Shell palette 0 is restored afterwards; the build asserts it matches `kernel/color.py`. |
| Joypad | Existing fixed `joy` routine; A is bit 4, B bit 5 of its result. |
| WRAM / HRAM | None. No new fixed WRAM, no new state bytes. |
| Interrupts, scheduler, services | Untouched. No IRQ, timer, scheduler or bank-15 service change; no new service thunk. |

Input handling: wait for A released, then a fresh press, then A released on three consecutive sampled frames (about 50 ms). A bounce during that window restarts the count. The routine then switches the LCD off inside VBlank (LY = 145), zeroes every VRAM byte it wrote, restores palette 0 and maps ROM bank 1 again. VRAM and palette state then match a boot without the splash, and init_start samples the released joypad into PREV as before.

## Art and storage

The art is generated deterministically by `kernel/splash_art.py` from small geometry and shape tables: the double ring and leaf (with midrib, three vein pairs and forward-pointing teeth) are computed, the wordmark letters are heavy rectangles sheared forward with a cut in the X, and the prompt uses the system 5 × 7 font. It is an adaptation of the approved `docs/assets/tanux-logo.png`, not a conversion of it. Run `python3 -m kernel.splash_art preview.png 4` for a host preview of the composed image (not an emulator capture).

The blob (tiles, 576-byte map, splash palette, restore palette) is appended to the ROM archive directly after the 1,024-byte boot font, in the same bank-aligned bank (the existing banked boot-art path). `dist/ROM-MANIFEST.json` records `splash_offset`, `splash_bytes` and `splash_tiles`. The packer asserts that font and splash share one bank and do not reach the service bank.

## Measurements

Measured on Kitsune with a fresh build of baseline 40a6f4b in an isolated worktree and the candidate build. PyBoy uses the real ROM, both 128 KiB and 32 KiB profiles.

| Metric | Baseline 40a6f4b | Splash candidate |
|---|---:|---:|
| Fixed ROM free (`dist/KERNEL-LAYOUT.json`) | 992 | 832 |
| Mapped bank 1 free | 113 | 113 |
| Bank-15 service free (`dist/SERVICE-LAYOUT.json`) | 5287 | 5287 |
| Splash tiles / blob bytes (`dist/ROM-MANIFEST.json`) | – | 73 / 1760 |
| Archive padding bytes | 79301 | 77541 |
| Fixed WRAM added | – | 0 |
| Splash setup / teardown instructions (`tests.test_splash` INFO line) | – | 12313 / 12260 |
| PyBoy power-on → splash frames | – | 78 (both) |
| PyBoy A release → LCD off frames | – | 3 (both) |
| PyBoy A release → G-Shell ready frames | – | 24 (both) |
| PyBoy power-on → G-Shell ready (no splash) | 96 / 95 | user-controlled wait |

Focused qualification passed: instruction splash test, both-profile PyBoy splash test, quick tier 4/4, init, native recovery and atomic replace PyBoy checks on both profiles. Full integration qualification remains pending.

Commands, serially, from the worktree (`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`; send output to a file, not a pipe):

```sh
../venv/bin/python -m kernel.splash_art /tmp/splash-preview.png 4   # tile count + host preview
../venv/bin/python build.py
../venv/bin/python -m tests.test_splash
../venv/bin/python -m tests.test_splash_pyboy                       # writes docs/screenshots/tanux/splash.png
../venv/bin/python -m tools.test_profiles quick --sdcc /home/aj/Documents/Development/GameBoyWin/tools/gbdk/bin/sdcc
../venv/bin/python -m tests.test_init_pyboy
../venv/bin/python -m tests.test_recovery_native_pyboy
../venv/bin/python -m tests.test_replace_pyboy
```

For the baseline, build 40a6f4b in a `git archive` scratch copy and record the same layout files.

## Tests

| Command | What it checks |
|---|---|
| `python3 -m tests.test_splash` | Instruction harness: ROM blob and manifest, art in VRAM, LCDC, bank 1 while waiting, 200,000 instructions without A stay at the splash, held A does not continue, held-at-power-on A needs release and a fresh press, bounce, exact VRAM restore, kernel input/command bytes unchanged, B and Start + Select skip. |
| `OPENBLAS_NUM_THREADS=1 python3 -m tests.test_splash_pyboy` | PyBoy CGB on both profiles: tiles, map, attributes, palette and the rendered frame pixel by pixel; ten seconds without A; 90 frames of held A; release to G-Shell ready; no ghost input; held A at a cold boot of the saved cartridge; bounce; B and Start + Select skip; screenshot capture. |
| `python3 -m tests.test_splash_navy_pyboy` | The navy colours as literal values, not taken from `kernel/splash_art.py`: palette 6BBE/1D95/28E1/1480 with no forest 1D04/0C82; ring and wordmark use the navy index, the leaf copper, the prompt deep navy; the palette bytes in both ROMs at the manifest offset; PyBoy palette RAM on both profiles while the splash waits; contrast on cream at least 7:1 for navy and deep navy. Profile `splash` runs it with the two tests above. |

Measured contrast on cream (WCAG 2 relative luminance of the quantised CGB colours, printed by `test_splash_navy_pyboy`): navy ring and wordmark 10.64:1, deep navy prompt 14.62:1, copper leaf 3.95:1. These are numbers, not a view of the LCD. The GBC screen's tint and gamma change how they look.

Shared helpers changed rather than weakened: `tools.capture_screenshots.wait()` now presses and releases A explicitly (`press_start`) when the splash is displayed,. `splash=False` disables it. `boot_recovery()` asserts that the splash never appears while B is held. In the instruction harness, `CPU.until()` models the same user action at `splash_press` and `splash_settle`; set `splash_user=False` to drive the joypad explicitly. The release ROM has no bypass.

## Pending

- Full qualification after M4b is integrated: full regression suite, reproducibility check, both profiles, as one boundary candidate. It was deliberately not rerun for this slice.
- Physical CGB validation of the splash (colors, contrast, button feel, power-off at the splash) remains with the owner. Checklist for the navy splash: (1) the ring and wordmark look navy, not green or black, and are clearly different from the darker prompt; (2) the copper leaf stands out against the navy ring; (3) the cream field does not look green next to the 0.7.4 shell; (4) PRESS A TO START is readable at arm's length, in daylight and in dim light; (5) note whether the console has a stock or a modded (IPS) screen, because the two render navy differently. If navy reads too dark on the LCD, the fix is a lighter navy in `kernel/splash_art.py` (its tile data and layout stay the same). Then update the literal in `tests/test_splash_navy_pyboy.py`.
- OQ-12 (`docs/contract/CONTRACT.md`) is answered (owner, 2026-12-24: yes, navy). GUI guide §3 now names `navy` for the splash ring and wordmark. Only the physical CGB check above is still pending.
