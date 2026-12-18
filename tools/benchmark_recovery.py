"""Instruction and mapper costs of ROM console paths from a fresh boot."""
import argparse,json
from pathlib import Path
from tools.benchmark_maintenance import Bench,load

class Recovery(Bench):
    def reset_metrics(self):
        super().reset_metrics()
        self.mapper=0
    def write(self,a,v):
        if 0x2000<=a<0x4000:self.mapper+=1
        super().write(a,v)

def run(version,current):
    load(version,current)
    results={}
    for cmd in ('help4','ls /bin','cat /boot/kernel.info','patch status /boot/kernel.info','mkdir temp','echo hello'):
        c=Recovery().boot()
        c.reset_metrics()
        output=c.command(cmd)
        assert c.rombank==1 and c.bank==0
        results[cmd]={**c.metrics(),'rom_mapper_writes':c.mapper,'output':output}
    return results

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous')
    parser.add_argument('current')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    before,after=run(args.previous,False),run(args.current,True)
    for cmd,x in before.items():
        y=after[cmd]
        assert x['output']==y['output'],cmd
        print(cmd,*[(r['instructions'],r['rom_mapper_writes'],r['peak_stack_bytes']) for r in (x,y)])
    args.output.write_text(json.dumps({args.previous:before,args.current:after},indent=2)+'\n')
