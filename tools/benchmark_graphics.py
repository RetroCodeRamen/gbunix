"""Submission or detected key through the next input poll. Normal CGB speed."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test import P,rom,sym
from kernel.state import CURRENT_PID,STACK_LOW,STACK_FAULT
from tools.benchmark_maintenance import Bench

# Bench starts a key at term_pressed with A already set, as at the PyBoy hook.
actions=[
    ('desk',None,2),('mouse_step','right',2),('open_paint','a',3),('ink','a',3),('move','right',3),
    ('menu','start',3),('save_to_desk','a',2),('system_menu','a',2),('return_shell','a',1)]
buttons={'a':16,'b':32,'start':128,'right':1,'up':4,'down':8}
target={1:'stdin_poll',2:'pointer_sample',3:'term_poll'}
# Hold the pointer to reach each hit area. Travel is outside click timings.
routes={'system_menu':[('right',48),('up',21)],'return_shell':[('down',28)]}

def send(c,button):
    assert c.pc==sym['pointer_sample']
    c.buttons=button
    c.step()
    c.until(sym['pointer_sample']+3)
    c.buttons=0


def instructions():
    c=Bench()
    c.until(sym['stdin_poll'])
    result={}
    for name,key,pid in actions:
        if key is None:
            result[name]=c.submit(name,target[pid])
        elif c.m[CURRENT_PID]==2:
            send(c,0)
            c.until(sym['pointer_sample'])
            for direction,count in routes.get(name,[]):
                for _ in range(count):
                    send(c,buttons[direction])
                    c.until(sym['pointer_sample'])
                send(c,0)
                c.until(sym['pointer_sample'])
            c.reset_metrics()
            send(c,buttons[key])
            c.until(sym[target[pid]])
            result[name]=c.metrics()
        else:
            c.r[7]=buttons[key]
            c.pc=sym['term_pressed']
            c.reset_metrics()
            c.until(sym[target[pid]])
            result[name]=c.metrics()
        assert c.m[CURRENT_PID]==pid and bool(c.m[0xff40]&8)==(pid!=1)
    return result

def frames():
    with TemporaryDirectory() as td:
        path=Path(td)/'bench.gbc'
        path.write_bytes(rom)
        g=PyBoy(str(path),window='null',cgb=True,sound_emulated=False)
        g.set_emulation_speed(0)
        frame=0
        stamp={}
        def event(name):
            stamp.setdefault((name,g.memory[CURRENT_PID]),frame)
        def wait(name,pid):
            nonlocal frame
            for _ in range(600):
                if (name,pid) in stamp:return stamp[name,pid]
                frame+=1
                g.tick(1,False)
            raise AssertionError((name,pid,stamp))
        for label in ('stdin_submit','stdin_poll','term_pressed','term_poll','pointer_sample'):
            a=sym[label]
            g.hook_register(a//16384,a,event,label)
        try:
            results={}
            wait('stdin_poll',1)
            for name,key,pid in actions:
                g.tick(10,False)
                frame+=10
                owner=g.memory[CURRENT_PID]
                if key is None:
                    g.memory[0xc000]=4
                    g.memory[0xc020:0xc025]=b'desk\0'
                for direction,count in routes.get(name,[]):
                    g.button_press(direction)
                    for _ in range(count):
                        stamp.clear()
                        wait('pointer_sample',2)
                    g.button_release(direction)
                    g.tick(8,False)
                    frame+=8
                stamp.clear()
                g.button_press(key or 'start')
                start=wait('pointer_sample' if owner==2 else 'term_pressed' if key else 'stdin_submit',owner)
                g.button_release(key or 'start')
                stamp.pop((target[pid],pid),None)
                stop=wait(target[pid],pid)
                assert bool(g.memory[0xff40]&8)==(pid!=1)
                assert not g.memory[STACK_FAULT]
                results[name]=(stop-start+1,256-g.memory[STACK_LOW])
            return results
        finally:g.stop(save=False)

if __name__=='__main__':
    data=instructions()
    for _ in range(3):
        for name,(value,peak) in frames().items():
            data[name].setdefault('frames',[]).append(value)
            data[name].setdefault('sampled_session_peak',[]).append(peak)
    for name,item in data.items():print(name,item)
    (P/'docs/benchmarks/graphics-0.7.2.3.json').write_text(json.dumps(data,indent=2)+'\n')
