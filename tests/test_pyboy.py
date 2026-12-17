"""Optional full-emulator smoke test (PyBoy 2.9.0); no injected commands."""
from tools.capture_screenshots import boot_recovery
from pathlib import Path
import shutil,tempfile
from pyboy import PyBoy
P=Path(__file__).resolve().parent.parent
KEYS='qwertyuiopasdfghjkl zxcvbnm.,/1234567890'
def tiles(g):
 return b''.join(bytes(g.memory[0,0x9800+32*y:0x9800+32*y+20]) for y in range(18))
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
 shutil.copyfile(P/'dist'/'gbunix-0.6.5.6.gbc',rom)
 shutil.copyfile(P/'dist'/'gbunix-0.6.5.6-demo.sav',str(rom)+'.ram')
 g=PyBoy(str(rom),window='null',cgb=True,sound_emulated=False)
 try:
  g.set_emulation_speed(0);boot_recovery(g)
  wait(g,lambda:tiles(g).startswith(b'GB/UNIX 0.6.5.6'),'boot')
  g.tick(30,False)
  type_command(g,'cat /proc/meminfo');wait(g,lambda:shell_has(g,'Blocks: 00240') and shell_has(g,'WRAM: 32 KiB'),'live memory')
  g.tick(30,False)
  type_command(g,'ls /dev');wait(g,lambda:shell_has(g,'null') and shell_has(g,'zero'),'devices')
  g.tick(30,False)
  type_command(g,'cat /dev/zero');wait(g,lambda:shell_has(g,'Infinite device.'),'bounded shell device read')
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
  assert tiles(g).startswith(b'GB/UNIX 0.6.5.6')
  g.tick(30,False)
  type_command(g,'procdemo');wait(g,lambda:shell_has(g,'P1: peer exit 7'),'two-task cooperative scheduler')
  assert shell_has(g,'P2: start') and shell_has(g,'P1: reply 43') and shell_has(g,'P2: exit')
  g.tick(30,False)
  type_command(g,'gbtop');wait(g,lambda:tiles(g).startswith(b'GBTOP 0.6'),'gbtop')
  def row(y):return tiles(g)[20*y:20*y+20]
  wait(g,lambda:all(row(y)[3:4] in (b'S',b'L') and row(y)[11:12]==b'1' for y in (7,8,9)) and row(6)[13:14]==b'1','three live workers')
  assert row(2).startswith(b'SRM ') and 0<=int(row(2)[4:7])<=100
  assert row(3).startswith(b'RAM 7/8')
  def attr(y):
   return bytes(g.memory[1,0x9800+32*y:0x9800+32*y+20])
  wait(g,lambda:attr(0)==bytes([1])*20 and attr(7)[:3]==bytes([2])*3 and attr(7)[4:]==bytes([2])*16,'CGB header and selected row palettes')
  def ticks():return [int.from_bytes(bytes(g.memory[a:a+2]),'little') for a in (0xc6f6,0xc6f8,0xc6fa,0xc6fc,0xc9a4)]
  def dispatches():return [int.from_bytes(bytes(g.memory[a:a+2]),'little') for a in (0xc692,0xc694,0xc6e8,0xc6f2)]
  before=ticks();db=dispatches();g.tick(360,False);after=ticks()
  assert all(a>b for a,b in zip(dispatches(),db))
  assert after[0]>before[0] and after[4]>before[4] and all(a>=b for a,b in zip(after,before)),(before,after)
  delta=sum(a-b for a,b in zip(after,before))
  # 360 LCD frames ~6 s: 64 Hz timer, allowing scheduler overhead.
  assert 260<=delta<=440,delta
  assert row(1).startswith(b'CPU ') and row(6)[15:20]==b'gbtop' and row(7)[15:20]==b'topwo'
  pct=int(row(2)[4:7]);filled=sum(pct>=5+10*i for i in range(10))
  wait(g,lambda:attr(2)[9:19]==bytes([3])*filled+bytes([6])*(10-filled),'measured per-cell storage bar')
  def hold(key):
   g.button_press(key);g.tick(80,False);g.button_release(key);g.tick(80,False)
  hold('start');wait(g,lambda:row(5).startswith(b'PID S TICKS'),'tick view')
  hold('start');wait(g,lambda:row(5).startswith(b'PID S TURNS'),'dispatch view')
  before=int(row(7)[5:10]);g.tick(120,False);assert int(row(7)[5:10])>before
  hold('start');wait(g,lambda:row(5).startswith(b'PID S   %'),'active share view')
  hold('left');wait(g,lambda:row(4).startswith(b'Sort: CPU'),'CPU sort')
  def sorted_rows():
   try:
    vals=[int(row(y)[6:9]) for y in range(6,10)]
    return vals==sorted(vals,reverse=True) and sum(row(y).startswith(b'>2') for y in range(6,10))==1
   except ValueError:return False
  wait(g,sorted_rows,'sort descending and retain selected PID')
  hold('right');wait(g,lambda:row(12).startswith(b'topworker') and row(13).startswith(b'Ticks:'),'process details')
  hold('right');hold('left');wait(g,lambda:row(4).startswith(b'Sort: PID') and row(7).startswith(b'>2'),'PID order restored')
  assert row(10).startswith(b'Idle ') and 0<=int(row(10)[5:8])<=100
  hold('up');assert row(6).startswith(b'>1') and row(7).startswith(b' 2')
  wait(g,lambda:attr(6)[:3]==bytes([2])*3 and attr(6)[4:]==bytes([2])*16 and attr(7)[:3]==bytes(3) and attr(7)[4:]==bytes(16),'selection palette')
  hold('select');assert b'Kill worker?' not in row(11)
  hold('down');hold('down');wait(g,lambda:row(8).startswith(b'>3'),'select PID3')
  hold('select');wait(g,lambda:b'Kill worker?' in row(11),'kill confirmation')
  wait(g,lambda:attr(11)==bytes([5])*20,'red confirmation palette')
  hold('a');wait(g,lambda:row(8)[3:4]==b'X' and b'Worker exit: 143' in row(11),'PID3 killed')
  assert row(8)[11:14]==b'0 0'
  before=ticks();db=dispatches();g.tick(180,False);after=ticks()
  da=dispatches();assert da[2]==db[2] and all(da[i]>db[i] for i in (0,1,3))
  assert after[2]==before[2] and all(after[i]>before[i] for i in (0,4)) and all(after[i]>=before[i] for i in (1,3)),(before,after)
  hold('b');wait(g,lambda:shell_has(g,'Monitor closed.'),'gbtop returned to shell')
  wait(g,lambda:attr(0)==bytes(20) and attr(11)==bytes(20),'shell palette restored')
  assert g.memory[0xffff]&4==0 and g.memory[0xff07]&4==0
  g.tick(30,False)
  type_command(g,'gbtop /usr/bin/sdhello');wait(g,lambda:tiles(g).startswith(b'GBTOP 0.6'),'gbtop custom app')
  wait(g,lambda:row(7)[3:4]==b'X' and b'Worker exit: 000' in row(11),'custom executable exited')
  assert row(7)[15:20]==b'sdhel'
  hold('b');wait(g,lambda:shell_has(g,'Monitor closed.'),'custom monitor return')
  g.tick(30,False)
  type_command(g,'bg /usr/bin/topworker');wait(g,lambda:shell_has(g,'Started PID 2'),'background worker 2')
  g.tick(30,False)
  type_command(g,'bg /usr/bin/topworker');wait(g,lambda:shell_has(g,'Started PID 3'),'background worker 3')
  g.tick(30,False);db=dispatches()
  type_command(g,'ps');wait(g,lambda:shell_has(g,'PID S NAME') and shell_has(g,'topworker'),'live process table')
  g.tick(30,False)
  type_command(g,'cat /proc/2/status');wait(g,lambda:shell_has(g,'Name: topworker') and shell_has(g,'Turns:'),'live status file')
  g.tick(30,False)
  type_command(g,'jobs');wait(g,lambda:shell_has(g,'PID S NAME') and shell_has(g,'topworker'),'jobs table')
  g.tick(30,False)
  type_command(g,'echo shell alive');wait(g,lambda:shell_has(g,'shell alive'),'shell while jobs run')
  g.tick(30,False);da=dispatches();assert da[1]>db[1] and da[2]>db[2]
  type_command(g,'sdhello');wait(g,lambda:shell_has(g,'Hello from SDCC!'),'foreground app with jobs')
  g.tick(30,False)
  type_command(g,'gbtop');wait(g,lambda:tiles(g).startswith(b'GBTOP 0.6'),'attached gbtop')
  wait(g,lambda:row(7)[15:20]==b'topwo' and row(8)[15:20]==b'topwo' and row(7)[11:12]==b'1' and row(8)[11:12]==b'1','existing jobs visible')
  assert row(9)[3:4]==b'X' and not row(9)[15:20].strip()
  db=dispatches();g.tick(240,False);da=dispatches();assert da[1]>db[1] and da[2]>db[2] and da[3]==0
  hold('b');wait(g,lambda:shell_has(g,'Monitor closed.'),'detach monitor')
  g.tick(60,False);assert g.memory[0xc6d0]==1 and g.memory[0xc686]!=0 and g.memory[0xc6e2]!=0
  db=dispatches();g.tick(180,False);da=dispatches();assert da[1]>db[1] and da[2]>db[2]
  type_command(g,'kill 2');wait(g,lambda:shell_has(g,'Job terminated.'),'shell kill')
  assert g.memory[0xc686]==0 and g.memory[0xc6e2]!=0
  g.tick(30,False)
  type_command(g,'bgstop');wait(g,lambda:shell_has(g,'Background stopped.'),'stop scheduler')
  assert g.memory[0xc6d0]==0 and g.memory[0xff07]&4==0
  g.tick(30,False)
  type_command(g,'sdstream');wait(g,lambda:shell_has(g,'SDCC stream OK'),'linked streams')
  g.tick(30,False)
  type_command(g,'sdfmt');wait(g,lambda:shell_has(g,'C -32768 65535 BEEF'),'variadic formatting')
  g.tick(30,False)
  type_command(g,'edit note');wait(g,lambda:tiles(g).startswith(b'GB/UNIX EDIT'),'editor')
  tap(g,'a');wait(g,lambda:tiles(g)[40]==ord('a'),'insert a')
  tap(g,'up');wait(g,lambda:tiles(g)[28]==(ord('b')|128),'select b')
  tap(g,'a');wait(g,lambda:tiles(g)[41]==ord('b'),'insert b')
  tap(g,'start');wait(g,lambda:shell_has(g,'Saved.'),'save editor document')
  g.tick(30,False)
  type_command(g,'cat note');wait(g,lambda:shell_has(g,'ab'),'editor document')
  g.tick(30,False)
  type_command(g,'write emutest hello');wait(g,lambda:shell_has(g,'Saved.'),'file write')
  g.tick(30,False)
  type_command(g,'cat emutest');wait(g,lambda:shell_has(g,'hello'),'file read')
 finally:g.stop(save=True)
 # A fresh emulator process must recover the actual battery save.
 g=PyBoy(str(rom),window='null',cgb=True,sound_emulated=False)
 try:
  g.set_emulation_speed(0);boot_recovery(g);wait(g,lambda:tiles(g).startswith(b'GB/UNIX 0.6.5.6'),'reboot')
  g.tick(30,False);type_command(g,'cat emutest');wait(g,lambda:shell_has(g,'hello'),'persisted file')
  g.tick(30,False);type_command(g,'cat note');wait(g,lambda:shell_has(g,'ab'),'persisted editor file')
 finally:g.stop(save=False)
print('PASS: PyBoy CGB boot, joypad shell, SDCC hello/data/wc/copy/cmp, full-screen menu, cooperative scheduler and IPC, four-task GBTop, timed sleep, measured idle ticks, active share view, per-cell CGB bars, CPU sort, process details, selective kill and custom app, persistent shell jobs and GBTop attachment, linked streams and formatting, editor, SRAM file write/read and persisted reboot.')
