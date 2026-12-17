"""v9 metadata, v8 migration safety, full record and overlay boundaries."""
from tests.test import CPU,sym
from tools.save_tool import inspect,migrate_v8,N,REC,MAP,record,import_file,migrate_v9,addr
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess,sys

# Construct a v8-compatible fixture using ordinary v9 records in old slots.
c=CPU().boot()
assert c.command('mkdir source')=='Saved.'
assert c.command('write source/main.c int x;')=='Saved.'
assert c.command('write /etc/config safe')=='Saved.'
s=import_file(c.sram,'myapp',b'\x01\x02\x03',N+5)
legacy=bytearray(s);legacy[3]=9
for i,(_,_,data) in inspect(s)[0].items():
 p=REC+i*64
 if legacy[p+12]:continue
 b=next(j for j in range(1,241) if not legacy[MAP+j-1]);q=addr(b)
 legacy[MAP+b-1]=1;legacy[q:q+512]=bytes(512)
 legacy[q:q+5]=bytes((len(data),0,sum(data)&255,0,0))
 legacy[q+5:q+5+len(data)]=data;legacy[q+510]=255
 legacy[p+12:p+62]=bytes(50);legacy[p+12]=b
assert inspect(migrate_v9(legacy))[0]==inspect(s)[0]
old=bytearray(legacy);old[:8192]=bytes(8192);old[:4]=b'GBU\x08'
old[0xc10:0xc10+240]=legacy[MAP:MAP+240]
for i in range(48):
 r=bytearray(record(legacy,i))
 if r[0] and N<=r[62]<N+64:r[62]-=64
 old[REC+i*64:REC+(i+1)*64]=r
snapshot=bytes(old)
d=CPU(old);d.until(sym['oldsavehalt']);assert bytes(d.sram)==snapshot
new=migrate_v8(old)
assert bytes(old)==snapshot and inspect(new)[0]==inspect(s)[0]
assert new[8192:]==old[8192:]
d=CPU(new).boot()
assert d.command('cat source/main.c')=='int x;'
assert d.command('cat /etc/config')=='safe'
assert inspect(d.sram)[0]==inspect(s)[0]
for pos in (4,5,0xd08,0xd10,0x1f00):
 bad=bytearray(old);bad[pos]=1
 try:migrate_v8(bad)
 except ValueError:pass
 else:raise AssertionError(('unsafe migration accepted',pos))
bad=bytearray(old);bad[0xc10]=0
try:migrate_v8(bad)
except ValueError:pass
else:raise AssertionError('corrupt map accepted')
with TemporaryDirectory() as td:
 root=Path(td);src=root/'old.sav';dst=root/'new.sav';src.write_bytes(old)
 args=[sys.executable,'-m','tools.save_tool','migrate-v8',str(src),str(dst)]
 subprocess.run(args,check=True)
 assert dst.read_bytes()==new and src.read_bytes()==snapshot
 assert subprocess.run(args,capture_output=True).returncode!=0
 assert dst.read_bytes()==new and src.read_bytes()==snapshot
# Directory cycle detection in offline checker.
bad=bytearray(s);i=next(i for i in range(N) if record(bad,i)[:7]==b'source\0')
bad[REC+i*64+62]=i
assert any('cyclic' in e for e in inspect(bad)[2])
# 112 writable entries and legacy cover metadata coexist.
d=CPU().boot()
for i in range(N-1):assert d.command('touch f%d'%i)=='Saved.'
assert d.command('stat').startswith('112/112')
assert d.command('touch extra')=='File slots full.'
assert d.command('write f110 patchtext')=='Saved.'
assert d.command('patch stage /boot/version f110')=='Patch staged.'
assert d.command('patch commit /boot/version')=='Patch active.'
assert d.command('cat /boot/version')=='patchtext'
assert d.command('rm f110')=='Removed.'
assert d.command('write last reused')=='Saved.'
d=CPU(d.sram).boot()
assert d.command('cat last')=='reused'
assert d.command('cat /boot/version')=='patchtext'
assert not inspect(d.sram)[2]
print('PASS: v9 full directory and overlays coexist, slot reuse, v8 boot refusal byte-for-byte, explicit lossless ordinary-file migration, nested paths, ROM-parent relocation, recovery/overlay/corruption refusal, exclusive output and cycle detection.')
