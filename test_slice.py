#!/usr/bin/env python3
"""Additional bank, binary, overlay and digital IR transport regression tests."""
from test import CPU,rom,sym
from bisect import bisect_right

BASE=0xc800; BUF=0xc900

def abi(c,i,path=None,fd=0,count=0,payload=None):
 if path is not None:c.m[BASE:BASE+len(path)+1]=path.encode()+b'\0'
 if payload is not None:c.m[BUF:BUF+len(payload)]=payload
 c.setpair(2,BASE if path is not None else BUF);c.r[0]=fd;c.r[1]=count;c.push(0xff80);c.pc=0x3000+3*i;c.until(0xff80);return c.r[7],c.c

def block(slot):return (1+(slot-1)//16)*8192+((slot-1)%16)*512

def patch_checks():
 c=CPU().boot();assert c.command('write new custom-v')=='Saved.'
 assert c.command('patch stage /boot/version new')=='Patch staged.'
 assert c.command('cat /boot/version')=='GB/UNIX alpha 0.2.3'
 assert c.command('patch status /boot/version')=='Active: ROM\nStaged: yes'
 assert c.command('patch list')=='/boot/version'
 c=CPU(c.sram).boot();assert c.command('patch commit /boot/version')=='Patch active.'
 assert c.command('cat /boot/version')=='custom-v';assert c.command('patch factory /boot/version')=='GB/UNIX alpha 0.2.3'
 assert c.command('write /boot/version x')=='Read-only ROM.'
 assert c.command('rm /boot/version')=='Read-only ROM.'
 c=CPU(c.sram).boot();assert abi(c,0,path='/boot/version')==(0,0);assert abi(c,1,count=255)==(8,0);assert c.m[BUF:BUF+8]==b'custom-v';assert abi(c,2,count=1,payload=b'X')==(255,1);assert abi(c,3)==(0,0)
 assert c.command('write new second')=='Saved.';assert c.command('patch stage /boot/version new')=='Patch staged.'
 # ROM version id remains stable (24+8+22 =54); get it through ABI rather than hardcode.
 version_id,_=abi(c,6,path='/boot/version');ptr=0x1f00+2*(version_id-24);active,stage=c.sram[ptr:ptr+2];assert active and stage and active!=stage
 c.sram[block(stage)+4]^=1;assert c.command('patch commit /boot/version')=='Patch check failed.';assert c.command('cat /boot/version')=='custom-v'
 assert c.command('patch discard /boot/version')=='Stage discarded.';assert c.sram[0x610+stage-1]==0
 assert c.command('patch stage /boot/version new')=='Patch staged.';assert c.command('patch commit /boot/version')=='Patch active.';assert c.sram[0x610+active-1]==1
 active=c.sram[ptr];c.sram[block(active)+4]^=1;assert c.command('cat /boot/version')=='GB/UNIX alpha 0.2.3'
 assert c.command('patch restore /boot/version')=='Factory restored.';assert c.command('patch list')=='/boot/version'
 # Binary data, overwrite suffix, explicit EOF and patch through ABI.
 assert abi(c,9,path='binary')==(0,0);p=bytes(range(255));assert abi(c,2,count=255,payload=p)==(255,0);assert abi(c,3)==(0,0)
 assert abi(c,0,path='binary')==(0,0);assert abi(c,1,count=255)==(255,0);assert c.m[BUF:BUF+255]==p;assert abi(c,1,count=1)==(0,0);assert abi(c,3)==(0,0)
 assert c.command('patch stage /boot/version binary')=='Patch staged.';assert c.command('patch commit /boot/version')=='Patch active.'
 assert abi(c,0,path='/boot/version')==(0,0);assert abi(c,1,count=255)==(255,0);assert c.m[BUF:BUF+255]==p;assert abi(c,3)==(0,0)
 # Simulate cut between active pointer and staged pointer updates, then discard stage.
 c.sram[ptr+1]=c.sram[ptr];assert c.command('patch discard /boot/version')=='Stage discarded.';assert c.sram[0x610+c.sram[ptr]-1]==1
 assert c.command('patch restore /boot/version')=='Factory restored.';assert c.bank==0
 # Allocation across all banks, including last block; exhaustion must leave no record.
 h=CPU().boot();h.sram[0x610:0x610+239]=b'\1'*239
 assert h.command('write last BANK15')=='Saved.';assert '240/240' in h.command('df');assert h.sram[block(240)+4:block(240)+10]==b'BANK15';assert h.bank==0
 assert h.command('write no data')=='File slots full.';assert h.command('cat no')=='File not found.'
 assert h.command('patch stage /boot/version last')=='Patch pool full.';assert h.command('cat /boot/version')=='GB/UNIX alpha 0.2.3'
 assert h.command('rm last')=='Removed.';assert h.sram[0x610+239]==0;assert h.command('write again yes')=='Saved.';assert h.command('cat again')=='yes'
 # Exact v3 migration fixture: old metadata and old 256-byte extent.
 old=bytearray(8192);old[:4]=b'GBU\3';o=16+4*64;old[o:o+5]=b'home\0';old[o+62:o+64]=bytes([255,2]);o=16+23*64;old[o:o+5]=b'last\0';old[o+62:o+64]=bytes([4,1]);old[0x1e00:0x1eff]=b'Z'*255
 m=CPU(old).boot();assert old[:4]==b'GBU\5';assert abi(m,0,path='last')==(0,0);assert abi(m,1,count=255)==(255,0);assert m.m[BUF:BUF+255]==b'Z'*255;assert m.bank==0
 print('PASS: staged/persistent/binary covers, immutable factory reads, explicit activation, corrupted stage rejection, corrupted active fallback, slot reclamation, interrupted pointer alias, binary descriptor EOF, bank 15 / block 240, exhaustion, exact v3 migration.')

class TimedCPU(CPU):
 """Digital optical wire model. Timings in normal-speed T-cycles; no analog effects."""
 def __init__(self,*args):
  super().__init__(*args);self.t=0;self.edges=[];self.input_edges=[];self.input_times=[]
 def read(self,a):
  if a==0xff56 and self.input_times:
   i=bisect_right(self.input_times,self.t)-1;light=i>=0 and self.input_edges[i][1]
   return (self.m[a]&0xc1)|(0 if light else 2)
  return super().read(a)
 def write(self,a,v):
  if a==0xff56 and (v&1)!=(self.m[a]&1):self.edges.append((self.t,v&1))
  super().write(a,v)
 def step(self):
  o=self.read(self.pc)
  if o in (0xc2,0xca,0xd2,0xda):cyc=16 if {0xc2:not self.z,0xca:self.z,0xd2:not self.c,0xda:self.c}[o] else 12
  elif o==0xc3:cyc=16
  elif o==0xcd:cyc=24
  elif o==0xc9:cyc=16
  elif o in (0xea,0xfa):cyc=16
  elif o in (0xe0,0xf0):cyc=12
  elif o&0xcf==1:cyc=12
  elif o&0xcf in (3,11,9):cyc=8
  elif o&0xcf==0xc5:cyc=16
  elif o&0xcf==0xc1:cyc=12
  elif o&0xc7==6:cyc=12 if (o>>3)&7==6 else 8
  elif o&0xc7 in (4,5):cyc=12 if (o>>3)&7==6 else 4
  elif o&0xc7==0xc6:cyc=8
  elif o in (0x12,0x1a,0x22,0x2a,0xcb):cyc=8
  elif 0x40<=o<0x80:cyc=8 if (o&7)==6 or ((o>>3)&7)==6 else 4
  elif 0x80<=o<0xc0:cyc=8 if (o&7)==6 else 4
  else:cyc=4
  super().step();self.t+=cyc
 def receive_edges(self,edges,delay=900000):
  start=edges[0][0];self.input_edges=[(self.t+delay+t-start,v) for t,v in edges];self.input_times=[t for t,v in self.input_edges]
 def runfunc(self,n):self.push(0xff80);self.pc=sym[n];self.until(0xff80,4000000)

def ir_checks():
 for payload in (b'',b'hello\x00\xff',bytes(range(32)),bytes(range(255))):
  tx=TimedCPU().boot();assert abi(tx,9,path='send')==(0,0);assert abi(tx,2,count=len(payload),payload=payload)==(len(payload),0);assert abi(tx,3)==(0,0)
  assert tx.command('ir send send')=='IR frame sent.\nNo ACK in alpha.'
  assert len(tx.edges)==(len(payload)+3)*8*4
  assert all(0<b[0]-a[0]<630 for a,b in zip(tx.edges[::2],tx.edges[1::2]))
  rx=TimedCPU().boot();rx.receive_edges(tx.edges);got=rx.command('ir recv result');assert got=='IR file received.',(payload,got)
  assert abi(rx,0,path='result')==(0,0);assert abi(rx,1,count=255)==(len(payload),0);assert rx.m[BUF:BUF+len(payload)]==payload;assert rx.m[0xff56]==0
  assert rx.command('ir recv result')=='File already exists.'
 # Corrupt last CRC bit by swapping short vs long dark gap, preserving later edge ordering.
 edges=list(tx.edges);gap=edges[-2][0]-edges[-3][0];delta=1200 if gap<1500 else -1200;edges[-2]=(edges[-2][0]+delta,1);edges[-1]=(edges[-1][0]+delta,0)
 rx=TimedCPU().boot();rx.receive_edges(edges);assert 'IR failed/timeout.' in rx.command('ir recv bad');assert rx.command('cat bad')=='File not found.';assert rx.m[0xff56]==0
 c=CPU().boot();assert '0/240' in c.command('df');assert c.command('ir')=='IR idle.';c.ir_input=1;assert c.command('ir')=='IR light detected.';assert c.command('ir pulse')=='IR pulse sent.';assert c.ir_writes[-2:]==[1,0]
 print('PASS: digital IR loopback for empty, binary, 32-byte and 255-byte payloads, bounded LED pulses, CRC corruption rejection, no overwrite, receiver shutdown and RP diagnostic. Analog/physical timing unverified.')

if __name__=='__main__':patch_checks();ir_checks()
