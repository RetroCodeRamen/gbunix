from tools.version import VERSION as _TV, BANNER as _TB
from c_sdk import gbx
"""Factory ROMFS: every file byte, every native loader entry, malformed index, shadow policy."""
from tools.capture_screenshots import boot_recovery
from pathlib import Path
import json,struct,sys,tempfile,shutil
from tests.test import CPU,rom,sym
from tools.save_tool import inspect,import_file
from tests.test_slice import abi
from c_sdk.app_sdk import App,PUTS
from pyboy import PyBoy
from tools.capture_screenshots import tiles,wait,type_command,shell_has
P=Path(__file__).resolve().parent.parent
manifest=json.loads((P/'dist'/'ROM-MANIFEST.json').read_text())
def raw(c,slot,fd=0,count=0,offset=None):
 c.setpair(0,(fd<<8)|count)
 c.setpair(2,0xc700 if offset is None else offset)
 c.push(0xff80);c.pc=0x3000+3*slot;c.until(0xff80)
 return c.r[7],c.c
c=CPU().boot();baseline=bytes(c.sram)
assert not inspect(c.sram)[0] and not inspect(c.sram)[1]
for f in manifest['files']:
 name=f['name'];data=(P/'apps'/name).read_bytes()
 assert abi(c,0,path='/usr/bin/'+name)==(0,0),name
 assert raw(c,16,offset=len(data))==(0,0),name
 assert raw(c,1,count=1)==(0,0)
 assert raw(c,16,offset=len(data)+1)==(255,1)
 assert raw(c,1,count=1)==(0,0)
 assert raw(c,16,offset=0)==(0,0)
 assert raw(c,1,count=0)==(0,0)
 out=bytearray()
 for pos in range(0,len(data),251):
  n=min(251,len(data)-pos)
  assert raw(c,1,count=251)==(n,0),(name,pos)
  out.extend(c.m[0xc700:0xc700+n])
  assert c.rombank==1 and c.bank==0 and c.wbank==1
 assert out==data,name
 assert raw(c,1,count=255)==(0,0)
 assert raw(c,4)==(0,0)
 assert raw(c,1,count=1)==(0,0)
 assert raw(c,2,count=1)==(255,1)
 assert raw(c,5)==(255,1)
 assert raw(c,3)==(0,0)
 assert abi(c,9,path='/rom/usr/bin/'+name)==(255,1)
 # Stop at the actual application entry; interactive programs need not run to completion.
 d=CPU(bytearray(baseline)).boot()
 cmd=('/usr/bin/'+name).encode()+b'\0';d.m[0xc020:0xc020+len(cmd)]=cmd
 d.push(0xff80);d.pc=sym['execute'];d.until(0xd000,maxsteps=4000000)
 assert d.m[0xcb69]==1 and d.sram[4]==0xa5
 if data[:4]==b'GBX\x06':
  from c_sdk import segmented
  from kernel import proctable as T
  members=segmented.parse(data)
  for i,member in enumerate(members,1):
   slot=1 if i==1 else next(k for k in range(2,T.NDESC) if d.m[T.MAIL+k]==i*32 and d.m[T.WAIT+k]==2)
   bank=d.m[T.BANK+slot];base=d.m[T.XBASE+slot]*16
   expected=gbx.load(member,0xd000+base)
   assert d.wram[bank][base:base+len(expected)]==expected,(name,i)
  assert d.wbank==d.m[T.BANK+1]
 else:
  payload=gbx.parse(data).payload
  for i in range((len(payload)+4095)//4096):
   chunk=payload[i*4096:(i+1)*4096]
   assert d.wram[i+1][:len(chunk)]==chunk,(name,i)
  assert d.wbank==1
 assert d.rombank==1
assert bytes(c.sram)==baseline
assert c.command('hello')=='Hello from GBX!'
assert c.command('sdhello')=='Hello from SDCC!'
assert c.command('procdemo')=='P1: start\nP2: start\nP2: exit\nP1: reply 43\nP1: peer exit 7'
assert c.command('write /rom/usr/bin/hello x')=='Read-only ROM.'
assert c.command('rm /rom/usr/bin/hello')=='Read-only ROM.'
assert c.command('patch status /usr/bin/hello').startswith('Invalid patch')
a=App();a.address(0x21,'msg');a.address(0xcd,PUTS);a.emit(0xaf,0xc9);a.text('msg','User shadow')
c=CPU(import_file(c.sram,'hello',a.finish(),117)).boot()
assert c.command('hello')=='User shadow'
assert c.command('rm /usr/bin/hello')=='Removed.'
assert abi(c,6,path='/usr/bin/hello')[1]
assert abi(c,6,path='/rom/usr/bin/hello')[1]==0
assert not inspect(c.sram)[2]
# A malformed archive header disables the archive, not the shell or writable FS.
for mode in ('header','zero_length','outside','index_overlap','reserved'):
 image=bytearray(rom)
 idx=next(i for i,f in enumerate(manifest['files']) if f['name']=='hello')
 at=32768+8+20*idx
 if mode=='header':image[32768]^=1
 if mode=='zero_length':image[at+16:at+18]=b'\0\0'
 if mode=='outside':image[at+12:at+16]=struct.pack('<I',len(rom)-1)
 if mode=='index_overlap':image[at+12:at+16]=struct.pack('<I',32768)
 if mode=='reserved':image[at+18]=1
 d=CPU();d.rom=image;d.m[:32768]=image[:32768];d.boot()
 assert abi(d,0,path='/usr/bin/hello')==(255,1),mode
 assert d.command('echo recovered')=='recovered'
 assert d.command('write saved ok')=='Saved.'
 assert d.command('cat saved')=='ok'
 assert not inspect(d.sram)[2]
print('PASS: all factory files byte-for-byte via descriptors, every native loader entry and WRAM payload, 16-bit seeks/EOF/write rejection, user shadow and tombstone, malformed archive recovery, unchanged SRAM.',flush=True)
# No battery save at all: real CGB boot and ROM-only native commands.
with tempfile.TemporaryDirectory() as td:
 f=Path(td)/'blank.gbc';shutil.copyfile(P/'dist'/('gbunix-'+_TV+'.gbc'),f)
 g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
 try:
  g.set_emulation_speed(0);boot_recovery(g);wait(g,lambda:tiles(g).startswith(_TB.encode()),'blank boot')
  g.tick(30,False);type_command(g,'sdhello');wait(g,lambda:shell_has(g,'Hello from SDCC!'),'ROM SDCC executable')
  g.tick(30,False);type_command(g,'procdemo');wait(g,lambda:shell_has(g,'P1: peer exit 7'),'ROM cooperative group')
  g.tick(30,False);type_command(g,'fardemo');wait(g,lambda:shell_has(g,'Bank 1 restored'),'ROM segmented far calls')
  g.tick(30,False);type_command(g,'df');wait(g,lambda:shell_has(g,'0/240'),'zero SRAM data allocation')
  g.tick(30,False);type_command(g,'write note hello');wait(g,lambda:shell_has(g,'Saved.'),'user data')
 finally:g.stop(save=True)
 s=Path(str(f)+'.ram').read_bytes()
 files,blocks,errors=inspect(s);assert not errors and len(files)==1 and len(blocks)==0
print('PASS: actual PyBoy blank cartridge boot, ROM-only SDCC and cooperative group, zero allocated blocks before first user write.',flush=True)
