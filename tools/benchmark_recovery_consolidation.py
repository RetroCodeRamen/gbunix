"""Measured overhead of AA inline redo and native recovery on matching ROMs."""
from pathlib import Path
import argparse,json,statistics
from tools.benchmark_maintenance import load,Bench
from tools.save_tool import import_file
from tests import test as t
from tests.test_slice import abi
from tools import benchmark_maintenance_frames as frames
from kernel.state import INIT_REASON,RECOVERY_ACTIVE

def run(version,candidate):
    load(version,candidate)
    out={}
    # Reset measurement immediately before one native raw write.
    for name,old,offset,payload in [('byte overwrite',b'0123456789',5,b'!'),
                                   ('47-byte overwrite',b'x'*47,0,b'y'*47),
                                   ('short append',b'abc',3,b'def')]:
        c=Bench(import_file(Bench().boot().sram,'note',old)).boot()
        assert abi(c,0,path='note')==(0,0)
        c.setpair(2,offset);c.r[0]=0;c.push(0xff80);c.pc=0x3030;c.until(0xff80)
        assert not c.c
        c.reset_metrics();assert abi(c,2,count=len(payload),payload=payload)==(len(payload),0)
        out[name]=c.metrics()
    for command in ('df','stat','patch status /boot/version','patch history /boot/version'):
        c=Bench().boot();c.reset_metrics();output=c.command(command)
        out[command]={**c.metrics(),'output':output}
    c=Bench().boot();c.seed('recovery');c.push(0xff80);c.pc=t.sym['execute'];c.reset_metrics()
    c.until(t.sym['stdin_poll'],maxsteps=6000000);out['manual native recovery entry']=c.metrics()
    for command in ('status','restore yes'):
        out['recovery '+command]=c.submit(command)
    bad=import_file(Bench().boot().sram,'init.conf',b'shell=/missing',115)
    c=Bench(bad);c.reset_metrics()
    c.until(t.sym['stdin_poll' if candidate else 'main'],maxsteps=6000000)
    out['invalid config boot to first prompt']=c.metrics()
    assert c.m[INIT_REASON]==6
    if not candidate:
        c.seed('recovery');c.push(0xff80);c.pc=t.sym['execute']
        c.until(t.sym['stdin_poll'],maxsteps=6000000)
    assert c.m[RECOVERY_ACTIVE]
    out['invalid config boot to native recovery']=c.metrics()
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('baseline');p.add_argument('candidate');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    data={v:run(v,i==1) for i,v in enumerate((a.baseline,a.candidate))}
    for k in data[a.baseline]:
        print(k,*(data[v][k]['instructions'] for v in data),flush=True)
    # Real CGB frame costs for G-Shell redirection (five repetitions).
    load(a.candidate,True)
    save=import_file(Bench().boot().sram,'note',b'original')
    frames.COMMANDS=('echo x > note','echo y >> note','cat note')
    results={v:frames.run(v,i==0,bytes(save),a.output.parent) for i,v in enumerate(data)}
    for v in data:data[v]['frames']=results[v]['commands']
    for cmd in frames.COMMANDS:
        print(cmd,*(statistics.median(row['frames'] for row in results[v]['commands'][cmd]) for v in data),flush=True)
    a.output.write_text(json.dumps(data,indent=2)+'\n')
