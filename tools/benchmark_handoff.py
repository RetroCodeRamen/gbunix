"""Measure supervised commands from real START submission through input or recovery."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from pyboy import PyBoy
from tests.test import sym
from tools.benchmark_maintenance import Bench
from kernel.state import INIT_READY,INIT_REASON,INIT_SWITCH,TERMINAL_PID,RECOVERY_ACTIVE

COMMANDS=('restart','restart /usr/bin/gsh','restart /missing')
def frames(suffix):
    with TemporaryDirectory() as td:
        path=Path(td)/'bench.gbc'
        path.write_bytes(Path('dist/gbunix-'+_TV+suffix+'.gbc').read_bytes())
        g=PyBoy(str(path),window='null',cgb=True,sound_emulated=False)
        g.set_emulation_speed(0)
        clock=0
        stamps={}
        def hook(name):
            a=sym[name]
            g.hook_register(a//16384,a,lambda _:stamps.setdefault(name,clock),None)
        def tick(n):
            nonlocal clock
            for _ in range(n):
                clock+=1
                g.tick(1,False)
        def wait(name):
            for _ in range(500):
                if name in stamps:return
                tick(1)
            raise AssertionError((name,stamps))
        try:
            for name in ('stdin_poll','stdin_submit','init_handoff','main'):hook(name)
            wait('stdin_poll')
            out={}
            for cmd in COMMANDS:
                samples=[]
                for i in range(1 if cmd.endswith('missing') else 5):
                    tick(8+i)
                    b=cmd.encode()
                    g.memory[0xc000]=len(b)
                    g.memory[0xc020:0xc021+len(b)]=b+b'\0'
                    stamps.clear()
                    g.button_press('start')
                    wait('stdin_submit')
                    g.button_release('start')
                    wait('init_handoff')
                    target='stdin_poll'
                    failed=cmd.endswith('missing')
                    wait(target)
                    assert stamps[target]>=stamps['init_handoff']
                    assert not g.memory[INIT_SWITCH] and not g.memory[0xa004]
                    assert g.memory[INIT_READY]==g.memory[TERMINAL_PID]==int(not failed)
                    assert g.memory[INIT_REASON]==(6 if failed else 2)
                    assert g.memory[RECOVERY_ACTIVE]==int(failed)
                    samples.append(stamps[target]-stamps['stdin_submit']+1)
                out[cmd]=samples
            return out
        finally:g.stop(save=False)

if __name__=='__main__':
    c=Bench();c.until(sym['stdin_poll'])
    result={'sm83':{cmd:c.submit(cmd,'stdin_poll') for cmd in COMMANDS},
            'frames_128k':frames(''),'frames_32k':frames('-32k')}
    print(result)
    Path('docs/benchmarks/maintenance-0.7.4-handoff.json').write_text(json.dumps(result,indent=2)+'\n')
