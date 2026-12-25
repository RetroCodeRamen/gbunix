#!/usr/bin/env python3
"""Small instruction-level harness for this ROM, not a complete Game Boy emulator.
Models CPU flags, stack, WRAM, cartridge SRAM enable and basic LCD/joypad registers.
"""
from tools.version import VERSION as _TV, BANNER as _TB, BOOT_VERSION as _BV
from pathlib import Path
P=Path(__file__).resolve().parent.parent
rom=(P/'dist'/('gbunix-'+_TV+'.gbc')).read_bytes()
sym={name:int(addr,16) for addr,name in (l.split() for l in (P/'dist'/'symbols.txt').read_text().splitlines())}
SPLASH_HOOKS=frozenset(sym[n] for n in ('splash_press','splash_settle') if n in sym)
class CPU:
 def __init__(self,sram=None):
  self.m=bytearray(65536); self.rom=rom; self.m[:32768]=rom[:32768]; self.r=[0]*8; self.z=self.n=self.h=self.c=0; self.pc=0x100; self.sp=0xfffe; self.sram=sram if sram is not None else bytearray(131072); self.sram.extend(bytes(max(0,131072-len(self.sram)))); self.bank=0; self.rombank=1; self.wbank=1; self.wram=[bytearray(4096) for _ in range(8)]; self.ir_input=0; self.ir_writes=[]; self.enabled=False; self.buttons=0; self.joyselect=0x30; self.ly=0; self.vbank=0; self.vram1=bytearray(8192)
 def read(self,a):
  a&=65535
  if 0x4000<=a<0x8000:return self.rom[self.rombank*16384+a-0x4000] if self.rombank!=1 else self.m[a]
  if 0xa000<=a<0xc000:return self.sram[self.bank*8192+a-0xa000] if self.enabled else 255
  if 0xd000<=a<0xe000:return self.wram[self.wbank][a-0xd000]
  if 0x8000<=a<0xa000 and self.vbank:return self.vram1[a-0x8000]
  if a==0xff4f:return 0xfe|self.vbank
  if a==0xff70:return 0xf8|self.wbank
  if a==0xff56:return (self.m[a]&0xc1)| (0 if self.ir_input else 2)
  if a==0xff00:
   b=0 if self.joyselect==0x30 else (self.buttons&15 if self.joyselect==0x20 else self.buttons>>4)
   return 0xc0|self.joyselect|((~b)&15)
  if a==0xff44:self.ly=(self.ly+1)%154;return self.ly
  return self.m[a]
 def write(self,a,v):
  a&=65535;v&=255
  if a<0x2000:self.enabled=(v&15)==10;return
  if a<0x3000:self.rombank=(self.rombank&256)|v;return
  if a<0x4000:self.rombank=(self.rombank&255)|((v&1)<<8);return
  if a<0x6000:self.bank=v&15;return
  if a<0x8000:return
  if 0xa000<=a<0xc000:
   if self.enabled:self.sram[self.bank*8192+a-0xa000]=v
   return
  if 0xd000<=a<0xe000:self.wram[self.wbank][a-0xd000]=v;return
  if a==0xff4f:self.vbank=v&1;return
  if 0x8000<=a<0xa000 and self.vbank:self.vram1[a-0x8000]=v;return
  if a==0xff70:self.wbank=(v&7) or 1;return
  if a==0xff56:self.ir_writes.append(v);self.m[a]=v;return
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
  if o==8:a=self.word();self.write(a,self.sp&255);self.write(a+1,self.sp>>8);return
  if o in (0,0xf3,0xfb):return
  if o==0x76:
   assert self.m[0xffff]&4 and self.m[0xff07]&4
   self.push(self.pc);self.pc=sym["clock_irq"];return
  if o==0x37:self.c=1;self.n=self.h=0;return
  if o==0x3f:self.c=not self.c;self.n=self.h=0;return
  if o in (0xe8,0xf8):
   imm=self.fetch();sp=self.sp;v=(sp+(imm if imm<128 else imm-256))&65535
   self.z=self.n=0;self.h=(sp&15)+(imm&15)>15;self.c=(sp&255)+imm>255
   if o==0xe8:self.sp=v
   else:self.setpair(2,v)
   return
  if o in (0x18,0x20,0x28,0x30,0x38):
   off=self.fetch();off=off if off<128 else off-256
   if o==0x18 or {0x20:not self.z,0x28:self.z,0x30:not self.c,0x38:self.c}.get(o):self.pc=(self.pc+off)&65535
   return
  if o in (0xc0,0xc8,0xd0,0xd8):
   if {0xc0:not self.z,0xc8:self.z,0xd0:not self.c,0xd8:self.c}[o]:self.pc=self.pop()
   return
  if o in (0xc4,0xcc,0xd4,0xdc):
   a=self.word()
   if {0xc4:not self.z,0xcc:self.z,0xd4:not self.c,0xdc:self.c}[o]:self.push(self.pc);self.pc=a
   return
  if o==0xf9:self.sp=self.pair(2);return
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
  if o in (0x22,0x2a,0x32,0x3a):
   a=self.pair(2)
   if o in (0x22,0x32):self.write(a,self.r[7])
   else:self.r[7]=self.read(a)
   self.setpair(2,a+(1 if o in (0x22,0x2a) else -1));return
  if o in (0x07,0x0f,0x17,0x1f):
   v=self.r[7];old=int(self.c)
   if o in (0x07,0x17):self.c=v>>7;w=(v<<1)|(self.c if o==0x07 else old)
   else:self.c=v&1;w=(v>>1)|((self.c if o==0x0f else old)<<7)
   self.r[7]=w&255;self.z=self.n=self.h=0;return
  if o in (0x02,0x0a):
   if o==0x02:self.write(self.pair(0),self.r[7])
   else:self.r[7]=self.read(self.pair(0))
   return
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
  if o in (0xc9,0xd9):self.pc=self.pop();return
  if o==0xe9:self.pc=self.pair(2);return
  if o&0xcf in (0xc1,0xc5):
   i=(o>>4)&3
   if i==3:
    if o&15==5:self.push(self.r[7]*256+(int(self.z)<<7)+(int(self.n)<<6)+(int(self.h)<<5)+(int(self.c)<<4))
    else:
     v=self.pop();self.r[7]=v>>8;self.z=bool(v&128);self.n=bool(v&64);self.h=bool(v&32);self.c=bool(v&16)
   elif o&15==5:self.push(self.pair(i))
   else:self.setpair(i,self.pop())
   return
  if o&0xc7==0xc6:self.alu((o>>3)&7,self.fetch());return
  if o==0xcb:
   x=self.fetch();r=x&7;v=self.rg(r);kind=x>>6;bit=(x>>3)&7
   if kind==1:self.z=not(v&(1<<bit));self.n=0;self.h=1;return
   if kind==2:self.rs(r,v&~(1<<bit));return
   if kind==3:self.rs(r,v|(1<<bit));return
   c=0
   if bit==0:c=v>>7;w=(v<<1)|c
   elif bit==1:c=v&1;w=(v>>1)|(c<<7)
   elif bit==2:c=v>>7;w=(v<<1)|int(self.c)
   elif bit==3:c=v&1;w=(v>>1)|(int(self.c)<<7)
   elif bit==4:c=v>>7;w=v<<1
   elif bit==5:c=v&1;w=(v>>1)|(v&128)
   elif bit==6:w=(v<<4)|(v>>4)
   else:c=v&1;w=v>>1
   w&=255;self.rs(r,w);self.z=w==0;self.n=self.h=0;self.c=c;return
  raise AssertionError(f'Unknown opcode {o:02x} at {at:04x}')
 # TanuX boot splash: like the user, press A once the splash waits for a
 # fresh press, release it when the routine starts checking release. Set
 # splash_user=False to drive the splash joypad states explicitly.
 splash_user=True; splash_passes=0
 def splash_event(self,pc):
  if pc==sym['splash_press'] and not self.buttons&16:self.buttons|=16;self.splash_held=True
  elif pc==sym['splash_settle'] and getattr(self,'splash_held',False):self.buttons&=~16;self.splash_held=False;self.splash_passes+=1
 def until(self,addr,maxsteps=2000000):
  hooks=SPLASH_HOOKS if self.splash_user else ()
  for _ in range(maxsteps):
   pc=self.pc
   if pc==addr:return
   if pc in hooks:self.splash_event(pc)
   self.step()
  raise AssertionError(f'timeout at {self.pc:04x}, target {addr:04x}')
 def boot(self):
  # Legacy kernel tests intentionally enter the ROM recovery environment.
  old=self.buttons;self.buttons|=32;self.until(sym['main']);self.buttons=old;self.m[0xc003]=old;return self
 def runfunc(self,n):self.push(0xff80);self.pc=sym[n];self.until(0xff80)
 def text(self):return '\n'.join(''.join(chr(x) if 32<=x<127 else ' ' for x in self.m[0xc100+i*20:0xc100+(i+1)*20]).rstrip() for i in range(2,9)).strip()
 def command(self,s):
  b=s.encode();assert len(b)<=37;self.m[0xc020:0xc020+len(b)+1]=b+b'\0';self.runfunc('execute');return self.text()
 def press(self,b):
  self.ly=0;self.buttons=b;self.pc=sym['main'];self.step();self.until(sym['main']);self.ly=0;self.buttons=0;self.step();self.until(sym['main'])

