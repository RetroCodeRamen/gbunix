"""Compare the old embedded Places viewer and independent native Files.
Counts actual instructions and frames from click to next pointer sample.
Pointer travel is outside measured intervals; no synthetic click state.
"""
import argparse,json
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests import test as t
from kernel.state import CURRENT_PID,STACK_LOW,STACK_FAULT
from tools.benchmark_maintenance import Bench,load

def scenario(click,modern,gbui=False):
    data={}
    click(65,6,2)
    data['open_programs']=click(70,34,3 if modern else 2)
    data['next_page']=click(136 if modern else 32,108,3 if modern else 2)
    data['return_desk']=click(137,4 if modern else 26,2)
    if modern:
        click(65,6,2);click(70,34,3)
        data['select_file']=click(20,36,3)
        data['open_preview']=click(38,124,4)
        data['return_files']=click(137,4,3)
        click(137,4,2)
    if gbui:
        click(65,6,2);click(66,20,3)
        data['open_file_tools']=click(24,140,4)
        data['open_delete_modal']=click(76,92,4)
        data['cancel_delete_modal']=click(120,84,4)
        data['return_from_tools']=click(137,4,3)
        click(137,4,2)
    return data

def instructions(version,modern,worktree=None,gbui=False):
    load(version,modern if worktree is None else worktree)
    c=Bench();s=t.sym['pointer_sample'];c.until(t.sym['stdin_poll'])
    c.submit('desk','pointer_sample')
    def send(button):
        assert c.pc==s
        c.buttons=button;c.step();c.until(s+3);c.buttons=0;c.until(s)
    def xy():return c.m[0xfe01]-8,c.m[0xfe00]-16
    def point(x,y):
        for axis,value in enumerate((x,y)):
            for _ in range(200):
                d=value-xy()[axis]
                if not d:break
                send((2,1,4,8)[2*axis+(d>0)]);send(0)
            assert xy()[axis]==value,(xy(),x,y)
    def click(x,y,pid):
        point(x,y);send(0);c.reset_metrics();send(16)
        assert c.m[CURRENT_PID]==pid,(xy(),c.m[CURRENT_PID],pid)
        assert not c.m[STACK_FAULT]
        return c.metrics()
    return scenario(click,modern,gbui)

def frames(version,modern,worktree=None,gbui=False):
    load(version,modern if worktree is None else worktree)
    with TemporaryDirectory() as td:
        f=Path(td)/'desk.gbc';f.write_bytes(t.rom)
        g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False);g.set_emulation_speed(0)
        frame=0;stamp={}
        def event(label):
            stamp.setdefault((label,g.memory[CURRENT_PID]),frame)
        def tick(n):
            nonlocal frame
            for _ in range(n):frame+=1;g.tick(1,False)
        def wait(label,pid):
            for _ in range(900):
                if (label,pid) in stamp:return stamp[label,pid]
                tick(1)
            raise AssertionError((label,pid,stamp))
        for label in ('stdin_poll','pointer_sample'):
            a=t.sym[label];g.hook_register(a//16384,a,event,label)
        def xy():return g.memory[0xfe01]-8,g.memory[0xfe00]-16
        def point(x,y):
            for axis,value in enumerate((x,y)):
                for _ in range(36):
                    d=value-xy()[axis]
                    if not d:break
                    key=('left','right','up','down')[2*axis+(d>0)]
                    n=min(abs(d),8);g.button(key,n);tick(n+4)
                assert xy()[axis]==value,(xy(),x,y)
        def click(x,y,pid):
            point(x,y);tick(8);owner=g.memory[CURRENT_PID];stamp.clear()
            g.button_press('a');start=wait('pointer_sample',owner)
            g.button_release('a');stamp.pop(('pointer_sample',pid),None)
            end=wait('pointer_sample',pid)
            assert g.memory[CURRENT_PID]==pid and not g.memory[STACK_FAULT]
            result=(end-start+1,256-g.memory[STACK_LOW]);tick(10)
            return result
        try:
            wait('stdin_poll',1);tick(10)
            g.memory[0xc000]=4;g.memory[0xc020:0xc025]=b'desk\0'
            g.button('start',8);wait('pointer_sample',2);tick(10)
            return scenario(click,modern,gbui)
        finally:g.stop(save=False)

def main():
    p=argparse.ArgumentParser();p.add_argument('baseline');p.add_argument('candidate');p.add_argument('--output',type=Path,required=True);p.add_argument('--baseline-modern',action='store_true');p.add_argument('--gbui',action='store_true');a=p.parse_args()
    results={}
    for i,version in enumerate((a.baseline,a.candidate)):
        modern=bool(i or a.baseline_modern);gbui=bool(i and a.gbui)
        data=instructions(version,modern,bool(i),gbui)
        for _ in range(3):
            for k,(f,peak) in frames(version,modern,bool(i),gbui).items():
                data[k].setdefault('frames',[]).append(f)
                data[k].setdefault('sampled_session_peak',[]).append(peak)
        results[version]=data
        print(version,flush=True)
        for k,v in data.items():print(k,v,flush=True)
    a.output.write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':main()
