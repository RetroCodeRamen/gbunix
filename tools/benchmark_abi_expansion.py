#!/usr/bin/env python3
"""Measure system-call ABI 6: direct slots vs the numbered gate.

All on the real shipping ROM (no patched images):

1. Path instructions (instruction harness, standalone): from the caller's
   first instruction of the call sequence to the handler's first
   instruction and from the handler's return to the caller, plus the
   deepest stack below the caller's SP, for a direct resident slot, a direct
   bank-15 (thunk) slot, the gate's resident and service classes and ENOSYS.
2. Compiled loops (independently built SDCC, 8,192 calls each, standalone):
   total harness instructions minus an empty loop, per call; and PyBoy
   frames for the same programs launched from the ROM shell (3 trials).
3. Fixed ROM, resident bank 1, bank 15 and WRAM against c5c32b9.

Usage: python -m tools.benchmark_abi_expansion <sdcc> [--out docs/benchmarks/abi-expansion.json]"""
from tools.version import VERSION as _TV, BANNER as _TB
import json, subprocess, sys, shutil, statistics
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
N = 8192
STUB = 0xd800      # harness-only stub location in WRAM bank 1

LOOP = '#include "process.h"\n#include "gbunix.h"\n' + r'''
static int bad(void) __naked { __asm
	ld	a, #255
	jp	0x313e
__endasm; }
int main(void){unsigned int n;volatile int r=0;
 for(n=0;n<%d;++n){%s}
 gb_puts("done");return 0;}
'''
BODIES = {
    'empty': '',
    'getpid_direct': 'r=getpid();',
    'proc_info_direct_service': 'r=proc_info(0,PROC_SYS_CAPACITY);',
    'sys_abi_gate_service': 'r=sys_abi(SYS_ABI_LIMIT);',
    'enosys_gate': 'r=bad();',
}


def path(c, sym, entry_pc, handler, a=None, args=(), stub=None):
    """Instructions to reach `handler` and from its RET back; min SP."""
    from tests.test import CPU
    c.sp = 0xcff0
    for v in reversed(args):
        c.push(v)
    c.push(0xff80)
    sp0 = c.sp
    if a is not None:
        c.r[7] = a
    c.pc = stub if stub else entry_pc
    pre = post = 0
    minsp = c.sp
    while not (c.pc == handler[0] and c.rombank == handler[1]):
        c.step(); pre += 1; minsp = min(minsp, c.sp)
        assert pre < 1000
    depth = c.sp
    # run the handler until SP returns above its entry frame
    while c.sp <= depth:
        c.step(); minsp = min(minsp, c.sp)
    while c.pc != 0xff80:
        c.step(); post += 1; minsp = min(minsp, c.sp)
    return {'to_handler': pre, 'handler_return_to_caller': post, 'stack_below_caller_sp': sp0 + 2 - minsp}


def paths():
    from tests.test import CPU, sym
    svc = json.loads((ROOT / 'dist/SERVICE-LAYOUT.json').read_text())['symbols']
    c = CPU().boot()
    c.wram[1][STUB - 0xd000:STUB - 0xd000 + 5] = bytes([0x3e, 107, 0xc3, 0x3e, 0x31])
    c.wram[1][STUB - 0xd000 + 8:STUB - 0xd000 + 13] = bytes([0x3e, 108, 0xc3, 0x3e, 0x31])
    c.wram[1][STUB - 0xd000 + 16:STUB - 0xd000 + 21] = bytes([0x3e, 255, 0xc3, 0x3e, 0x31])
    out = {
        'direct_resident getpid (3090 -> sd_pid)': path(c, sym, 0x3090, (sym['sd_pid'], 1)),
        'direct_service proc_info (309C -> thunk -> service_sd_info)':
            path(c, sym, 0x309c, (svc['service_sd_info'], 15), args=(0, 10)),
        'gate_service sys_abi (stub -> gate -> service_sys_abi)':
            path(c, sym, None, (svc['service_sys_abi'], 15), args=(3,), stub=STUB),
        'gate_resident sig_wait (stub -> gate -> sd_sig_wait)':
            path(c, sym, None, (sym['sd_sig_wait'], 1), args=(5,), stub=STUB + 8),
    }
    # ENOSYS: whole call (no handler).
    c.sp = 0xcff0; c.push(0xff80); sp0 = c.sp; c.pc = STUB + 16; n = 0; minsp = c.sp
    while c.pc != 0xff80:
        c.step(); n += 1; minsp = min(minsp, c.sp)
    out['gate ENOSYS (stub -> gate -> RET)'] = {'whole_call': n, 'stack_below_caller_sp': sp0 + 2 - minsp}
    return out


