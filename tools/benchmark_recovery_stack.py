"""Actual native recovery stack measurement for a 224-byte checked append."""
from tests.test import sym,rom,CPU
from tools.benchmark_maintenance import Bench
from tools.save_tool import import_file,inspect
from kernel.state import RECOVERY_ACTIVE,STACK_LOW,STACK_FAULT
from tools.capture_screenshots import tiles,wait,shell_has,type_command
from tempfile import TemporaryDirectory
from pathlib import Path
from pyboy import PyBoy
import argparse,json

def run():
    s=bytes(import_file(import_file(CPU().boot().sram,'init.conf',b'shell=/missing',115),'full',b'x'*200))
    c=Bench(bytearray(s));c.until(sym['stdin_poll'],maxsteps=6000000)
    result={'boot':c.metrics()}
    commands=[('append full '+'y'*24,'Saved'),('append full z','Append refused'),
              ('mkdir temp','Saved'),('rmdir temp','Removed'),('write note repair','Saved'),
              ('rename note fixed','Renamed'),('restore yes','Factory boot set.')]
    for cmd,expected in commands:
        result[cmd]=c.submit(cmd);assert expected in c.text()
    assert not c.m[STACK_FAULT]
    with TemporaryDirectory() as td:
        p=Path(td)/'recovery.gbc';p.write_bytes(rom);Path(str(p)+'.ram').write_bytes(s)
        g=PyBoy(str(p),window='null',cgb=True,sound_emulated=False);g.set_emulation_speed(0)
        count=[0]
        def irq(_):count[0]+=1
        g.hook_register(0,sym['stack_irq_check'],irq,None)
        try:
            wait(g,lambda:g.memory[RECOVERY_ACTIVE] and tiles(g).startswith(b'Recovery'),'recovery')
            for cmd,expected in commands:
                g.tick(20,False);type_command(g,cmd);wait(g,lambda:shell_has(g,expected),cmd)
            result['pyboy']={'sampled_peak_bytes':256-g.memory[STACK_LOW],'irq_checks':count[0],'stack_fault':g.memory[STACK_FAULT]}
            assert not g.memory[STACK_FAULT]
        finally:g.stop(save=True)
        assert any(n=='full' and data==b'x'*200+b'y'*24 for n,_,data in inspect(Path(str(p)+'.ram').read_bytes())[0].values())
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    result=run();a.output.write_text(json.dumps(result,indent=2)+'\n')
    print('RECOVERY STACK',max(v['peak_stack_bytes'] for k,v in result.items() if k!='pyboy'),result['pyboy'])
