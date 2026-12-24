"""Start+Select returns to actual G-Shell without killing background jobs."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
from tests.test_preemption_pyboy import boot, ROOT, SPIN, LIVE_MARKER
from tests.proctable_view import pyboy_table
from tools.capture_screenshots import tiles, wait, type_command, shell_has
from tools.save_tool import import_file
from kernel.state import TERMINAL_PID, STACK_FAULT, INIT_READY

for suffix in ('','-32k'):
 with TemporaryDirectory() as td:
  rom=Path(td)/'m2e.gbc';shutil.copyfile(ROOT/('dist/gbunix-'+_TV+suffix+'.gbc'),rom)
  g=boot(rom)
  # Save only after readline cleared the live-app marker (INIT_READY).
  try:wait(g,lambda:shell_has(g,'G-Shell ready.') and g.memory[INIT_READY],'format')
  finally:g.stop(save=True)
  ram=Path(str(rom)+'.ram').read_bytes();assert ram[LIVE_MARKER]==0,'live-app marker still set in saved SRAM'
  ram=import_file(bytearray(ram),'spin',SPIN.read_bytes(),117)
  g=boot(rom,bytes(ram));t=pyboy_table(g)
  try:
   wait(g,lambda:shell_has(g,'G-Shell ready.'),'boot')
   def cmd(s):g.tick(30,False);type_command(g,s)
   def line(s):return any(bytes(tiles(g)[20*y:20*y+20]).rstrip(b' \0')==s.encode() for y in range(2,9))
   cmd('spin &');wait(g,lambda:len(t.live())==2 and shell_has(g,'started'),'background spinner')
   bg=next(d for d in t.live() if d!=0);pid=t.pid(bg);ticks=t.ticks(bg)
   cmd('spin');wait(g,lambda:len(t.live())==3 and g.memory[TERMINAL_PID]>1,'foreground spinner')
   fg=g.memory[TERMINAL_PID]-1;assert fg!=bg
   g.button_press('start');g.button_press('select');g.tick(30,False);g.button_release('start');g.button_release('select')
   wait(g,lambda:g.memory[TERMINAL_PID]==1 and len(t.live())==2,'foreground interrupt')
   assert t.pid(bg)==pid and t.ticks(bg)>ticks and g.memory[STACK_FAULT]==0
   cmd('status');wait(g,lambda:line('130'),'status 130')
   cmd('echo survived');wait(g,lambda:line('survived'),'shell usable')
   assert t.pid(bg)==pid and bg in t.live()
   print('PASS',suffix or '128k','foreground status 130, shell responsive and unrelated spinner alive',flush=True)
  finally:g.stop(save=False)
