"""Editor maintenance instruction/stack comparison on identical saves."""
import argparse,json
from pathlib import Path
from tools.benchmark_maintenance import Bench,load,t
from tools.save_tool import import_file,inspect
class EditorBench(Bench):
    def __init__(self,sram,keys):
        super().__init__(bytearray(sram));self.keys=list(keys)
    def step(self):
        if self.pc==t.sym['stdin_release']:self.buttons=0
        elif self.pc==t.sym['term_poll']:
            assert self.keys,'Unexpected editor input'
            self.buttons=self.keys.pop(0)
        super().step()
def run(v,worktree):
    load(v,worktree)
    s=import_file(Bench().boot().sram,'sample',b'alpha')
    result={}
    for name,cmd,keys in [('save','edit sample',[16,128]),('cancel','edit sample',[16,160]),('create','edit new',[16,128]),('reject','edit /rom/boot/version',[])]:
        c=EditorBench(s,keys).boot();c.reset_metrics();out=c.command(cmd)
        assert not c.keys and not inspect(c.sram)[2]
        result[name]={**c.metrics(),'output':out}
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('baseline');p.add_argument('candidate');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    data={a.baseline:run(a.baseline,False),a.candidate:run(a.candidate,True)}
    for k in data[a.baseline]:
        x,y=(data[v][k] for v in (a.baseline,a.candidate))
        print(k,x['instructions'],y['instructions'],'stack',x['peak_stack_bytes'],y['peak_stack_bytes'],flush=True)
    a.output.write_text(json.dumps(data,indent=2)+'\n')
