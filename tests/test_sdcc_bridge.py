"""Execute the real GBX5 SDCC CRT and library bridges, including input."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from tests.test import CPU,sym
from tools.save_tool import import_file
from c_sdk.sdcc_build import build,package
from c_sdk import gbx

compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
with TemporaryDirectory() as td:
 p=Path(td)/'bridge.c'
 def app(body,inspect=None):
  p.write_text('#include <stdio.h>\nint main(void){'+body+'}\n')
  return build(p,compiler,inspect=inspect)
 def inspect(ctx):
  assert gbx.load(ctx['linked'].gbx(),0xd010)==ctx['image_at'](0xd010).memory
  for bad in (ctx['map'].replace('_main','_other'),ctx['map'].replace('_gb_start','_wrong')):
   try:package(ctx['modules'](),bad,ctx['ihx'])
   except ValueError:pass
   else:raise AssertionError('invalid entry accepted')
 s=CPU().boot().sram
 for n,body in [('bridge','puts("Bridge OK");return 0;'),('bridge2',"putchar('A');return 7;"),('bridge3','return getchar();')]:
  s=import_file(s,n,app(body,inspect if n=='bridge' else None),117)
c=CPU(s).boot()
assert c.command('bridge')=='Bridge OK',c.text()
assert c.command('bridge2')=='A\nExit: 0x07',c.text()
class InputCPU(CPU):
 def __init__(self,sram,keys):super().__init__(sram);self.keys=list(keys)
 def step(self):
  if self.pc==sym['stdin_release']:self.buttons=0
  elif self.pc==sym['stdin_poll']:self.buttons=self.keys.pop(0)
  super().step()
assert InputCPU(s,[160]).boot().command('bridge3')=='Exit: 0xFF'
got=InputCPU(s,[16,128]).boot().command('bridge3');assert got.endswith('Exit: 0x71'),got
print('PASS: actual SDCC GBX5 CRT, independent relink, puts, putchar, getchar, status and invalid entry rejection.')
