"""Real CGB boots: persistent config, power cycle after ready, failure and manual recovery."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tools.capture_screenshots import tiles,wait,type_command,shell_has,boot_recovery
from tools.save_tool import import_file,inspect
from tests.test import CPU
from tests.proctable_view import pyboy_table
import shutil
ROOT=Path(__file__).resolve().parents[1]
def open_game(f):
 g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
 g.set_emulation_speed(0);return g
def ready(g):
 wait(g,lambda:g.memory[0xc9de]==1 and g.memory[0xc9da]==2 and tiles(g).startswith(b'G-Shell'),'boot ready')
 # Only the session root (PID 1) is held once the shell is ready.
 t=pyboy_table(g)
 assert t.group_active() and t.descriptors()==[0] and t.pid(0)==1 and t.current()==0,t.descriptors()
 assert g.memory[0xa004]==0
with TemporaryDirectory() as td:
 for profile in ('','-32k'):
  f=Path(td)/('cart'+profile+'.gbc');shutil.copyfile(ROOT/'dist'/('gbunix-'+_TV+profile+'.gbc'),f)
  g=open_game(f)
  try:ready(g)
  finally:g.stop(save=True)
  g=open_game(f)
  try:
   ready(g)
   g.tick(30,False);type_command(g,'exit')
   wait(g,lambda:g.memory[0xc9da]==7 and tiles(g).startswith(_TB.encode()),'exit to ROM')
   g.tick(30,False);type_command(g,'write /etc/init.conf shell=recovery')
   wait(g,lambda:shell_has(g,'Saved.'),'configure recovery')
  finally:g.stop(save=True)
  g=open_game(f)
  try:
   wait(g,lambda:g.memory[0xc9da]==4 and tiles(g).startswith(b'Recovery'),'configured recovery')
   g.tick(30,False);type_command(g,'restore yes')
   wait(g,lambda:shell_has(g,'Factory boot set.'),'native repair')
   g.tick(30,False);type_command(g,'exit')
   wait(g,lambda:tiles(g).startswith(_TB.encode()),'exit to repair monitor')
   g.tick(30,False);type_command(g,'rm /etc/init.conf')
   wait(g,lambda:shell_has(g,'Removed.'),'restore default')
   g.tick(30,False);type_command(g,'cd /etc')
   wait(g,lambda:shell_has(g,'/etc'),'change config directory')
   g.tick(30,False);type_command(g,'write init.conf shell=/usr/bin/nope')
   wait(g,lambda:shell_has(g,'Saved.'),'missing shell configured')
  finally:g.stop(save=True)
  g=open_game(f)
  try:
   wait(g,lambda:g.memory[0xc9da]==6 and tiles(g).startswith(b'Recovery'),'missing shell recovery')
   g.tick(30,False);type_command(g,'rm /etc/init.conf')
   wait(g,lambda:shell_has(g,'Removed'),'repair config')
  finally:g.stop(save=True)
  g=open_game(f)
  try:
   boot_recovery(g);assert g.memory[0xc9da]==3
   g.tick(30,False);type_command(g,'gsh')
   wait(g,lambda:tiles(g).startswith(b'G-Shell') and shell_has(g,'G-Shell ready.'),'manual native launch')
  finally:g.stop(save=False)
  assert not inspect(Path(str(f)+'.ram').read_bytes())[2]
  print('PASS: PyBoy',profile or '128 KiB','auto boot, ready power cycle, persistent config, missing shell fallback, manual recovery and relaunch.',flush=True)
