"""Real CGB (PyBoy), both SRAM profiles: an infinite loop cannot freeze G-Shell.

An independently compiled GBX whose main is `for(;;);` (no yield, no
syscall) is installed in /usr/bin. G-Shell starts it as a background job.
With M2d preemption:

* G-Shell keeps answering commands while the loop is runnable;
* another worker started afterwards makes progress (its dispatch count rises);
* the loop's own CPU ticks rise (it really runs);
* GBTop lists the loop under its real PID and name and performs a
  generation-confirmed kill: a zombie with status 143 that holds no bank;
* G-Shell collects it; a shell restart ends the worker, leaving the shell alone.

tests/native/spin.gbx (59 bytes) is the SDCC build of preempt_sources 'spin'
(`int main(void){for(;;);}`); tests/test_preemption.py checks it is current.

Optional argument: a ROM path prefix (default dist/gbunix-0.7.4), used by
tools/benchmark_m2d.py to show the same script on a cooperative kernel.
"""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
import re, sys, shutil, time
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from kernel import proctable as T
from tests.proctable_view import pyboy_table
from tools.capture_screenshots import tiles, wait, type_command, shell_has
from tools.save_tool import import_file
from kernel.state import INIT_READY

ROOT = Path(__file__).resolve().parents[1]
SPIN = ROOT / 'tests/native/spin.gbx'
# SRAM A004 (bank 0): live startup marker, cleared by init_mark_ready.
LIVE_MARKER = 0xa004 - 0xa000


def boot(rom, ram=None):
    if ram is not None:
        Path(str(rom) + '.ram').write_bytes(ram)
    g = PyBoy(str(rom), window='null', cgb=True, sound_emulated=False)
    g.set_emulation_speed(0)
    return g


