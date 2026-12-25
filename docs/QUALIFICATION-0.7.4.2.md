# TanuX 0.7.4.2 qualification

2026-12-25, release reviewer. Main `022c124` (Game Boy chain `88cb0f4`, PC
chain `c3aaab4`, integrated 2026-12-24) plus the release commits below.
Game Boy Color edition: alpha. PC edition: P4c2n, experimental. Physical
Game Boy Color validation is pending. The last PC image recorded as
validated by the owner on a real ThinkPad 380ED is P4b3c (`a7c8104`,
2026-12-23). The owner's ThinkPad reports on 0.7.4.1 led to the two fixes
in this release; this image is tested in QEMU only.

## Release commits

| Commit | Change |
|---|---|
| `c3ef492` | Version records (C-027f P4, P6): `VERSION` 0.7.4.2, `x86/MILESTONE` P4c2n, second line of the Game Boy `/boot/version`, About Desk card, CONTRACT.md text for the decided OQ-6 |
| `683f21c` | Release notes, README and documentation |

All results below are for `683f21c`. The only later change before the tag
is this record and `docs/benchmarks/full-0.7.4.2.json`.

## GBC regression

Result: **144/144 modules passed**, no failures and no re-runs,
03:02-03:27 ET, 94.2 module-minutes recorded
([record](benchmarks/full-0.7.4.2.json)). Longest: `test_relocation`
547 s, `test_preemption` 423 s, `test_gsh_signals_pyboy` 364 s,
`test_swap_auto` 197 s, `test_ls_columns_pyboy` 187 s.

How it ran differs from 0.7.4.1. The `full` list of `tools.test_profiles`
was split into four shards, each serial in its own copy of the commit
(`git archive`), at the same time as the PC test and the clean rebuild.
Each copy built its ROMs and saves with the runner's `--prepare` steps;
all 24 are byte-identical to the released files. The runner then merged
the shard results into the record. Module times are therefore longer than
in a run with nothing beside it and should not be compared with 0.7.4.1.

`tools.verify_reference`: PASS (106 compiled direct slots, gate `313E`,
69 factory executables, ABI 6).

## PC

`make -C x86 clean && make -C x86 test`: **PASS**, 03:02-03:12 ET, 78 PASS
lines, including `abi-test` and `hwtest-test`. Floppy 1,474,560 bytes. No
physical disk was written.

## Independent reproducibility

Detached clean worktree `v11-release-0.7.4.2` at `683f21c`, the same SDCC,
03:02-03:22 ET (removed afterwards). Rebuild of all 69 factory executables
and the factory hook (`tools.rebuild_factory`), both ROMs, the demo, full
and QA saves, then `make -C x86 clean && make -C x86 test` (**PASS**, 78
PASS lines). Exact comparison with the tested worktree: **80 files
byte-identical** (both ROMs, four saves, `dist/ROM-MANIFEST.json`,
`dist/symbols.txt`, the 70 `apps/` files, `x86/build/gbunix.img` and
`x86/build/IMAGE-MANIFEST.json`). Tracked files unchanged after the
rebuild.

## SHA-256

```text
3d35e6f8fc1a9a2df40668d863478bac044aa4af8c0ee136d0a94875bf989eab  dist/gbunix-0.7.4.2-32k.gbc
420bb138d81b3a9de0e2dc44d0104eade39b28f60b37a0a8c8ad8f844e60c5b6  dist/gbunix-0.7.4.2-demo.sav
420bb138d81b3a9de0e2dc44d0104eade39b28f60b37a0a8c8ad8f844e60c5b6  dist/gbunix-0.7.4.2-full.sav
7b4fa079c1fe4102c880fd1cdad8ff3eb72f9268e1de4d63a0de48bfc924413e  dist/gbunix-0.7.4.2.gbc
ad398ec5f856845e2077eba7792c5b563be5ece622d816e851f6e76b27292164  dist/gbunix-0.7.4.2-qa-128k.sav
aab60eef2f9a61ea66942877e7d79a3413f6bbe2e1356c64e6f43afc61716eb9  dist/gbunix-0.7.4.2-qa-32k.sav
c88650af31d3eaf5223670289d82aad71d20665550454777d75c09d7f0fdc424  x86/build/gbunix.img
```

The identical demo and full sample save bytes are intentional, as in
0.7.4. Release assets: the Game Boy files above under their published
names, `tanux-pc-p4c2n-0.7.4.2.img` (= `x86/build/gbunix.img`), the
hardware kit, the GBX zip and individual GBX files, the source zip and the
screenshot zip, all listed in `gbunix-0.7.4.2-SHA256SUMS.txt`.
