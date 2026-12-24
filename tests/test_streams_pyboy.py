"""Drive actual G-Shell syntax from the on-screen keyboard under both headers."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tools.capture_screenshots import tiles,type_command,wait,shell_has
from tools.save_tool import inspect,import_file
from kernel.streams import COUNT,WR,RD
from kernel.state import CURRENT_PID,TERMINAL_PID,INIT_READY
from tests.test import sym
LIVE_MARKER=0xa004-0xa000  # SRAM bank 0 live startup marker
for suffix in ('','-32k'):
    with TemporaryDirectory() as td:
        f=Path(td)/'pipe.gbc'
        f.write_bytes(Path('dist/gbunix-'+_TV+suffix+'.gbc').read_bytes())
        ram=Path(str(f)+'.ram')
        def start():
            g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
            g.set_emulation_speed(0)
            # INIT_READY: readline cleared the live-app marker; saving earlier
            # boots the imported image into factory recovery.
            wait(g,lambda:shell_has(g,'G-Shell ready.') and g.memory[INIT_READY],'G-Shell')
            return g
        g=start();g.stop(save=True)
        assert ram.read_bytes()[LIVE_MARKER]==0,'live-app marker still set in saved SRAM'
        data=import_file(ram.read_bytes(),'raw',bytes(range(256)))
        ram.write_bytes(import_file(data,'demo',b'echo start >out\necho more >>out\nwc <out\n'))
        g=start()
        state={'done':False,'waits':0}
        def poll(_):
            if g.memory[CURRENT_PID]==1:state['done']=True
        def block(_):
            assert g.memory[WR] and g.memory[RD] and g.memory[COUNT] in (0,64)
            state['waits']+=1
        for name,fn in [('stdin_poll',poll),('stream_sleep',block)]:
            addr=sym[name];g.hook_register(addr//16384,addr,fn,None)
        try:
            def command(cmd):
                g.tick(20,False)
                type_command(g,cmd)
                state['done']=False
                wait(g,lambda:state['done'],'return '+cmd,frames=3000)
                assert g.memory[CURRENT_PID]==g.memory[TERMINAL_PID]==1
                assert not g.memory[WR] and not g.memory[RD]
            command('cat raw | cat >dst')
            assert state['waits']>=3
            command('echo fruit | sort >sorted')
            command('sh demo')
            assert shell_has(g,'2 2 11'),tiles(g)
            command('echo ok|wc')
            assert shell_has(g,'1 1 3'),tiles(g)
        finally:g.stop(save=True)
        entries,_,errors=inspect(ram.read_bytes())
        files={n:d for n,_,d in entries.values()}
        assert files['sorted']==b'fruit\n'
        assert not errors and files['dst']==bytes(range(256)) and files['out']==b'start\nmore\n'
        print('PASS: actual PyBoy input, binary pipe, saved output and script',suffix,state)
