"""Test the actual explicit 32 KiB cartridge header and complete 48-block pool."""
from tools.version import VERSION as _TV, BANNER as _TB
from tools.capture_screenshots import boot_recovery
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tools.capture_screenshots import tiles,wait,type_command,tap,shell_has
from tools.save_tool import inspect,capacity
import shutil
ROOT=Path(__file__).resolve().parent.parent
with TemporaryDirectory() as td:
 p=Path(td)/'small.gbc';shutil.copyfile(ROOT/'dist'/('gbunix-'+_TV+'-32k.gbc'),p)
 g=PyBoy(str(p),window='null',cgb=True,sound_emulated=False)
 try:
  g.set_emulation_speed(0);boot_recovery(g)
  def row(i):return tiles(g)[i*20:(i+1)*20]
  wait(g,lambda:row(0).startswith(_TB.encode()),'boot')
  assert g.memory[0xcb7e]==49 and g.memory[0xcb7f]==4
  g.tick(30,False);type_command(g,'df');wait(g,lambda:shell_has(g,'0/48'),'df')
  g.tick(30,False);type_command(g,'storcheck')
  wait(g,lambda:row(0).startswith(b'GB/UNIX SRAM TRACE') and row(17).startswith(b'B: exit'),'trace',frames=240000)
  assert row(3).startswith(b'50515253--------') and row(10).startswith(b'RAW PASS')
  tap(g,'a');wait(g,lambda:row(0).startswith(b'GB/UNIX FS TRACE') and row(17).startswith(b'B: exit'),'filesystem report')
  assert row(1).startswith(b'Inline:  PASS') and row(2).startswith(b'Pool:    PASS')
  tap(g,'b');wait(g,lambda:row(0).startswith(_TB.encode()),'shell')
  g.tick(30,False);type_command(g,'write check hello');wait(g,lambda:shell_has(g,'Saved.'),'write')
 finally:g.stop(save=True)
 s=Path(str(p)+'.ram').read_bytes();assert len(s)==32768 and capacity(s)==48 and not inspect(s)[2]
 g=PyBoy(str(p),window='null',cgb=True,sound_emulated=False)
 try:
  g.set_emulation_speed(0);boot_recovery(g);wait(g,lambda:tiles(g).startswith(_TB.encode()),'reboot')
  g.tick(30,False);type_command(g,'cat check');wait(g,lambda:shell_has(g,'hello'),'persisted file')
 finally:g.stop(save=False)
print('PASS: 32 KiB header, all 48 blocks, raw and filesystem trace, 32 KiB save and persisted reboot')
