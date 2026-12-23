"""Exercise the actual terminal ABI and SDCC-compiled menu through native code."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tests.test import CPU,sym
from tools.save_tool import import_file
P=Path(__file__).resolve().parent.parent
class InputCPU(CPU):
 def __init__(self,sram,keys):
  super().__init__(sram);self.keys=list(keys);self.screens=[];self.vram=[]
 def step(self):
  if self.pc==sym['stdin_release']:self.buttons=0
  elif self.pc==sym['term_poll']:
   self.screens.append(bytes(self.m[0xc100:0xc268]))
   self.vram.append(b''.join(bytes(self.m[0x9800+32*y:0x9800+32*y+20]) for y in range(18)))
   self.buttons=self.keys.pop(0)
  super().step()
s=import_file(CPU().boot().sram,'termdemo',(P/'apps/termdemo').read_bytes(),117)
for keys,expected in [([8,16],2),([16,16,32],3),([32],1)]:
 c=InputCPU(bytearray(s),keys).boot()
 assert c.command('termdemo')=='Menu closed.',c.text()
 assert len(c.screens)==expected and c.vram==c.screens and not c.keys
 assert c.screens[0][:12]==b'GB/UNIX MENU'
 assert c.screens[0][41:46]==bytes(x|128 for x in b'Hello')
 if keys[0]==8:
  assert c.screens[1][81:85]==bytes(x|128 for x in b'Exit')
 if keys[0]==16:
  assert c.screens[1][142:158]==b'Hello, Game Boy!'
 assert c.m[0xc100:0xc100+len(_TB.encode())]==_TB.encode()
 assert c.command('echo shell OK')=='shell OK'
# Raw ABI: rejected when not active; last cell, invalid bounds and control characters.
c=CPU().boot()
def abi(name,row=0,col=0,ch=65):
 c.r[0]=row;c.r[1]=col;c.r[7]=ch;c.runfunc(name);return c.c
assert abi('term_clear')
c.m[0xcb69]=1
assert not abi('term_clear')
assert c.m[0xc100:0xc268]==b' '*360
assert not abi('term_cell',17,19,0xda)
assert c.m[0xc267]==0xda
before=c.m[0xc100:0xc268]
for row,col,ch in [(18,0,65),(0,20,65),(255,255,65),(0,0,10),(0,0,127)]:
 assert abi('term_cell',row,col,ch)
assert c.m[0xc100:0xc268]==before
print('PASS: SDCC native menu navigation, inverse text, refresh, key input, shell restoration, bounds and active-app guard.')
# The LCD-safe row transaction masks interrupt sources without changing the
# caller's IE or pending IF. Bank 15 color rendering must restore ROM/VBK.
for name in ('render','color_render'):
 for mask in (0,4,0x1f):
  c=CPU().boot();c.m[0xffff]=mask;c.m[0xff0f]=4
  c.runfunc(name)
  assert c.m[0xffff]==mask and c.m[0xff0f]==4,(name,mask)
  assert (c.rombank,c.bank,c.wbank,c.vbank)==(1,0,1,0)
print('PASS: LCD row writes preserve caller IE, pending IF and mapper state.')
