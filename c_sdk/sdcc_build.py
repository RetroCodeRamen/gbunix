#!/usr/bin/env python3
"""SDCC SM83 adapter for a small freestanding application profile.
A fixed bridge replaces cartridge startup; --argv adds main(argc,argv).
Data follows linked code; zero tail is omitted from disk. No heap.
"""
from pathlib import Path
import argparse, re, shutil, subprocess, tempfile
try: from .ihx2gbx import parse
except ImportError: from ihx2gbx import parse
from c_sdk.app_sdk import pack
ROOT=Path(__file__).resolve().parent

def map_areas(maptext):
    return {n:(int(a,16),int(sz,16)) for n,a,sz in re.findall(r'(?m)^\s*(_[A-Za-z][A-Za-z0-9_]*)\s+([0-9A-Fa-f]{4,8})\s+([0-9A-Fa-f]{4,8})(?:\s|$)',maptext)}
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
    areas=map_areas(maptext)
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
    for addr,value in data.items():
        if not src<=addr<src+n:image[addr-0xd000]=value
    for i in range(n):image[dst-0xd000+i]=data[src+i]
    # Native loader clears the entire bank and flag 1 disables the bump heap.
    payload=bytes(image).rstrip(b"\0")
    out=bytearray(pack(payload));out[7]=1;return bytes(out)

def build(source,compiler,argv=False,inspect=None):
    """Return the packed GBX. If inspect is given it is called once, after
    the packaged image is complete, with the build directory, final map,
    final IHX text and a relink(code_loc,data_loc,stem) helper. The hook is
    measurement-only and cannot change the returned bytes."""
    exe=shutil.which(compiler)
    if not exe:raise SystemExit('SDCC not found. Install SDCC with SM83 support and retry.')
    source=source.resolve()
    with tempfile.TemporaryDirectory() as td:
        p=Path(td); out=p/'app.ihx'
        data_base=0xe000
        if argv:
            wrapper=p/'startup.c'
            wrapper.write_text('#define main gb_user_main\n#include "'+str(source).replace('\\','/')+'"\n#undef main\n#include "argv_start.h"\n')
            source=wrapper
        flags=[exe,'-msm83','--sdcccall','0','--nostdlib','--no-std-crt0','-I'+str(ROOT/'sdcc')]
        # GBDK distributes target headers separately from the SDCC executable.
        inc=Path(exe).resolve().parent.parent/'include'
        if (inc/'stdarg.h').exists():flags+=['-I'+str(inc)]
        def run(args):
            subprocess.run(args,cwd=p,check=True)
        # Separate translation units and an indexed archive. Only referenced
        # object modules are extracted by ASlink.
        run(flags+['-c',str(source),'-o','app.rel'])
        lib=[]
        for unit in sorted((ROOT/'sdcc'/'lib').glob('*.c')):
            obj=unit.stem+'.rel'
            run(flags+['-c',str(unit),'-o',obj]);lib.append(obj)
        ar=Path(exe).resolve().with_name('sdar')
        if not ar.exists():ar=shutil.which('sdar')
        if not ar:raise ValueError('SDCC sdar required')
        run([str(ar),'-rc','gb.lib',*lib])
        def link(base):
            run(flags+['--no-std-crt0','--code-loc','0xd040','--data-loc',hex(base),'--out-fmt-ihx','app.rel','gb.lib','-o',str(out)])
            return out.with_suffix('.map').read_text()
        probe=map_areas(link(data_base))
        # Probe uses an out-of-arena data address and is NEVER packaged.
        end=max(a+n for k,(a,n) in probe.items() if n and k not in ('_DATA','_BSS','_INITIALIZED','_INITIALIZER'))
        data_base=(end+15)&~15
        if not 0xd040<=data_base<0xe000:raise ValueError('code exceeds application bank')
        mt=link(data_base)
        result=link_image(out.read_text(),mt,data_base)
        if inspect is not None:
            ihx=out.read_text()
            def relink(code_loc,data_loc,stem):
                target=p/(stem+'.ihx')
                run(flags+['--no-std-crt0','--code-loc',hex(code_loc),'--data-loc',hex(data_loc),'--out-fmt-ihx','app.rel','gb.lib','-o',str(target)])
                return target.read_text(),target.with_suffix('.map').read_text()
            inspect(dict(directory=p,map=mt,ihx=ihx,data_base=data_base,relink=relink,argv=argv,source=source))
        return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('output',type=Path);p.add_argument('--sdcc',default='sdcc');p.add_argument('--argv',action='store_true');a=p.parse_args();a.output.write_bytes(build(a.source,a.sdcc,a.argv));print(a.output)
if __name__=='__main__':main()
