"""Operate both shipped qualification kits with joypad input and real SRAM reloads."""
import json
import subprocess
import sys
from zipfile import ZipFile
from tools.package_qualification import package
from pathlib import Path
from tempfile import TemporaryDirectory

from pyboy import PyBoy
from tools.capture_screenshots import shell_has, tiles, type_command, wait
from tools.qualify import DIST, VERSION, ROUNDS, generate, report
from tools.save_tool import inspect, addr, REC
from kernel.state import TERMINAL_PID, CURRENT_PID
from kernel import proctable as T
from kernel.streams import RD, WR, IN, OUT
from tests.test import sym

cycles = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 2
assert cycles >= 1


def session(path, command, message):
    g = PyBoy(str(path), window='null', cgb=True, sound_emulated=False)
    g.set_emulation_speed(0)
    events = dict(root=False, blocks=0, launches=0)

    def poll(_):
        if g.memory[CURRENT_PID] == 1:
            events['root'] = True

    def blocked(_):
        events['blocks'] += 1

    def launch(_):
        events['launches'] += 1

    try:
        wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'boot')
        for name, fn in [('stdin_poll', poll), ('stream_sleep', blocked), ('stream_install', launch)]:
            a = sym[name]
            g.hook_register(a // 16384, a, fn, None)
        g.tick(20, False)
        type_command(g, command)
        events['root'] = False
        wait(g, lambda: events['root'], command, frames=30000)
        assert shell_has(g, message), (command, tiles(g), events)
        assert g.memory[CURRENT_PID] == g.memory[TERMINAL_PID] == 1
        assert not any(g.memory[x] for x in (RD, WR, IN, OUT))
        assert [d for d in range(T.NDESC) if g.memory[T.FLAGS + d] & T.F_USED] == [0]
        if command == 'sh qa':
            assert events['blocks'] >= 2 * ROUNDS and events['launches'] >= 10 * ROUNDS
        g.tick(20, False)
        type_command(g, 'exit')
        wait(g, lambda: tiles(g).startswith(b'GB/UNIX ' + VERSION.encode()), 'recovery')
        g.tick(30, False)
        print('PASS', command, events, flush=True)
    finally:
        g.stop(save=True)


for kib, suffix in ((32, '-32k'), (128, '')):
    with TemporaryDirectory() as td:
        archive = Path(td) / 'hardware.zip'
        package(archive)
        with ZipFile(archive) as z:
            assert z.testzip() is None
            z.extractall(td)
        path = Path(td) / f'cartridge/GBUQ{kib}.gbc'
        assert path.read_bytes() == (DIST / f'gbunix-{VERSION}{suffix}.gbc').read_bytes()
        ram = Path(str(path) + '.ram')
        kit = (DIST / f'gbunix-{VERSION}-qa-{kib}k.sav').read_bytes()
        assert kit == generate(kib) == path.with_suffix('.sav').read_bytes()
        assert not report(kit)['passed']
        ram.write_bytes(kit)
        counts = set()
        for cycle in range(cycles):
            session(path, 'sh qa', 'QA COMPLETE')
            interim = report(ram.read_bytes())
            assert not interim['passed'] and interim['rounds_completed'] == ROUNDS, interim
            session(path, 'sh check', 'CHECK COMPLETE')
            image = ram.read_bytes()
            result = report(image)
            assert result['passed'], result
            counts.add(result['blocks_used'])
            print(kib, cycle + 1, result, flush=True)
        assert len(counts) == 1
        # The extracted kit must work with only the Python standard library.
        def check(expected):
            cmd = [sys.executable, '-S', '-m', 'tools.qualify', '--check', str(ram)]
            run = subprocess.run(cmd, cwd=td, capture_output=True, text=True)
            assert run.returncode == (0 if expected else 1), run.stderr
            assert json.loads(run.stdout)['passed'] == expected
        check(True)
        assert ram.read_bytes() == image
        files = inspect(image)[0]
        raw = next(i for i, (name, _, _) in files.items() if name == 'qraw')
        damaged = bytearray(image)
        damaged[addr(damaged[REC + raw * 64 + 12]) + 5] ^= 1
        ram.write_bytes(damaged)
        check(False)
        assert ram.read_bytes() == damaged
        assert not report(damaged)['passed']
        assert not report(image[:-1])['passed']
        assert not report(image[:6] + b'\x01' + image[7:])['passed']
        active = bytearray(image)
        active[4] = 0xa5
        assert not report(active)['passed']
