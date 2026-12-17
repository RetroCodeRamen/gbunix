#!/usr/bin/env python3
"""SDCC SM83 adapter for a small freestanding application profile.
A fixed bridge replaces cartridge startup; --argv adds main(argc,argv).
Data is materialized in GBX. No heap. Data starts at DF00 or DC00 (--argv).
"""
from pathlib import Path
import argparse, re, shutil, subprocess, tempfile
try: from .ihx2gbx import parse
except ImportError: from ihx2gbx import parse
from app_sdk import pack
ROOT=Path(__file__).resolve().parent

def link_image(text,maptext,data_base=0xdf00):
    data,entry=parse(text)
    # ASlink map uses hexadecimal address then symbol; reject ambiguous or missing entry.
    hits={int(m,16) for m in re.findall(r'(?m)^\s*(?:[A-Za-z]:\s*)?([0-9a-fA-F]{4,8})\s+_main(?:\s|$)',maptext)}
    if len(hits)!=1:raise ValueError('Cannot find unique _main address in SDCC map')
    main=hits.pop()
    if not 0xd040<=main<data_base or main not in data:raise ValueError('main must be linked in the code region')
    if entry is not None and entry!=main:raise ValueError('unexpected linker entry point')
    if any(a<0xd040 for a in data):raise ValueError('unexpected bytes in CRT area')
    # Check ASlink area table, fail closed if the map lacks the required sections.
    areas={n:(int(a,16),int(sz,16)) for n,a,sz in re.findall(r'(?m)^\s*(_[A-Za-z][A-Za-z0-9_]*)\s+([0-9A-Fa-f]{4,8})\s+([0-9A-Fa-f]{4,8})(?:\s|$)',maptext)}
    if '_CODE' not in areas:raise ValueError('Missing _CODE area in linker map')
    for name,(addr,size) in areas.items():
        if not size:continue
        if name in ('_GSINIT','_GSFINAL','_HOME','_HEADER','_BSEG','_HEAP'):
            raise ValueError('unsupported startup/data area '+name)
        if name in ('_DATA','_BSS','_INITIALIZED'):
            if not data_base<=addr or addr+size>0xe000:raise ValueError('data outside reserved data region')
        elif name=='_INITIALIZER':
            if not 0xd040<=addr or addr+size>0xe000 or (addr<data_base<addr+size):raise ValueError('initializer outside image')
        elif not 0xd040<=addr or addr+size>data_base:raise ValueError('section outside code area '+name)
    # Reject overlapping nonempty areas and mismatched initialization pairs.
    occupied=sorted((addr,addr+size,name) for name,(addr,size) in areas.items() if size)
    for a,b in zip(occupied,occupied[1:]):
        if a[1]>b[0]:raise ValueError('overlapping linker areas')
    src,n=areas.get('_INITIALIZER',(0,0)); dst,m=areas.get('_INITIALIZED',(0,0))
    if n!=m:raise ValueError('initializer length mismatch')
    if any(a not in data for a in range(src,src+n)):raise ValueError('missing initializer bytes')
    if any(not any(lo<=a<hi and name not in ('_DATA','_BSS','_INITIALIZED') for lo,hi,name in occupied) for a in data):raise ValueError('HEX byte outside declared code/initializer areas')
    # Stack-based __sdcccall(0): args at SP+2, 16-bit return in DE.
    image=bytearray(4096) # full reservation: no bump heap; data starts zero.
    image[:5]=bytes((0xcd,main&255,main>>8,0x7b,0xc9)) # CALL _main; LD A,E; RET
    image[0x10:0x10+11]=bytes.fromhex('210200392a666fcd1830c9')
    image[0x20:0x20+9]=bytes.fromhex('210200397ecd1530c9')
    # getchar returns 0..255 in DE, or -1 on carry/EOF.
    image[0x30:0x30+13]=bytes.fromhex('cd4230da3ad05f1600c911ffff')
    image[0x3d]=0xc9
    for addr,value in data.items():image[addr-0xd000]=value
    for i in range(n):image[dst-0xd000+i]=data[src+i]
    return pack(bytes(image))

def build(source,compiler,argv=False):
    exe=shutil.which(compiler)
    if not exe:raise SystemExit('SDCC not found. Install SDCC with SM83 support and retry.')
    source=source.resolve()
    with tempfile.TemporaryDirectory() as td:
        p=Path(td); out=p/'app.ihx'
        data_base=0xdc00 if argv else 0xdf00
        if argv:
            wrapper=p/'startup.c'
            wrapper.write_text('#define main gb_user_main\n#include "'+str(source).replace('\\','/')+'"\n#undef main\n#include "argv_start.h"\n')
            source=wrapper
        subprocess.run([exe,'-msm83','--sdcccall','0','--no-std-crt0','--nostdlib','--code-loc','0xd040','--data-loc',hex(data_base),'--out-fmt-ihx','-I'+str(ROOT/'sdcc'),str(source),'-o',str(out)],cwd=p,check=True)
        return link_image(out.read_text(),out.with_suffix('.map').read_text(),data_base)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('output',type=Path);p.add_argument('--sdcc',default='sdcc');p.add_argument('--argv',action='store_true');a=p.parse_args();a.output.write_bytes(build(a.source,a.sdcc,a.argv));print(a.output)
if __name__=='__main__':main()
