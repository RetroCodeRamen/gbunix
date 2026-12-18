"""Measure native editor SRAM traffic and inclusive PyBoy save latency."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tools.benchmark_editor import EditorBench,load,t
from tools.save_tool import inspect,import_file
from tools.capture_screenshots import tiles

class CountWrites(EditorBench):
    writes=0
    def write(self,a,v):
        if self.enabled and 0xa000<=a<0xc000:
            self.writes+=1
        super().write(a,v)

def frames(save,expected):
    with TemporaryDirectory() as tmp:
        f=Path(tmp)/'bench.gbc'
        f.write_bytes(t.rom)
        battery=Path(str(f)+'.ram')
        battery.write_bytes(save)
        g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
        g.set_emulation_speed(0)
        events={}
        def register(name):
            a=t.sym[name]
            g.hook_register(a//16384,a,lambda _:events.setdefault(name,frame),None)
        def until(key):
            nonlocal frame
            for _ in range(1200):
                if key in events:return
                frame+=1
                g.tick(1,False)
            raise AssertionError((key,events,tiles(g)))
        frame=0
        try:
            for key in ('stdin_poll','stdin_submit','term_poll','term_pressed'):
                register(key)
            until('stdin_poll')
            g.tick(12,False)
            cmd=b'edit note'
            g.memory[0xc000]=len(cmd)
            g.memory[0xc020:0xc021+len(cmd)]=cmd+b'\0'
            g.button_press('start')
            until('stdin_submit')
            g.button_release('start')
            until('term_poll')
            g.button('a',8)
            g.tick(32,False)
            events.clear()
            until('term_poll')
            g.button_press('start')
            until('term_pressed')
            g.button_release('start')
            until('stdin_poll')
            elapsed=events['stdin_poll']-events['term_pressed']+1
        finally:
            g.stop()
        validate(battery.read_bytes(),expected)
        return elapsed

def validate(save,expected):
    files,_,errors=inspect(save)
    assert not errors and next(d for n,_,d in files.values() if n=='note')==expected

def run(v,worktree,blank):
    load(v,worktree)
    if not worktree:
        assert subprocess.check_output(['git','show',f'v{v}:dist/gbunix-{v}.gbc'])==t.rom
    result={}
    for n in (0,5,47,100,199):
        data=b'x'*n
        save=import_file(blank,'note',data) if n else blank
        c=CountWrites(save,[16,128]).boot()
        c.reset_metrics()
        c.writes=0
        assert c.command('edit note')=='Saved.'
        validate(c.sram,b'a'+data)
        spans=[frames(save,b'a'+data) for _ in range(3)]
        result[n]={**c.metrics(),'sram_writes':c.writes,'save_frames':spans}
        print(v,n,result[n],flush=True)
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('baseline')
    p.add_argument('candidate')
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    blank=t.CPU().boot().sram
    results={v:run(v,bool(i),blank) for i,v in enumerate((a.baseline,a.candidate))}
    a.output.write_text(json.dumps(results,indent=2)+'\n')
