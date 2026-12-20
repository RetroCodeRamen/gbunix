#!/usr/bin/env python3
"""Actual ROM tests: independent multi-block covers, rollback, link validation."""
from tests.test import CPU
from tests.test_slice import abi,block
from tests.test_chains import seek,read
from tests.test_history import TraceCPU,refs,MARK,MAP
from tools.save_tool import import_file,inspect
from c_sdk.app_sdk import pack,examples

PATH='/bin/echo'
def chain(c,head):
 ids=[]
 while head:
  assert 1<=head<=240 and head not in ids
  ids.append(head);head=c.sram[block(head)+509]
 return ids

def image(msg):
 # 4 KiB image with a message at the very end of executable WRAM.
 text=msg.encode()+b'\0';offset=4096-len(text);address=0xd000+offset
 code=bytes([0x21,address&255,address>>8,0xcd,0x18,0x30,0xaf,0xc9]);return pack(code+bytes(offset-len(code))+text)

def stage(c,name='cover',path=PATH):
 assert c.command('patch stage '+path+' '+name)=='Patch staged.'

def activate(c,name='cover',path=PATH):
 stage(c,name,path);assert c.command('patch commit '+path)=='Patch active.'

def main():
 # too_big is the GBX5 six-bank maximum 24592 (kernel/covers.py) + 1 byte.
 c=CPU().boot();big=image('Full cover OK!');small=examples()['bigdemo'];s=import_file(c.sram,'cover',big);s=import_file(s,'small',small);s=import_file(s,'too_big',big.ljust(24593,b'!'));c=CPU(s).boot()
 stage(c);assert c.command('echo factory')=='factory';staged=refs(c,PATH)[1];assert len(chain(c,staged))==9
 # Copies own their data. Deleting the source must not change the staged copy.
 assert c.command('rm cover')=='Removed.';assert c.command('patch commit '+PATH)=='Patch active.';assert c.command('echo test')=='Full cover OK!'
 assert not inspect(c.sram)[2]
 assert abi(c,0,path=PATH)==(0,0);assert seek(c,254)==(0,0);assert read(c,255)==big[254:509];assert seek(c,4090)==(0,0);assert read(c,100)==big[4090:];assert read(c,1)==b''
 assert abi(c,2,count=1,payload=b'!')==(255,1);assert abi(c,5)==(255,1);assert abi(c,4)==(0,0);assert abi(c,3)==(0,0)
 assert c.command('ir send '+PATH).startswith('File >255 bytes.')
 activate(c,'small');assert c.command('echo test')=='Chained GBX works!';assert c.command('patch rollback '+PATH+' 1')=='Rollback active.';assert c.command('echo test')=='Full cover OK!'
 c=CPU(c.sram).boot();assert c.command('echo test')=='Full cover OK!';assert not inspect(c.sram)[2]
 assert c.command('patch stage '+PATH+' too_big').startswith('Cover too large.');assert c.command('echo test')=='Full cover OK!';assert not inspect(c.sram)[2]
 assert c.command('patch stage /lib/putc.hook small').startswith('Cover too large.');assert not inspect(c.sram)[2]
 # Corrupt the last payload block and a link separately. Either must fall back to ROM.
 for at in (block(chain(c,refs(c,PATH)[0])[-1])+5,block(refs(c,PATH)[0])+509):
  d=CPU(bytearray(c.sram)).boot();d.sram[at]^=1;assert d.command('echo factory')=='factory';assert 'INVALID' in d.command('patch verify '+PATH);assert inspect(d.sram)[2]
 # Factory bypass and cleanup reclaim all active/history chains without removing sources.
 assert c.command('patch safe')=='Factory mode: ON.';assert c.command('echo factory')=='factory';assert c.command('patch reset yes')=='All covers removed.\nUser files kept.';assert not inspect(c.sram)[2];assert len(inspect(c.sram)[0])==2
 # Full history, multi-block eviction, interrupted commit replay, idempotent reclamation.
 c=TraceCPU().boot();c=TraceCPU(import_file(c.sram,'cover',small)).boot()
 for _ in range(4):activate(c)
 stage(c);old=refs(c,PATH);victims=chain(c,old[4]);assert len(victims)==2
 c.trace=[];assert c.command('patch commit '+PATH)=='Patch active.';trace=c.trace;c.trace=None;expected=refs(c,PATH);marked=False
 for i,(a,v,s) in enumerate(trace):
  if a==MARK and v==0xa9:marked=True
  d=CPU(bytearray(s)).boot();assert refs(d,PATH)==(expected if marked else old),(i,a,v);assert d.command('echo test')=='Chained GBX works!';assert all(d.sram[MAP+b-1]==(0 if marked else 1) for b in victims);assert not inspect(d.sram)[2],(i,inspect(d.sram)[2])
 print(f'PASS: 4,104-byte native cover, full 4 KiB execution with tail message, source independence, ABI cross-block reads/seek/EOF, write protection, 2-block rollback, oversized/hook/IR guards, corrupt tail/link fallback, factory reset, {len(trace)} multi-block eviction power-cut snapshots.')
if __name__=='__main__':main()
