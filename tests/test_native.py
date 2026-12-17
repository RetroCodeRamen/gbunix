from tests.test import CPU,sym
from tests.test_slice import abi,block
from tools.save_tool import import_file,inspect
from c_sdk.app_sdk import examples,pack
from pathlib import Path

def main():
 c=CPU().boot();s=c.sram
 for n,data in examples().items():s=import_file(s,n,data,117)
 c=CPU(s).boot();assert c.command('path')=='/bin:/usr/bin'
 for cmd,expected in [('hello','Hello from GBX!'),('args hello world','hello world'),('/usr/bin/hello','Hello from GBX!'),('filedemo','File written.'),('cat app.txt','GBX file'),('allocdemo','A'),('bigdemo','Chained GBX works!'),('bankdemo','Bank OK'),('/bin/pwd','/home'),('cd /usr/bin','/usr/bin'),('./hello','Hello from GBX!'),('cd /home','/home')]:
  got=c.command(cmd);assert got==expected,(cmd,got,expected);assert c.sram[4]==0;assert not any(c.m[0xc090:0xc0a0:4]);assert c.bank==0
 assert CPU(c.sram).boot().command('hello')=='Hello from GBX!'
 # Native application returning nonzero and exact maximum image; malformed/truncated/trailing data.
 for n,data,out in [('status',pack(b'\x3e\xfe\xc9'),'Exit: 0xFE'),('max',pack(b'\xaf\xc9'+bytes(4094)),''),('trunc',pack(b'\xaf\xc9')[:-1],'Invalid executable.'),('trail',pack(b'\xaf\xc9')+b'X','Invalid executable.'),('wrong',b'GBX\x02\x01\x00\x00\x00\xc9','Invalid executable.'),('huge',b'GBX\x04\x01\x10\x00\x00','Invalid executable.')]:
  c=CPU(import_file(c.sram,n,data,117)).boot();got=c.command(n);assert out in got,(n,got);assert not any(c.m[0xc090:0xc0a0:4]);assert c.sram[4]==0
 # Built-in replacement is an independently compiled program; rollback restores ROM.
 c=CPU(import_file(c.sram,'cover',examples()['hello'])).boot();assert c.command('patch stage /bin/echo cover')=='Patch staged.';assert c.command('patch commit /bin/echo')=='Patch active.';assert c.command('echo ignored')=='Hello from GBX!'
 assert c.command('patch safe')=='Factory mode: ON.';assert c.command('echo normal')=='normal';assert 'Native apps blocked.' in c.command('hello');assert c.command('patch normal')=='Covers enabled.';assert c.command('echo ignored')=='Hello from GBX!'
 assert c.command('patch restore /bin/echo')=='Factory restored.';assert c.command('echo normal')=='normal'
 # Interrupted app: simulate reset once it reaches entry, before executing instruction.
 c.m[0xc020:0xc026]=b'hello\0';c.push(0xff80);c.pc=sym['execute'];c.until(0xd000);assert c.sram[4]==0xa5
 c=CPU(c.sram).boot();assert 'Factory mode: ON.' in c.text();assert c.sram[4]==0;assert 'Native apps blocked.' in c.command('hello');assert c.command('echo safe')=='safe';assert c.command('patch normal')=='Covers enabled.';assert c.command('hello')=='Hello from GBX!'
 assert not inspect(c.sram)[2]
 # Heap ABI outside program rejects access.
 c.setpair(0,1);c.push(0xff80);c.pc=0x3033;c.until(0xff80);assert c.c and c.pair(2)==0
 print('PASS: independent GBX binaries, VFS PATH and explicit paths, arguments, file syscalls, heap bounds, chained and max-size native load, malformed image rejection, exit status and descriptor cleanup, executable ROM cover and factory restore, reset-during-app recovery, offline integrity.')
if __name__=='__main__':main()
