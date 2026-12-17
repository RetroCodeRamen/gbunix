"""Dense-format boundary, partial write, and corruption checks against built ROM."""
from tests.test import CPU
from tests.test_slice import abi,block
from tests.test_chains import seek,read,write,MAP
from tools.save_tool import inspect,import_file
class StackCPU(CPU):
 def __init__(self,*args):super().__init__(*args);self.low=0xd000
 def push(self,v):super().push(v);self.low=min(self.low,self.sp)
c=StackCPU().boot()
for n in (0,1,254,255,256,257,502,503,504,505,1008,1009):
 data=bytes((i*29+7)&255 for i in range(n));assert abi(c,9,path='edge')==(0,0)
 for i in range(0,n,255):assert write(c,data[i:i+255])==(len(data[i:i+255]),0)
 assert seek(c,0)==(0,0);assert b''.join(read(c,255) for _ in range((n+254)//255))==data;assert read(c,1)==b''
 assert seek(c,n)==(0,0);assert seek(c,n+1)==(255,1);assert write(c,b'')==(0,0)
 assert abi(c,3)==(0,0);assert not inspect(c.sram)[2];assert c.command('rm edge')=='Removed.'
assert c.low>0xcef8
# Exact pool boundary: only one free block; append partially and report the count.
c=CPU().boot();c.sram[MAP:MAP+239]=b'\1'*239;assert abi(c,9,path='last')==(0,0)
assert write(c,b'a'*255)==(255,0);assert write(c,b'b'*245)==(245,0);assert write(c,b'c'*10)==(4,0);assert write(c,b'd')==(255,1)
assert seek(c,500)==(0,0);assert read(c,10)==b'cccc';assert abi(c,3)==(0,0);assert c.command('rm last')=='Removed.'
# File-length cap also returns partial progress, even with spare blocks.
c=CPU().boot();s=import_file(c.sram,'cap',b'x'*65518);c=CPU(s).boot();assert abi(c,0,path='cap')==(0,0);assert abi(c,4)==(0,0);assert write(c,b'1234')==(2,0);assert write(c,b'5')==(255,1);assert seek(c,65518)==(0,0);assert read(c,4)==b'12';assert not inspect(c.sram)[2]
# Reject malformed length rather than reading through cache or stack.
c=CPU().boot();assert abi(c,9,path='broken')==(0,0);assert write(c,b'Z'*48)==(48,0);assert seek(c,0)==(0,0);c.sram[block(1)+4]=2;assert abi(c,1,count=1)==(255,1);assert any('invalid length' in e for e in inspect(c.sram)[2]);assert c.bank==0
print('PASS: 12 length boundaries, zero-length transfers, exact EOF, partial pool/file-cap writes, malformed 16-bit block length, offline integrity, stack/cache separation on boundary calls.')
