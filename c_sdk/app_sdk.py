#!/usr/bin/env python3
"""Independent GBX/4 packer and example SM83 application builder.
No dependency on the kernel builder or its internal symbols.
"""
import argparse, struct
from pathlib import Path
BASE=0xD000
PUTS=0x3018; CREATE=0x301B; WRITE=0x3006; ALLOC=0x3033; BANK_ALLOC=0x3036; BANK_FREE=0x3039; BANK_READ=0x303c; BANK_WRITE=0x303f

def pack(code):
 if not 1<=len(code)<=4096: raise ValueError('Native image must be 1..4096 bytes')
 return b'GBX\x04'+struct.pack('<H',len(code))+b'\0\0'+code

FAR_CALL=0x3045

def pack_banked(images):
 """Link each image at D000. Pad all but the last to 4 KiB."""
 if not 1<=len(images)<=6 or any(not 1<=len(x)<=4096 for x in images):
  raise ValueError('Need 1..6 images, each 1..4096 bytes')
 code=b''.join(x.ljust(4096,b'\0') if i<len(images)-1 else x for i,x in enumerate(images))
 return b'GBX\x04'+struct.pack('<HBB',len(code),len(images)-1,0)+code

class App:
 def __init__(self):self.code=bytearray();self.labels={};self.fix=[]
 def emit(self,*values):self.code.extend(values)
 def address(self,op,value):
  self.emit(op)
  if isinstance(value,str):self.fix.append((len(self.code),value));value=0
  self.code.extend(struct.pack('<H',value))
 def label(self,n):self.labels[n]=BASE+len(self.code)
 def text(self,n,s):self.label(n);self.code.extend(s.encode('ascii')+b'\0')
 def raw(self):
  for p,n in self.fix:self.code[p:p+2]=struct.pack('<H',self.labels[n])
  return bytes(self.code)
 def finish(self):return pack(self.raw())

def pack_hook(code):
 if not 1<=len(code)<=251: raise ValueError("Hook code must be 1..251 bytes")
 return b"GBH\x01"+code

def upper_hook():
 # GBH/1, linked at D000: ASCII lowercase -> uppercase, all other bytes unchanged.
 return pack_hook(bytes.fromhex('fe61da0cd0fe7bd20cd0d620c9'))

def examples():
 a=App();a.address(0x21,'msg');a.address(0xcd,PUTS);a.emit(0xaf,0xc9);a.text('msg','Hello from GBX!');hello=a.finish()
 a=App();a.address(0xcd,PUTS);a.emit(0xaf,0xc9);args=a.finish()
 a=App();a.address(0x21,'path');a.address(0xcd,CREATE);a.address(0xda,'fail');a.emit(0x47);a.address(0x21,'msg');a.emit(0x0e,8);a.address(0xcd,WRITE);a.address(0xda,'fail');a.emit(0xfe,8);a.address(0xc2,'fail');a.address(0x21,'ok');a.address(0xcd,PUTS);a.emit(0xaf,0xc9);a.label('fail');a.emit(0x3e,1,0xc9);a.text('path','/home/app.txt');a.text('msg','GBX file');a.text('ok','File written.');filedemo=a.finish()
 a=App();a.address(0x01,512);a.address(0xcd,ALLOC);a.address(0xda,'fail');a.emit(0x36,65,0x23,0x36,0,0x2b);a.address(0xcd,PUTS);a.address(0x01,4096);a.address(0xcd,ALLOC);a.address(0xd2,'fail');a.emit(0xaf,0xc9);a.label('fail');a.emit(0x3e,2,0xc9);allocdemo=a.finish()
 # A second-block message proves native code/data loading across storage boundaries.
 a=App();a.address(0x21,'msg');a.address(0xcd,PUTS);a.emit(0xaf,0xc9);a.code.extend(bytes(600));a.text('msg','Chained GBX works!');bigdemo=a.finish()
 # Real native caller writes/reads at the end of a separate WRAM bank.
 a=App();a.address(0xcd,BANK_ALLOC);a.address(0xda,'fail');a.address(0xea,'page');a.emit(0x47,0x0e,8);a.address(0x21,4088);a.address(0x11,'msg');a.address(0xcd,BANK_WRITE);a.address(0xda,'fail');a.emit(0xfe,8);a.address(0xc2,'fail');a.address(0xfa,'page');a.emit(0x47,0x0e,8);a.address(0x21,4088);a.address(0x11,'buf');a.address(0xcd,BANK_READ);a.address(0xda,'fail');a.emit(0xfe,8);a.address(0xc2,'fail');a.address(0xfa,'page');a.emit(0x47);a.address(0xcd,BANK_FREE);a.address(0xda,'fail');a.address(0x21,'buf');a.address(0xcd,PUTS);a.emit(0xaf,0xc9);a.label('fail');a.emit(0x3e,3,0xc9);a.label('page');a.emit(0);a.text('msg','Bank OK');a.label('buf');a.code.extend(bytes(8));bankdemo=a.finish()
 return {'hello':hello,'args':args,'filedemo':filedemo,'allocdemo':allocdemo,'bigdemo':bigdemo,'bankdemo':bankdemo}

def main():
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True);b=sub.add_parser('pack');b.add_argument('raw',type=Path);b.add_argument('output',type=Path);k=sub.add_parser('pack-banked');k.add_argument('output',type=Path);k.add_argument('images',nargs='+',type=Path);h=sub.add_parser('pack-hook');h.add_argument('raw',type=Path);h.add_argument('output',type=Path);e=sub.add_parser('examples');e.add_argument('directory',type=Path);a=p.parse_args()
 if a.cmd=='pack':a.output.write_bytes(pack(a.raw.read_bytes()))
 elif a.cmd=='pack-banked':a.output.write_bytes(pack_banked([p.read_bytes() for p in a.images]))
 elif a.cmd=='pack-hook':a.output.write_bytes(pack_hook(a.raw.read_bytes()))
 else:
  a.directory.mkdir(parents=True,exist_ok=True)
  for n,data in examples().items():(a.directory/n).write_bytes(data)
  (a.directory/'upper.gbh').write_bytes(upper_hook())
if __name__=='__main__':main()
