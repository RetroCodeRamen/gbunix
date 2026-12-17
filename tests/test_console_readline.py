"""Native line API bounds, EOF, stream isolation and ownership checks."""
from pathlib import Path
from tempfile import TemporaryDirectory
from tests.test import CPU,sym
from tools.save_tool import import_file,inspect
from c_sdk.sdcc_build import build
import sys
source=r'''
#include <stdio.h>
#include "gbunix.h"
static char line[40];
int main(void){
 int i,n;
 line[38]='X';line[39]='Y';
 if(gb_console_readline(line,"bad",2)!=-1)return 1;
 n=gb_console_readline(line,"line test",1);
 if(n||line[0])return 2;
 n=gb_console_readline(line,"12345678901234567890LONG",0);
 if(n!=37||line[37]||line[38]!='X'||line[39]!='Y')return 3;
 for(i=0;i<37;++i)if(line[i]!='q')return 4;
 if(getchar()!='q'||getchar()!=10)return 5;
 if(gb_console_readline(line,"EOF",0)!=-1)return 6;
 puts("LINE API OK");return 0;
}
'''
class InputCPU(CPU):
 def __init__(self,sram):
  super().__init__(sram);self.keys=[128]+[16]*38+[128,16,128,160];self.raw_draws=0;self.raw_finishes=0
 def step(self):
  if self.pc==sym['stdin_release']:self.buttons=0
  elif self.pc==sym['stdin_poll']:
   assert self.keys,'unexpected input'
   self.buttons=self.keys.pop(0)
  elif self.pc==sym['stdin_draw'] and self.m[0xc953]:self.raw_draws+=1
  elif self.pc==sym['stdin_finished'] and self.m[0xc953]:self.raw_finishes+=1
  super().step()
 def until(self,addr,maxsteps=10000000):return super().until(addr,maxsteps)
with TemporaryDirectory() as td:
 p=Path(td)/'line.c';p.write_text(source)
 b=build(p,sys.argv[1] if len(sys.argv)>1 else 'sdcc')
 c=InputCPU(import_file(CPU().boot().sram,'linetest',b,117)).boot()
 got=c.command('linetest')
 assert 'LINE API OK' in got,got
 assert not c.keys and c.raw_finishes==3 and c.raw_draws==41,(c.raw_finishes,c.raw_draws)
 assert c.m[0xc953]==0 and not inspect(c.sram)[2]
print('PASS: public line API blank/max-length input, bounded title, no overflow, no intermediate redraw, EOF, independent stdio stream.')
