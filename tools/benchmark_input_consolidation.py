"""Resident relocation: actual native virtual-file workloads and CGB frames."""
import argparse,json
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.benchmark_maintenance import Bench,load
from tools import benchmark_maintenance_frames as frames
from tests.test import CPU
CMDS=('cat /proc/cpuinfo','cat /proc/meminfo','cat /proc/ps','cat /proc/1/status','cat /proc/rominfo')
def run(base,candidate):
    result={}
    save=bytes(CPU().boot().sram)
    with TemporaryDirectory() as td:
        for i,v in enumerate((base,candidate)):
            load(v,i!=0)
            c=Bench(bytearray(save)).boot();c.start_gsh()
            counts={cmd:c.submit(cmd) for cmd in CMDS}
            frames.COMMANDS=CMDS
            actual=frames.run(v,i==0,save,Path(td))
            result[v]={'instructions':counts,'emulator':actual}
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('baseline');p.add_argument('candidate');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    r=run(a.baseline,a.candidate);a.output.write_text(json.dumps(r,indent=2)+'\n')
    for cmd in CMDS:
        print(cmd,*(r[v]['instructions'][cmd]['instructions'] for v in r))
