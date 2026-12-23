"""Real CGB emulator: startup arguments through gb_startup_arg in every
shipped launch context. Init-started G-Shell foreground child (argv),
shell_args child, sh redirect stage, pipeline writer (spawn_writer) plus
foreground reader, sh script, G-Shell background job, then ROM recovery
standalone, persistent-recovery background job and attached foreground."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
import re, tempfile, shutil
from pyboy import PyBoy
from tools.capture_screenshots import tiles, wait, type_command, shell_has
from kernel.state import INIT_REASON, GROUP_ACTIVE, BACKGROUND_ACTIVE
ROOT = Path(__file__).resolve().parents[1]


def gsh(g, cmd, *expect):
    g.tick(30, False)
    type_command(g, cmd)
    wait(g, lambda: all(shell_has(g, e) for e in expect) and tiles(g)[180] == 62, cmd)


def recovery(g, cmd, *expect):
    g.tick(30, False)
    type_command(g, cmd)
    wait(g, lambda: all(shell_has(g, e) for e in expect) and g.memory[0xc000] == 0, cmd)


with tempfile.TemporaryDirectory() as td:
    f = Path(td) / 'args.gbc'
    shutil.copyfile(ROOT / ('dist/gbunix-'+_TV+'.gbc'), f)
    g = PyBoy(str(f), window='null', cgb=True, sound_emulated=False)
    try:
        g.set_emulation_speed(0)
        wait(g, lambda: tiles(g).startswith(b'G-Shell') and shell_has(g, 'G-Shell ready.'), 'init-started G-Shell')
        assert g.memory[INIT_REASON] == 2
        gsh(g, 'sdargs alpha beta', '/usr/bin/sdargs', 'alpha', 'beta')
        gsh(g, '/usr/bin/echo one  two', 'one  two')
        gsh(g, 'echo pipe text > /home/m1')
        gsh(g, 'cat /home/m1', 'pipe text')
        gsh(g, 'sdargs kappa lambda | sduniq', 'kappa', 'lambda')
        gsh(g, 'echo sdargs gamma delta > /home/s1')
        gsh(g, 'sh /home/s1', 'gamma', 'delta')
        gsh(g, 'sdargs &', ' started')
        # PIDs are logical and not reused: the job's number follows the
        # earlier foreground children, so read it from the screen.
        job = re.findall(rb'(\d+) started', tiles(g))[-1].decode()
        assert int(job) > 2, job
        gsh(g, 'wait ' + job)
        gsh(g, 'status', '0')
        g.tick(30, False)
        type_command(g, 'exit')
        wait(g, lambda: tiles(g).startswith(_TB.encode()) and shell_has(g, 'G-Shell closed.'), 'recovery')
        recovery(g, 'sdargs rho  sigma', 'rho', 'sigma')
        recovery(g, 'bg /usr/bin/sdargs', 'Started PID 2')
        assert g.memory[BACKGROUND_ACTIVE] == 1
        recovery(g, 'sdargs tau upsilon', 'tau', 'upsilon')
        recovery(g, 'bgstop', 'Background stopped.')
        assert g.memory[GROUP_ACTIVE] == 0 and g.memory[BACKGROUND_ACTIVE] == 0
    finally:
        g.stop(save=False)
print('PASS: PyBoy CGB startup arguments: init G-Shell argv child, shell_args child, sh redirect, '
      'pipeline writer+reader, sh script, G-Shell job, recovery standalone, recovery bg job and attached foreground.')
