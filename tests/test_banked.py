from tests.test import CPU,sym
from tools.save_tool import import_file,inspect
from c_sdk.app_sdk import pack_banked, App, PUTS, FAR_CALL, BANK_ALLOC, BANK_FREE, upper_hook
from c_sdk.banked_sdk import demo
from tests.test_bankhooks import invoke

def install(c,n,data):return CPU(import_file(c.sram,n,data,117)).boot()
def longcmd(c,s):
 b=s.encode()+b"\0";c.m[0xc020:0xc020+len(b)]=b;c.push(0xff80);c.pc=sym["execute"];c.until(0xff80,20000000);return c.text()
def main():
 c=install(CPU().boot(),'fardemo',demo()); expected='Bank 2\nBank 3\nBank 2 restored\nBank 1 restored'; assert c.command('fardemo')==expected,c.text(); assert c.wbank==1 and c.m[0xcb6c]==c.m[0xcb70]==0
 c=CPU(import_file(c.sram,'upper',upper_hook())).boot(); assert c.command('patch stage /lib/putc.hook upper')=='Patch staged.'; assert c.command('patch commit /lib/putc.hook')=='Patch active.'; assert c.command('fardemo')==expected.upper(),c.text(); assert c.wbank==1; assert c.command('patch restore /lib/putc.hook')=='Factory restored.'
 # Largest executable; far jump to bank 6, call primary bank again, return through both banks.
 a=App();a.emit(0x06,6);a.address(0x21,0xd000);a.address(0xcd,FAR_CALL);a.address(0xda,'fail');a.emit(0xfe,43);a.address(0xc2,'fail');a.address(0xcd,BANK_ALLOC);a.address(0xd2,'fail');a.emit(0xaf,0xc9);a.label('fail');a.emit(0x3e,9,0xc9);a.code.extend(bytes(0x100-len(a.code)));a.emit(0x3e,43,0xc9)
 b=App();b.emit(0x06,1);b.address(0x21,0xd100);b.address(0xcd,FAR_CALL);b.emit(0xc9)
 data=pack_banked([a.raw(),b'\xc9',b'\xc9',b'\xc9',b'\xc9',b.raw().ljust(4096,b'\0')]);assert len(data)==24584
 c=install(c,'maxbank',data);assert longcmd(c,'maxbank')=='',c.text();assert c.wbank==1;assert c.m[0xcb6c]==0
 # reject invalid far targets, unowned code banks, and attempts to free code banks.
 a=App();
 for bank,target in [(0,0xd000),(3,0xd000),(7,0xd000),(2,0xcfff),(2,0xe000)]:
  a.emit(0x06,bank);a.address(0x21,target);a.address(0xcd,FAR_CALL);a.address(0xd2,'fail')
 a.emit(0x06,2);a.address(0xcd,BANK_FREE);a.address(0xd2,'fail');a.emit(0xaf,0xc9);a.label('fail');a.emit(0x3e,9,0xc9)
 c=install(c,'guard',pack_banked([a.raw(),b'\xc9']));assert c.command('guard')=='',c.text()
 # malformed bank count, missing bytes, trailing bytes, oversize declarations
 for n,d in [('count',demo()[:6]+b'\x01'+demo()[7:]),('short',demo()[:-1]),('extra',demo()+b'X'),('oversize',b'GBX\x04\x01\x60\x05\x00')]:
  c=install(c,n,d);assert 'Invalid executable.' in longcmd(c,n),c.text();assert c.wbank==1 and c.sram[4]==0
 # reset in a far bank triggers recovery; check no application can run in safe mode.
 c.m[0xc020:0xc028]=b'fardemo\0';c.push(0xff80);c.pc=sym['execute'];
 for _ in range(10000000):
  if c.wbank==2 and c.pc==0xd000 and c.sram[4]==0xa5:break
  c.step()
 else:raise AssertionError('never entered far bank')
 c=CPU(c.sram).boot();assert 'Factory mode: ON.' in c.text();assert 'Native apps blocked.' in c.command('fardemo');assert not inspect(c.sram)[2]
 print('PASS: nested far calls, bank 1 re-entry, terminal hooks from overlays, 24 KiB image, code-bank protection, malformed images, allocation cleanup, reset recovery.')
if __name__=='__main__':main()
