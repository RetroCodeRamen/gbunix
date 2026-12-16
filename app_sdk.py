#!/usr/bin/env python3
"""Independent GBX/3 packer and example SM83 application builder.
No dependency on the kernel builder or its internal symbols.
"""
import argparse, struct
from pathlib import Path
BASE=0xD000
PUTS=0x3018; CREATE=0x301B; WRITE=0x3006; ALLOC=0x3033

def pack(code):
 if not 1<=len(code)<=4096: raise ValueError('Native image must be 1..4096 bytes')
 return b'GBX\x03'+struct.pack('<H',len(code))+b'\0\0'+code

class App:
 def __init__(self):self.code=bytearray();self.labels={};self.fix=[]
 def emit(self,*values):self.code.extend(values)
 def address(self,op,value):
  self.emit(op)
  if isinstance(value,str):self.fix.append((len(self.code),value));value=0
  self.code.extend(struct.pack('<H',value))
 def label(self,n):self.labels[n]=BASE+len(self.code)
 def text(self,n,s):self.label(n);self.code.extend(s.encode('ascii')+b'\0')
 def finish(self):
  for p,n in self.fix:self.code[p:p+2]=struct.pack('<H',self.labels[n])
  return pack(bytes(self.code))

def examples():
 a=App();a.address(0x21,'msg');a.address(0xcd,PUTS);a.emit(0xaf,0xc9);a.text('msg','Hello from GBX!');hello=a.finish()
 a=App();a.address(0xcd,PUTS);a.emit(0xaf,0xc9);args=a.finish()
 a=App();a.address(0x21,'path');a.address(0xcd,CREATE);a.address(0xda,'fail');a.emit(0x47);a.address(0x21,'msg');a.emit(0x0e,8);a.address(0xcd,WRITE);a.address(0xda,'fail');a.emit(0xfe,8);a.address(0xc2,'fail');a.address(0x21,'ok');a.address(0xcd,PUTS);a.emit(0xaf,0xc9);a.label('fail');a.emit(0x3e,1,0xc9);a.text('path','/home/app.txt');a.text('msg','GBX file');a.text('ok','File written.');filedemo=a.finish()
 a=App();a.address(0x01,512);a.address(0xcd,ALLOC);a.address(0xda,'fail');a.emit(0x36,65,0x23,0x36,0,0x2b);a.address(0xcd,PUTS);a.address(0x01,4096);a.address(0xcd,ALLOC);a.address(0xd2,'fail');a.emit(0xaf,0xc9);a.label('fail');a.emit(0x3e,2,0xc9);allocdemo=a.finish()
 # A second-block message proves native code/data loading across storage boundaries.
 a=App();a.address(0x21,'msg');a.address(0xcd,PUTS);a.emit(0xaf,0xc9);a.code.extend(bytes(600));a.text('msg','Chained GBX works!');bigdemo=a.finish()
 return {'hello':hello,'args':args,'filedemo':filedemo,'allocdemo':allocdemo,'bigdemo':bigdemo}

def main():
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True);b=sub.add_parser('pack');b.add_argument('raw',type=Path);b.add_argument('output',type=Path);e=sub.add_parser('examples');e.add_argument('directory',type=Path);a=p.parse_args()
 if a.cmd=='pack':a.output.write_bytes(pack(a.raw.read_bytes()))
 else:
  a.directory.mkdir(parents=True,exist_ok=True)
  for n,data in examples().items():(a.directory/n).write_bytes(data)
if __name__=='__main__':main()
