"""Banked archive and MBC5 9-bit copy tests with real SDCC and PyBoy."""
from tools.version import VERSION as _TV, BANNER as _TB
from tools.capture_screenshots import boot_recovery
from pathlib import Path
import sys,json,struct,tempfile,shutil
from tests.test import CPU,rom,sym
from kernel.rompack import verify,pack,SERVICE_OFFSET,SERVICE_CAPACITY
from tools.save_tool import import_file,inspect
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
from pyboy import PyBoy
from tools.capture_screenshots import tiles,wait,type_command,shell_has
P=Path(__file__).resolve().parent.parent
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
manifest=json.loads((P/'dist'/'ROM-MANIFEST.json').read_text())
assert verify(rom,manifest,P/'apps')==len(manifest['files'])
assert pack(rom[:32768],P/'apps',rom[SERVICE_OFFSET:SERVICE_OFFSET+SERVICE_CAPACITY])[0]==rom
# Header-controlled fixture tests the full 9-bit register range, without
# inflating the actual release. Write distinct patterns near bank edges.
fixture=bytearray(rom).ljust(8*1024*1024,b'\xff')
fixture[0x148]=8
for bank in (255,256,511):
 for off in (0,16368):
  fixture[bank*16384+off:bank*16384+off+16]=bytes((bank*19+off+i)&255 for i in range(16))
# Low/high bank alias check: 256 must differ from bank 0.
fixture[256*16384:256*16384+16]=b'HIGH BANK 256!!!'
fixture[0x14d]=(-sum(fixture[0x134:0x14d])-25)&255
fixture[0x14e:0x150]=b'\0\0';fixture[0x14e:0x150]=struct.pack('>H',sum(fixture)&65535)

def cpu_for(image):
 c=CPU();c.rom=image;c.m[:32768]=image[:32768];return c.boot()

def read(c,bank,off,dest,n):
 sp=c.sp
 for x in (n,dest,off,bank):c.push(x)
 c.runfunc('sd_rom_read');v=c.pair(1);c.sp+=8;assert c.sp==sp
 return v
for image in (rom,fixture):
 c=cpu_for(image)
 c.write(0x4000,13);c.write(0xff70,4)
 before=bytes(c.sram)
 # Entire factory archive read by kernel, with repeated cross-bank reads.
 for pos in range(32768,32768+manifest['index_bytes']+manifest['payload_bytes'],251):
  n=min(251,32768+manifest['index_bytes']+manifest['payload_bytes']-pos)
  assert read(c,pos//16384,pos%16384,0xd100,n)==n
  assert c.wram[4][0x100:0x100+n]==image[pos:pos+n]
  assert c.rombank==1 and c.bank==13 and c.wbank==4
 assert read(c,0,0x100,0xd100,64)==64
 assert c.wram[4][0x100:0x140]==image[0x100:0x140]
 limit=len(image)//16384
 for bank,off,n in [(limit-1,16383,1),(2,16383,2),(0,16383,255),(limit-1,16384,0)]:
  got=read(c,bank,off,0xd100,n)
  if off==16384:assert got==65535
  else:assert got==n and c.wram[4][0x100:0x100+n]==image[bank*16384+off:bank*16384+off+n]
 for bank,off,dst,n in [(limit,0,0xd100,1),(limit-1,16383,0xd100,2),(65535,0,0xd100,1),(2,0,0xcfff,1),(2,0,0xe000,1),(2,0,0xdfff,2),(2,0,0xd100,256)]:
  assert read(c,bank,off,dst,n)==65535,(bank,off,dst,n)
  assert c.rombank==1 and c.bank==13 and c.wbank==4
 assert read(c,2,0,0xd100,0)==0
 if limit==512:
  assert read(c,255,16368,0xd100,32)==32
  assert c.wram[4][0x100:0x120]==image[256*16384-16:256*16384+16]
  assert read(c,511,16368,0xd100,16)==16
  assert c.wram[4][0x100:0x110]==image[-16:]
 assert bytes(c.sram)==before
print('PASS: complete ROM payload via kernel reader, archive byte identity, bounds, exact and crossed bank edges, 9-bit MBC5 and independent SRAM/WRAM selection.',flush=True)

# Execute actual native code under PyBoy's MBC5 and timer emulation.
def source(image):
 limit=len(image)//16384
 cases=[(0,0x100,64),(1,16380,16),(2,16375,32),(limit-1,16368,16)]
 if limit==512:cases.extend([(255,16368,32),(256,0,16)])
 arrays=[];checks=[]
 for i,(bank,off,n) in enumerate(cases):
  data=image[bank*16384+off:bank*16384+off+n]
  arrays.append('static const unsigned char expected%d[]={%s};'%(i,','.join(map(str,data))))
  checks.append('if(gb_rom_read(%d,%d,b+1,%d)!=%d||memcmp(b+1,expected%d,%d)||b[0]!=0xa5||b[%d]!=0xa5)return %d;'%(bank,off,n,n,i,n,n+1,10+i))
  checks.append('memset(b,0xa5,sizeof b);')
 return '''
#include "gbunix.h"
#include "process.h"
#include <string.h>
static unsigned char b[260];
'''+ '\n'.join(arrays)+'''
int main(void){
 int before,i;
 memset(b,0xa5,sizeof b);
'''+ '\n'.join(checks)+'''
 if(gb_rom_read(%d,0,b,1)!=-1||gb_rom_read(%d,16383,b,2)!=-1||gb_rom_read(2,0,b,256)!=-1||gb_rom_read(2,0,(void*)0xcfff,1)!=-1)return 30;
 before=proc_info(1,PROC_TICKS);
 for(i=0;i<80;++i)if(gb_rom_read(2,16300,b,255)!=255)return 31;
 if(proc_info(1,PROC_TICKS)==before)return 32;
 if(sleep_ticks(3)||proc_info(0,PROC_TICKS)<3)return 33;
 gb_puts("ROM banks OK");return 0;
}
'''%(limit,limit-1)

with tempfile.TemporaryDirectory() as td:
 root=Path(td)
 for tag,image in [('release',rom),('high',fixture)]:
  src=root/'romtest.c';src.write_text(source(image))
  app=pack_leader(build(src,compiler))
  s=import_file(CPU().boot().sram,'romtest',app,117)
  assert not inspect(s)[2]
  file=root/(tag+'.gbc');file.write_bytes(image);Path(str(file)+'.ram').write_bytes(s)
  g=PyBoy(str(file),window='null',cgb=True,sound_emulated=False)
  try:
   g.set_emulation_speed(0);boot_recovery(g);wait(g,lambda:tiles(g).startswith(_TB.encode()),'boot '+tag)
   g.tick(30,False);type_command(g,'romtest')
   wait(g,lambda:shell_has(g,'ROM banks OK'),'native bank read '+tag,frames=1800)
   assert g.memory[0xff07]&4==0 and g.memory[0xc680]==0
   g.tick(30,False);type_command(g,'echo restored');wait(g,lambda:shell_has(g,'restored'),'kernel bank restoration')
  finally:g.stop(save=False)
  print('PASS: PyBoy '+tag+' cartridge, actual SDCC reader, cross-bank bytes, timer progress during reads, idle wake and kernel restoration.',flush=True)
