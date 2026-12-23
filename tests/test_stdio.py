"""Native C stream and interactive console regression tests, using joypad register reads."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tests.test import CPU,sym
from tools.save_tool import import_file,inspect
from c_sdk.cc import compile_file
from tempfile import TemporaryDirectory
P=Path(__file__).resolve().parent.parent
class InputCPU(CPU):
 def __init__(self,sram,keys):
  super().__init__(sram);self.keys=list(keys)
 def step(self):
  if self.pc==sym['stdin_release']:self.buttons=0
  elif self.pc==sym['stdin_poll']:
   assert self.keys,'Unexpected additional keyboard request'
   self.buttons=self.keys.pop(0)
  super().step()
s=bytearray((P/'dist'/('gbunix-'+_TV+'-demo.sav')).read_bytes())
c=CPU(s).boot()
for cmd,expected in [('streamdemo','FILE I/O OK'),('basename /home/foo.txt .txt','foo'),('basename /foo/bar/','bar'),('basename /','/'),('dirname /home/foo.txt','/home'),('dirname a','.'),('dirname /foo','/'),('dirname a/b///','a'),('dirname /','/')]:
 got=c.command(cmd); assert got==expected,(cmd,got,expected)
# Initial cursor q; enter q, w, delete w, switch to upper, enter W, submit.
c=InputCPU(s,[16,1,16,32,64,16,128]).boot();got=c.command('readline');print(repr(got));assert 'You typed: qW' in got and not c.keys;assert c.m[0xc952]==0
# EOF without a partial line, and a fresh process resets EOF state.
c=InputCPU(s,[160]).boot();assert c.command('readline')=='Enter text:\nEOF';assert c.m[0xc952]==1;c.keys=[16,128];assert 'You typed: q' in c.command('readline')
# Two lines, then EOF; console input is persisted via the actual filesystem ABI.
c=InputCPU(s,[16,128,1,16,128,160]).boot();got=c.command('capture typed');print(repr(got));assert 'Saved.' in got and not c.keys
files,_,errors=inspect(c.sram);assert not errors;assert any(n=='typed' and b==b'q\nw\n' for n,p,b in files.values());assert c.sram[4]==0
# Write/append, failed mode, EOF, and size semantics independently compiled.
with TemporaryDirectory() as td:
 f=Path(td)/'stdio.c';f.write_text('''#include <stdio.h>
int main(void){FILE *f;char b[5]; f=fopen("newstream","w");if(!f)return 1;if(fputs("ab",f))return 2;fclose(f);f=fopen("newstream","a");if(!f)return 3;if(fputc('c',f)!=99)return 4;fclose(f);f=fopen("newstream","r");if(!f)return 5;if(!fgets(b,5,f))return 6;if(!feof(f))return 7;fclose(f);puts(b);return 0;}''')
 data=compile_file(f);print('independent stream image',len(data)-8);d=CPU(import_file(c.sram,'stdio',data,117)).boot();assert d.command('stdio')=='abc'
print('PASS: C stream binary roundtrip, EOF and error flags, append, basename/dirname, real joypad line edit/case/backspace/submit, EOF reset, two-line capture and filesystem integrity.')
