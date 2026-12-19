"""Compare ordinary raw writes, native redirection, SRAM traffic and CGB frames."""
import argparse,json,statistics
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test_slice import abi
from tests.test_chains import seek,write
from tools.save_tool import import_file,inspect
from tools.benchmark_maintenance import Bench,load,t
from kernel.state import STACK_LOW,STACK_FAULT

def data(n):return bytes((i*17+i//251)&255 for i in range(n))
class StorageBench(Bench):
    def reset_metrics(self):
        super().reset_metrics()
        self.sram_stores=self.sram_maps=self.rom_maps=0
    def write(self,a,v):
        if 0xa000<=a<0xc000 and self.enabled:self.sram_stores+=1
        elif 0x4000<=a<0x6000:self.sram_maps+=1
        elif 0x2000<=a<0x4000:self.rom_maps+=1
        super().write(a,v)
    def metrics(self):
        return dict(super().metrics(),sram_byte_stores=self.sram_stores,
                    sram_bank_writes=self.sram_maps,rom_bank_writes=self.rom_maps)
CASES=[('inline append',46,46,1),('promotion',47,47,1),
       ('new 255-byte file',0,0,255),('single byte overwrite',504,22,1),
       ('224-byte overwrite',504,30,224),('255-byte overwrite',504,30,255),
       ('in-block extension',250,249,11),('new tail',504,504,255),
       ('cross-block extension',504,490,255),('cross-block overwrite',810,499,255)]
COMMANDS=['echo x >>promote','echo abcdef >>tail','echo more >>full','cat src >dest']
def seed():
    s=t.CPU().boot().sram
    for name,n in [('promote',47),('tail',500),('full',504),('src',600)]:
        s=import_file(s,name,data(n))
    return s
def verify(s):
    records,_,errors=inspect(s);assert not errors,errors
    f={n:d for n,_,d in records.values()}
    assert f['promote']==data(47)+b'x\n'
    assert f['tail']==data(500)+b'abcdef\n'
    assert f['full']==data(504)+b'more\n'
    assert f['dest']==data(600)
def raw():
    results={}
    for name,length,pos,n in CASES:
        old=data(length);payload=data(n)[::-1]
        c=StorageBench(import_file(t.CPU().boot().sram,'note',old)).boot()
        assert abi(c,0,path='note')==(0,0) and seek(c,pos)==(0,0)
        c.reset_metrics();assert write(c,payload)==(n,0)
        results[name]=c.metrics()
        files,_,errors=inspect(c.sram)
        assert not errors and next(iter(files.values()))[2]==old[:pos]+payload+old[pos+n:]
    return results
def shell(worktree):
    s=seed();c=StorageBench(bytearray(s));c.until(t.sym['stdin_poll'])
    counts={cmd:c.submit(cmd) for cmd in COMMANDS};verify(c.sram)
    for cmd in COMMANDS:counts[cmd].update(frames=[],sampled_stack_peak_bytes=[],storage_timer_irqs=[])
    for rep in range(3):
        with TemporaryDirectory() as td:
            p=Path(td)/'bench.gbc';p.write_bytes(t.rom);ram=Path(str(p)+'.ram');ram.write_bytes(s)
            g=PyBoy(str(p),window='null',cgb=True,sound_emulated=False);g.set_emulation_speed(0)
            frame=0;stamp={};storage={'active':False,'irqs':0}
            def tick(n=1):
                nonlocal frame
                for _ in range(n):frame+=1;g.tick(1,False)
            def wait(name):
                for _ in range(3500):
                    if name in stamp:return
                    tick()
                raise AssertionError((name,stamp))
            def event(name):
                if g.memory[0xc681]==1:stamp.setdefault(name,frame)
            for name in ('stdin_poll','stdin_submit'):
                a=t.sym[name];g.hook_register(a//16384,a,event,name)
            if worktree:
                layout=json.loads(Path('dist/SERVICE-LAYOUT.json').read_text())
                def storage_begin(_):storage['active']=True
                def storage_end(_):storage['active']=False
                def irq(_):
                    if storage['active']:storage['irqs']+=1
                g.hook_register(layout['bank'],layout['symbols']['service_blockredo_commit'],storage_begin,None)
                g.hook_register(0,t.sym['service_return'],storage_end,None)
                g.hook_register(0,t.sym['clock_irq'],irq,None)
            try:
                wait('stdin_poll')
                for cmd in COMMANDS:
                    tick(9+rep)
                    b=cmd.encode();g.memory[0xc000]=len(b);g.memory[0xc020:0xc021+len(b)]=b+b'\0'
                    stamp.clear();storage['irqs']=0;g.button_press('start');wait('stdin_submit');stamp.pop('stdin_poll',None)
                    g.button_release('start');wait('stdin_poll')
                    counts[cmd]['frames'].append(stamp['stdin_poll']-stamp['stdin_submit']+1)
                    counts[cmd]['sampled_stack_peak_bytes'].append(256-g.memory[STACK_LOW])
                    if worktree:counts[cmd]['storage_timer_irqs'].append(storage['irqs'])
                    assert not g.memory[STACK_FAULT]
            finally:g.stop(save=True)
            verify(ram.read_bytes())
    for v in counts.values():v['median_frames']=statistics.median(v['frames'])
    return counts
def covers():
    c=StorageBench(seed()).boot()
    assert c.command('patch stage /boot/kernel.info promote')=='Patch staged.'
    out={}
    for name,cmd,result in [('replace stage','patch stage /boot/kernel.info src','Patch staged.'),
                            ('discard stage','patch discard /boot/kernel.info','Stage discarded.'),
                            ('stage again','patch stage /boot/kernel.info src','Patch staged.'),
                            ('activate','patch commit /boot/kernel.info','Patch active.')]:
        c.reset_metrics();assert c.command(cmd)==result;out[name]=c.metrics()
        assert not inspect(c.sram)[2]
    c.reset_metrics();assert abi(c,0,path='/boot/kernel.info')==(0,0)
    from tests.test_chains import read
    assert read(c,255)==data(600)[:255];out['open and read cover']=c.metrics()
    return out
def main():
    p=argparse.ArgumentParser();p.add_argument('baseline');p.add_argument('candidate');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    results={}
    for v,worktree in [(a.baseline,False),(a.candidate,True)]:
        load(v,worktree);results[v]={'raw':raw(),'shell':shell(worktree),'covers':covers()}
        print(v,json.dumps(results[v]),flush=True)
    a.output.write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':main()
