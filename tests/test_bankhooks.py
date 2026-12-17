"""Run the generated ROM machine code with bank-aware WRAM and reset simulation."""
from tests.test import CPU,sym
from tools.save_tool import import_file,inspect
from c_sdk.app_sdk import examples,pack

def invoke(c,addr,b=0,cc=0,hl=0,de=0):
 c.setpair(0,b*256+cc);c.setpair(1,de);c.setpair(2,hl);c.push(0xff80);c.pc=addr;c.until(0xff80);return c.r[7],c.c

def main():
 c=CPU().boot();assert c.sram[5]==0 and c.wbank==1
 assert invoke(c,0x3036)==(255,1)
 # Simulate a running process to exercise actual fixed ABI entries.
 c.m[0xcb69]=1
 for i in range(2,7):
  c.wram[i][:]=b'X'*4096;assert invoke(c,0x3036)==(i,0);assert c.wbank==1;assert not any(c.wram[i])
 assert invoke(c,0x3036)==(255,1)
 for i in range(2,7):
  data=bytes((i+j)&255 for j in range(255));c.wram[1][0x100:0x1ff]=data
  assert invoke(c,0x303f,i,255,3841,0xd100)==(255,0);assert c.wram[i][3841:]==data;assert c.wbank==1
  c.wram[1][0x100:0x1ff]=bytes(255)
  assert invoke(c,0x303c,i,255,3841,0xd100)==(255,0);assert c.wram[1][0x100:0x1ff]==data
 for b,off,ptr in [(7,0,0xd000),(1,0,0xd000),(2,4090,0xd000),(2,0,0xdfff),(2,0,0xcfff),(2,4096,0xd000)]:
  assert invoke(c,0x303f,b,8,off,ptr)==(255,1);assert c.wbank==1
 assert invoke(c,0x3039,4)==(0,0);assert invoke(c,0x3039,4)==(255,1);assert invoke(c,0x303c,4,1,0,0xd000)==(255,1);assert invoke(c,0x3036)==(4,0);assert not any(c.wram[4]);assert c.wbank==1
 c=CPU(c.sram).boot();assert c.m[0xcb70]==0
 c=CPU(import_file(c.sram,'bankdemo',examples()['bankdemo'],117)).boot();assert c.command('bankdemo')=='Bank OK';assert c.m[0xcb70]==0 and c.wbank==1
 # Hook runs in bank 7; public puts routes through it, normal shell bypasses it.
 from c_sdk.app_sdk import upper_hook
 c=CPU(import_file(c.sram,'upper',upper_hook())).boot();assert c.command('filter Hello!')=='Hello!'
 assert c.command('patch stage /lib/putc.hook upper')=='Patch staged.';assert c.command('filter Hello!')=='Hello!';assert c.command('patch commit /lib/putc.hook')=='Patch active.'
 assert c.command('filter Hello!')=='HELLO!';assert c.command('echo Hello!')=='Hello!';assert c.wbank==1 and c.sram[4]==0
 c=CPU(import_file(c.sram,'hello',examples()['hello'],117)).boot();assert c.command('hello')=='HELLO FROM GBX!';assert c.sram[4]==0
 # Replace with second hook, then rollback to uppercase.
 c=CPU(import_file(c.sram,'identity',b'GBH\x01\xc9')).boot();assert c.command('patch stage /lib/putc.hook identity')=='Patch staged.';assert c.command('patch commit /lib/putc.hook')=='Patch active.';assert c.command('filter Mixed')=='Mixed';assert c.command('patch rollback /lib/putc.hook 1')=='Rollback active.';assert c.command('filter Mixed')=='MIXED'
 assert c.command('patch safe')=='Factory mode: ON.';assert c.command('filter Mixed')=='Mixed';assert c.command('patch normal')=='Covers enabled.';assert c.command('filter Mixed')=='MIXED'
 # Power loss in hook: stop at its entry with bank 7 selected.
 c.m[0xc020:0xc029]=b'filter a\0';c.push(0xff80);c.pc=sym['execute'];c.until(0xd000);assert c.wbank==7 and c.sram[4]==0xa5
 c=CPU(c.sram).boot();assert 'Factory mode: ON.' in c.text() and c.command('filter Mixed')=='Mixed';assert c.sram[4]==0
 assert c.command('patch normal')=='Covers enabled.';assert c.command('filter Mixed')=='MIXED';assert c.command('patch restore /lib/putc.hook')=='Factory restored.';assert c.command('filter Mixed')=='Mixed'
 # Interrupt startup after boot marker, before successful screen setup.
 c=CPU(c.sram);c.until(sym['history_boot']);assert c.sram[5]==0xa5
 c=CPU(c.sram).boot();assert c.sram[5]==0 and 'Factory mode: ON.' in c.text()
 assert not inspect(c.sram)[2]
 print('PASS: five zeroed data banks, page isolation and boundaries, exhaustion/free/reuse, fixed ABI calls, hook activation and rollback, native output, factory bypass, reset during hook and boot.')
if __name__=='__main__':main()
