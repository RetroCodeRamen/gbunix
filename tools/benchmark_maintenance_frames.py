"""Before/after actual CGB frame benchmarks, same cartridge save and commands.
Uses real Start presses with preseeded command text to exclude typing time.
Frame spans are inclusive and quantized; not physical hardware timing.
"""
import argparse,hashlib,json,statistics,subprocess,tempfile
from pathlib import Path
from pyboy import PyBoy
from tests.test import CPU
from tools.save_tool import import_file
from tools.capture_screenshots import tiles,capture

ROOT=Path(__file__).resolve().parents[1]
COMMANDS=('pwd','echo hello world','ls /home','cat sample.txt','sdhello','sdargs alpha beta','missing','clear','ls /usr/bin')

def run(version,baseline,save,outdir):
    path=ROOT/'dist'/f'gbunix-{version}.gbc'
    if baseline:
        tag='v'+version
        assert path.read_bytes()==subprocess.check_output(['git','show',f'{tag}:dist/{path.name}'],cwd=ROOT)
        symbols=subprocess.check_output(['git','show',f'{tag}:dist/symbols.txt'],cwd=ROOT,text=True)
    else:symbols=(ROOT/'dist/symbols.txt').read_text()
    sy={n:int(a,16) for a,n in (l.split() for l in symbols.splitlines())}
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'bench.gbc';f.write_bytes(path.read_bytes());Path(str(f)+'.ram').write_bytes(save)
        g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
        g.set_emulation_speed(0)
        frame=0
        st={'start':None,'end':None,'mode':None,'renders':0,'colors':0,'ready':False,'sleeps':[]}
        def tick(n=1):
            nonlocal frame
            for _ in range(n):
                frame+=1;g.tick(1,False)
        def wait(predicate):
            for _ in range(1200):
                if predicate():return
                tick()
            raise AssertionError((version,st,tiles(g)))
        def hook(n,cb):
            a=sy[n];g.hook_register(a//16384,a,cb,None)
        def ready(_):
            if g.memory[0xc681]!=1:return
            st['ready']=True
            if st['mode']=='command' and st['start'] is not None and st['end'] is None:st['end']=frame
        def start(_):
            if st['mode'] and st['start'] is None and g.memory[0xc681]==1:st['start']=frame
        def render(_):
            if st['start'] is not None and st['end'] is None:st['renders']+=1
        def color(_):
            if st['start'] is not None and st['end'] is None:st['colors']+=1
        def sleep(_):
            if g.memory[0xc681]==3 and st['mode']=='monitor':
                st['sleeps'].append(frame)
                if st['start'] is not None and st['end'] is None:st['end']=frame
        def submit(cmd,mode='command'):
            assert g.memory[0xc000]==0,(cmd,g.memory[0xc000])
            b=cmd.encode();g.memory[0xc000]=len(b);g.memory[0xc020:0xc021+len(b)]=b+b'\0'
            st.update(start=None,end=None,mode=mode,renders=0,colors=0,sleeps=[])
            g.button_press('start')
            wait(lambda:st['start'] is not None)
            g.button_release('start')
            wait(lambda:st['end'] is not None)
            result={'frames':st['end']-st['start']+1,'renders':st['renders'],'color_renders':st['colors']}
            if mode=='command':st['mode']=None
            return result
        hook('stdin_poll',ready);hook('stdin_submit',start);hook('render',render);hook('color_render',color);hook('sd_sleep',sleep)
        try:
            wait(lambda:st['ready']);boot=frame;tick(10)
            results={}
            for cmd in COMMANDS:
                vals=[]
                for rep in range(5):
                    tick(7+rep);vals.append(submit(cmd))
                results[cmd]=vals
                print(version,cmd,[v['frames'] for v in vals],flush=True)
            # Real background process; observe dispatch count with no input.
            tick(10);submit('topworker &');tick(10)
            def turns():return g.memory[0xc694]+256*g.memory[0xc695]
            initial=turns();tick(180);idle=turns()-initial
            # Real joypad entry, preserve command draft while background runs.
            g.button_press('a');tick(8);g.button_release('a');tick(20)
            assert g.memory[0xc000]==1
            draft=bytes(g.memory[0xc020:0xc046]);initial=turns();tick(180)
            draft_turns=turns()-initial;assert bytes(g.memory[0xc020:0xc046])==draft
            g.button_press('b');tick(8);g.button_release('b');tick(20)
            assert g.memory[0xc000]==0
            first=submit('gbtop','monitor')
            wait(lambda:len(st['sleeps'])>=6)
            intervals=[b-a for a,b in zip(st['sleeps'],st['sleeps'][1:])]
            st['mode']=None
            capture(g,outdir,version+'-gbtop',lambda:tiles(g).startswith(b'GBTOP  LIVE TASKS'))
            print(version,'boot',boot,'idle turns',idle,'draft turns',draft_turns,'monitor',first,'intervals',intervals,flush=True)
            return {'rom_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'boot_to_input_frames':boot,'commands':results,'worker_dispatches_during_180_idle_frames':idle,'worker_dispatches_during_180_draft_frames':draft_turns,'draft_unchanged':True,'gbtop_first_draw':first,'gbtop_refresh_intervals':intervals}
        finally:g.stop(save=False)
def recovery_ipc(version,baseline,save):
    path=ROOT/'dist'/f'gbunix-{version}.gbc'
    symbols=subprocess.check_output(['git','show',f'v{version}:dist/symbols.txt'],cwd=ROOT,text=True) if baseline else (ROOT/'dist/symbols.txt').read_text()
    sy={n:int(a,16) for a,n in (l.split() for l in symbols.splitlines())}
    with tempfile.TemporaryDirectory() as td:
        f=Path(td)/'ipc.gbc';f.write_bytes(path.read_bytes());Path(str(f)+'.ram').write_bytes(save)
        g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
        g.set_emulation_speed(0)
        frame=0;st={'ready':False,'armed':False,'start':None,'end':None}
        def tick(n=1):
            nonlocal frame
            for _ in range(n):frame+=1;g.tick(1,False)
        def wait(pred):
            for _ in range(1200):
                if pred():return
                tick()
            raise AssertionError((version,st,tiles(g)))
        def ready(_):
            st['ready']=True
            if st['armed'] and st['start'] is not None and st['end'] is None:st['end']=frame
        def start(_):
            if st['armed'] and st['start'] is None:st['start']=frame
        def hook(n,cb):
            a=sy[n];g.hook_register(a//16384,a,cb,None)
        hook('main',ready);hook('key_start',start)
        try:
            g.button_press('b');wait(lambda:st['ready']);g.button_release('b');tick(20)
            vals=[]
            for rep in range(5):
                tick(7+rep)
                cmd=b'procdemo';g.memory[0xc000]=len(cmd);g.memory[0xc020:0xc021+len(cmd)]=cmd+b'\0'
                st.update(armed=True,start=None,end=None)
                g.button_press('start');wait(lambda:st['start'] is not None);g.button_release('start')
                wait(lambda:st['end'] is not None)
                vals.append(st['end']-st['start']+1);st['armed']=False
                assert b'P1: peer exit 7' in tiles(g),tiles(g)
            print(version,'recovery IPC',vals,flush=True)
            return vals
        finally:g.stop(save=False)
def main():
    p=argparse.ArgumentParser();p.add_argument('baseline');p.add_argument('candidate');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.parent.mkdir(parents=True,exist_ok=True)
    save=import_file(CPU().boot().sram,'sample.txt',b'alpha beta\ngamma delta\nalpha again\nlast line\n')
    results={v:run(v,i==0,bytes(save),a.output.parent) for i,v in enumerate((a.baseline,a.candidate))}
    for i,v in enumerate(results):results[v]['recovery_procdemo_frames']=recovery_ipc(v,i==0,bytes(save))
    a.output.write_text(json.dumps(results,indent=2)+'\n')
    for cmd in COMMANDS:
        print(cmd,*(statistics.median(x['frames'] for x in results[v]['commands'][cmd]) for v in results))
if __name__=='__main__':main()
