#!/usr/bin/env python3
"""Small instruction-level harness for this ROM, not a complete Game Boy emulator.
Models CPU flags, stack, WRAM, cartridge SRAM enable and basic LCD/joypad registers.
"""
from pathlib import Path
P=Path(__file__).resolve().parent
rom=(P/'gbunix-alpha.gbc').read_bytes()
sym={name:int(addr,16) for addr,name in (l.split() for l in (P/'symbols.txt').read_text().splitlines())}
class CPU:
 def __init__(self,sram=None):
  self.m=bytearray(65536); self.m[:len(rom)]=rom; self.r=[0]*8; self.z=self.n=self.h=self.c=0; self.pc=0x100; self.sp=0xfffe; self.sram=sram if sram is not None else bytearray(8192); self.enabled=False; self.buttons=0; self.joyselect=0x30; self.ly=0
 def read(self,a):
  a&=65535
  if 0xa000<=a<0xc000:return self.sram[a-0xa000] if self.enabled else 255
  if a==0xff00:
   b=0 if self.joyselect==0x30 else (self.buttons&15 if self.joyselect==0x20 else self.buttons>>4)
   return 0xc0|self.joyselect|((~b)&15)
  if a==0xff44:self.ly=(self.ly+1)%154;return self.ly
  return self.m[a]
 def write(self,a,v):
  a&=65535;v&=255
  if a<0x2000:self.enabled=(v&15)==10;return
  if a<0x8000:return
  if 0xa000<=a<0xc000:
   if self.enabled:self.sram[a-0xa000]=v
   return
  if a==0xff00:self.joyselect=v&0x30;return
  self.m[a]=v
 def pair(self,i):return self.sp if i==3 else self.r[i*2]*256+self.r[i*2+1]
 def setpair(self,i,v):
  v&=65535
  if i==3:self.sp=v
  else:self.r[i*2]=v>>8;self.r[i*2+1]=v&255
 def rg(self,i):return self.read(self.pair(2)) if i==6 else self.r[i]
 def rs(self,i,v):
  if i==6:self.write(self.pair(2),v)
  else:self.r[i]=v&255
 def fetch(self):v=self.read(self.pc);self.pc=(self.pc+1)&65535;return v
 def word(self):l=self.fetch();return l|self.fetch()<<8
 def push(self,v):self.sp=(self.sp-1)&65535;self.write(self.sp,v>>8);self.sp=(self.sp-1)&65535;self.write(self.sp,v)
 def pop(self):v=self.read(self.sp);self.sp=(self.sp+1)&65535;v|=self.read(self.sp)<<8;self.sp=(self.sp+1)&65535;return v
 def alu(self,k,v):
  a=self.r[7]; c=self.c if k in (1,3) else 0
  if k in (0,1):w=a+v+c;self.n=0;self.h=(a&15)+(v&15)+c>15;self.c=w>255
  elif k in (2,3,7):w=a-v-c;self.n=1;self.h=(a&15)<(v&15)+c;self.c=w<0
  elif k==4:w=a&v;self.n=0;self.h=1;self.c=0
  elif k==5:w=a^v;self.n=self.h=self.c=0
  elif k==6:w=a|v;self.n=self.h=self.c=0
  self.z=(w&255)==0
  if k!=7:self.r[7]=w&255
 def step(self):
  at=self.pc;o=self.fetch()
  if o in (0,0xf3):return
  if 0x40<=o<0x80 and o!=0x76:self.rs((o>>3)&7,self.rg(o&7));return
  if 0x80<=o<0xc0:self.alu((o>>3)&7,self.rg(o&7));return
  if o&0xc7==6:self.rs((o>>3)&7,self.fetch());return
  if o&0xc7 in (4,5):
   i=(o>>3)&7;v=self.rg(i);d=1 if o&7==4 else -1;w=(v+d)&255;self.rs(i,w);self.z=w==0;self.n=d<0;self.h=(v&15)==(15 if d==1 else 0);return
  if o&0xcf==1:self.setpair((o>>4)&3,self.word());return
  if o&0xcf in (3,11):i=(o>>4)&3;self.setpair(i,self.pair(i)+(1 if o&15==3 else -1));return
  if o&0xcf==9:
   a=self.pair(2);b=self.pair((o>>4)&3);self.n=0;self.h=(a&4095)+(b&4095)>4095;self.c=a+b>65535;self.setpair(2,a+b);return
  if o in (0x12,0x1a):
   if o==0x12:self.write(self.pair(1),self.r[7])
   else:self.r[7]=self.read(self.pair(1))
   return
  if o in (0x22,0x2a):
   a=self.pair(2)
   if o==0x22:self.write(a,self.r[7])
   else:self.r[7]=self.read(a)
   self.setpair(2,a+1);return
  if o==0x2f:self.r[7]^=255;self.n=self.h=1;return
  if o in (0xea,0xfa,0xe0,0xf0):
   a=self.word() if o in (0xea,0xfa) else 0xff00+self.fetch()
   if o in (0xea,0xe0):self.write(a,self.r[7])
   else:self.r[7]=self.read(a)
   return
  if o in (0xc3,0xc2,0xca,0xd2,0xda):
   a=self.word()
   if o==0xc3 or {0xc2:not self.z,0xca:self.z,0xd2:not self.c,0xda:self.c}.get(o):self.pc=a
   return
  if o==0xcd:a=self.word();self.push(self.pc);self.pc=a;return
  if o==0xc9:self.pc=self.pop();return
  if o&0xcf in (0xc1,0xc5):
   i=(o>>4)&3
   assert i!=3
   if o&15==5:self.push(self.pair(i))
   else:self.setpair(i,self.pop())
   return
  if o&0xc7==0xc6:self.alu((o>>3)&7,self.fetch());return
  if o==0xcb:
   x=self.fetch();assert x==0x37,hex(x);a=self.r[7];self.r[7]=((a<<4)|(a>>4))&255;self.z=self.r[7]==0;self.n=self.h=self.c=0;return
  raise AssertionError(f'Unknown opcode {o:02x} at {at:04x}')
 def until(self,addr,maxsteps=500000):
  for _ in range(maxsteps):
   if self.pc==addr:return
   self.step()
  raise AssertionError(f'timeout at {self.pc:04x}, target {addr:04x}')
 def boot(self):self.until(sym['main']);return self
 def runfunc(self,n):self.push(0xff80);self.pc=sym[n];self.until(0xff80)
 def text(self):return '\n'.join(''.join(chr(x) if 32<=x<127 else ' ' for x in self.m[0xc100+i*20:0xc100+(i+1)*20]).rstrip() for i in range(2,9)).strip()
 def command(self,s):
  b=s.encode();assert len(b)<=37;self.m[0xc020:0xc020+len(b)+1]=b+b'\0';self.runfunc('execute');return self.text()
 def press(self,b):
  self.ly=0;self.buttons=b;self.pc=sym['main'];self.step();self.until(sym['main']);self.ly=0;self.buttons=0;self.step();self.until(sym['main'])

