"""Optional full-emulator smoke test (PyBoy 2.9.0); no injected commands."""
from pathlib import Path
import shutil,tempfile
from pyboy import PyBoy
P=Path(__file__).resolve().parent
KEYS='qwertyuiopasdfghjkl zxcvbnm.,/1234567890'
def tiles(g):
 return b''.join(bytes(g.memory[0x9800+32*y:0x9800+32*y+20]) for y in range(18))
def wait(g,predicate,description,frames=1200):
 for _ in range(frames//5):
  g.tick(5,False)
  if predicate():return
 raise AssertionError(description+': '+repr(tiles(g)))
def tap(g,name):
 g.button(name,8);g.tick(20,False)
def type_command(g,text):
 assert g.memory[0xc000]==0
 for ch in text:
  target=KEYS.index(ch)
  for _ in range(40):
   cur=g.memory[0xc001]
   if cur==target:break
   # Right/left wrap across all 40 positions; choose shortest path.
   tap(g,'right' if (target-cur)%40<=20 else 'left')
  else:raise AssertionError('cursor never reached '+ch)
  tap(g,'a')
 assert bytes(g.memory[0xc020:0xc020+len(text)])==text.encode()
 tap(g,'start')
def shell_has(g,text):
 return text.encode() in tiles(g)[40:180]
with tempfile.TemporaryDirectory() as td:
 rom=Path(td)/'test.gbc'
 shutil.copyfile(P/'gbunix-0.4.5.gbc',rom)
 shutil.copyfile(P/'gbunix-0.4.5-demo.sav',str(rom)+'.ram')
 g=PyBoy(str(rom),window='null',cgb=True,sound_emulated=False)
 try:
  g.set_emulation_speed(0)
  wait(g,lambda:tiles(g).startswith(b'GB/UNIX ALPHA 0.4.5'),'boot')
  g.tick(30,False)
  type_command(g,'sdhello');wait(g,lambda:shell_has(g,'Hello from SDCC!'),'SDCC hello')
  g.tick(30,False)
  type_command(g,'sddata');wait(g,lambda:shell_has(g,'Z'),'SDCC initialized data')
  g.tick(30,False)
  type_command(g,'sdwc sample.txt');wait(g,lambda:shell_has(g,'4 8 45'),'SDCC wc')
  g.tick(30,False)
  type_command(g,'sdcp sample.txt cp.txt');wait(g,lambda:shell_has(g,'Copied.'),'SDCC copy')
  g.tick(30,False)
  type_command(g,'sdcmp sample.txt cp.txt');wait(g,lambda:shell_has(g,'Files are identical'),'SDCC cmp')
  g.tick(30,False)
  type_command(g,'termdemo');wait(g,lambda:tiles(g).startswith(b'GB/UNIX MENU'),'menu')
  assert tiles(g)[41:46]==bytes(x|128 for x in b'Hello')
  tap(g,'down');wait(g,lambda:tiles(g)[81:85]==bytes(x|128 for x in b'Exit'),'menu selection')
  tap(g,'a');wait(g,lambda:shell_has(g,'Menu closed.'),'menu exit')
  assert tiles(g).startswith(b'GB/UNIX ALPHA 0.4.5')
  g.tick(30,False)
  type_command(g,'write emutest hello');wait(g,lambda:shell_has(g,'Saved.'),'file write')
  g.tick(30,False)
  type_command(g,'cat emutest');wait(g,lambda:shell_has(g,'hello'),'file read')
 finally:g.stop(save=True)
 # A fresh emulator process must recover the actual battery save.
 g=PyBoy(str(rom),window='null',cgb=True,sound_emulated=False)
 try:
  g.set_emulation_speed(0);wait(g,lambda:tiles(g).startswith(b'GB/UNIX ALPHA 0.4.5'),'reboot')
  g.tick(30,False);type_command(g,'cat emutest');wait(g,lambda:shell_has(g,'hello'),'persisted file')
 finally:g.stop(save=False)
print('PASS: PyBoy CGB boot, joypad shell, SDCC hello/data/wc/copy/cmp, full-screen menu, SRAM file write/read and persisted reboot.')
