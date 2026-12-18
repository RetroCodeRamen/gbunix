"""Native G-Shell -> GBTop foreground attachment, live jobs, slot reuse."""
from pathlib import Path
import tempfile,shutil
from pyboy import PyBoy
from tools.capture_screenshots import tiles,wait,tap,type_command,shell_has,capture
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as td:
    f=Path(td)/'gbtop.gbc'
    shutil.copyfile(ROOT/'dist/gbunix-0.6.5.8.1.gbc',f)
    g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
    try:
        g.set_emulation_speed(0)
        wait(g,lambda:shell_has(g,'G-Shell ready.'),'shell')
        def row(y):return tiles(g)[20*y:20*y+20]
        def command(s):
            g.tick(30,False);type_command(g,s)
        def monitor(pid):
            command('gbtop')
            wait(g,lambda:row(0).startswith(b'GBTOP  LIVE TASKS') and row(5+pid)[12:17]==b'gbtop','monitor')
            assert row(6)[12:15]==b'gsh'
            assert row(5+pid)[3:4]==b'1'
        def close():
            g.button_press('b');g.tick(80,False);g.button_release('b')
            wait(g,lambda:row(0).startswith(b'G-Shell') and shell_has(g,'Monitor closed.'),'restore shell')
        monitor(2)
        assert all(b'free' in row(y) for y in (8,9))
        close()
        command('topworker &')
        wait(g,lambda:shell_has(g,'2 started'),'background job')
        monitor(3)
        wait(g,lambda:row(7)[12:20]==b'topworke' and b'free' in row(9),'live worker')
        # PID 3 cannot kill its sibling (PID 2) or its parent.
        g.button_press('up');g.tick(80,False);g.button_release('up');g.tick(40,False)
        wait(g,lambda:row(7).startswith(b'>2'),'select sibling')
        g.button_press('select');g.tick(80,False);g.button_release('select');g.tick(40,False)
        assert b'Kill PID?' not in row(13)
        g.button_press('a');g.tick(80,False);g.button_release('a');g.tick(40,False)
        assert g.memory[0xc686]!=0
        out=ROOT/'docs/screenshots/0.6.5.8.1';out.mkdir(parents=True,exist_ok=True)
        capture(g,out,'gbtop',lambda:row(8)[12:17]==b'gbtop')
        close()
        assert g.memory[0xc686]!=0
        command('exit')
        wait(g,lambda:row(0).startswith(b'GB/UNIX'),'recovery')
    finally:g.stop(save=False)
print('PASS: G-Shell foreground GBTop, no demo tasks, live job and PID reuse, terminal recovery.')
