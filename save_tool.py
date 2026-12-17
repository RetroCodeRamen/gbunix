#!/usr/bin/env python3
"""Offline v8 SRAM checker and /home file importer. Never edits input saves."""
import argparse
from pathlib import Path
SIZE=131072; MAP=0xc10; REC=16; N=48; PATCH=0x1f00; HIST=0xd10; J=0xd00
ROM=Path(__file__).with_name('gbunix-0.6.1.gbc').read_bytes()
ROMRECS=[ROM[i:i+64] for i in range(0x4000,0x5000,64) if ROM[i]]
def addr(i):return (1+(i-1)//16)*8192+((i-1)%16)*512
def record(s,i):return s[REC+i*64:REC+(i+1)*64]
def inspect(s):
 if len(s)!=SIZE or s[:4]!=b'GBU\10':raise ValueError('Not an initialized raw 128 KiB v8 save')
 if s[J+8]:raise ValueError('Pending/faulted journal: boot ROM recovery first')
 claimed={};files={};errors=[]
 def claim(i,owner,cover=0):
  data=bytearray();seen=set()
  if not i:errors.append(f'{owner}: missing block');return bytes(data)
  while i:
   if not 1<=i<=240 or i in seen:errors.append(f'{owner}: invalid/cyclic block {i}');break
   if i in claimed:errors.append(f'{owner}: shared block {i} with {claimed[i]}');break
   seen.add(i);claimed[i]=owner;p=addr(i);lo,typ,chk,_,hi=s[p:p+5];n=lo+256*hi;nxt=s[p+509];chunk=s[p+5:p+5+n]
   if n>504:errors.append(f'{owner}: invalid length {n}');break
   if s[MAP+i-1]!=1:errors.append(f'{owner}: block {i} unallocated')
   if typ!=cover or sum(chunk)&255!=chk:errors.append(f'{owner}: block {i} owner/checksum mismatch')
   if cover and s[p+3]!=(sum(ROMRECS[cover-N][12:62].split(b'\0')[0])&255):errors.append(f'{owner}: base mismatch at {i}')
   if s[p+510]!=(nxt^255):errors.append(f'{owner}: bad link complement at {i}');break
   if nxt and (n!=504):errors.append(f'{owner}: malformed continuation at {i}');break
   data.extend(chunk);i=nxt
  if not cover and len(data)>64512:errors.append(f'{owner}: oversized file')
  if cover and (len(data)>24584 or (ROMRECS[cover-N][:12].split(b'\0')[0]==b'putc.hook' and len(data)>255)):errors.append(f'{owner}: oversized cover')
  return bytes(data)
 for i in range(N):
  r=record(s,i)
  if not r[0]:continue
  name=r[:12].split(b'\0')[0].decode('ascii','replace');kind=r[63];parent=r[62]
  if kind==1:files[i]=(name,parent,claim(r[12],f'file {i}:{name}'))
  elif kind!=2:errors.append(f'record {i}: invalid kind {kind}')
  if parent!=255:
   pr=record(s,parent) if parent<N else ROMRECS[parent-N] if parent-N<len(ROMRECS) else b''
   if not pr or not pr[0] or pr[63]!=2:errors.append(f'record {i}: invalid parent {parent}')
 for k,r in enumerate(ROMRECS):
  refs=list(s[PATCH+2*k:PATCH+2*k+2])+list(s[HIST+3*k:HIST+3*k+3])
  for j,i in enumerate(refs):
   if not i:continue
   if r[63]!=1:errors.append(f'ROM {k+N}: cover on directory')
   claim(i,f'cover {k+N}/{j}',k+N)
   if 1<=i<=240 and s[addr(i)+3]!=(sum(r[12:62].split(b'\0')[0])&255):errors.append(f'cover {k+N}/{j}: base mismatch')
 for i,v in enumerate(s[MAP:MAP+240],1):
  if v not in (0,1):errors.append(f'block {i}: bad allocation flag {v}')
  if v and i not in claimed:errors.append(f'block {i}: allocated but unreachable')
 return files,claimed,errors

def import_file(s,name,data,parent=4):
 files,claimed,errors=inspect(s)
 if errors:raise ValueError('Save has integrity errors; run check first')
 try:n=name.encode('ascii')
 except UnicodeEncodeError:raise ValueError('ASCII name required') from None
 if not 1<=len(n)<=11 or any(x<=32 or x>=127 or x==47 for x in n) or name in ('.','..'):raise ValueError('Use 1–11 ASCII filename characters, no spaces or slashes')
 if any(record(s,i)[0] and record(s,i)[62]==parent and record(s,i)[:12].split(b'\0')[0]==n for i in range(N)):raise ValueError('Destination already exists')
 slot=next((i for i in range(N) if not record(s,i)[0]),None)
 free=[i for i in range(1,241) if not s[MAP+i-1]];need=max(1,(len(data)+503)//504)
 if len(data)>64512:raise ValueError('File exceeds 64,512 bytes')
 if slot is None or len(free)<need:raise ValueError('Insufficient free records or blocks')
 s=bytearray(s);ids=free[:need]
 for j,i in enumerate(ids):
  part=data[j*504:(j+1)*504];p=addr(i);s[p:p+512]=bytes(512);s[p:p+5]=bytes((len(part)&255,0,sum(part)&255,0,len(part)>>8));s[p+5:p+5+len(part)]=part;s[p+509]=ids[j+1] if j+1<need else 0;s[p+510]=s[p+509]^255;s[MAP+i-1]=1
 p=REC+slot*64;s[p:p+64]=bytes(64);s[p:p+len(n)]=n;s[p+12]=ids[0];s[p+62:p+64]=bytes((parent,1));assert not inspect(s)[2];return s

def import_home(s,name,data):return import_file(s,name,data,4)

def main():
 a=argparse.ArgumentParser(description=__doc__);sub=a.add_subparsers(dest='cmd',required=True);c=sub.add_parser('check');c.add_argument('save',type=Path);i=sub.add_parser('import');i.add_argument('save',type=Path);i.add_argument('input',type=Path);i.add_argument('name');i.add_argument('output',type=Path);i.add_argument('--bin',action='store_true',help='install in /usr/bin');args=a.parse_args()
 try:
  s=args.save.read_bytes()
  if args.cmd=='check':
   files,blocks,errors=inspect(s);print(f'{len(files)} files; {len(blocks)}/240 referenced blocks')
   for _,(name,parent,data) in files.items():print(f'{name:11} {len(data):6} B parent={parent}')
   for e in errors:print('ERROR:',e)
   return int(bool(errors))
  out=import_file(s,args.name,args.input.read_bytes(),53 if args.bin else 4);
  with args.output.open('xb') as f:f.write(out)
  print(f'Imported {args.name} into {args.output}');return 0
 except (ValueError,OSError) as e:print('ERROR:',e);return 1
if __name__=='__main__':raise SystemExit(main())