def check():
 assert len(rom)==32768 and rom[0x147]==0x1b and rom[0x149]==2
 assert ((sum(rom[0x134:0x14e])+25)&255)==0
 assert (sum(rom[:0x14e])+sum(rom[0x150:]))&65535==int.from_bytes(rom[0x14e:0x150],'big')
 c=CPU().boot();assert 'GB/UNIX ready.' in c.text();assert c.sram[:4]==b'GBU\1';assert c.m[0x9800:0x9811]==b'GB/UNIX  ALPHA 0.'
 # Keyboard, all directions, mode changes, delete and clear chord.
 c.press(16);assert c.m[0xc020]==ord('q');c.press(1);c.press(16);assert c.m[0xc020:0xc022]==b'qw';c.press(32);assert c.m[0xc020:0xc022]==b'q\0';c.press(64);c.press(16);assert c.m[0xc020:0xc022]==b'qW';c.press(96);assert c.m[0xc000]==0
 c.press(4);assert c.m[0xc001]==31;c.press(8);assert c.m[0xc001]==1;c.press(2);assert c.m[0xc001]==0;c.press(128);assert 'write NAME TEXT' in c.text()
 checks=[('ls','(empty)'),('pwd','/home'),('echo Hello world','Hello world'),('write notes hello world','Saved.'),('cat notes','hello world'),('ls','notes'),('stat','1/4 file slots used.'),('write notes changed','Saved.'),('cat notes','changed'),('touch a','Saved.'),('touch b','Saved.'),('touch c','Saved.'),('touch d','File slots full.'),('rm b','Removed.'),('touch d','Saved.'),('write abcdefghijkl x','Name: 1-11 chars.'),('write a/b x','Name: 1-11 chars.'),('bogus','Unknown command.'),('mem','CGB WRAM: 32 KiB'),('ver','GB/UNIX alpha 0.1'),('clear','')]
 for cmd,expect in checks:
  got=c.command(cmd);assert expect in got,(cmd,expect,got)
 # Execute a real command via the joypad path, not direct command injection.
 k=CPU().boot(); keyboard='qwertyuiopasdfghjkl zxcvbnm.,/1234567890'
 for ch in 'write a hi':
  target=keyboard.index(ch)
  while k.m[0xc001]!=target:k.press(1)
  k.press(16)
 k.press(128);assert k.text()=='Saved.';assert k.command('cat a')=='hi'
 assert k.command('touch a')=='Saved.';assert k.command('cat a')=='hi'
 assert k.command('write demo echo hi;echo bye')=='Saved.';assert k.command('run demo')=='hi\nbye'
 assert k.command('write loop run loop')=='Saved.';assert k.command('run loop')=='Nested run blocked.'
 c2=CPU(c.sram).boot();assert c2.command('cat notes')=='changed';assert 'notes' in c2.command('ls');assert c2.command('rm notes')=='Removed.';assert c2.command('cat notes')=='File not found.'
 print(f'PASS: ROM header/checksums, boot, VRAM banner, D-pad/keyboard, {len(checks)} shell cases, end-to-end joypad file creation, touch preservation, script execution and recursion guard, SRAM reboot persistence.')
 return c2
if __name__=='__main__':check()
