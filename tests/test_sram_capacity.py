"""Actual kernel on mirrored cartridge models; no out-of-range data writes."""
from tests.test import CPU,sym
from tools.save_tool import inspect,capacity
from tests.test_slice import abi
class Masked(CPU):
 def __init__(self,mask,sram=None):
  super().__init__(sram);self.mask=mask;self.selected=[]
 def write(self,a,v):
  if 0x4000<=a<0x6000:self.selected.append(v);v&=self.mask
  return super().write(a,v)
for mask in (0,3,7,15):
 c=Masked(mask).boot();cap=mask*16
 assert c.m[0xcb7e]==cap+1 and c.m[0xcb7f]==mask+1
 assert f'0/{cap}' in c.command('df'),c.text()
 assert f'Blocks: {cap:05d}' in c.command('cat /proc/meminfo')
 c.selected.clear()
 assert c.command('write short hello')=='Saved.'
 assert c.command('cat short')=='hello'
 # Allocate every available physical block using the actual kernel allocator.
 for i in range(1,cap+1):
  c.runfunc('alloc');assert not c.c and c.r[7]==i,(mask,i,c.r[7])
 c.runfunc('alloc');assert c.c
 assert max(c.selected,default=0)<=mask,(mask,max(c.selected))
 assert f'{cap}/{cap}' in c.command('df'),c.text()
 # Reboot must preserve the negotiated capacity and existing inline data.
 d=Masked(mask,bytearray(c.sram)).boot()
 assert d.command('cat short')=='hello'
 assert capacity(d.sram)==cap
 print(f'PASS: {mask+1} distinct banks, {cap} allocations then ENOSPC, no out-of-range selects, reboot inline data retained')
# New volume at one geometry cannot be mounted at another.
c=Masked(3).boot();d=Masked(15,bytearray(c.sram));d.until(sym['oldsavehalt'])
print('PASS: capacity mismatch refuses mount')
