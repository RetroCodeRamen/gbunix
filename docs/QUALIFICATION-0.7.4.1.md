# TanuX 0.7.4.1 qualification

2026-12-23, release reviewer. Main `a627140` (GBC Notes editor coverage
`775e576`, PC P4c2c `da80140`) plus the release commits listed below.
Game Boy Color edition: alpha. PC edition: P4c2c, experimental. Physical
Game Boy Color validation is pending. The owner validated the PC P4b3c
image (`a7c8104`) on a real ThinkPad 380ED on 2026-12-23; P4c1 to P4c2c,
including this image, are tested in QEMU only.

## Release commits

| Commit | Change |
|---|---|
| `e8864f7` | Version records (C-027f P6): `VERSION` 0.7.4.1, `x86/MILESTONE` P4c2c, `tools/version.py`, versioned build outputs, `x86/build/IMAGE-MANIFEST.json`; banner, `ver`, `/boot/version` and PC `version` from those files |
| `cf70f38` | Release notes and README |
| `8a535b5`, `d7e2872` | Tests and the PyBoy capture helper detect the ROM shell by the `TanuX 0.7.4.1` banner instead of `GB/UNIX` |
| `e7e8f4b` | Hardware kit ships `tools/version.py` and `VERSION` (its offline reader needs them); overlay seek test reads the banner |
| `a7639f4` | Hardware kit README names the release by its `VERSION` file |
| `7c8c865` | Full-suite record; GBTop screenshots re-rendered by the suite |

From `e8864f7` on, no kernel, SDK, factory application, build script or
x86 source changed: the later commits touch tests, test helpers, the kit
packager and documents only.

## GBC regression

`python -m tools.test_profiles full --sdcc … --prepare --progress …
--budget 330 --record docs/benchmarks/full-0.7.4.1.json`, serial, nine
budgeted calls from 12:59 to 14:30 ET. `--prepare` built the ROMs, the
demo/full saves and the QA saves once at `cf70f38`; they were not rebuilt
afterwards and match the clean rebuild below.

Result: **133/133 modules passed**, 55.9 min recorded
([record](benchmarks/full-0.7.4.1.json)). Longest: `test_relocation`
449 s, `test_preemption` 278 s, `test_gsh_signals_pyboy` 153 s,
`test_scheduler` 150 s, `test_swap_auto` 149 s.

The first calls failed six modules, all from the version-records change
in the tests, not from the product:

- `test_abi_gate_pyboy`, `test_gbtop_pyboy`, `test_init_pyboy`,
  `test_overlay_pyboy` waited for a `GB/UNIX` first row at the ROM shell;
  `test_hwtest` and `test_init_pyboy` also reached that wait through
  `tools/capture_screenshots.py` `boot_recovery`. Fixed in `8a535b5` and
  `d7e2872`.
- `test_overlay_foundation` read bytes 3-8 of the old banner. Fixed in
  `e7e8f4b`.
- `test_qualification` caught a real packaging defect: the hardware kit's
  `tools/qualify.py` and `tools/save_tool.py` import `tools/version.py`,
  which the kit did not include. Fixed in `e7e8f4b`; the kit now carries
  `tools/version.py` and `VERSION`.

Each failed module was re-run after its fix and passed, with the ROM
unchanged. The modules that passed before the fixes kept their results
under the docs/TESTING.md reuse rule: same ROM, saves and factory
executables, and their own sources unchanged. No module that passed went
through `boot_recovery` (with the new banner that wait could not succeed),
so the helper fix does not affect them.

## PC

`make -C x86 clean && make -C x86 test` at `a7639f4` (x86 tree identical
to `e8864f7` and to the tag): **PASS**, 14:30-14:38 ET, including
`cli-test`. The kernel shell `version` prints `TanuX 0.7.4.1` and
`PC P4c2c experimental`. Floppy 1,474,560 bytes. No physical disk was
written.

## Independent reproducibility

Detached clean worktree `v11-release-0.7.4.1` at `7c8c865`, the same SDCC,
14:43-14:58 ET (removed afterwards). Serial rebuild of all 66 factory
executables and the factory hook (`tools.rebuild_factory`), both ROMs
(`build.py`), the demo, full and QA saves, then `make -C x86 clean &&
make -C x86 test` (**PASS**, 63 PASS lines including `cli-test`).
Exact comparison with the tested worktree: **77 files byte-identical**
(both ROMs, six saves, `dist/ROM-MANIFEST.json`, `dist/symbols.txt`, the
67 `apps/` files, `x86/build/gbunix.img` and
`x86/build/IMAGE-MANIFEST.json`). Tracked files unchanged after the
rebuild.

## SHA-256

```text
969e0b244e9745cfe331b6b9f8428b485d155a1a23acebf91d3c7d66a0d53fa5  dist/gbunix-0.7.4.1-32k.gbc
420bb138d81b3a9de0e2dc44d0104eade39b28f60b37a0a8c8ad8f844e60c5b6  dist/gbunix-0.7.4.1-demo.sav
420bb138d81b3a9de0e2dc44d0104eade39b28f60b37a0a8c8ad8f844e60c5b6  dist/gbunix-0.7.4.1-full.sav
1478c8fd66974b3dbeb5afefde1a89d9888c654c767ae07cc1f5c1fd4114f09f  dist/gbunix-0.7.4.1-qa-128k.sav
74df23ad69147e74d15950c5522422c488c1806f1b078a094a808764d4ad999e  dist/gbunix-0.7.4.1-qa-32k.sav
08aab57d2c3b5413e944e07fdca2a5572d654432e9595e0287bd137e239ca9e1  dist/gbunix-0.7.4.1.gbc
a68a8cdf668ca1404c10f9a1d007534ecdda640a07a362d96dd1efaa8c0d0d82  x86/build/gbunix.img
```

The identical demo and full sample save bytes are intentional, as in
0.7.4. Release assets: the Game Boy files above under their published
names, `tanux-pc-p4c2c-0.7.4.1.img` (= `x86/build/gbunix.img`), the
hardware kit, the GBX zip and individual GBX files, the source zip and the
screenshot zip, all listed in `gbunix-0.7.4.1-SHA256SUMS.txt`.
