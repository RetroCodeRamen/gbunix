"""Run actual diagnostic GBX with aliased MBC5 SRAM selector bits."""
from tests.test import CPU
for mask,expected in [(15,0),(7,0x48),(3,0x4c),(0,0x4f)]:
 class Aliased(CPU):
  probe_mask=15
  def write(self,a,v):
   return super().write(a,v&self.probe_mask if 0x4000<=a<0x6000 else v)
 c=Aliased().boot();c.probe_mask=mask;before=bytes(c.sram)
 c.command('diagsram')
 assert c.m[0xcb6a]==expected,(mask,c.m[0xcb6a])
 assert c.bank==0 and bytes(c.sram)==before
 print(f'RAM bank mask {mask:02x}: {expected:02x}, bytes restored')
print('PASS: direct mapper probe detects 16/8/4/1-bank alias fixtures, restores all sampled bytes and bank zero.')