def check():
 assert len(rom)==(32768<<rom[0x148]) and rom[0x147]==0x1b and rom[0x149]==4
 assert ((sum(rom[0x134:0x14e])+25)&255)==0
 assert (sum(rom[:0x14e])+sum(rom[0x150:]))&65535==int.from_bytes(rom[0x14e:0x150],'big')
 c=CPU().boot();assert 'GB/UNIX ready.' in c.text();assert c.sram[:4]==b'GBU\x0a';assert c.m[0x9800:0x9800+len(_TB.encode())]==_TB.encode()
 c.press(16);assert c.m[0xc020]==ord('q');c.press(1);c.press(16);assert c.m[0xc020:0xc022]==b'qw';c.press(32);assert c.m[0xc020:0xc022]==b'q\0';c.press(64);c.press(16);assert c.m[0xc020:0xc022]==b'qW';c.press(96);assert c.m[0xc000]==0
 c.press(4);assert c.m[0xc001]==31;c.press(8);assert c.m[0xc001]==1;c.press(2);assert c.m[0xc001]==0;c.press(128);assert 'write PATH TEXT' in c.text()
 cases=[('pwd','/home'),('ls','(empty)'),('ls /','home/'),('mkdir work','Saved.'),('mkdir work','Already exists.'),('cd work','/home/work'),('write a hello','Saved.'),('cat a','hello'),('append a world','Saved.'),('cat a','helloworld'),('touch a','Saved.'),('cat a','helloworld'),('mkdir sub','Saved.'),('cd sub','/home/work/sub'),('cat ../a','helloworld'),('write b hi','Saved.'),('cat /home/work/sub/b','hi'),('cd b','Not a directory.'),('mkdir b/sub','Invalid path/name.'),('cd /','/'),('ls /home/work','a\nsub/'),('rm /home/work','Is a directory.'),('rmdir /home/work','Directory not empty.'),('rmdir /home','Directory busy.'),('rmdir /','Directory busy.'),('rm /home/work/sub/b','Removed.'),('rmdir /home/work/sub','Removed.'),('cd /home/work/./../','/home'),('touch abcdefghijkl','Invalid path/name.'),('touch missing/x','Invalid path/name.'),('cat missing','File not found.'),('write demo echo hi;echo bye','Saved.'),('run demo','hi\nbye'),('write loop run loop','Saved.'),('run loop','Nested run blocked.'),('echo Hello world','Hello world'),('stat','5/112 records used.'),('ver',_TB),('abi','ABI 4: CALL $3000'),('bogus','Unknown command.'),('clear','')]
 for cmd,expected in cases:
  got=c.command(cmd);assert expected in got,(cmd,expected,got)
 assert CPU(c.sram).boot().command('cat /home/work/a')=='helloworld'
 # Joypad end-to-end entry and output.
 k=CPU().boot(); keyboard='qwertyuiopasdfghjkl zxcvbnm.,/1234567890'
 for ch in 'write a hi':
  target=keyboard.index(ch)
  while k.m[0xc001]!=target:k.press(1)
  k.press(16)
 k.press(128);assert k.text()=='Saved.';assert k.command('cat a')=='hi'
 # Filesystem full; scroll all 23 entries; delete and reuse slot.
 f=CPU().boot()
 for i in range(111):assert f.command('touch f'+str(i))=='Saved.'
 assert f.command('stat').startswith('112/112');assert f.command('touch overflow')=='File slots full.'
 f.command('ls');assert 'f0' in f.text()
 for i in range(17):f.press(0x28)
 assert 'f23' in f.text() or 'f22' in f.text();f.press(0x24);assert f.m[0xc01e]==16
 assert f.command('rm f0')=='Removed.';assert f.command('touch reuse')=='Saved.'
 # Call actual fixed ABI entry addresses, not internal labels.
 a=CPU().boot(); base=0xc800; buf=0xc900
 def abi(i, path=None, fd=0, count=0, payload=None):
  if path is not None:a.m[base:base+len(path)+1]=path.encode()+b'\0'
  if payload is not None:a.m[buf:buf+len(payload)]=payload
  a.setpair(2,base if path is not None else buf);a.r[0]=fd;a.r[1]=count;a.push(0xff80);a.pc=0x3000+3*i;a.until(0xff80);return a.r[7],a.c
 assert abi(10,path='api')==(0,0);assert abi(11,path='api')==(0,0)
 assert abi(9,path='file')==(0,0);assert abi(2,fd=0,count=5,payload=b'hello')==(5,0)
 assert abi(0,path='file')==(1,0);assert abi(1,fd=1,count=2)==(2,0);assert a.m[buf:buf+2]==b'he'
 assert abi(2,fd=1,count=1,payload=b'X')==(1,0);assert abi(1,fd=1,count=5)==(2,0);assert a.m[buf:buf+2]==b'lo';assert abi(1,fd=1,count=5)==(0,0)
 assert abi(0,path='file')==(2,0);assert abi(0,path='file')==(3,0);assert abi(0,path='file')==(255,1);assert abi(9,path='nope')==(255,1)
 assert abi(3,fd=3)==(0,0);assert abi(3,fd=3)==(255,1);assert abi(3,fd=9)==(255,1)
 assert abi(4,fd=0)==(0,0);assert abi(2,fd=0,count=250,payload=b'z'*250)==(250,0);assert abi(2,fd=0,count=1,payload=b'!')==(1,0)
 assert abi(5,fd=0)==(0,0);assert abi(2,fd=0,count=3,payload=b'a\0b')==(3,0);assert abi(5,fd=0)==(0,0);assert abi(2,fd=0,count=3,payload=b'new')==(3,0)
 assert abi(3,fd=0)==(0,0);assert abi(3,fd=1)==(0,0);assert abi(3,fd=2)==(0,0);assert a.command('cat file')=='new';assert a.command('cat nope')=='File not found.'
 # ROM VFS and writable mount integration, through shell and actual ABI.
 v=CPU().boot()
 checks=[('cat /boot/version',_BV),('cat /bin/ls','builtin ls'),('cat /lib/abi','CALL $3000'),('ls /bin','help\nls\ncat'),('cd /bin','/bin'),('pwd','/bin'),('cd ..','/'),('mkdir /bin/new','Saved.'),('touch /boot/new','Saved.'),('write /rom/boot/version x','Read-only ROM.'),('append /rom/bin/ls x','Read-only ROM.'),('rm /rom/bin/ls','Read-only ROM.'),('rmdir /lib','Directory not empty.'),('rename /rom/boot/version x','Invalid path/name.'),('write /etc/config yes','Saved.'),('cat /etc/config','yes'),('write /usr/bin/demo echo OK','Saved.'),('run /usr/bin/demo','OK'),('mkdir /usr/test','Saved.'),('cd /usr/test','/usr/test'),('rename /usr/test work','Renamed.'),('pwd','/usr/work'),('cd /home','/home'),('touch a','Saved.'),('rename a b','Renamed.'),('rename b .','Invalid path/name.'),('cat a','File not found.'),('cat /boot/version',_BV),('mount','Root: merged')]
 for cmd,expected in checks:
  got=v.command(cmd);assert expected in got,(cmd,expected,got)
 assert CPU(v.sram).boot().command('cat /etc/config')=='yes'
 assert CPU(v.sram).boot().command('run /usr/bin/demo')=='OK'
 # Check scrollback includes all VFS directories and all 22 command records.
 v.command('ls /'); output=bytes(v.m[0xc400:0xc680]);assert all(x in output for x in (b'home/',b'bin/',b'boot/',b'lib/',b'etc/',b'usr/',b'dev/',b'proc/'))
 v.command('ls /bin'); output=bytes(v.m[0xc400:0xc680]);assert b'rename' in output and b'help3' in output
 # ABI read-only semantics and 255-byte boundary. Reuse ABI helper with new CPU.
 a=CPU().boot();assert abi(0,path='/boot/version')==(0,0);version=_BV.encode();assert abi(1,fd=0,count=255)==(len(version),0);assert a.m[buf:buf+len(version)]==version;assert abi(1,fd=0,count=1)==(0,0)
 assert abi(2,fd=0,count=1,payload=b'X')==(255,1);assert abi(5,fd=0)==(255,1);assert abi(4,fd=0)==(0,0);assert abi(3,fd=0)==(0,0);assert abi(9,path='/rom/boot/version')==(255,1);assert abi(9,path='/rom/bin/new')==(255,1);assert abi(10,path='/rom/lib/new')==(255,1)
 assert abi(9,path='big')==(0,0);payload=bytes(65+i%26 for i in range(255));assert abi(2,fd=0,count=255,payload=payload)==(255,0);assert abi(2,fd=0,count=1,payload=b'Z')==(1,0);assert abi(3,fd=0)==(0,0)
 assert abi(0,path='big')==(0,0);assert abi(1,fd=0,count=255)==(255,0);assert bytes(a.m[buf:buf+255])==payload;assert abi(1,fd=0,count=1)==(1,0);assert abi(1,fd=0,count=1)==(0,0);assert abi(3,fd=0)==(0,0)
 # Ensure each extent is disjoint, including highest slot, and survives reboot.
 x=CPU().boot()
 for i in range(111):assert x.command('touch f'+str(i))=='Saved.'
 a=x;assert abi(0,path='f22')==(0,0);assert abi(2,fd=0,count=255,payload=b'Q'*255)==(255,0);assert abi(3,fd=0)==(0,0);slot=x.sram[16+23*64+12]; off=(1+(slot-1)//16)*8192+((slot-1)%16)*512;assert x.sram[off+5:off+260]==b'Q'*255;assert x.bank==0
 assert CPU(x.sram).boot().command('cat f21')==''
 # Scripts can exceed the old 49-byte record limit, but individual commands cannot overflow the interactive buffer.
 x=CPU().boot();assert x.command('write demo echo one;echo two')=='Saved.';assert x.command('append demo ;echo three;echo four')=='Saved.';assert x.command('append demo ;echo five;echo six')=='Saved.';assert 'six' in x.command('run demo')
 a=x;assert abi(9,path='long')==(0,0);assert abi(2,fd=0,count=43,payload=b'echo '+b'A'*38)==(43,0);assert abi(3,fd=0)==(0,0);assert 'Script command >37B.' in x.command('run long')
 print(f'PASS: {len(checks)} new VFS shell checks, root/bin scrollback, ROM write protection via ABI, writable mounts, 255-byte reads/writes and EOF, highest extent isolation, longer scripts and overflow guard.')
 print(f'PASS: ROM header/checksums, boot, VRAM banner, keyboard and joypad command entry; {len(cases)} shell cases; nested directories, script execution, persistence, full storage and scrollback, fixed-address ABI descriptor allocation/read/write/EOF/overflow/truncate/close/errors.')
if __name__=='__main__':check()
