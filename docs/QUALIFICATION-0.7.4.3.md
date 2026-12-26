# TanuX 0.7.4.3 qualification

2026-12-26, release reviewer. Main `1fc3fb7` (Game Boy chain `0a76922`, PC
chain `d279ee8`, integrated 2026-12-25) plus the release commits below.
Game Boy Color edition: alpha. PC edition: P4f3, experimental. Physical
Game Boy Color validation is pending. The last PC image recorded as
validated by the owner on a real ThinkPad 380ED is P4b3c (`a7c8104`,
2026-12-23). Graphics, the mouse, the desktop and saving to the floppy
are tested in QEMU only.

## Release commits

| Commit | Change |
|---|---|
| `b0b20ca` | Version records (C-027g): `VERSION` 0.7.4.3, `x86/MILESTONE` P4f3 |
| `83dde69` | Release notes, README and documentation |
| `f5beb46` | `test_segmented_runtime` expects the present size of `cbank` |
| `8cff6d8` | Release date in the documentation |

All results below are for `8cff6d8`. The only later change before the tag is
this record and `docs/benchmarks/full-0.7.4.3.json`.

## GBC regression

Result: **147/147 modules passed**, no failures and no re-runs,
03:06-03:28 ET, 108.0 module-minutes recorded
([record](benchmarks/full-0.7.4.3.json)). Longest: `test_relocation` 623 s, `test_preemption` 430 s, `test_gsh_signals_pyboy` 287 s, `test_scheduler` 250 s, `test_swap_auto` 199 s.

This was the second full run. The first, on `83dde69` on 2026-12-25, passed
146 of 147 modules. `test_segmented_runtime` failed because it expected the
`cbank` example to need 2,240 bytes of memory; since `a018845` the host-C
runtime is 42 bytes longer and `cbank` needs 2,272, as its GBX headers and
the kernel both say. The test was corrected in `f5beb46`; no product file
changed.

The `full` list of `tools.test_profiles` was split into five shards, each
serial in its own copy of the commit (`git archive`), at the same time as
the PC test and the clean rebuild. Each copy built its ROMs and saves with
the runner's `--prepare` steps; all 30 are byte-identical to the released
files. The shard results were then merged into the record. Module times are
longer than in a run with nothing beside it.

`tools.verify_reference`: PASS (106 compiled direct slots, gate `313E`,
69 factory executables, ABI 6).

## PC

`make -C x86 clean && make -C x86 test`: **PASS**, 03:06-03:26 ET, 129 PASS
lines, including `desk-test`, `files-test`, `paint-test`, `pipes-test` and
`persist-test` (full, write-protected, missing, exchanged and failing
floppy, and power cuts). Floppy 1,474,560 bytes. No physical disk was
written.

## Independent reproducibility

Detached clean worktree `v11-release-0.7.4.3` at `8cff6d8`, the same SDCC,
03:06-03:26 ET (removed afterwards). Rebuild of all 69 factory executables
and the factory hook (`tools.rebuild_factory`), both ROMs, the demo, full
and QA saves, and `make -C x86 clean && make -C x86 test` (**PASS**, 129
PASS lines). Exact comparison with the tested worktree: **80 files
byte-identical** (both ROMs, four saves, `dist/ROM-MANIFEST.json`,
`dist/symbols.txt`, the 70 `apps/` files, `x86/build/gbunix.img` and
`x86/build/IMAGE-MANIFEST.json`). Tracked files unchanged after the
rebuild.

## SHA-256

```text
247b5051246d6e72ea08eff63263410f8778eb6ed6e336df98af57b93b58d63f  dist/gbunix-0.7.4.3-32k.gbc
420bb138d81b3a9de0e2dc44d0104eade39b28f60b37a0a8c8ad8f844e60c5b6  dist/gbunix-0.7.4.3-demo.sav
420bb138d81b3a9de0e2dc44d0104eade39b28f60b37a0a8c8ad8f844e60c5b6  dist/gbunix-0.7.4.3-full.sav
826fb3d32594fcdbb010d2518f12b92d92d708df87ff5c67de44bb1cfc6c4be5  dist/gbunix-0.7.4.3.gbc
0e45880d3cd5cfc716e4f19a86d2ddd6aef2d0a55696c913840392d92d732057  dist/gbunix-0.7.4.3-qa-128k.sav
99f1974cca599524871e30f1e6c868101a2af28dadb389926c0d9999c8986ad1  dist/gbunix-0.7.4.3-qa-32k.sav
9f760bdb7632d21b9348aa391b070f7dbd051bd4db3b4a9c78f974d432d37d90  x86/build/gbunix.img
```

The identical demo and full sample save bytes are intentional, as in
0.7.4. Release assets: the Game Boy files above under their published
names, `tanux-pc-p4f3-0.7.4.3.img` (= `x86/build/gbunix.img`), the
hardware kit, the GBX zip and individual GBX files, the source zip and the
screenshot zip, all listed in `gbunix-0.7.4.3-SHA256SUMS.txt`.
