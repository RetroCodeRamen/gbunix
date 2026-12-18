from pathlib import Path
from tests.test import CPU
from tools.save_tool import import_file,inspect
from tests.test_banked import longcmd
from tests.test_covers import chain
from tests.test_history import refs
from c_sdk.app_sdk import pack_banked,App,FAR_CALL,PUTS
from c_sdk.cc import compile_file
from c_sdk.sdcc_build import link_image
from tests.test_sdcc_bridge import rec
P=Path(__file__).resolve().parent.parent
s=(P/'dist'/'gbunix-0.6.5.8.2.7-demo.sav').read_bytes()
for name in ('uniq','tail','strings'):
 assert compile_file(P/'c_sdk'/'ports'/(name+'.c'))==(P/'apps'/name).read_bytes()
c=CPU(bytearray(s)).boot()
cases=[('uniq repeat.txt','alpha\nbeta\nalpha'),('uniq -c repeat.txt','2 alpha\n1 beta\n2 alpha'),('uniq -d repeat.txt','alpha\nalpha'),('uniq -u repeat.txt','beta'),('tail -2 sample.txt','alpha again\nlast line'),('tail -0 sample.txt',''),('tail sample.txt','alpha beta\ngamma delta\nalpha again\nlast line'),('strings words.bin','HELLO\nworld!'),('uniq absent','Exit: 0x02'),('tail absent','Exit: 0x02'),('strings absent','Exit: 0x02')]
for cmd,expected in cases:
 got=c.command(cmd);assert got==expected,(cmd,got,expected)
print('PASS: 11 demo utility cases; deterministic C builds',flush=True)
# Test initialized globals and BSS: code reads DF04 (copied init), DF00 (zero).
code=bytes.fromhex('fa04dfcd1530fa00df5f1600c9')
text='\n'.join([rec(0,0xd040,code),rec(0,0xd060,b'Z'),rec(1,0)])
mt='_CODE 0000D040 00000020 = 32. bytes\n_DATA 0000DF00 00000004 = 4. bytes\n_INITIALIZER 0000D060 00000001 = 1. bytes\n_INITIALIZED 0000DF04 00000001 = 1. bytes\n 0000D040 _main module\n'
image=link_image(text,mt)
assert image[7]==1 and image[8+0xf04]==ord('Z') and image[8+0xf00]==0
c=CPU(import_file(CPU().boot().sram,'init',image,117)).boot();assert c.command('init')=='Z'
for bad in (mt.replace('0000DF04','0000DF03'),mt.replace('_INITIALIZED 0000DF04 00000001','_INITIALIZED 0000DF04 00000002'),mt.replace('0000D060','0000D070')):
 try:link_image(text,bad)
 except ValueError:pass
 else:raise AssertionError(bad)
print('PASS: initialized data, BSS, invalid section rejection (synthetic SDCC link)',flush=True)
# Max banked executable with real far-call in bank 6. Independent source copy.
a=App();a.emit(0x06,6);a.address(0x21,0xd000);a.address(0xcd,FAR_CALL);a.emit(0xc9)
b=App();b.address(0x21,'m');b.address(0xcd,PUTS);b.emit(0xaf,0xc9);b.text('m','Six bank cover OK')
image=pack_banked([a.raw(),b'\xc9',b'\xc9',b'\xc9',b'\xc9',b.raw().ljust(4096,b'\0')]);assert len(image)==24584
c=CPU(import_file(CPU().boot().sram,'maxcover',image)).boot()
assert longcmd(c,'patch stage /bin/echo maxcover')=='Patch staged.',c.text()
assert len(chain(c,refs(c,'/bin/echo')[1]))==49
assert longcmd(c,'patch commit /bin/echo')=='Patch active.'
assert longcmd(c,'rm maxcover')=='Removed.'
assert longcmd(c,'echo test')=='Six bank cover OK',c.text()
assert not inspect(c.sram)[2],inspect(c.sram)[2]
c=CPU(c.sram).boot();assert longcmd(c,'echo test')=='Six bank cover OK'
assert longcmd(c,'patch restore /bin/echo')=='Factory restored.'
assert c.command('echo test')=='test'
assert longcmd(c,'patch rollback /bin/echo 1')=='Rollback active.'
assert longcmd(c,'echo test')=='Six bank cover OK'
assert not inspect(c.sram)[2]
print('PASS: 24,584-byte cover, 49 blocks, far call to bank 6, reboot, factory restore and rollback',flush=True)
