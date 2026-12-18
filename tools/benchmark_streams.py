"""New v0.6.5.9.1 workloads. Inclusive frames from real START to root input."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from pyboy import PyBoy
from tests.test import CPU,sym,rom
from kernel.state import CURRENT_PID
from kernel.streams import COUNT
from tools.save_tool import import_file,inspect
from tools.benchmark_maintenance import Bench

def main():
    save=import_file(CPU().boot().sram,'raw',bytes(range(256)))
    save=import_file(save,'rows',b'one two\nthree\n'*8)
    save=import_file(save,'go',b'echo hello >log\necho more >>log\nwc < log\n')
    c=Bench(bytearray(save));c.until(sym['stdin_poll'])
    results={}
    with TemporaryDirectory() as td:
        f=Path(td)/'bench.gbc';f.write_bytes(rom)
        ram=Path(str(f)+'.ram');ram.write_bytes(save)
        g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
        g.set_emulation_speed(0)
        frame=0
        stamp={}
        def tick(n=1):
            nonlocal frame
            for _ in range(n):
                frame+=1
                g.tick(1,False)
        def wait(name):
            for _ in range(3000):
                if name in stamp:return
                tick()
            raise AssertionError((name,stamp))
        def event(name):
            if name=='stream_sleep':
                key='writer_full' if g.memory[COUNT] else 'reader_empty'
                stamp[key]=stamp.get(key,0)+1
            elif g.memory[CURRENT_PID]==1:stamp.setdefault(name,frame)
        for name in ('stdin_poll','stdin_submit','stream_sleep'):
            a=sym[name];g.hook_register(a//16384,a,event,name)
        try:
            wait('stdin_poll')
            for cmd in ('echo ok | wc','cat rows | grep two','wc <rows','cat raw|cat >copy','sh go'):
                metrics=c.submit(cmd)
                tick(15)
                b=cmd.encode()
                g.memory[0xc000]=len(b)
                g.memory[0xc020:0xc021+len(b)]=b+b'\0'
                stamp.clear()
                g.button_press('start')
                wait('stdin_submit')
                stamp.pop('stdin_poll',None)
                g.button_release('start')
                wait('stdin_poll')
                metrics.update(frames=stamp['stdin_poll']-stamp['stdin_submit']+1,
                               writer_full=stamp.get('writer_full',0),reader_empty=stamp.get('reader_empty',0))
                results[cmd]=metrics
                print(cmd,metrics,flush=True)
        finally:g.stop(save=True)
        for s in (ram.read_bytes(),c.sram):
            files,_,errors=inspect(s)
            byname={n:d for n,p,d in files.values()}
            assert not errors and byname['copy']==bytes(range(256)) and byname['log']==b'hello\nmore\n'
    Path('docs/benchmarks/maintenance-0.6.5.9.1-streams.json').write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':main()
