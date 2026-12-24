# TanuX 0.7.4 candidate qualification

2026-12-21, Kitsune. Frozen native Game Boy Color + PC P2a tree at
797b40a; x86 P2a source at 681153e. Not yet published. Physical Game Boy
Color and ThinkPad validation are deferred by the owner, not claimed.

## GBC regression

The original serial full suite from add4977 completed 124 modules:
123 passed and test_coverredo_pyboy failed (see the complete original
[results](benchmarks/v074-original-full-regressions.json)). The test
pressed A at the same LCD-enable frame, before splash code sampled
released A. The kernel intentionally requires a fresh press. Instrumented
PyBoy confirmed PC 0369 (splash_release) at initial detection; after
three released frames, one fresh press and release succeeded without a
kernel change. The single test module was corrected at 797b40a, then its
unchanged recovery assertions all passed: four prepared-cover interruption
cuts on each of 128 KiB and 32 KiB SRAM. The other modules and all runtime
inputs remain unchanged. This gives passing evidence for all 124
modules across the original run and corrected targeted rerun.

## Independent reproducibility

Detached clean worktree v11-release-repro at 797b40a, SDK SDCC as used
during development. Serial rebuild of all 64 factory executables, both
ROMs, generated demo/full/QA saves, and tracked build metadata; exact
comparison against the tested worktree succeeded (71 files, including
the factory app directory files). Git diff for tracked build artifacts
empty. x86 clean build and QEMU test passed and floppy binary matched
exactly. Independent operation completed successfully at 20:23 ET.


```text
971de0b4d8a6a7c67b8bda930edb38d4bf5f7c32c80b409506142a125b8e9479  dist/gbunix-0.7.4-32k.gbc
420bb138d81b3a9de0e2dc44d0104eade39b28f60b37a0a8c8ad8f844e60c5b6  dist/gbunix-0.7.4-demo.sav
420bb138d81b3a9de0e2dc44d0104eade39b28f60b37a0a8c8ad8f844e60c5b6  dist/gbunix-0.7.4-full.sav
16f6beeb94cda6e4e6e6e8826cc7d56c1d4476f6bfeac02fc50d5ce07a038b8c  dist/gbunix-0.7.4-qa-128k.sav
96b397513ab9c5060e7e793e5e17bd06b7c064abbee3957ecbbde683428385d4  dist/gbunix-0.7.4-qa-32k.sav
b547c4e87deb1e0d57e97261cec3b433a05272aab58f34e6c61502b6a2828f4f  dist/gbunix-0.7.4.gbc
46d97f7b5b44d38f5ee91c569ff747c45f6a13e120882186268caaccf61f12db  x86/build/gbunix.img
```

x86 QEMU BIOS/Pentium: paging and allocator at 16/32/64 MiB, keyboard,
serial, VGA readback and all shell commands passed. Floppy 1,474,560
bytes; P2b (ring-3 probe) is separate development, not part of this release.
No physical disk was written. The identical demo and full sample save
bytes are intentional in the existing factory-ROM sample-data generator.
