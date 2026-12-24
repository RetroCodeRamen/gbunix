"""Actual joypad chord recall/edit, draft restore and scrollback under PyBoy."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
from pyboy import PyBoy
from tools.capture_screenshots import tiles,wait,type_command,tap,shell_has
ROOT=Path(__file__).resolve().parents[1]
def chord(g,a,b):
 g.button_press(a);g.button_press(b);g.tick(8,False);g.button_release(a);g.button_release(b);g.tick(20,False)
def line(g):
 return bytes(g.memory[0xc020:0xc020+g.memory[0xc000]]) if g.memory[0xc000] else b""
with TemporaryDirectory() as td:
 f=Path(td)/'shell.gbc';shutil.copyfile(ROOT/('dist/gbunix-'+_TV+'.gbc'),f)
 g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
 try:
  g.set_emulation_speed(0);wait(g,lambda:g.memory[0xc9de]==1 and tiles(g).startswith(b'G-Shell'),'boot')
  g.tick(30,False);type_command(g,'echo alpha');wait(g,lambda:shell_has(g,'alpha'),'alpha')
  g.tick(30,False);type_command(g,'echo beta');wait(g,lambda:shell_has(g,'beta'),'beta')
  g.tick(30,False);assert shell_has(g,'alpha') and shell_has(g,'beta')
  chord(g,'select','up');assert line(g)==b'echo beta'
  chord(g,'select','up');assert line(g)==b'echo alpha'
  chord(g,'select','down');assert line(g)==b'echo beta'
  chord(g,'select','down');assert line(g)==b''
  tap(g,'a');draft=line(g);assert len(draft)==1
  chord(g,'select','up');assert line(g)==b'echo beta'
  chord(g,'select','down');assert line(g)==draft
  chord(g,'select','up');tap(g,'b');assert line(g)==b'echo bet'
  tap(g,'start');wait(g,lambda:g.memory[0xc9e2]==3 and line(g)==b'','edited history')
  g.tick(30,False);assert shell_has(g,'> echo bet')
  before=g.memory[0xc01e];assert before>0
  chord(g,'b','up');assert g.memory[0xc01e]==before-1 and line(g)==b''
  chord(g,'b','down');assert g.memory[0xc01e]==before
  # Overflow through normal typed commands and retain latest entries.
  for i in range(17):
   type_command(g,'echo z');g.tick(30,False)
  assert g.memory[0xc9df]>0 and g.memory[0xc01d]==32
  type_command(g,'clear');g.tick(30,False);assert not any(x!=32 for x in g.memory[0xc400:0xc680])
  assert g.memory[0xc9e2]==21
  chord(g,'select','up');assert line(g)==b'clear'
  for _ in range(5):tap(g,'b')
  assert line(g)==b''
  type_command(g,'exit');wait(g,lambda:tiles(g).startswith((_TB.encode(),b'GB/UNIX')),'recovery')
  assert not g.memory[0xc9e0]
 finally:g.stop(save=False)
print('PASS: PyBoy persistent terminal, scroll chords, history recall, draft, edit and submit, circular eviction, clear preserves history, recovery.')
