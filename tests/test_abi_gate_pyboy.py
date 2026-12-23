"""System-call ABI 6 on a real CGB (PyBoy), 128 KiB and 32 KiB headers.

The same independently compiled programs as tests.test_abi_gate_native
(tests/abi_sources.py), imported into /usr/bin of a freshly formatted save,
are started after G-Shell `exit` from the ROM shell, so `abilead` is the
session root (spawn is root-only), exactly as in the harness. On the real
emulated timer, joypad and MBC5 it covers sys_abi, ten ENOSYS IDs with
register/flag/stack checks, sig_wait at depth woken by SIGTERM across an M3
suspend/resume, timeout and errors, 1,200 gate calls under real preemption
beside a spinner, and a foreground sig_wait catcher woken by a real
Start+Select press (41). Success is the leader's own `abileadok` line; any
failing check prints the ROM shell's exit status instead. The shell must
answer afterwards.

Usage: python -m tests.test_abi_gate_pyboy <sdcc>"""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
import sys, shutil
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from kernel import proctable as T
from kernel.state import INIT_READY, TERMINAL_PID
from tests.preempt_sources import compile_all
from tests.abi_sources import NAMES
from tools.capture_screenshots import tiles, wait, type_command, shell_has
from tools.save_tool import import_file

ROOT = Path(__file__).resolve().parents[1]
LIVE_MARKER = 0xa004 - 0xa000


def boot(rom, ram=None):
    if ram is not None:
        Path(str(rom) + '.ram').write_bytes(ram)
    g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
    g.set_emulation_speed(0)
    return g


def session(suffix, imgs):
    with TemporaryDirectory() as td:
        rom = Path(td) / 'a.gbc'
        shutil.copyfile(str(ROOT / ('dist/gbunix-'+_TV)) + suffix + '.gbc', rom)
        g = boot(rom)
        try:
            wait(g, lambda: shell_has(g, 'G-Shell ready.') and g.memory[INIT_READY], 'format boot')
        finally:
            g.stop(save=True)
        ram = Path(str(rom) + '.ram').read_bytes()
        assert ram[LIVE_MARKER] == 0
        ram = bytearray(ram)
        for n, img in imgs.items():
            ram = import_file(ram, n, img, 117)
        g = boot(rom, bytes(ram))
        try:
            wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'boot')
            g.tick(30, False)
            type_command(g, 'exit')
            wait(g, lambda: tiles(g).startswith(_TB.encode()), 'ROM shell')
            g.tick(30, False)
            type_command(g, 'abilead')

            def fg_sleeping():
                d = g.memory[TERMINAL_PID] - 1
                return 1 <= d < T.NDESC and g.memory[T.STATE + d] == T.S_SLEEP

            frames = 0
            while not fg_sleeping():
                g.tick(1, False)
                frames += 1
                assert frames < 20000, tiles(g)
                assert not shell_has(g, 'Exit'), tiles(g)
            g.tick(20, False)
            assert fg_sleeping(), 'abiwfg must still be asleep before the chord'
            g.button_press('start'); g.button_press('select')
            g.tick(10, False)
            g.button_release('start'); g.button_release('select')
            wait(g, lambda: shell_has(g, 'abileadok'), 'abileadok', frames=6000)
            g.tick(60, False)
            type_command(g, 'echo after')
            wait(g, lambda: shell_has(g, 'after'), 'shell answers')
            return frames
        finally:
            g.stop(save=False)


if __name__ == '__main__':
    imgs = compile_all(sys.argv[1] if len(sys.argv) > 1 else 'sdcc', names=NAMES)
    for suffix in ('', '-32k'):
        f = session(suffix, imgs)
        print('PASS %s: abilead as session root (%d frames to the foreground sig_wait), Start+Select '
              'wake, abileadok, shell answers' % (suffix or '128k', f), flush=True)
    print('PASS: system-call ABI 6 on PyBoy, both SRAM profiles.')