def session(prefix, suffix, spin):
    out = {}
    with TemporaryDirectory() as td:
        rom = Path(td) / 'p.gbc'
        shutil.copyfile(str(prefix) + suffix + '.gbc', rom)
        # First boot formats a blank cartridge for this header's geometry.
        # Save only after readline acknowledged readiness (INIT_READY), which
        # clears the SRAM live-app marker; G-Shell prints its banner before
        # that, and a save taken in between boots into factory recovery.
        g = boot(rom)
        try:
            wait(g, lambda: shell_has(g, 'G-Shell ready.') and g.memory[INIT_READY], 'format boot')
        finally:
            g.stop(save=True)
        ram = Path(str(rom) + '.ram').read_bytes()
        assert ram[LIVE_MARKER] == 0, 'live-app marker still set in saved SRAM'
        ram = import_file(bytearray(ram), 'spin', spin, 117)
        g = boot(rom, bytes(ram))
        t = pyboy_table(g)
        try:
            wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'boot')
            def row(y): return bytes(tiles(g)[20 * y:20 * y + 20])
            def output_line(s): return any(row(y).rstrip(b' \0') == s.encode() for y in range(2, 9))
            def screen(): return b'\n'.join(row(y) for y in range(18)).decode('ascii', 'replace')
            def cmd(s): g.tick(30, False); type_command(g, s)
            def press(k): g.button_press(k); g.tick(80, False); g.button_release(k); g.tick(40, False)
            def started(): return int(re.findall(rb'(\d+) started', bytes(tiles(g)))[-1])
            def in_gbtop(): return row(0).startswith(b'GBTOP  PROCESSES')
            def visible():
                v = {}
                for y in range(6, 10):
                    r = row(y)
                    if r[1:6].isdigit():
                        v[int(r[1:6])] = (y, chr(r[7]), r[15:20].rstrip(b' \0').decode())
                return v
            def selected(): return next(p for p, (y, _, _) in visible().items() if row(y)[0:1] == b'>')
            def frames_until(pred, limit):
                for k in range(limit):
                    if pred():
                        return k
                    g.tick(1, False)
                return None

            cmd('spin &')
            ok = frames_until(lambda: shell_has(g, 'started'), 600)
            out['spin_started'] = ok is not None
            if ok is None:
                # Cooperative kernels: the loop never yields, the shell never
                # prints its job line again (a freeze).
                d = t.current()
                # Distinguish a real non-yielding resident from a failed
                # launch or a missing status line.
                out['current_pid'] = t.pid(d) if d is not None else None
                out['live_pids'] = [t.pid(x) for x in t.live()]
                if d is not None and d != 0 and d in t.live():
                    b = t.ticks(d)
                    g.tick(60, False)
                    out['spinner_ticks_while_frozen'] = (t.ticks(d) - b) & 0x7fff
                    out['frozen'] = (t.current() == d and
                                     out['spinner_ticks_while_frozen'] > 0)
                else:
                    out['frozen'] = False
                return out
            spin_pid = started()
            d = t.by_pid(spin_pid)
            ticks0 = g.memory[T.TICK + 2 * d] | g.memory[T.TICK + 2 * d + 1] << 8
            # G-Shell must answer while the loop is runnable.
            cmd('echo alive1')
            out['echo_frames'] = frames_until(lambda: output_line('alive1'), 1200)
            if out['echo_frames'] is None:
                out['frozen'] = True
                return out
            ticks1 = g.memory[T.TICK + 2 * d] | g.memory[T.TICK + 2 * d + 1] << 8
            out['spin_ticks'] = (ticks1 - ticks0) & 0x7fff
            assert out['spin_ticks'] > 0, 'the loop never ran'
            # Another worker makes progress beside the loop.
            cmd('topworker &')
            wait(g, lambda: shell_has(g, 'started') and started() != spin_pid, 'worker')
            worker = started()
            dw = t.by_pid(worker)
            turns = t.turns(dw)
            g.tick(240, False)
            out['worker_turns_240_frames'] = t.turns(dw) - turns
            assert out['worker_turns_240_frames'] > 0
            # GBTop sees the real identity and kills it, generation-confirmed.
            cmd('gbtop')
            wait(g, lambda: in_gbtop() and any(r[0:1] == b'>' and r[1:6].isdigit() for r in (row(y) for y in range(6, 10))), 'gbtop')
            for _ in range(12):
                if selected() == spin_pid:
                    break
                press('up' if selected() > spin_pid else 'down')
            assert selected() == spin_pid, (spin_pid, screen())
            assert visible()[spin_pid][2] == 'spin', screen()
            assert b'SELECT kill' in row(14), screen()
            press('select'); wait(g, lambda: b'Kill? A confirms' in row(13), 'arm kill')
            press('a')
            wait(g, lambda: visible().get(spin_pid, (0, ''))[1] == 'Z' and b'Zombie exit 143' in row(10), 'zombie')
            assert t.zombie(d) and t.bank(d) == 0
            press('b')
            wait(g, lambda: row(0).startswith(b'G-Shell') and shell_has(g, 'Monitor closed.'), 'close gbtop')
            cmd('wait %d' % spin_pid); cmd('status')
            wait(g, lambda: shell_has(g, '143'), 'reaped')
            assert t.by_pid(spin_pid) is None
            # topworker runs until killed: end the session's jobs with a
            # supervised shell restart, which leaves the shell alone.
            assert worker in t.pids()
            cmd('restart')
            wait(g, lambda: row(0).startswith(b'G-Shell') and shell_has(g, 'G-Shell ready.') and t.pids() == [1],
                 'restart')
            cmd('echo alive2')
            out['echo_frames_after'] = frames_until(lambda: output_line('alive2'), 600)
            assert out['echo_frames_after'] is not None, screen()
            out['passed'] = True
        finally:
            g.stop(save=False)
    return out


if __name__ == '__main__':
    prefix = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / ('dist/gbunix-'+_TV)
    spin = SPIN.read_bytes()
    for suffix in ('', '-32k'):
        r = session(prefix, suffix, spin)
        assert r.get('passed'), r
        print('PASS', suffix or '128k', r, flush=True)
    print('PASS: infinite-loop GBX preempted under real G-Shell; GBTop killed it on both SRAM profiles.')
