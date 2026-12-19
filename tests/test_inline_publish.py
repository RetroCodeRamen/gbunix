"""Inline files and journaled publication on actual kernel instructions."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from tests.test import CPU,sym
from tests.test_slice import abi,BUF
from tests.test_chains import seek,read,write,MAP
from tests.test_history import TraceCPU
from tools.save_tool import inspect,record,N,REC,import_file
from c_sdk.sdcc_build import build

def publish(c,src,dst):
 for addr,name in [(0xc800,src),(0xc840,dst)]:
  c.m[addr:addr+len(name)+1]=name.encode()+b'\0'
 sp=c.sp;c.push(0xc840);c.push(0xc800);c.push(0xff80);c.pc=0x30c3;c.until(0xff80);result=c.pair(1);c.sp+=4;assert c.sp==sp
 return result

def file(c,name):
 return next(data for n,_,data in inspect(c.sram)[0].values() if n==name)

for n in (0,1,31,46,47,48,49,255,505):
 c=CPU().boot();data=bytes((x*17)&255 for x in range(n));assert abi(c,9,path='tmp')==(0,0)
 for i in range(0,n,13):assert write(c,data[i:i+13])==(len(data[i:i+13]),0)
 assert seek(c,0)==(0,0)
 assert b''.join(read(c,255) for _ in range((n+254)//255))==data
 assert read(c,1)==b'';assert write(c,b'')==(0,0)
 assert abi(c,3)==(0,0)
 c=CPU(c.sram).boot();assert file(c,'tmp')==data
 assert len(inspect(c.sram)[1])==(0 if n<=47 else (n+503)//504)
 assert not inspect(c.sram)[2]
 assert c.command('rm tmp')=='Removed.';assert not inspect(c.sram)[1]
# Two independent descriptors survive promotion and preserve byte offsets.
c=CPU().boot();assert abi(c,9,path='tiny')==(0,0)
assert write(c,b'a'*47)==(47,0)
assert abi(c,0,path='tiny')==(1,0);assert read(c,5,1)==b'a'*5
assert write(c,b'Z')==(1,0);assert read(c,100,1)==b'a'*42+b'Z'
assert abi(c,3,fd=0)==(0,0);assert abi(c,3,fd=1)==(0,0)
assert file(c,'tiny')==b'a'*47+b'Z'
# Inline writes and directory creation work with completely exhausted data pool.
c=CPU().boot();c.sram[MAP:MAP+240]=b'\1'*240
assert abi(c,9,path='tiny')==(0,0);assert write(c,b'A'*47)==(47,0)
snapshot=bytes(c.sram);assert write(c,b'B')==(255,1);assert bytes(c.sram)==snapshot
assert seek(c,0)==(0,0);assert read(c,255)==b'A'*47
assert seek(c,9)==(0,0);assert write(c,b'Z')==(1,0)
assert seek(c,0)==(0,0);assert read(c,255)==b'A'*9+b'Z'+b'A'*37
assert abi(c,5)==(0,0);assert read(c,1)==b''
assert abi(c,3)==(0,0);assert c.command('mkdir work')=='Saved.'
# Inline corruption is not returned as valid file content.
c=CPU().boot();assert c.command('write bad hello')=='Saved.'
i=next(i for i in range(N) if record(c.sram,i)[:4]==b'bad\0')
c.sram[REC+64*i+15]^=1
assert abi(c,0,path='bad')==(0,0);assert abi(c,1,count=5)==(255,1)
assert any('inline' in e for e in inspect(c.sram)[2])
assert abi(c,3)==(0,0)
# Complete publish, old/new representations in all combinations.
cuts=0
for old,new in [(b'old',b'new'),(b'old',b'N'*700),(b'O'*700,b'new'),(b'O'*700,b'N'*900)]:
 c=TraceCPU().boot();c=TraceCPU(import_file(import_file(c.sram,'out',old),'tmp',new)).boot()
 assert publish(c,'tmp','missing')==65535
 assert publish(c,'tmp','/rom/boot/version')==65535
 assert publish(c,'tmp','tmp')==65535
 assert abi(c,0,path='tmp')==(0,0);assert publish(c,'tmp','out')==65535;assert abi(c,3)==(0,0)
 assert file(c,'out')==old and file(c,'tmp')==new
 c.trace=[];assert publish(c,'tmp','out')==0;trace=c.trace;c.trace=None
 assert file(c,'out')==new;assert c.command('cat tmp')=='File not found.';assert not inspect(c.sram)[2]
 committed=False
 for address,value,snapshot in trace:
  if address==0x1e05 and value==0xa5:committed=True
  d=CPU(bytearray(snapshot)).boot()
  assert file(d,'out')==(new if committed else old),(address,value)
  names=[x[0] for x in inspect(d.sram)[0].values()]
  assert ('tmp' in names)==(not committed),(address,value)
  assert not inspect(d.sram)[2] and d.sram[0x1e05]==0
  cuts+=1
 # Corrupt journal checksum, kernel refuses further filesystem mutations.
 bad=bytearray(next(s for a,v,s in trace if a==0x1e05 and v==0xa5));bad[0x1e04]^=1
 d=CPU(bad).boot();assert 'Factory mode: ON.' in d.text()
 assert d.command('write nope x').startswith('Journal invalid.')
 assert d.command('patch reset yes').startswith('Journal invalid.')
# Native SDCC ABI test builds into a temp file and publishes only after close.
src=r'''
#include <unistd.h>
#include <stdio.h>
#include <string.h>
int main(void){
 int fd;char b[8];
 fd=open("out",O_WRONLY|O_CREAT|O_TRUNC);if(fd<0||write(fd,"old",3)!=3||close(fd))return 1;
 fd=open("tmp",O_WRONLY|O_CREAT|O_TRUNC);if(fd<0||write(fd,"new",3)!=3)return 2;
 if(gb_publish("tmp","out")!=-1||close(fd)||gb_publish("tmp","out"))return 3;
 fd=open("out",O_RDONLY);if(fd<0||read(fd,b,8)!=3||memcmp(b,"new",3)||close(fd))return 4;
 if(open("tmp",O_RDONLY)!=-1)return 5;
 puts("Publish OK");return 0;
}
'''
with TemporaryDirectory() as td:
 p=Path(td)/'pub.c';p.write_text(src);app=build(p,sys.argv[1] if len(sys.argv)>1 else 'sdcc')
c=CPU(import_file(CPU().boot().sram,'pubtest',app,N+5)).boot()
assert c.command('pubtest')=='Publish OK',c.text()
assert not inspect(c.sram)[2]
print(f'PASS: inline 0..47-byte storage, promotion, concurrent offsets, full-pool preservation, checksum rejection, four publish combinations, {cuts} individual SRAM-write power-cut snapshots, invalid journal refusal and native SDCC publish ABI.')
