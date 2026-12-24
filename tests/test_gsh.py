"""Real joypad input to the independent G-Shell executable."""
from pathlib import Path
from tests.test import CPU,sym,rom
from tools.save_tool import import_file,inspect
from c_sdk.process_sdk import pack_leader
from c_sdk.sdcc_build import build
import sys,tempfile
ROOT=Path(__file__).resolve().parents[1]
# Keyboard data is private to the service bank after 0.7.2.5.
import json
from pathlib import Path
service=json.loads((Path(__file__).resolve().parents[1]/'dist/SERVICE-LAYOUT.json').read_text())
offsets=[service['offset']+service['symbols']['keys'+str(i)]-0x4000 for i in range(3)]
KEYS=[rom[addr:addr+40].decode('ascii') for addr in offsets]
class ShellCPU(CPU):
    def __init__(self,sram,lines):
        super().__init__(sram);self.lines=list(lines);self.typed=[];self.keys=[]
    def until(self,addr,maxsteps=20000000):
        return super().until(addr,maxsteps)
    def step(self):
        if self.pc==sym['stdin_release']:self.buttons=0
        elif self.pc==sym['stdin_poll']:
            if not self.keys:
                assert self.lines,"Unexpected line input"
                self.typed.append(self.text())
                line=self.lines.pop(0);cur=self.m[0xc001];mode=self.m[0xc002]
                if callable(line):line=line(self)  # computed from the screen
                if line is None:self.keys=[160]
                else:
                    for ch in line:
                        while ch not in KEYS[mode]:
                            self.keys.append(64);mode=(mode+1)%3
                        dest=KEYS[mode].index(ch)
                        while cur!=dest:
                            self.keys.append(1);cur=(cur+1)%40
                        self.keys.append(16)
                    self.keys.append(128)
            self.buttons=self.keys.pop(0)
        super().step()
import re
def job_pid(c):
    return re.findall(r'(\d+) started',c.text())[-1]
def wait_job(c):
    return 'wait '+job_pid(c)
lines=['pwd','mkdir work','cd work','pwd','sdargs alpha beta','false','status','true','status','ls /home','cat /home/sample.txt','missing','status','true &','jobs',wait_job,'wait 2','exit']
s=import_file(CPU().boot().sram,'sample.txt',b'hello there')
c=ShellCPU(s,lines).boot()
result=c.command('gsh')
for cmd,out in zip(lines,c.typed[1:]):print(cmd,repr(out))
assert not c.lines and not c.keys
assert c.typed[0]=='G-Shell ready.\nhelp / exit',c.typed[0]
assert c.typed[1].endswith('/home')
assert c.typed[4].endswith('/home/work'),c.typed[4]
assert 'alpha' in c.typed[5] and 'beta' in c.typed[5],c.typed[5]
assert c.typed[7].endswith('\n1') and c.typed[9].endswith('\n0'),c.typed
assert 'work/' in c.typed[10]
assert c.typed[11].endswith('hello there')
assert 'Command not found' in c.typed[12]
assert c.typed[13].endswith('\n2')
# The job's PID is whatever the kernel assigned (earlier foreground runs
# consumed identities); jobs and wait use it, multi-digit capable.
job=re.findall(r'(\d+) started',c.typed[14])[-1]
assert int(job)>2 and job+' done' in c.typed[15],c.typed
assert c.typed[17].endswith('No such job'),c.typed[17]   # 'wait 2': not a job of this shell
assert result=='G-Shell closed.',result
assert c.command('pwd')=='/home' and not inspect(c.sram)[2]
# An EOF is a normal exit; immutable recovery remains available.
c=ShellCPU(CPU().boot().sram,[None]).boot()
assert c.command('/usr/bin/gsh')=='G-Shell closed.'
# A writable /usr/bin replacement shadows factory gsh without reflashing.
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
with tempfile.TemporaryDirectory() as td:
    f=Path(td)/'replacement.c';f.write_text('#include <stdio.h>\nint main(void){puts("Replacement shell");return 0;}\n')
    b=pack_leader(build(f,compiler))
    s=import_file(CPU().boot().sram,'gsh',b,117)
    c=CPU(s).boot()
    assert c.command('gsh')=='Replacement shell'
    assert c.command('echo recovery')=='recovery'
    assert not inspect(c.sram)[2]
# A foreground app may paint every cell and change the CGB attributes.
with tempfile.TemporaryDirectory() as td:
    f=Path(td)/'paint.c';f.write_text("""
#include "gbunix.h"
int main(void){
 unsigned int y,x;
 gb_clear();
 for(y=0;y<18;++y){gb_rowcolor(y,3);for(x=0;x<20;++x)gb_cell(y,x,'X');}
 gb_refresh();gb_puts("Paint done");return 0;
}
""")
    s=import_file(CPU().boot().sram,'paint',build(f,compiler),117)
    class PaintCPU(ShellCPU):
        def step(self):
            if self.pc==sym['stdin_poll'] and not self.keys and self.lines==['exit']:
                assert self.text().endswith('Paint done')
                # C-052: the title shows the CWD (was the fixed /usr/bin).
                assert self.m[0xc100:0xc100+20]==b'G-Shell  /home      '
                assert b'X' not in self.m[0xc100+320:0xc100+360]
                assert not any(self.vram1[0x1800:0x1a40])
            super().step()
    c=PaintCPU(s,['paint','exit']).boot()
    assert c.command('gsh')=='G-Shell closed.'
print('PASS: independent interactive shell, argv, status, cwd, directory/file builtins, background, EOF, recovery, replaceable executable.')
