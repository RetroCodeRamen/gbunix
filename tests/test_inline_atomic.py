"""Every SRAM-byte cut of ordinary inline writes, replay, and shared marker faults."""
from tests.test import CPU,sym
from tests.test_slice import abi
from tests.test_replace import Trace,recover
from tools.save_tool import import_file,inspect

MARK=0x1e05
BASE=CPU().boot().sram
cases=[(b'',0,b'x'),(b'abc',1,b'\x00\xff'),(b'abc',3,b'def'),
       (bytes(range(47)),0,b'z'*47),(b'abc',3,bytes(range(44)))]
cuts=repeats=0
for old,pos,payload in cases:
    s=import_file(import_file(BASE,'keep',b'unrelated'*12),'note',old)
    c=Trace(bytearray(s)).boot()
    assert abi(c,0,path='note')==(0,0)
    c.setpair(2,pos);c.r[0]=0;c.push(0xff80);c.pc=0x3030;c.until(0xff80)
    assert not c.c
    c.trace=[]
    assert abi(c,2,count=len(payload),payload=payload)==(len(payload),0)
    trace=c.trace;c.trace=None
    assert abi(c,1,count=1)==(1,0) if pos+len(payload)<len(old) else abi(c,1,count=1)==(0,0)
    expected=old[:pos]+payload+old[pos+len(payload):]
    def verify(d,value):
        records,blocks,errors=inspect(d.sram)
        assert not errors,errors
        assert {n:data for n,_,data in records.values()}=={'note':value,'keep':b'unrelated'*12}
        assert not d.sram[MARK] and not d.m[0xcb27] and d.bank==0
    verify(c,expected)
    committed=False
    for off,val in trace:
        s[off]=val
        if off==MARK and val==0xaa:
            committed=True
            replay=recover(s,True);verify(replay,expected)
            verify(CPU(bytearray(s)).boot(),expected)
            interrupted=bytearray(s)
            for a,b in replay.trace:
                interrupted[a]=b
                verify(recover(interrupted),expected);repeats+=1
            # Bad payload or length rejects before touching record data.
            for at in (0x1e07,0x1e08,0x1e09):
                bad=bytearray(s);bad[at]^=0x80
                d=recover(bad);assert d.m[0xcb27] and d.m[0xcb19] and bytes(d.sram)==bytes(bad)
            bad=bytearray(s);bad[0x1e06]=255
            bad[0x1e08]=(bad[0x1e06]+bad[0x1e07]+sum(bad[0x1e09:0x1e09+bad[0x1e07]]))&255
            d=recover(bad);assert d.m[0xcb27] and bytes(d.sram)==bytes(bad)
            # Ordinary pending writes cannot be discarded by legacy cover reset.
            bad=bytearray(s);bad[0x1e08]^=1
            d=CPU(bad).boot();before=bytes(d.sram)
            assert 'Journal invalid' in d.command('patch reset yes') and bytes(d.sram)==before
        verify(recover(s),expected if committed else old);cuts+=1
    assert committed
# Full block pool doesn't prevent a 47-byte inline write. No blocks touched.
c=CPU().boot();assert abi(c,9,path='small')==(0,0)
c.sram[0x1c10:0x1d00]=b'\1'*240
assert abi(c,2,count=47,payload=b'x'*47)==(47,0)
assert c.sram[0x1c10:0x1d00]==b'\1'*240
assert abi(c,2,count=1,payload=b'y')==(255,1)
assert c.command('cat small')=='\n'.join(['x'*20,'x'*20,'x'*7])
print(f'PASS: {cuts} ordinary inline-write cuts, {repeats} interrupted redo cuts, binary overwrite, append, full pool, invalid record and marker handling.')

# The resident monitor must use the same A8 transaction as native rmdir.
from tools.save_tool import record
c=Trace().boot();assert c.command('mkdir repair')=='Saved.'
rid,err=abi(c,6,path='/home/repair');assert not err
s=bytearray(c.sram);c.trace=[];assert c.command('rmdir repair')=='Removed.'
committed=False
for off,val in c.trace:
    s[off]=val
    if off==MARK and val==0xa8:committed=True
    d=recover(s)
    assert bool(record(d.sram,rid)[0])!=committed
    assert not d.sram[MARK] and not d.m[0xcb27]
assert committed
print('PASS: resident rmdir uses shared A8 redo at every byte cut.')
