"""Legacy IR receives also use ordinary inline/promotion redo, no leaked map."""
from tests.test_slice import TimedCPU,abi
from tests.test_replace import Trace,recover
from tools.save_tool import inspect
MARK=0x1e05
class TimedTrace(Trace,TimedCPU):pass
for payload,marker in [(b'abc\x00\xff',0xaa),(bytes(range(255)),0xac)]:
    tx=TimedCPU().boot();assert abi(tx,9,path='send')==(0,0)
    assert abi(tx,2,count=len(payload),payload=payload)==(len(payload),0)
    assert abi(tx,3)==(0,0);assert tx.command('ir send send').startswith('IR frame sent.')
    rx=TimedTrace().boot();rx.receive_edges(tx.edges);s=bytearray(rx.sram);rx.trace=[]
    assert rx.command('ir recv result')=='IR file received.'
    committed=False;cuts=repeats=0
    for off,val in rx.trace:
        s[off]=val
        if off==MARK and val==marker:
            committed=True
            d=recover(s,True);files,_,errors=inspect(d.sram)
            assert not errors and next(iter(files.values()))[2]==payload
            interrupted=bytearray(s)
            for a,b in d.trace:
                interrupted[a]=b
                z=recover(interrupted);files,_,errors=inspect(z.sram)
                assert not errors and next(iter(files.values()))[2]==payload;repeats+=1
        d=recover(s);files,_,errors=inspect(d.sram);assert not errors,errors
        values={n:v for n,_,v in files.values()}
        assert values=={'result':payload} if committed else values in ({},{'result':b''})
        assert not d.sram[MARK] and not d.m[0xcb27]
        cuts+=1
    assert committed
    print('PASS IR',len(payload),cuts,'write cuts',repeats,'replay cuts',flush=True)
