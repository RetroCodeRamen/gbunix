"""Compare actual SM83 instruction counts on identical disposable saves."""
import argparse,json
from pathlib import Path
from tools.benchmark_maintenance import Bench,load,t
from tools.save_tool import import_file,inspect

def call(c,addr,path,second=None):
    for ptr,value in ((0xc900,path),(0xc920,second)):
        if isinstance(value,str):c.m[ptr:ptr+len(value)+1]=value.encode()+b'\0'
    sp=c.sp
    if second is not None:c.push(0xc920 if isinstance(second,str) else second)
    c.push(0xc900);c.push(0xff80);c.pc=addr
    c.until(0xff80,maxsteps=10000000)
    c.sp+=4 if second is not None else 2
    assert c.sp==sp and (c.bank,c.rombank)==(0,1)
    return c.pair(1)

def run(v,worktree):
    load(v,worktree);blank=bytes(Bench().boot().sram);results={}
    def command(label,cmd,save=blank):
        c=Bench(bytearray(save)).boot();c.reset_metrics();answer=c.command(cmd)
        results[label]={**c.metrics(),'result':answer,'allocated_blocks':len(inspect(c.sram)[1])}
        assert not inspect(c.sram)[2]
    command('ordinary truncate+write','write note x',import_file(bytearray(blank),'note',b'a'*2000))
    command('factory read','cat /boot/version')
    command('virtual meminfo','cat /proc/meminfo')
    command('ordinary unlink','rm note',import_file(bytearray(blank),'note',b'a'*2000))
    command('factory unlink','rm /boot/version')
    if worktree:
        for label,addr,path,second in (
            ('inline copy-up',0x3120,'/boot/version',0),('GBX copy-up',0x3120,'/usr/bin/gsh',0),
            ('GBX truncate',0x3120,'/usr/bin/gsh',1),('GBX rename',0x3123,'/usr/bin/gsh','newshell'),
            ('directory rename',0x3123,'/boot','startup'),('factory restore',0x311d,'/boot/version',None)):
            c=Bench(bytearray(blank)).boot()
            if label=='factory restore':assert call(c,0x311a,path)==0
            c.reset_metrics();ret=call(c,addr,path,second)
            assert ret==0 and not inspect(c.sram)[2],label
            results[label]={**c.metrics(),'result':ret,'allocated_blocks':len(inspect(c.sram)[1])}
    return results
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('baseline');p.add_argument('candidate');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    data={a.baseline:run(a.baseline,False),a.candidate:run(a.candidate,True)}
    a.output.write_text(json.dumps(data,indent=2)+'\n')
    for k,y in data[a.candidate].items():
        x=data[a.baseline].get(k,{})
        print(k,x.get('instructions','unsupported'),'->',y['instructions'],'instructions; allocated blocks:',x.get('allocated_blocks','-'),'->',y['allocated_blocks'])