def compiled(compiler):
    from c_sdk.sdcc_build import build
    imgs = {}
    with TemporaryDirectory() as td:
        for name, body in BODIES.items():
            f = Path(td) / ('ab_' + name[:8] + '.c')
            f.write_text(LOOP % (N, body))
            imgs[name] = build(f, compiler)
    return imgs


def loop_instructions(imgs):
    from tests.test import CPU
    from tests.test_stack import start
    from tools.save_tool import import_file
    s = CPU().boot().sram
    names = {}
    for k, (name, img) in enumerate(imgs.items()):
        names[name] = 'abb%d' % k
        s = import_file(s, names[name], img, 117)
    res = {}
    for name in imgs:
        c = CPU(bytearray(s)).boot()
        start(c, names[name])
        n = 0
        while c.pc != 0xff80:
            c.step(); n += 1
        assert 'done' in c.text(), c.text()
        res[name] = n
    base = res['empty']
    return {k: {'total': v, 'per_call_over_empty_loop': round((v - base) / N, 2)} for k, v in res.items()}


def pyboy_frames(imgs, trials=3):
    from pyboy import PyBoy
    from tools import capture_screenshots as cs
    from tools.capture_screenshots import tiles, wait, type_command, shell_has, tap
    from tools.save_tool import import_file
    from kernel.state import INIT_READY
    out = {}
    with TemporaryDirectory() as td:
        rom = Path(td) / 'b.gbc'
        shutil.copyfile(ROOT / ('dist/gbunix-'+_TV+'.gbc'), rom)
        g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False); g.set_emulation_speed(0)
        try:
            wait(g, lambda: shell_has(g, 'G-Shell ready.') and g.memory[INIT_READY], 'format')
        finally:
            g.stop(save=True)
        ram = bytearray(Path(str(rom) + '.ram').read_bytes())
        for k, (name, img) in enumerate(imgs.items()):
            ram = import_file(ram, 'abb%d' % k, img, 117)
        Path(str(rom) + '.ram').write_bytes(bytes(ram))
        g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False); g.set_emulation_speed(0)
        try:
            wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'boot')
            g.tick(30, False); type_command(g, 'exit')
            wait(g, lambda: tiles(g)[:7] == b'GB/UNIX', 'ROM shell')
            for k, name in enumerate(imgs):
                fr = []
                for _ in range(trials):
                    g.tick(20, False); type_command(g, 'clear'); g.tick(20, False)
                    cmd = 'abb%d' % k
                    # Type without the final START, then count from the press.
                    cs.tap = lambda g_, k_, _t=cs.tap: None if k_ == 'start' else _t(g_, k_)
                    try:
                        type_command(g, cmd)
                    finally:
                        cs.tap = tap
                    g.button('start', 8)
                    f = 0
                    while not shell_has(g, 'done'):
                        g.tick(1, False); f += 1
                        assert f < 5000
                    g.tick(20, False)
                    fr.append(f)
                out[name] = {'frames_trials': fr, 'median': statistics.median(fr)}
        finally:
            g.stop(save=False)
    return out


def layout_at(rev):
    def load(rel):
        if rev is None:
            return json.loads((ROOT / rel).read_text())
        return json.loads(subprocess.run(['git', 'show', '%s:%s' % (rev, rel)], cwd=ROOT, capture_output=True,
                                         text=True, check=True).stdout)
    k, s = load('dist/KERNEL-LAYOUT.json'), load('dist/SERVICE-LAYOUT.json')
    return {'fixed_rom_free': k['fixed']['free_bytes'], 'bank1_free': k['mapped']['free_bytes'],
            'bank15_free': s['free_bytes']}


def main():
    compiler = sys.argv[1] if len(sys.argv) > 1 else 'sdcc'
    out = Path(sys.argv[sys.argv.index('--out') + 1]) if '--out' in sys.argv else None
    from c_sdk import syscalls as S
    report = {'abi': S.SYSCALL_ABI, 'gate': '%04X' % S.GATE, 'extended_ids': len(S.EXTENDED),
              'paths': paths()}
    imgs = compiled(compiler)
    report['loops_8192_calls_instructions'] = loop_instructions(imgs)
    report['loops_8192_calls_pyboy_frames'] = pyboy_frames(imgs)
    before, after = layout_at('c5c32b9'), layout_at(None)
    report['resources'] = {'c5c32b9': before, 'abi6': after,
                           'delta': {k: after[k] - before[k] for k in before}}
    text = json.dumps(report, indent=2) + '\n'
    if out:
        out.write_text(text)
    print(text)


if __name__ == '__main__':
    main()
