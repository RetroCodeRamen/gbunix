from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tests.test import CPU
from tools.save_tool import import_file,inspect
from tests.test_banked import longcmd
from tests.test_covers import chain
from tests.test_history import refs
from c_sdk.app_sdk import pack_banked,App,FAR_CALL,PUTS
from c_sdk.cc import compile_file
from c_sdk.sdcc_build import build,package
from c_sdk import gbx
from tempfile import TemporaryDirectory
import sys
P=Path(__file__).resolve().parent.parent
s=(P/'dist'/('gbunix-'+_TV+'-demo.sav')).read_bytes()
for name in ('uniq','tail','strings'):
 assert compile_file(P/'c_sdk'/'ports'/(name+'.c'))==(P/'apps'/name).read_bytes()
c=CPU(bytearray(s)).boot()
cases=[('uniq repeat.txt','alpha\nbeta\nalpha'),('uniq -c repeat.txt','2 alpha\n1 beta\n2 alpha'),('uniq -d repeat.txt','alpha\nalpha'),('uniq -u repeat.txt','beta'),('tail -2 sample.txt','alpha again\nlast line'),('tail -0 sample.txt',''),('tail sample.txt','alpha beta\ngamma delta\nalpha again\nlast line'),('strings words.bin','HELLO\nworld!'),('uniq absent','Exit: 0x02'),('tail absent','Exit: 0x02'),('strings absent','Exit: 0x02')]
for cmd,expected in cases:
 got=c.command(cmd);assert got==expected,(cmd,got,expected)
print('PASS: 11 demo utility cases; deterministic C builds',flush=True)
# Independently compile initialized data and BSS through the GBX5 linker.
with TemporaryDirectory() as td:
 p=Path(td)/'init.c'
 p.write_text("#include <stdio.h>\nvolatile char value='Z'; volatile char zero; int main(void){putchar(value);return zero;}")
 def inspect_link(ctx):
  for bad in (ctx['map'].replace('_main','_other'),ctx['map'].replace('_INITIALIZED','_INVALID')):
   try:package(ctx['modules'](),bad,ctx['ihx'])
   except ValueError:pass
   else:raise AssertionError('inconsistent linker map accepted')
 image=build(p,sys.argv[1] if len(sys.argv)>1 else 'sdcc',inspect=inspect_link)
assert gbx.parse(image).kind==1
c=CPU(import_file(CPU().boot().sram,'init',image,117)).boot();assert c.command('init')=='Z'
print('PASS: initialized data, BSS, inconsistent linker metadata rejection',flush=True)
# Max banked executable with real far-call in bank 6. Independent source copy.
a=App();a.emit(0x06,6);a.address(0x21,0xd000);a.address(0xcd,FAR_CALL);a.emit(0xc9)
b=App();b.address(0x21,'m');b.address(0xcd,PUTS);b.emit(0xaf,0xc9);b.text('m','Six bank cover OK')
image=pack_banked([a.raw(),b'\xc9',b'\xc9',b'\xc9',b'\xc9',b.raw().ljust(4096,b'\0')]);assert len(image)==24592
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
print('PASS: 24,592-byte cover, 49 blocks, far call to bank 6, reboot, factory restore and rollback',flush=True)
