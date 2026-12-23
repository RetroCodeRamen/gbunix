"""Run the actual normal ROM, without a save; launch hwtest from its shell."""
from tools.version import VERSION as _TV, BANNER as _TB
from tools.capture_screenshots import boot_recovery
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
from pyboy import PyBoy
from tools.capture_screenshots import tiles,wait,tap,type_command,capture,shell_has
from tools.save_tool import inspect
ROOT=Path(__file__).resolve().parent.parent
with TemporaryDirectory() as td:
 p=Path(td)/'normal.gbc';shutil.copyfile(ROOT/'dist'/('gbunix-'+_TV+'.gbc'),p)
 g=PyBoy(str(p),window='null',cgb=True,sound_emulated=False)
 try:
  g.set_emulation_speed(0);boot_recovery(g)
  def row(i):return tiles(g)[i*20:(i+1)*20]
  def report():print('\n'.join(row(i).decode('ascii','replace') for i in range(18)),flush=True)
  def run_test(full):
   g.tick(30,False);type_command(g,'hwtest')
   wait(g,lambda:row(0).startswith(b'GB/UNIX HW TEST'),'dashboard',frames=1800)
   for i in range(300):
    g.tick(600,False)
    if row(12)[15:19] in (b'PASS',b'FAIL',b'SKIP'):break
   else:raise AssertionError('disk test timed out')
   report()
   assert all(row(i)[15:19]==b'PASS' for i in range(2,12))
   assert row(12)[15:19]==(b'PASS' if full else b'SKIP')
   tap(g,'a')
   wait(g,lambda:row(16).startswith(b'Press all'),'joypad step')
   for k in ['right','left','up','down','a','b','select','start']:tap(g,k)
   wait(g,lambda:row(16).startswith(b'ALL TESTS PASSED' if full else b'DONE; SOME SKIPPED'),'final')
   assert row(15).startswith(b'PASS 13 FAIL 00' if full else b'PASS 12 FAIL 00')
   assert row(1).startswith(b'F:00 R:00 P:00' if full else b'F:00 R:00 P:FE'),row(1)
   if full:
    out=ROOT/'docs/screenshots/0.7.4';out.mkdir(parents=True,exist_ok=True)
    capture(g,out,'hwtest',lambda:row(16).startswith(b'ALL TESTS PASSED'))
   tap(g,'b');wait(g,lambda:row(0).startswith(_TB.encode()),'return to shell')
  wait(g,lambda:row(0).startswith(_TB.encode()),'normal boot',frames=1800)
  run_test(True)
  # The exact same ROM and save can run a normal app and run diagnostics again.
  g.tick(30,False);type_command(g,'sdhello');wait(g,lambda:shell_has(g,'Hello from SDCC!'),'normal native application')
  run_test(False)
 finally:g.stop(save=True)
 s=Path(str(p)+'.ram').read_bytes()
 files,blocks,errors=inspect(s);assert not errors,errors
 assert len(blocks)==0
print('PASS: normal ROM boots without a supplied save, shell-launched hwtest passes 11 automatic and 2 simulated interactive checks, returns to shell, normal app works, repeat reports existing test files honestly and leaves valid GBUFS.')
