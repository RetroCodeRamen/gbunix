"""Verify the documented ABI slots and factory catalog against compiled bytes."""
from pathlib import Path
import re,json
from kernel.rompack import verify
ROOT=Path(__file__).resolve().parents[1]
manifest=json.loads((ROOT/'dist/ROM-MANIFEST.json').read_text())
version=re.search(r'Release v([0-9.]+)',(ROOT/'docs/ABI.md').read_text()).group(1)
rom=(ROOT/'dist'/f'gbunix-{version}.gbc').read_bytes()
symbols={n:int(a,16) for a,n in (l.split() for l in (ROOT/'dist/symbols.txt').read_text().splitlines())}
rows=re.findall(r'^\| ([0-9A-F]{4}) \| ([a-zA-Z_][a-zA-Z_0-9]*) \|', (ROOT/'docs/ABI.md').read_text(),re.M)
assert len(rows)==106
for i,(address,name) in enumerate(rows):
    a=int(address,16)
    assert a==0x3000+3*i and rom[a]==0xc3,(a,name)
    assert int.from_bytes(rom[a+1:a+3],'little')==symbols[name],(a,name)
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
assert set(catalog)=={f['name'] for f in manifest['files']}
assert verify(rom,manifest,ROOT/'apps')==len(catalog)==64
print('PASS: 106 compiled ABI jump slots and 64 compiled/cataloged factory executables')
