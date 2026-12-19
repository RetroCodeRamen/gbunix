#!/usr/bin/env python3
"""v9 chain regressions through actual SM83 fixed ABI calls."""
from tests.test import CPU,sym
from tests.test_slice import abi,block,BUF
MAP=0x1c10

def seek(c,offset,fd=0):
 c.setpair(2,offset);c.r[0]=fd;c.push(0xff80);c.pc=0x3030;c.until(0xff80);return c.r[7],c.c

def read(c,n,fd=0):
 result,err=abi(c,1,fd=fd,count=n);assert not err
 return bytes(c.m[BUF:BUF+result])

def write(c,b,fd=0):return abi(c,2,fd=fd,count=len(b),payload=b)

def main(quick=False):
 c=CPU().boot();assert abi(c,9,path='big')==(0,0)
 payload=bytes((i*17+i//251)%256 for i in range(8200+83))
 for i in range(0,len(payload),193):
  part=payload[i:i+193];assert write(c,part)==(len(part),0)
 assert c.bank==0 and sum(c.sram[MAP:MAP+240])==17
 assert seek(c,254)==(0,0);assert read(c,7)==payload[254:261]
 assert seek(c,8063)==(0,0);assert read(c,5)==payload[8063:8068] # boundary into bank 2
 assert seek(c,8070)==(0,0);replacement=bytes(range(200));assert write(c,replacement)==(200,0)
 payload=payload[:8070]+replacement+payload[8270:]
 assert seek(c,len(payload)+1)==(255,1);assert read(c,7)==payload[8270:8277]
 assert abi(c,4)==(0,0);assert read(c,1)==b'';assert write(c,b'XYZ')==(3,0);payload+=b'XYZ'
 assert abi(c,3)==(0,0)
 c=CPU(c.sram).boot();assert abi(c,0,path='big')==(0,0)
 assert b''.join(read(c,251) for _ in range((len(payload)+250)//251))==payload
 assert read(c,1)==b'';assert abi(c,3)==(0,0)
 for cmd in ('run big','ir send big'):
  assert c.command(cmd).startswith('File >255 bytes.'),cmd
 assert c.command('patch stage /boot/version big')=='Patch staged.'
 assert c.command('patch discard /boot/version')=='Stage discarded.'
 assert c.command('patch safe')=='Factory mode: ON.';assert c.command('patch reset yes')=='All covers removed.\nUser files kept.';assert sum(c.sram[MAP:MAP+240])==17
 assert abi(c,0,path='big')==(0,0);assert seek(c,8064)==(0,0);assert read(c,100)==payload[8064:8164]
 assert abi(c,0,path='big')==(1,0);assert seek(c,1000,1)==(0,0)
 assert abi(c,5)==(0,0);assert sum(c.sram[MAP:MAP+240])==0;assert abi(c,1,fd=1,count=1)==(255,1);assert abi(c,4,fd=1)==(0,0);assert read(c,1,1)==b''
 assert abi(c,3)==(0,0);assert abi(c,3,fd=1)==(0,0);assert c.command('rm big')=='Removed.';assert sum(c.sram[MAP:MAP+240])==0
 # Last two blocks, crossing boundary, short write on exhaustion, no space leak.
 c=CPU().boot();c.sram[MAP:MAP+238]=b'\1'*238
 assert abi(c,9,path='last')==(0,0)
 payload=b'A'*250+b'B'*255+b'C'*255+b'D'*248
 for i in range(0,len(payload),255):assert write(c,payload[i:i+255])==(len(payload[i:i+255]),0)
 assert write(c,b'D')==(255,1)
 assert seek(c,502)==(0,0);assert read(c,12)==payload[502:514];assert seek(c,1003)==(0,0);assert read(c,10)==payload[1003:];assert c.bank==0
 assert abi(c,3)==(0,0);assert c.command('rm last')=='Removed.';assert c.sram[MAP+238:MAP+240]==b'\0\0'
 if not quick:
  # Two files fill all 240 physical blocks. Actual ROM writes every byte.
  c=CPU().boot()
  for name,blocks in [('max',130),('other',110)]:
   assert abi(c,9,path=name)==(0,0)
   for i in range(blocks):
    assert write(c,bytes([i])*252)==(252,0),(name,i,0)
    assert write(c,bytes([i])*252)==(252,0),(name,i,1)
   assert write(c,b'!')==(255,1);assert seek(c,blocks*504-1)==(0,0);assert read(c,2)==bytes([blocks-1]);assert seek(c,blocks*504)==(0,0);assert read(c,1)==b''
   assert abi(c,3)==(0,0)
  assert sum(c.sram[MAP:MAP+240])==240 and c.bank==0
  from tools.save_tool import inspect
  f,_,errors=inspect(c.sram);assert not errors and sum(len(x[2]) for x in f.values())==120960
  for name in ('max','other'):assert c.command('rm '+name)=='Removed.'
  assert sum(c.sram[MAP:MAP+240])==0
 # Corruption detected by selected block checksum; no data returned.
 c=CPU().boot();assert abi(c,9,path='corrupt')==(0,0);assert write(c,b'Z'*252)==(252,0);assert write(c,b'Z'*252)==(252,0);assert write(c,b'Y'*5)==(5,0);assert seek(c,504)==(0,0);c.sram[block(2)+5]^=1;assert abi(c,1,count=1)==(255,1);assert c.bank==0
 # Refuse legacy saves without changing a byte.
 old=bytearray(131072);old[:4]=b'GBU\5';old[500]=77;snapshot=bytes(old);c=CPU(old);c.until(sym['oldsavehalt']);assert bytes(old)==snapshot
 print('PASS: 8,286-byte binary chain, crossing banks, seek/overwrite/append, reboot, short-loader guards, recovery preserves chains, truncate with concurrent descriptors, partial writes/EOF, corruption rejection, legacy save refusal.' + (' Full 120,960-byte allocation skipped.' if quick else ' Full 120,960-byte allocation across 240 blocks passed.'))
if __name__=='__main__':
 import sys
 main('--quick' in sys.argv)
