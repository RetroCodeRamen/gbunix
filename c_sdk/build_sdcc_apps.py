#!/usr/bin/env python3
"""Build the freestanding and argv SDCC applications using a real SM83 compiler.

Every image is a relocatable GBX5 (c_sdk/sdcc_build.py). SDCC_APPS is the
single list of SDCC factory programs; tools and tests import it.
"""
from pathlib import Path
import argparse, sys
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_group, pack_leader, unpack

LEADERS = ('gbtop', 'gsh', 'sh', 'desk', 'files', 'hwtest', 'storcheck', 'procdemo')
# (source relative to c_sdk, factory name, argv startup)
SDCC_APPS = [
    ('sdcc/hello.c', 'sdhello', False), ('sdcc/initialized.c', 'sddata', False),
    ('sdcc/termdemo.c', 'termdemo', False),
    ('sdcc/args.c', 'sdargs', True), ('sdcc/copy.c', 'sdcp', True), ('ports/wc.c', 'sdwc', True),
    ('ports/cmp.c', 'sdcmp', True), ('sdcc/ports/sum.c', 'sum', True),
    ('sdcc/streamtest.c', 'sdstream', False), ('sdcc/formattest.c', 'sdfmt', False),
    ('sdcc/edit.c', 'edit', True), ('ports/uniq.c', 'sduniq', True),
    ('sdcc/recovery.c', 'recovery', False), ('sdcc/install.c', 'install', True),
    ('sdcc/desk.c', 'desk', False), ('sdcc/files.c', 'files', False),
    ('sdcc/fileview.c', 'fileview', False), ('sdcc/fileops.c', 'fileops', False),
    ('sdcc/filecopy.c', 'filecopy', False), ('sdcc/guidemo.c', 'guidemo', False),
    ('sdcc/paint.c', 'paint', False), ('sdcc/sort.c', 'sort', False), ('sdcc/sh.c', 'sh', False),
    ('sdcc/ls.c', 'ls', False), ('sdcc/pwd.c', 'pwd', False), ('sdcc/cat.c', 'cat', False),
    ('sdcc/echo.c', 'echo', False), ('sdcc/gsh.c', 'gsh', False), ('sdcc/gbtop.c', 'gbtop', False),
    ('sdcc/gbtop_worker.c', 'topworker', False),
    # tools/build_hwtest.py (diagnostics and self-test)
    ('sdcc/diagdisk.c', 'diagdisk', False), ('sdcc/diagpeer.c', 'diagpeer', False),
    ('sdcc/diagfs.c', 'diagfs', False), ('sdcc/diagsram.c', 'diagsram', False),
    ('sdcc/hwtest.c', 'hwtest', False), ('sdcc/storcheck.c', 'storcheck', False),
    ('sdcc/procdemo.c', 'procdemo', False),
    ('sdcc/tracepool.c', 'tracepool', False),
    # Graphical text editor (GBUI) and its File menu helper; edit stays
    # the text editor.
    ('sdcc/notes.c', 'notes', False), ('sdcc/notesmenu.c', 'notesmenu', False),
    # Shared pager (C-054), the 67th factory program.
    ('sdcc/pg.c', 'pg', False),
    # Shared reboot and shutdown (C-055), the 68th and 69th.
    ('sdcc/reboot.c', 'reboot', False), ('sdcc/shutdown.c', 'shutdown', False),
]
GROUPS = []  # legacy fixed-pair support is retained in build_group


def build_one(src, dst, argv, compiler, inspect=None):
    data = build(ROOT / src, compiler, argv, inspect=inspect)
    return pack_leader(data) if dst in LEADERS else data


def build_group(root, peer, compiler):
    # Each task is separately linked at D000; a group is a fixed image.
    return pack_group(*(unpack(build(ROOT / s, compiler)) for s in (root, peer)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sdcc', default='sdcc')
    args = p.parse_args()
    for src, dst, argv in SDCC_APPS:
        data = build_one(src, dst, argv, args.sdcc)
        (ROOT.parent / 'apps' / dst).write_bytes(data)
        print(dst, len(data), 'bytes')
    for dst, root, peer in GROUPS:
        group = build_group(root, peer, args.sdcc)
        (ROOT.parent / 'apps' / dst).write_bytes(group)
        print(dst, len(group), 'bytes')


if __name__ == '__main__':
    main()
