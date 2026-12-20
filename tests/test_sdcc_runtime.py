"""Compact images, linked SDCC library, formatted streams and text editor."""
from pathlib import Path
import sys
from tests.test import CPU,sym
from tools.save_tool import import_file,inspect
from c_sdk.sdcc_build import build
from c_sdk.app_sdk import App,pack,pack_banked
from c_sdk import gbx
P=Path(__file__).resolve().parent.parent
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
sources={'sdstream':('sdcc/streamtest.c',False),'sdfmt':('sdcc/formattest.c',False),'edit':('sdcc/edit.c',True),'sduniq':('ports/uniq.c',True)}
s=CPU().boot().sram
for name,(src,argv) in sources.items():
    b=build(P/'c_sdk'/src,compiler,argv)
    assert b==(P/'apps'/name).read_bytes(),name
    assert gbx.parse(b).kind==1 and gbx.parse(b).mem_len<=4096
    s=import_file(s,name,b,117)
s=import_file(s,'repeated',b'alpha\nalpha\nbeta\nalpha\nalpha\n')
s=import_file(s,'long',b'x'*201)
s=import_file(s,'binary',b'a\x00b')
s=import_file(s,'old',b'abc\n')
c=CPU(s).boot()
for cmd,expected in [('sdstream','SDCC stream OK'),('sdfmt','C -32768 65535 BEEF\n% !'),('sduniq -c repeated','2 alpha\n1 beta\n2 alpha'),('edit long','File too large\nExit: 0x02'),('edit binary','Text only\nExit: 0x02'),('edit /rom/boot/version','Not writable text\nExit: 0x02')]:
    got=c.command(cmd);assert got==expected,(cmd,got)
files,_,err=inspect(c.sram);assert not err
assert any(n=='sdf.bin' and data==b'A\0B' for n,p,data in files.values())
# Compact flag reserves BSS: raw kernel malloc cannot allocate over omitted zero tail.
a=App();a.emit(0x01,1,0);a.address(0xcd,0x3033);a.address(0xda,'ok');a.emit(0x3e,1,0xc9);a.label('ok');a.emit(0xaf,0xc9)
b=gbx.pack(gbx.load(a.finish()),kind=1)
for n,app,out in [('noheap',b,''),('badflag',b[:7]+b'\x02'+b[8:],'Invalid executable.'),('badbank',pack_banked([b'\xaf\xc9',b'\xc9'])[:7]+b'\x01'+pack_banked([b'\xaf\xc9',b'\xc9'])[8:],'Invalid executable.')]:
    c=CPU(import_file(c.sram,n,app,117)).boot();got=c.command(n);assert (got==out if not out else got.startswith(out)),(n,got)
# Screen capture and genuine input path.
class InputCPU(CPU):
    def __init__(self,sram,keys):super().__init__(sram);self.keys=list(keys);self.screens=[]
    def step(self):
        if self.pc==sym['stdin_release']:self.buttons=0
        elif self.pc==sym['term_poll']:
            self.screens.append(bytes(self.m[0xc100:0xc268]));self.buttons=self.keys.pop(0)
        super().step()
g=InputCPU(c.sram,[16,4,16,64,16,32,128]).boot()
assert g.command('edit note')=='Saved.' and not g.keys
assert g.screens[0][:12]==b'GB/UNIX EDIT'
assert g.screens[1][40]==ord('a')
def file(s,name):
    files,_,errors=inspect(s);assert not errors
    return next(data for n,p,data in files.values() if n==name)
assert file(g.sram,'note')==b'ab\n'
g=InputCPU(g.sram,[1,16,160]).boot()
assert g.command('edit old')=='Cancelled.' and file(g.sram,'old')==b'abc\n'
g=InputCPU(g.sram,[1,1,32,128]).boot()
assert g.command('edit old')=='Saved.' and file(g.sram,'old')==b'ac\n'
assert CPU(g.sram).boot().command('cat old')=='ac'
print('PASS: compact GBX flags and no-heap guard; actual linked streams and variadic formatting; migrated uniq; editor creation, reopening, cancellation, deletion, save and persistence; binary/oversize/ROM refusal.')
