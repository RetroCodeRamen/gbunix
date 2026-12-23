#!/usr/bin/env python3
"""Offline v10 SRAM checker and /home file importer. Never edits input saves."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.version import VERSION as _TV, BANNER as _TB
SIZE=131072; MAP=0x1c10; REC=16; N=112; PATCH=0x1f00; HIST=0x1d10; J=0x1d00
ROM=(Path(__file__).resolve().parents[1]/'dist'/('gbunix-'+_TV+'.gbc')).read_bytes()
def decode_rom_records(rom):
 # Rebuild the historical record view for cover checks without changing SRAM.
 records=[]
 empty=0x4400
 if rom[empty:empty+3]!=bytes(3):raise ValueError('Invalid empty ROM body')
 cursor=empty+3
 for i in range(0x4000,empty,16):
  entry=rom[i:i+16]
  ptr=int.from_bytes(entry[12:14],'little')
  if ptr not in (empty,cursor) or not entry[0] or entry[11] or entry[15] not in (1,2):
   raise ValueError('Invalid ROM directory entry')
  end=rom.find(b'\0',ptr+2,min(ptr+50,0x8000))
  if end<0:raise ValueError('Unterminated ROM data')
  if ptr!=empty:cursor=end+1
  records.append(entry[:12]+rom[ptr+2:end].ljust(48,b'\0')+rom[ptr:ptr+2]+entry[14:])
 return records
ROMRECS=decode_rom_records(ROM)
DIRMAP=0x1dd0; MASK=0x1f80; FLAG_SPILL=DIRMAP+6; FLAG_DIRECT=127
def flag_offset(base):
 i=base-N
 if not 0<=i<FLAG_DIRECT+0x1dff-FLAG_SPILL:raise ValueError('Invalid overlay flag ID')
 return MASK+i if i<FLAG_DIRECT else FLAG_SPILL+i-FLAG_DIRECT
FACTORY_END=N+len(ROMRECS)+int.from_bytes(ROM[32772:32774],'little')
VSTART=next(N+i for i,r in enumerate(ROMRECS) if r[:12].split(b'\0')[0]==b'null')
def addr(i):return (1+(i-1)//16)*8192+((i-1)%16)*512
def record(s,i):return s[REC+i*64:REC+(i+1)*64]
def capacity(s):
 if len(s) not in (8192,32768,65536,131072) or s[:4]!=b'GBU\x0a':raise ValueError('Not a supported initialized v10 save')
 cap=s[6]-1 if s[6] else 240
 if cap not in (0,48,112,240) or (cap//16+1)*8192>len(s):raise ValueError('Save capacity marker exceeds image size')
 return cap
def inspect(s):
 cap=capacity(s)
 if s[J+8] or s[0x1e05]:raise ValueError('Pending/faulted journal: boot ROM recovery first')
 claimed={};files={};errors=[]
 def claim(i,owner,cover=0):
  data=bytearray();seen=set()
  if not i:errors.append(f'{owner}: missing block');return bytes(data)
  while i:
   if not 1<=i<=cap or i in seen:errors.append(f'{owner}: invalid/cyclic block {i}');break
   if i in claimed:errors.append(f'{owner}: shared block {i} with {claimed[i]}');break
   seen.add(i);claimed[i]=owner;p=addr(i);lo,typ,chk,_,hi=s[p:p+5];n=lo+256*hi;nxt=s[p+509];chunk=s[p+5:p+5+n]
   if n>504:errors.append(f'{owner}: invalid length {n}');break
   if s[MAP+i-1]!=1:errors.append(f'{owner}: block {i} unallocated')
   if typ!=cover or sum(chunk)&255!=chk:errors.append(f'{owner}: block {i} owner/checksum mismatch')
   if cover and s[p+3]!=(sum(ROMRECS[cover-N][12:62].split(b'\0')[0])&255):errors.append(f'{owner}: base mismatch at {i}')
   if s[p+510]!=(nxt^255):errors.append(f'{owner}: bad link complement at {i}');break
   if nxt and (n!=504):errors.append(f'{owner}: malformed continuation at {i}');break
   data.extend(chunk);i=nxt
  if not cover and len(data)>65520:errors.append(f'{owner}: oversized file')
  if cover and (len(data)>24592 or (ROMRECS[cover-N][:12].split(b'\0')[0]==b'putc.hook' and len(data)>255)):errors.append(f'{owner}: oversized cover')
  return bytes(data)
 records={i:record(s,i) for i in range(N) if record(s,i)[0]}
 siblings=set()
 bindings={}
 for base in range(N,N+6):
  slot=s[DIRMAP+base-N]
  flag=s[flag_offset(base)]
  if flag not in (0,1,3) or bool(slot)!=(flag==3):errors.append(f'directory {base}: invalid binding/flag')
  if slot:
   i=slot-1;r=records.get(i,b'')
   if not r or r[63]!=2 or r[12]!=base or r[62]!=ROMRECS[base-N][62] or i in bindings:
    errors.append(f'directory {base}: invalid binding record {i}')
   else:bindings[i]=base
 for base in range(N+6,FACTORY_END):
  flag=s[flag_offset(base)]
  virtual=N<=base<N+len(ROMRECS) and (ROMRECS[base-N][63]==2 or base>=VSTART)
  if flag not in (0,1,2) or virtual and flag:errors.append(f'factory {base}: invalid overlay flag {flag}')
 for i,r in records.items():
  raw=r[:12].split(b'\0')[0];name=raw.decode('ascii','replace');kind=r[63];parent=r[62]
  if len(raw)>11 or not raw or any(x<=32 or x>=127 or x==47 for x in raw) or raw in (b'.',b'..'):errors.append(f'record {i}: invalid name')
  key=(parent,bytes(raw))
  if key in siblings:errors.append(f'record {i}: duplicate sibling name')
  siblings.add(key)
  if kind==1:
   if r[12]:data=claim(r[12],f'file {i}:{name}')
   else:
    n=r[13];data=bytes(r[15:15+n])
    if n>47 or sum(data)&255!=r[14]:errors.append(f'record {i}: invalid inline length/checksum')
   files[i]=(name,parent,data)
  elif kind!=2:errors.append(f'record {i}: invalid kind {kind}')
  elif r[12] and i not in bindings:errors.append(f'record {i}: orphan directory binding')
  if parent!=255:
   pr=records.get(parent,b'') if parent<N else ROMRECS[parent-N] if parent-N<len(ROMRECS) else b''
   if not pr or not pr[0] or pr[63]!=2:errors.append(f'record {i}: invalid parent {parent}')
  # Walk only writable ancestors; immutable directory ancestry is fixed.
  seen={i};ancestor=parent
  while ancestor<N and ancestor in records:
   if ancestor in seen:errors.append(f'record {i}: cyclic directory ancestry');break
   seen.add(ancestor);ancestor=records[ancestor][62]
 for k,r in enumerate(ROMRECS):
  refs=list(s[PATCH+2*k:PATCH+2*k+2])+list(s[HIST+3*k:HIST+3*k+3])
  for j,i in enumerate(refs):
   if not i:continue
   if r[63]!=1:errors.append(f'ROM {k+N}: cover on directory')
   claim(i,f'cover {k+N}/{j}',k+N)
   if 1<=i<=cap and s[addr(i)+3]!=(sum(r[12:62].split(b'\0')[0])&255):errors.append(f'cover {k+N}/{j}: base mismatch')
 for i,v in enumerate(s[MAP:MAP+240],1):
  if i>cap and v:errors.append(f'block {i}: outside detected capacity')
  if v not in (0,1,2):errors.append(f'block {i}: bad allocation flag {v}')
  # V11 M3: 2 is ephemeral process backing, owned by no file and tagged
  # [53 'S', descriptor+1, generation, sequence]; reclaimed at boot.
  elif v==2:
   if i in claimed:errors.append(f'block {i}: process backing reachable from a file')
   elif i<=cap and not (s[addr(i)]==0x53 and 1<=s[addr(i)+1]<=9):errors.append(f'block {i}: untagged process backing')
  elif v and i not in claimed:errors.append(f'block {i}: allocated but unreachable')
 return files,claimed,errors

def import_file(s,name,data,parent=4):
 files,claimed,errors=inspect(s)
 if errors:raise ValueError('Save has integrity errors; run check first')
 try:n=name.encode('ascii')
 except UnicodeEncodeError:raise ValueError('ASCII name required') from None
 if not 1<=len(n)<=11 or any(x<=32 or x>=127 or x==47 for x in n) or name in ('.','..'):raise ValueError('Use 1–11 ASCII filename characters, no spaces or slashes')
 if parent==255 and name=='rom':raise ValueError('Reserved factory-view anchor')
 if any(record(s,i)[0] and record(s,i)[62]==parent and record(s,i)[:12].split(b'\0')[0]==n for i in range(N)):raise ValueError('Destination already exists')
 slot=next((i for i in range(N) if not record(s,i)[0]),None)
 free=[i for i in range(1,capacity(s)+1) if not s[MAP+i-1]];need=0 if len(data)<=47 else (len(data)+503)//504
 if len(data)>65520:raise ValueError('File exceeds 65,520 bytes')
 if slot is None or len(free)<need:raise ValueError('Insufficient free records or blocks')
 s=bytearray(s);ids=free[:need]
 for j,i in enumerate(ids):
  part=data[j*504:(j+1)*504];p=addr(i);s[p:p+512]=bytes(512);s[p:p+5]=bytes((len(part)&255,0,sum(part)&255,0,len(part)>>8));s[p+5:p+5+len(part)]=part;s[p+509]=ids[j+1] if j+1<need else 0;s[p+510]=s[p+509]^255;s[MAP+i-1]=1
 p=REC+slot*64;s[p:p+64]=bytes(64);s[p:p+len(n)]=n;s[p+12]=ids[0] if ids else 0
 if not ids:s[p+13]=len(data);s[p+14]=sum(data)&255;s[p+15:p+15+len(data)]=data
 s[p+62:p+64]=bytes((parent,1));assert not inspect(s)[2];return s

def local_bin(s):
 """Return a checked COPY with ordinary /usr/local/bin directories and its ID.
 Refuse shadowed /usr or conflicting components; never overwrite or relocate data."""
 if inspect(s)[2]:raise ValueError('Save has integrity errors; run check first')
 out=bytearray(s)
 def child(parent,name):
  return next((i for i in range(N) if record(out,i)[0] and record(out,i)[62]==parent and record(out,i)[:12].split(bytes(1))[0]==name),None)
 usr=N+4
 if child(255,b'usr') is not None:raise ValueError('Writable /usr shadows factory mount; repair explicitly first')
 for name in (b'local',b'bin'):
  slot=child(usr,name)
  if slot is not None:
   if record(out,slot)[63]!=2:raise ValueError('Install path conflicts with an existing file')
  else:
   slot=next((i for i in range(N) if not record(out,i)[0]),None)
   if slot is None:raise ValueError('Insufficient free directory records')
   pos=REC+slot*64;out[pos:pos+64]=bytes(64)
   out[pos:pos+len(name)]=name;out[pos+62:pos+64]=bytes((usr,2))
  usr=slot
 assert not inspect(out)[2]
 return out,usr

def import_local_bin(s,name,data):
 out,parent=local_bin(s)
 return import_file(out,name,data,parent)

def migrate_v8(s):
 """Convert an intact, cover-free v8 save to v9 without altering data banks.
 v8 ROM IDs 48..111 become 112..175. User slots and block IDs stay put.
 Refuse pending recovery/overlays instead of silently losing revisions.
 """
 if len(s)!=SIZE or s[:4]!=b'GBU\x08':raise ValueError('Expected raw 128 KiB v8 save')
 if s[4] or s[5] or s[0xd08]:raise ValueError('v8 save needs recovery with its original ROM before migration')
 if any(s[0xd10:0xd10+3*64]) or any(s[0x1f00:0x1f00+2*64]):raise ValueError('v8 save contains patch revisions; preserve it and export files with the original release first')
 out=bytearray(s);out[:8192]=bytes(8192);out[:4]=b'GBU\x0a'
 out[MAP:MAP+240]=s[0xc10:0xc10+240]
 for i in range(48):
  r=bytearray(record(s,i))
  if not r[0]:continue
  if r[63]==1 and not r[12]:raise ValueError("v8 file has no block")
  parent=r[62]
  if 48<=parent<112:r[62]=parent+64
  elif parent>=48 and parent!=255:raise ValueError(f'Invalid v8 parent ID: {parent}')
  out[REC+i*64:REC+(i+1)*64]=r
 files,_,errors=inspect(out)
 if any(len(data)>64512 for _,_,data in files.values()):errors.append('Invalid v8 file length')
 if errors:raise ValueError('v8 integrity check failed: '+'; '.join(errors))
 return compact_small(out)

def compact_small(s):
 """Offline compaction of checked chain-backed tiny files."""
 files,_,errors=inspect(s)
 if errors:raise ValueError('; '.join(errors))
 out=bytearray(s)
 for i,(_,_,data) in files.items():
  p=REC+i*64;head=out[p+12]
  if head and len(data)<=47:
   out[MAP+head-1]=0;out[p+12:p+62]=bytes(50)
   out[p+13]=len(data);out[p+14]=sum(data)&255;out[p+15:p+15+len(data)]=data
 assert not inspect(out)[2]
 return out

def migrate_v9(s):
 if len(s)!=SIZE or s[:4]!=b'GBU\x09':raise ValueError('Expected raw 128 KiB v9 save')
 if s[4] or s[5] or s[J+8]:raise ValueError('Recover v9 with its original ROM first')
 if any(s[HIST:HIST+192]) or any(s[PATCH:PATCH+128]):raise ValueError('v9 contains patch revisions; export with original ROM first')
 for i in range(N):
  r=record(s,i)
  if r[0] and r[63]==1 and not r[12]:raise ValueError('v9 file has no block')
 out=bytearray(s);out[3]=10
 return compact_small(out)

def import_home(s,name,data):return import_file(s,name,data,4)

def main():
 a=argparse.ArgumentParser(description=__doc__);sub=a.add_subparsers(dest='cmd',required=True);c=sub.add_parser('check');c.add_argument('save',type=Path);i=sub.add_parser('import');i.add_argument('save',type=Path);i.add_argument('input',type=Path);i.add_argument('name');i.add_argument('output',type=Path);group=i.add_mutually_exclusive_group();group.add_argument('--bin',action='store_true',help='legacy install in /usr/bin');group.add_argument('--local-bin',action='store_true',help='install in /usr/local/bin (preferred; create directories on copy)');m=sub.add_parser('migrate-v8',help='convert intact v8 user files into a new v10 save');m.add_argument('save',type=Path);m.add_argument('output',type=Path);m=sub.add_parser('migrate-v9');m.add_argument('save',type=Path);m.add_argument('output',type=Path);args=a.parse_args()
 try:
  s=args.save.read_bytes()
  if args.cmd=='check':
   files,blocks,errors=inspect(s);print(f'{len(files)} files; {len(blocks)}/{capacity(s)} referenced blocks')
   for _,(name,parent,data) in files.items():print(f'{name:11} {len(data):6} B parent={parent}')
   for e in errors:print('ERROR:',e)
   return int(bool(errors))
  if args.cmd in ('migrate-v8','migrate-v9'):
   out=(migrate_v8 if args.cmd=='migrate-v8' else migrate_v9)(s)
   with args.output.open('xb') as f:f.write(out)
   print(f'Migrated user files into {args.output}; original unchanged');return 0
  out=import_local_bin(s,args.name,args.input.read_bytes()) if args.local_bin else import_file(s,args.name,args.input.read_bytes(),(N+5) if args.bin else 4);
  with args.output.open('xb') as f:f.write(out)
  print(f'Imported {args.name} into {args.output}');return 0
 except (ValueError,OSError) as e:print('ERROR:',e);return 1
if __name__=='__main__':raise SystemExit(main())
