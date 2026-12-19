"""Measure native factory-view, copy, publication and reset on current ROM."""
import argparse
import json
from pathlib import Path
from tests.test import sym
from tools.benchmark_maintenance import Bench
from tools.save_tool import inspect, import_file, record, N


def usage(c):
    files, blocks, errors = inspect(c.sram)
    assert not errors, errors
    return sum(bool(record(c.sram, i)[0]) for i in range(N)), len(blocks)


def measure():
    c = Bench().boot()
    c.start_gsh()
    out = {}
    for cmd in ('ls /usr/bin', 'ls /rom/usr/bin',
                'sdcp /rom/usr/bin/gsh stage', 'install stage /usr/bin/gsh'):
        records, blocks = usage(c)
        metrics = c.submit(cmd)
        after_records, after_blocks = usage(c)
        out[cmd] = dict(metrics, records_before=records, records_after=after_records,
                        blocks_before=blocks, blocks_after=after_blocks, output=c.text())
    assert 'Installed' in c.text()
    c = Bench(import_file(c.sram, 'usrdata', b'a'*900)).boot()
    c.seed('recovery')
    c.push(0xff80)
    c.pc = sym['execute']
    c.until(sym['stdin_poll'], maxsteps=6000000)
    c.seed('reset erase')
    c.reset_metrics()
    c.pc = sym['stdin_submit']
    c.until(sym['boot'], maxsteps=6000000)
    c.buttons = 32
    c.until(sym['main'], maxsteps=6000000)
    records, blocks = usage(c)
    assert (records, blocks) == (1, 0)
    out['factory reset to ROM monitor'] = dict(c.metrics(), records_after=records,
                                               blocks_after=blocks)
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = json.dumps(measure(), indent=2) + '\n'
    if args.output:
        args.output.write_text(result)
    else:
        print(result, end='')
