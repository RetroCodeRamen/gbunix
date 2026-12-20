"""Compare a tagged release and worktree on identical SM83 workloads.
Instruction counts, not physical timing; harness models timer IRQ on HALT only.
Run: python -m tools.benchmark_maintenance 0.6.5.8.2 0.6.5.8.2.1
"""
import argparse,json,subprocess
from pathlib import Path
from tests import test as t
from tools.save_tool import import_file
ROOT=Path(__file__).resolve().parents[1]

# Bank 6 stack-pool window counted as snapshot traffic. Taken from each
# version's own PROCESS-LAYOUT.json (pool grew to D000-D8FF with nine
# descriptors in M2c2); tags before that file keep the historical D000-D7FF.
POOL=(0xd000,0xd800)

class Bench(t.CPU):
    def __init__(self,*a):
        self.reset_metrics();super().__init__(*a)
    def reset_metrics(self):
        self.steps=self.stack_saved=self.stack_restored=self.bank_writes=0
        self.min_sp=getattr(self,'sp',0xd000)
    def step(self):
        self.steps+=1
        super().step()
        self.min_sp=min(self.min_sp,self.sp)
    def read(self,a):
        if POOL[0]<=a<POOL[1] and self.wbank==6:self.stack_restored+=1
        return super().read(a)
    def write(self,a,v):
        if POOL[0]<=a<POOL[1] and self.wbank==6:self.stack_saved+=1
        if a==0xff70:self.bank_writes+=1
        super().write(a,v)
    def metrics(self):
        return {'instructions':self.steps,'snapshot_written':self.stack_saved,
                'snapshot_read':self.stack_restored,'wram_map_writes':self.bank_writes,
                'peak_stack_bytes':max(0,0xd000-self.min_sp)}
    def seed(self,cmd):
        b=cmd.encode();self.m[0xc020:0xc021+len(b)]=b+b'\0';self.m[0xc000]=len(b)
    def start_gsh(self):
        self.seed('gsh');self.push(0xff80);self.pc=t.sym['execute'];self.until(t.sym['stdin_poll'],maxsteps=15000000)
    def submit(self,cmd,target='stdin_poll'):
        self.seed(cmd);self.reset_metrics();self.pc=t.sym['stdin_submit']
        self.until(t.sym[target],maxsteps=15000000);return self.metrics()
def load(v,worktree):
    t.rom=(ROOT/'dist'/f'gbunix-{v}.gbc').read_bytes()
    raw=(ROOT/'dist/symbols.txt').read_text() if worktree else subprocess.check_output(['git','show',f'v{v}:dist/symbols.txt'],cwd=ROOT,text=True)
    t.sym={n:int(a,16) for a,n in (l.split() for l in raw.splitlines())}
    global POOL
    try:
        layout=(ROOT/'dist/PROCESS-LAYOUT.json').read_text() if worktree else subprocess.check_output(['git','show',f'v{v}:dist/PROCESS-LAYOUT.json'],cwd=ROOT,text=True,stderr=subprocess.DEVNULL)
        d=json.loads(layout);base=int(d['bank6']['stacks'],16);POOL=(base,base+d['stack_pool_bytes'])
    except (subprocess.CalledProcessError,FileNotFoundError,KeyError):
        POOL=(0xd000,0xd800)
def run(v,worktree):
    load(v,worktree)
    out={}
    for cmd in ('sdhello','procdemo'):
        c=Bench().boot();c.reset_metrics();output=c.command(cmd);out[cmd]={**c.metrics(),'output':output}
    c=Bench().boot()
    s=import_file(c.sram,'sample.txt',b'alpha beta\ngamma delta\nalpha again\nlast line\n')
    c=Bench(s).boot();c.start_gsh()
    for cmd in ('pwd','echo hello world','ls /home','cat sample.txt','sdhello','sdargs alpha beta','missing','clear','ls /usr/bin'):
        out['gsh '+cmd]=c.submit(cmd)
    c=Bench().boot();c.start_gsh();c.submit('topworker &')
    # stop only at the monitor's sleep boundary, not the background worker
    c.seed('gbtop');c.reset_metrics();c.pc=t.sym['stdin_submit']
    for i in range(4):
        while True:
            c.until(t.sym['sd_sleep'],maxsteps=15000000)
            if c.m[0xc681]==3:break
            c.step()
        out['gbtop first draw' if i==0 else 'gbtop steady sample '+str(i)]=c.metrics()
        c.reset_metrics();c.step()
    return out
def main():
    p=argparse.ArgumentParser();p.add_argument('baseline');p.add_argument('candidate');p.add_argument('--output',type=Path);a=p.parse_args()
    results={a.baseline:run(a.baseline,False),a.candidate:run(a.candidate,True)}
    for key in results[a.baseline]:
        x,y=(results[v][key] for v in (a.baseline,a.candidate))
        print(f"{key}: {x['instructions']} -> {y['instructions']} instructions; stack copies {x['snapshot_written']+x['snapshot_read']} -> {y['snapshot_written']+y['snapshot_read']}",flush=True)
        if 'output' in x:assert x['output']==y['output'],(key,x['output'],y['output'])
    if a.output:a.output.write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':main()
