#!/usr/bin/env python3
"""V11 M4b: G-Shell built-in dispatch cost, before and after (SM83 instructions).

M4b replaced G-Shell's chain of one strcmp per built-in name (18 names, the
ABI 6 shell) with one lookup over a packed name table (19 names, `kill`
added) and a switch. That change is what made `kill`, the `jobs` status and
GBTop's signal column fit in their 4 KiB banks. This tool measures what it
costs on the path every typed command takes.

Both dispatchers are compiled by the real SDCC toolchain into one GBX5 image
with the same SDK `strcmp`. The old one is the ABI 6 chain verbatim (each
built-in body replaced by `return k`); the new one is the M4b `builtin()`
verbatim. The linked image is loaded at D000 in the repository's SM83
instruction harness (tests/test.py), and each dispatcher is called directly
with every built-in name and with an external command name, counting
instructions from the call to the return. Code sizes come from the link map.

Usage: python -m tools.benchmark_m4b --sdcc PATH [--out docs/benchmarks/m4b-supervision.json]
"""
import argparse, json, re, sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
OLD = ['help', 'echo', 'clear', 'exit', 'restart', 'status', 'cd', 'pwd', 'ls', 'rename', 'rmdir', 'rm',
       'restore', 'mkdir', 'cat', 'jobs', 'swap', 'wait']
NEW = ['help', 'echo', 'clear', 'exit', 'restart', 'status', 'cd', 'pwd', 'ls', 'rename', 'rmdir', 'rm',
       'restore', 'mkdir', 'cat', 'jobs', 'swap', 'kill', 'wait']
SOURCE = ('#include <string.h>\n'
          'unsigned char old_dispatch(const char *cmd){\n' +
          ''.join('    if(!strcmp(cmd,"%s"))return %d;\n' % (n, i) for i, n in enumerate(OLD)) +
          '    return 255;\n}\n'
          'static const char builtins[]="' + ''.join(n + '\\0' for n in NEW) + '";\n'
          'unsigned char builtin(const char *c){\n'
          '    const char *t=builtins;unsigned char k=0;\n'
          '    for(;*t;++k){if(!strcmp(c,t))break;while(*t++);}\n'
          '    return k;\n}\n'
          'int main(void){return old_dispatch("")+builtin("");}\n')


def build(compiler):
    from c_sdk.sdcc_build import build as sdcc
    got = {}
    with TemporaryDirectory() as td:
        f = Path(td) / 'dispatch.c'
        f.write_text(SOURCE)
        sdcc(f, compiler, False, inspect=got.update)
    syms = {n: int(a, 16) for a, n in re.findall(r'(?m)^\s+(?:[0-9A-F]{8}\s+)?([0-9A-F]{4,8})\s+(_[A-Za-z_]\w*)\b', got['map'])}
    return got['linked'], syms


class Count:
    def __init__(self, linked):
        from tests import test as t
        self.t = t
        self.img = linked

    def call(self, addr, text):
        c = self.t.CPU()
        c.rombank, c.wbank, c.vbank, c.enabled, c.bank = 1, 1, 0, False, 0
        c.wram = [bytearray(4096) for _ in range(8)]
        mem = self.img.memory
        c.wram[1][:len(mem)] = mem
        s = text.encode() + b'\0'
        c.m[0xc800:0xc800 + len(s)] = s
        c.sp = 0xcf00
        c.push(0xc800)          # sdcccall 0: argument on the stack
        c.push(0xff80)          # return address
        c.pc, n = addr, 0
        while c.pc != 0xff80:
            c.step(); n += 1
            if n > 200000:
                raise AssertionError('runaway')
        return n, c.r[3]        # result in E (r = B C D E H L - A)


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('--sdcc', default='sdcc')
    p.add_argument('--out', type=Path, default=ROOT / 'docs' / 'benchmarks' / 'm4b-supervision.json')
    a = p.parse_args()
    sys.path.insert(0, str(ROOT))
    linked, syms = build(a.sdcc)
    old, new = syms['_old_dispatch'], syms['_builtin']
    order = sorted(v for v in syms.values() if 0xd000 <= v < 0xe000)
    def size(start):
        return next(v for v in order if v > start) - start
    m = Count(linked)
    rows = {}
    for name in NEW + ['external', 'x']:
        on, oi = m.call(old, name)
        nn, ni = m.call(new, name)
        assert oi == (OLD.index(name) if name in OLD else 255), (name, oi)
        assert ni == (NEW.index(name) if name in NEW else len(NEW)), (name, ni)
        rows[name] = {'old_instructions': on if name in OLD else None, 'old_unmatched_instructions': on if name not in OLD else None,
                      'new_instructions': nn}
    ext = rows['external']
    report = {
        'schema': 'm4b-supervision-1',
        'method': 'real SDCC link, SM83 instruction harness (tests/test.py), call to return, image at D000',
        'old': 'ABI 6 G-Shell: one strcmp per built-in name, 18 names',
        'new': 'M4b G-Shell builtin(): one strcmp site over a packed table, 19 names (kill added)',
        'code_bytes': {'old_dispatch_incl_strings': size(old), 'new_builtin_incl_name_table': size(new),
                       'new_name_table': len(''.join(n + '\0' for n in NEW)) + 1},
        'note': 'Code bytes here are the standalone functions; in G-Shell the old chain was inline in '
                'execute(), whose size fell from 2,707 to 2,193 bytes (measured from the SDCC listing).',
        'commands': rows,
        'external_command_delta': ext['new_instructions'] - ext['old_unmatched_instructions'],
    }
    a.out.write_text(json.dumps(report, indent=1) + '\n')
    for k, r in rows.items():
        print('%-9s old %5s  new %5s' % (k, r['old_instructions'] or r['old_unmatched_instructions'], r['new_instructions']))
    print('code', report['code_bytes'])


if __name__ == '__main__':
    main()
