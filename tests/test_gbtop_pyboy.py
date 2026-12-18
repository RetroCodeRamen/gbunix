"""Real CGB: G-Shell -> GBTop, executable launcher, guarded sibling kill and reaping."""
from pathlib import Path
import tempfile,shutil
from pyboy import PyBoy
from tools.capture_screenshots import tiles,wait,tap,type_command,shell_has,capture
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as td:
    f=Path(td)/'gbtop.gbc'
    shutil.copyfile(ROOT/'dist/gbunix-0.6.5.9.1.gbc',f)
    g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
    try:
        g.set_emulation_speed(0)
        wait(g,lambda:shell_has(g,'G-Shell ready.'),'shell')
        def row(y):return tiles(g)[20*y:20*y+20]
        def command(s):
            g.tick(30,False);type_command(g,s)
        def press(k):
            g.button_press(k);g.tick(80,False);g.button_release(k);g.tick(40,False)
        def monitor(pid):
            command('gbtop')
            wait(g,lambda:row(0).startswith(b'GBTOP  LIVE TASKS') and row(5+pid)[12:17]==b'gbtop','monitor')
            assert row(6)[12:15]==b'gsh'
            assert row(5+pid)[3:4]==b'1'
        def close():
            press('b')
            wait(g,lambda:row(0).startswith(b'G-Shell') and shell_has(g,'Monitor closed.'),'restore shell')
        def launch(path,msg):
            press('a');wait(g,lambda:row(0).startswith(b'Run path [args]'),'launcher')
            command(path)
            wait(g,lambda:row(0).startswith(b'GBTOP  LIVE TASKS') and msg in row(13),'launch result')
        monitor(2)
        assert all(b'free' in row(y) for y in (8,9))
        assert b'/usr/bin/gbtop' in row(11)
        launch('/usr/bin/sdargs alpha beta',b'Run exit: 000')
        launch('/usr/bin/missing',b'Path not found')
        launch('/boot/version',b'Launch/wait failed')
        press('a');wait(g,lambda:row(0).startswith(b'Run path [args]'),'cancel prompt')
        g.button_press('b');g.button_press('start');g.tick(30,False);g.button_release('start');g.button_release('b')
        wait(g,lambda:row(0).startswith(b'GBTOP  LIVE TASKS'),'cancel launch')
        close()
        command('topworker &');wait(g,lambda:shell_has(g,'2 started'),'background job 2')
        # While no command is submitted, the worker must wake and run repeatedly.
        def turns():return g.memory[0xc694]+256*g.memory[0xc695]
        old=turns();g.tick(180,False);assert turns()>old,(old,turns())
        # Editor state and output remain owned by G-Shell while worker runs.
        tap(g,'a');draft=bytes(g.memory[0xc020:0xc046]);assert g.memory[0xc000]==1
        old=turns();g.tick(180,False)
        assert turns()>old and bytes(g.memory[0xc020:0xc046])==draft and g.memory[0xc000]==1
        tap(g,'b');assert g.memory[0xc000]==0
        command('topworker &');wait(g,lambda:shell_has(g,'3 started'),'background job 3')
        monitor(4)
        launch('/usr/bin/true',b'Launch/wait failed')
        press('up');wait(g,lambda:row(8).startswith(b'>3'),'select sibling')
        press('select');wait(g,lambda:b'Kill PID?' in row(13),'confirm sibling')
        # Simulate replacement after confirmation, before dispatching A.
        generation=g.memory[0xc9eb]
        g.memory[0xc9eb]=generation+1
        wait(g,lambda:b'Target changed' in row(13),'stale confirmation')
        press('a');assert g.memory[0xc6e2]!=0 and row(0).startswith(b'GBTOP')
        g.memory[0xc9eb]=generation
        press('select');wait(g,lambda:b'Kill PID?' in row(13),'fresh confirmation')
        press('a');wait(g,lambda:b'free' in row(8) and b'143' in row(10),'sibling terminated')
        assert g.memory[0xc686]!=0 and g.memory[0xc6e2]==0
        launch('/usr/bin/true',b'Launch/wait failed') # exited sibling belongs to G-Shell until reaped
        press('up');press('up');wait(g,lambda:row(6).startswith(b'>1'),'select shell')
        press('select');assert b'Kill PID?' not in row(13)
        press('down');wait(g,lambda:row(7).startswith(b'>2'),'select surviving sibling')
        out=ROOT/'docs/screenshots/0.6.5.9.1';out.mkdir(parents=True,exist_ok=True)
        capture(g,out,'gbtop',lambda:row(7).startswith(b'>2'))
        close()
        command('wait 3');wait(g,lambda:row(0).startswith(b'G-Shell') and tiles(g)[180]==62,'reap killed job')
        command('status');wait(g,lambda:shell_has(g,'143'),'shell preserved status')
        assert g.memory[0xc686]!=0
        monitor(3)
        launch('/usr/bin/false',b'Run exit: 001')
        close()
        assert g.memory[0xc686]!=0
        # PID 1 has a distinct action. Cancelling must not affect the group.
        monitor(3)
        press('up');press('up')
        wait(g,lambda:row(6).startswith(b'>1') and b'SELECT restart' in row(14),'root action')
        press('select')
        wait(g,lambda:b'Restart?' in row(13),'handoff confirmation')
        assert g.memory[0xc686]!=0
        press('select')
        assert b'Restart?' not in row(13) and g.memory[0xc686]!=0
        press('select');press('a')
        wait(g,lambda:row(0).startswith(b'G-Shell') and shell_has(g,'G-Shell ready.'),'fresh shell')
        assert g.memory[0xc9de]==1 and g.memory[0xc9ac]==1 and g.memory[0xa004]==0
        assert not any(g.memory[a] for a in (0xc686,0xc6e2,0xc6ec,0xc9ae,0xc9ef))
        command('exit');wait(g,lambda:row(0).startswith(b'GB/UNIX'),'recovery')
    finally:g.stop(save=False)
print('PASS: GBTop launcher, args, invalid/absent image, cancel, full slots, sibling kill, protected shell, unreaped status and recovery.')
