"""Reproduce the 0.6.5.4/0.6.5.5 shell audit from repository root; requires both release tags and ROMs."""
import subprocess,sys,json
from pathlib import Path
from tests import test as t
from tools.save_tool import import_file
P=Path.cwd()
def setversion(v):
    t.rom=(P/'dist'/f'gbunix-{v}.gbc').read_bytes()
    raw=(P/'dist/symbols.txt').read_text() if '--worktree' in sys.argv and v==sys.argv[1] else subprocess.check_output(['git','show',f'v{v}:dist/symbols.txt'],text=True)
    t.sym={name:int(addr,16) for addr,name in (l.split() for l in raw.splitlines())}
class Bench(t.CPU):
    def __init__(self,*a):
        super().__init__(*a);self.steps=0;self.minsp=0xd000;self.switches=0;self.mapwrites=0
    def reset(self):
        self.steps=self.switches=self.mapwrites=0;self.minsp=self.sp
    def step(self):
        self.steps+=1
        before=self.wbank
        super().step()
        self.minsp=min(self.minsp,self.sp)
        if before!=self.wbank:self.switches+=1
    def write(self,a,v):
        if a==0xff70:self.mapwrites+=1
        super().write(a,v)
    def submit(self,cmd,native=False):
        b=cmd.encode();self.m[0xc020:0xc020+len(b)+1]=b+b'\0';self.m[0xc000]=len(b)
        self.reset()
        self.pc=t.sym['stdin_submit' if native else 'key_start']
        self.until(t.sym['stdin_poll' if native else 'main'],maxsteps=15000000)
        return {'instructions':self.steps,'min_sp':hex(self.minsp),'stack_bytes':0xd000-self.minsp,'bank_switches':self.switches,'output':self.text()}
    def launch(self):
        b=b'gsh';self.m[0xc020:0xc024]=b+b'\0';self.m[0xc000]=3
        self.reset();self.pc=t.sym['key_start'];self.until(t.sym['stdin_poll'],maxsteps=15000000)
        return {'instructions':self.steps,'stack_bytes':0xd000-self.minsp,'bank_switches':self.switches}
cmds=['pwd','echo hello world','ls /home','cat sample.txt','sdhello','sdargs alpha beta','missing','clear','ls /usr/bin']
out={}
extra=[(sys.argv[1],True,"optimized")] if len(sys.argv)>1 else []
for v,native,label in [('0.6.5.4',False,'old_rom'),('0.6.5.5',False,'new_recovery'),('0.6.5.5',True,'gsh')]+extra:
    setversion(v)
    c=Bench().boot();s=import_file(c.sram,'sample.txt',b'alpha beta\ngamma delta\nalpha again\nlast line\n')
    c=Bench(s).boot()
    boot={'instructions':c.steps,'stack_bytes':0xd000-c.minsp,'bank_switches':c.switches}
    launch=c.launch() if native else None
    print(label,'boot',boot,'launch',launch,flush=True)
    roles=[]
    for bank in range(8):
        c.r[7]=bank;c.runfunc('resource_role');roles.append(c.r[7])
    results={}
    for cmd in cmds:
        results[cmd]=c.submit(cmd,native);print(label,cmd,results[cmd],flush=True)
    out[label]={'boot':boot,'launch':launch,'roles':roles,'commands':results}
Path('/tmp/gbunix-shell-bench.json').write_text(json.dumps(out,indent=2))
