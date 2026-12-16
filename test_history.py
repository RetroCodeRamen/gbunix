#!/usr/bin/env python3
"""Machine-code tests of the v5 patch manager and power-cut recovery."""
from test import CPU, sym
from test_slice import abi, block
J=0x700; H=0x710; P=0x1f00; MAP=0x610
PATH='/boot/version'; FACTORY='GB/UNIX alpha 0.2.3'
def stage(c,value,path=PATH):
 assert c.command('write new '+value)=='Saved.'
 assert c.command('patch stage '+path+' new')=='Patch staged.'
def activate(c,value,path=PATH):
 stage(c,value,path); assert c.command('patch commit '+path)=='Patch active.'
def refs(c,path=PATH):
 i,err=abi(c,6,path=path);assert not err;i-=24
 return list(c.sram[P+2*i:P+2*i+2])+list(c.sram[H+3*i:H+3*i+3])
class TraceCPU(CPU):
 def __init__(self,*args):super().__init__(*args);self.trace=None
 def write(self,a,v):
  super().write(a,v)
  if self.trace is not None and 0xa000<=a<0xc000 and self.enabled:
   self.trace.append((self.bank*8192+a-0xa000,v,bytes(self.sram)))
def main():
 c=CPU().boot();assert c.command('patch reset yes').startswith('Factory mode first.')
 for value in ('one','two','three','four'):activate(c,value)
 old=refs(c);assert all(old[i] for i in (0,2,3,4));assert old[1]==0
 assert c.command('patch history '+PATH)=='Active: valid\n1: valid\n2: valid\n3: valid\n0: factory ROM'
 c=CPU(c.sram).boot();assert c.command('cat '+PATH)=='four'
 assert c.command('patch show '+PATH+' 2')=='two';assert c.command('patch show '+PATH+' 0')==FACTORY;assert c.command('patch rollback '+PATH+' 2')=='Rollback active.';assert c.command('cat '+PATH)=='two'
 assert c.command('patch rollback '+PATH+' 2')=='Rollback active.';assert c.command('cat '+PATH)=='four'
 assert c.command('patch rollback '+PATH+' 0')=='Factory restored.';assert c.command('cat '+PATH)==FACTORY
 assert c.command('patch rollback '+PATH+' 1')=='Rollback active.';assert c.command('cat '+PATH)=='four'
 assert c.command('patch rollback '+PATH+' 9')=='Invalid patch path.'
 assert c.command('patch rollback '+PATH+' 1')=='No saved revision.'
 c=CPU(c.sram).boot();assert c.command('cat '+PATH)=='four'
 d=CPU(bytearray(c.sram));d.buttons=0xc0;d.boot();assert d.command('cat '+PATH)==FACTORY
 assert abi(d,0,path=PATH)==(0,0);assert abi(d,1,count=255)==(19,0);assert d.m[0xc900:0xc913]==FACTORY.encode();assert abi(d,3)==(0,0)
 assert d.command('patch normal')=='Covers enabled.';assert d.command('cat '+PATH)=='four'
 assert d.command('patch safe')=='Factory mode: ON.';assert d.command('cat '+PATH)==FACTORY
 assert d.command('patch normal')=='Covers enabled.'
 # Corrupt historical payload: rollback must leave active unchanged.
 r=refs(c);slot=r[3];assert slot;c.sram[block(slot)+4]^=1
 assert c.command('patch rollback '+PATH+' 2')=='Patch check failed.';assert c.command('cat '+PATH)=='four';assert 'INVALID' in c.command('patch verify '+PATH)
 # Full history evicts oldest and frees its allocation, GC never removes active.
 c=CPU().boot()
 for v in ('one','two','three','four'):activate(c,v)
 old=refs(c);activate(c,'five');new=refs(c);assert new[2:]==[old[0],old[2],old[3]];assert c.sram[MAP+old[4]-1]==0
 victim=new[4];assert c.command('patch gc '+PATH)=='Oldest removed.';assert c.sram[MAP+victim-1]==0;assert c.command('cat '+PATH)=='five'
 # v4 migration preserves normal files and active covers whose ROM base is unchanged.
 v=CPU().boot();activate(v,'custom','/bin/ls');v.sram[3]=4;v.sram[J:J+512]=b'\xfe'*512
 v=CPU(v.sram).boot();assert v.sram[:4]==b'GBU\5';assert v.command('cat /bin/ls')=='custom';assert refs(v,'/bin/ls')[2:]==[0,0,0];assert v.command('cat new')=='custom'
 # Capture each individual SRAM write during commit, including final marker clear.
 c=TraceCPU().boot()
 for v in ('one','two','three','four'):activate(c,v)
 stage(c,'five');old=refs(c);baseline=bytes(c.sram);c.trace=[];assert c.command('patch commit '+PATH)=='Patch active.';trace=c.trace;c.trace=None
 expected=refs(c);assert expected[2:]==[old[0],old[2],old[3]]
 marked=False
 for i,(addr,val,snapshot) in enumerate(trace):
  if addr==J+8 and val==0xa5:marked=True
  d=CPU(bytearray(snapshot)).boot();assert d.command('cat '+PATH)==('five' if marked else 'four'),(i,addr,val)
  assert refs(d)==(expected if marked else old),(i,addr,val,refs(d))
  assert d.sram[J+8]==0 and d.bank==0
  assert d.sram[MAP+old[4]-1]==(0 if marked else 1)
 # Corrupt a prepared journal: force safe mode and block patch writes; explicit reset preserves files.
 snapshot=next(s for a,v,s in trace if a==J+8 and v==0xa5);bad=bytearray(snapshot);bad[J+7]^=1
 d=CPU(bad).boot();assert d.command('cat '+PATH)==FACTORY;assert d.command('patch normal').startswith('Journal invalid.');assert d.command('patch stage '+PATH+' new').startswith('Journal invalid.')
 assert d.command('write new x').startswith('Journal invalid.');assert abi(d,9,path='bad')==(255,1);assert d.command('patch reset yes')=='All covers removed.\nUser files kept.';assert d.command('cat new')=='five';assert d.command('patch list')=='No patches.';assert d.command('patch normal')=='Covers enabled.';assert d.command('cat '+PATH)==FACTORY
 assert CPU(d.sram).boot().command('cat new')=='five'
 print(f'PASS: retained history, rollback swap/factory/reboot, safe boot chord and ABI, invalid revision rejection, bounded history eviction and GC, v4 migration, corrupt-journal safe mode and explicit reset; {len(trace)} individual commit SRAM-write power-cut snapshots replayed.')
if __name__=='__main__':main()
