from pathlib import Path
from tests.test import CPU,sym
from tools.save_tool import import_file
from c_sdk.sdcc_build import link_image

def rec(kind,a,p=b''):
 b=bytes([len(p),a>>8,a&255,kind])+p;return ':'+(b+bytes([-sum(b)&255])).hex()
# _main: push string pointer; call bridge puts; caller pops; return 0 in DE.
code=bytes.fromhex('2150d0e5cd10d0e1110000c9')+bytes(4)+b'Bridge OK\0'
text='\n'.join([rec(0,0xd040,code),rec(1,0)])
maptext='_CODE 0000D040 0000001A = 26. bytes\n_DATA 0000DF00 00000004 = 4. bytes\n 0000D040 _main module\n'
image=link_image(text,maptext);c=CPU(import_file(CPU().boot().sram,'bridge',image,117)).boot();assert c.command('bridge')=='Bridge OK',c.text()
# Test putc, status return, getchar EOF on an uninitialized/EOF input path via direct syscall interception? use EOF from actual stdin harness elsewhere.
code=bytes.fromhex('214100e5cd20d0e1110700c9');text2='\n'.join([rec(0,0xd040,code),rec(1,0)])
c=CPU(import_file(c.sram,'bridge2',link_image(text2,maptext),117)).boot();assert c.command('bridge2')=='A\nExit: 0x07',c.text()
class InputCPU(CPU):
 def __init__(self,sram,keys):super().__init__(sram);self.keys=list(keys)
 def step(self):
  if self.pc==sym['stdin_release']:self.buttons=0
  elif self.pc==sym['stdin_poll']:self.buttons=self.keys.pop(0)
  super().step()
# _main calls bridge getchar, then returns low byte as exit status.
code=bytes.fromhex('cd30d0c9');text3='\n'.join([rec(0,0xd040,code),rec(1,0)])
s=import_file(c.sram,'bridge3',link_image(text3,maptext),117)
assert InputCPU(s,[160]).boot().command('bridge3')=='Exit: 0xFF'
got=InputCPU(s,[16,128]).boot().command('bridge3');print(repr(got));assert got.endswith('Exit: 0x71')
for badmap in (maptext.replace('_main','_other'),maptext.replace('0000DF00','0000D080'),maptext+'\n_INITIALIZER 0000D080 00000001',maptext.replace('00000004','00000200')):
 try:link_image(text,badmap)
 except ValueError:pass
 else:raise AssertionError(badmap)
print('PASS: synthetic SDCC-style linker output, actual CRT and stack argument bridge execution, status return, malformed entry/data/initialization checks. SDCC itself not run.')
