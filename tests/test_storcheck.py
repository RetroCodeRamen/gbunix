"""Test the real cartridge image, then inject mirrored SRAM in the CPU harness."""
from tools.version import VERSION as _TV, BANNER as _TB
from tools.capture_screenshots import boot_recovery
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tools.capture_screenshots import tiles,wait,tap,type_command,capture
from tests.test import CPU,sym
import shutil
ROOT=Path(__file__).resolve().parent.parent
with TemporaryDirectory() as td:
 p=Path(td)/'test.gbc';shutil.copyfile(ROOT/'dist'/('gbunix-'+_TV+'.gbc'),p)
 g=PyBoy(str(p),window='null',cgb=True,sound_emulated=False)
 try:
  g.set_emulation_speed(0);boot_recovery(g)
  def row(i):return tiles(g)[i*20:(i+1)*20]
  def report():print('\n'.join(row(i).decode('ascii','replace').rstrip() for i in range(18)),flush=True)
  wait(g,lambda:row(0).startswith(_TB.encode()),'boot')
  g.tick(30,False);type_command(g,'storcheck')
  wait(g,lambda:row(0).startswith(b'GB/UNIX SRAM TRACE') and row(17).startswith(b'B: exit'),'storage trace',frames=240000)
  report();assert row(10).startswith(b'RAW PASS');assert row(3).startswith(b'5051525354555657');assert row(4).startswith(b'58595A5B5C5D5E5F');assert row(13).startswith(b'RESTORE: PASS')
  out=ROOT/'docs/screenshots/0.7.4';out.mkdir(parents=True,exist_ok=True)
  capture(g,out,'storcheck-sram',lambda:row(10).startswith(b'RAW PASS'))
  tap(g,'a');wait(g,lambda:row(0).startswith(b'GB/UNIX FS TRACE') and row(17).startswith(b'B: exit'),'FS page')
  report();assert row(1).startswith(b'Inline:  PASS');assert row(2).startswith(b'Pool:    PASS')
  capture(g,out,'storcheck-fs',lambda:row(2).startswith(b'Pool:    PASS'))
  tap(g,'b');wait(g,lambda:row(0).startswith(_TB.encode()),'shell return')
 finally:g.stop(save=False)
print('PASS: real PyBoy normal ROM raw bank tags and full-pool trace, both pages and shell return')
class Mirrored(CPU):
 mask=15
 def write(self,a,v):return super().write(a,v&self.mask if 0x4000<=a<0x6000 else v)
c=Mirrored().boot();c.mask=7;cmd=b'storcheck\0';c.m[0xc020:0xc020+len(cmd)]=cmd
c.push(0xff80);c.pc=sym['execute'];c.until(0x30a5,maxsteps=4000000)
def row(i):return bytes(c.m[0xc100+20*i:0xc100+20*(i+1)])
assert row(10).startswith(b'RAW FAIL'),row(10)
assert row(3).startswith(b'58595A5B5C5D5E5F'),row(3)
assert row(11).startswith(b'BANK: 00  ADDR:BDFF'),row(11)
assert row(12).startswith(b'EXP:50  GOT:58'),row(12)
assert row(13).startswith(b'RESTORE: PASS'),row(13)
assert c.bank==0
print('PASS: mirrored mapper gives exact bank 00/address BDFF/expected 50/actual 58; sampled bytes restored')
