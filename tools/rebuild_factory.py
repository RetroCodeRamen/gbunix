#!/usr/bin/env python3
"""Rebuild every factory executable in apps/ with the current SDK, serially.

Uses exactly the recipes tools/memory_inventory.py verifies (SDCC plain,
argv and leaders; the C-subset compiler; the segmented banked C example;
app_sdk and banked_sdk assembly). Resumable: finished names are recorded in
--progress and skipped on the next call, and no new SDCC build starts after
--budget seconds, so a long rebuild can run as several short foreground
calls under a process limit. One compiler process at a time.

--compare REF (a directory holding the previous apps/) reports, per file,
the byte offsets that differ; used to prove that an SDK change that should
only touch the GBX5 header (ABI byte 14) touched nothing else.

Usage: python -m tools.rebuild_factory --sdcc PATH [--progress F] [--budget S]
       python -m tools.rebuild_factory --compare OLD_APPS_DIR"""
import argparse, json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build_one(name, compiler):
    from tools import memory_inventory as M
    from c_sdk.process_sdk import pack_leader
    if name in M.SDCC_PLAIN or name in M.SDCC_ARGV:
        src = M.SDCC_PLAIN.get(name) or M.SDCC_ARGV[name]
        data, _ = M.build_sdcc(src, compiler, name in M.SDCC_ARGV)
        return pack_leader(data) if name in M.LEADERS else data
    if name in M.CC_SUBSET:
        (data, _), = M.build_cc([M.CC_SUBSET[name]])
        return data
    if name in M.CC_BANKED:
        from c_sdk.segmented import pack
        return pack([b for b, _ in M.build_cc([ROOT / 'c_sdk' / s for s in M.CC_BANKED[name]], overlay_from=1)])
    if name in M.ASM_EXAMPLES:
        from c_sdk import app_sdk
        return app_sdk.examples()[name]
    if name == 'fardemo':
        from c_sdk import banked_sdk
        return banked_sdk.demo(True)
    raise KeyError(name)


def header_offsets(data):
    """Offsets of every GBX5 header byte 14 in a file (GBX6 members too)."""
    if data[:4] == b'GBX\x05':
        return {14}
    if data[:4] == b'GBX\x06':
        out, pos = set(), 8
        for _ in range(data[4]):
            n = data[pos] | data[pos + 1] << 8
            out.add(pos + 2 + 14)
            pos += 2 + n
        return out
    return set()


def compare(old_dir):
    from tools import memory_inventory as M
    report = {}
    for name in M.recipe_names():
        a, b = (Path(old_dir) / name).read_bytes(), (ROOT / 'apps' / name).read_bytes()
        diff = [i for i in range(max(len(a), len(b))) if i >= len(a) or i >= len(b) or a[i] != b[i]]
        report[name] = {'old_bytes': len(a), 'new_bytes': len(b), 'differing_bytes': len(diff),
                        'first_differing_offsets': diff[:16],
                        'only_abi_byte': len(a) == len(b) and set(diff) <= header_offsets(b) and bool(diff)}
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sdcc')
    p.add_argument('--progress', type=Path)
    p.add_argument('--budget', type=float, default=1e9)
    p.add_argument('--compare')
    a = p.parse_args()
    if a.compare:
        r = compare(a.compare)
        bad = [n for n, v in r.items() if not v['only_abi_byte']]
        print(json.dumps({'files': len(r), 'only_abi_byte': len(r) - len(bad), 'other': {n: r[n] for n in bad}},
                         indent=1))
        return 1 if bad else 0
    from tools import memory_inventory as M
    done = set(json.loads(a.progress.read_text())) if a.progress and a.progress.exists() else set()
    start = time.time()
    for name in M.recipe_names():
        if name in done:
            continue
        if time.time() - start > a.budget:
            print('budget reached; rerun to continue', flush=True)
            return 2
        data = build_one(name, a.sdcc)
        (ROOT / 'apps' / name).write_bytes(data)
        done.add(name)
        if a.progress:
            a.progress.write_text(json.dumps(sorted(done)))
        print(name, len(data), flush=True)
    print('all %d factory executables rebuilt' % len(done))
    return 0


if __name__ == '__main__':
    sys.exit(main())
