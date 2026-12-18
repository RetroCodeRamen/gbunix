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
 shutil.copyfile(P/'dist'/'gbunix-0.6.5.8.1.gbc',rom)
 shutil.copyfile(P/'dist'/'gbunix-0.6.5.8.1-demo.sav',str(rom)+'.ram')
 g=PyBoy(str(rom),window='null',cgb=True,sound_emulated=False)
 try:
  g.set_emulation_speed(0);boot_recovery(g)
  wait(g,lambda:tiles(g).startswith(b'GB/UNIX 0.6.5.8.1'),'boot')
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
  assert tiles(g).startswith(b'GB/UNIX 0.6.5.8.1')
  g.tick(30,False)
  type_command(g,'procdemo');wait(g,lambda:shell_has(g,'P1: peer exit 7'),'two-task cooperative scheduler')
  assert shell_has(g,'P2: start') and shell_has(g,'P1: reply 43') and shell_has(g,'P2: exit')
  g.tick(30,False)
  type_command(g,'gbtop');wait(g,lambda:tiles(g).startswith(b'GBTOP  LIVE TASKS'),'gbtop')
  def row(y):return tiles(g)[20*y:20*y+20]
  def attr(y):return bytes(g.memory[1,0x9800+32*y:0x9800+32*y+20])
  def dispatches():return [int.from_bytes(bytes(g.memory[a:a+2]),'little') for a in (0xc692,0xc694,0xc6e8,0xc6f2)]
  def hold(key):
   g.button_press(key);g.tick(80,False);g.button_release(key);g.tick(80,False)
  wait(g,lambda:row(6)[12:17]==b'gbtop' and all(b'free' in row(y) for y in (7,8,9)),'no auto-workers')
  assert row(2).startswith(b'Free KB:16') and row(4).startswith(b'Owner R1----RR')
  hold('start');wait(g,lambda:b'TICK' in row(5),'ticks view')
  hold('start');wait(g,lambda:b'TURN' in row(5),'dispatch view')
  hold('b');wait(g,lambda:shell_has(g,'Monitor closed.'),'gbtop return')
  wait(g,lambda:attr(0)==bytes(20),'palette restored')
  g.tick(30,False)
  type_command(g,'gbtop /usr/bin/sdhello');wait(g,lambda:shell_has(g,'gbtop: no arguments'),'arguments rejected')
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
  type_command(g,'gbtop');wait(g,lambda:tiles(g).startswith(b'GBTOP  LIVE TASKS'),'attached gbtop')
  wait(g,lambda:row(7)[12:20]==b'topworke' and row(8)[12:20]==b'topworke','existing jobs visible')
  assert b'free' in row(9)
  db=dispatches();g.tick(240,False);da=dispatches();assert da[1]>db[1] and da[2]>db[2] and da[3]==0
  hold('down');wait(g,lambda:row(7).startswith(b'>2'),'select existing job')
  hold('select');wait(g,lambda:b'Kill PID?' in row(13),'kill confirmation')
  hold('a');wait(g,lambda:b'free' in row(7) and b'143' in row(10),'kill authorized peer')
  assert g.memory[0xc686]==0 and g.memory[0xc6e2]!=0
  hold('b');wait(g,lambda:shell_has(g,'Monitor closed.'),'detach monitor')
  g.tick(60,False);assert g.memory[0xc6d0]==1 and g.memory[0xc686]==0 and g.memory[0xc6e2]!=0
  db=dispatches();g.tick(180,False);da=dispatches();assert da[1]==db[1] and da[2]>db[2]
  type_command(g,'kill 3');wait(g,lambda:shell_has(g,'Job terminated.'),'shell kill')
  assert g.memory[0xc686]==0 and g.memory[0xc6e2]==0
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
  g.set_emulation_speed(0);boot_recovery(g);wait(g,lambda:tiles(g).startswith(b'GB/UNIX 0.6.5.8.1'),'reboot')
  g.tick(30,False);type_command(g,'cat emutest');wait(g,lambda:shell_has(g,'hello'),'persisted file')
  g.tick(30,False);type_command(g,'cat note');wait(g,lambda:shell_has(g,'ab'),'persisted editor file')
 finally:g.stop(save=False)
print('PASS: PyBoy recovery, native apps, standalone and attached live monitor, authorized kill, background jobs, editor and persisted reboot.')
