"""Verify the documented ABI slots and factory catalog against compiled bytes."""
from pathlib import Path
import re,json
from kernel.rompack import verify
ROOT=Path(__file__).resolve().parents[1]
manifest=json.loads((ROOT/'dist/ROM-MANIFEST.json').read_text())
# The ROM under test is this tree's build (contract C-027f P6), not the
# release named in docs/ABI.md.
from tools.version import VERSION as version
rom=(ROOT/'dist'/f'gbunix-{version}.gbc').read_bytes()
symbols={n:int(a,16) for a,n in (l.split() for l in (ROOT/'dist/symbols.txt').read_text().splitlines())}
from c_sdk import syscalls as S
from tools.rebuild_factory import header_offsets
abi_text=(ROOT/'docs/ABI.md').read_text()
rows=re.findall(r'^\| ([0-9A-F]{4}) \| ([a-zA-Z_][a-zA-Z_0-9]*) \|', abi_text,re.M)
assert len(rows)==len(S.DIRECT)==S.GATE_ID
for (i,label,name,cls),(address,doc) in zip(S.DIRECT,rows):
    a=int(address,16)
    assert a==S.address(i) and doc==label and rom[a]==0xc3,(a,label,doc)
    assert int.from_bytes(rom[a+1:a+3],'little')==symbols[label],(a,label)
# Gate and extended table: the bytes the registry promises.
assert symbols['sys_gate']==S.GATE and rom[S.GATE:S.GATE+4]==bytes([0xd6,S.FIRST_EXT,0xfe,len(S.EXTENDED)])
ext=re.findall(r'^\| ([0-9]{3}) \| ([a-z_]+) \| (resident|service) \|',abi_text,re.M)
assert [(int(i),n,k) for i,n,k in ext]==[(i,n,k) for i,n,k,_,_ in S.EXTENDED],ext
table=symbols['sys_ext_table']
for k,(i,name,kind,label,_) in enumerate(S.EXTENDED):
    w=int.from_bytes(rom[table+2*k:table+2*k+2],'little')
    assert (w>>15)==(kind=='service') and (kind=='service' or w==symbols[label]),(name,hex(w))
assert not S.stale(),S.stale()
modes={'Normal':0,'Compact':1,'Prelinked pair':2,'Group leader':3,'Segmented':0}
catalog={}
for l in (ROOT/'docs/PROGRAM-CATALOG.md').read_text().splitlines():
    cells=[x.strip() for x in l.strip('|').split('|')]
    if len(cells)!=5 or cells[-1] not in modes:continue
    name,_,size,banks,mode=cells
    data=(ROOT/'apps'/name).read_bytes()
    from c_sdk.gbx import parse
    if mode=='Segmented':
        from c_sdk.segmented import parse as segments
        assert len(segments(data))==int(banks),name
    else:
        image=parse(data)
        assert image.extra_banks+1==int(banks) and image.kind==modes[mode],name
    assert len(data)==int(size.replace(',','')),name
    catalog[name]=len(data)
    assert header_offsets(data) and all(data[o]==S.SYSCALL_ABI for o in header_offsets(data)),(name,'ABI byte')
assert set(catalog)=={f['name'] for f in manifest['files']}
# 66 since notes and notesmenu (0.7.5 graphical editor) joined the catalog,
# 67 since the shared pager pg (C-054); 69 since reboot and shutdown (C-055).
assert verify(rom,manifest,ROOT/'apps')==len(catalog)==69
print('PASS: %d compiled direct slots, gate at %04X with %d extended IDs, and 69 compiled/cataloged factory executables built for ABI %d'%(len(S.DIRECT),S.GATE,len(S.EXTENDED),S.SYSCALL_ABI))
