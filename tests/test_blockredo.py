"""Power-cut every SRAM store of SM83 chained writes, promotion and append."""
from tests.test import CPU
from tests.test_slice import abi
from tests.test_chains import seek,read,write
from tests.test_replace import Trace,recover
from tools.save_tool import import_file,inspect,addr,record
MARK=0x1e05; MAP=0x1c10
BASE=CPU().boot().sram
KEEP=b'unrelated'*12
def data(n):return bytes((i*17+i//251)&255 for i in range(n))
def expected(old,pos,payload,count):
    return old[:pos]+payload[:count]+old[pos+count:]
def verify(d,value):
    records,blocks,errors=inspect(d.sram)
    assert not errors,errors
    assert {n:p for n,_,p in records.values()}=={'note':value,'keep':KEEP}
    assert not d.sram[MARK] and not d.m[0xcb27] and (d.bank,d.rombank)==(0,1)
def test_case(old,pos,payload):
    s=import_file(import_file(BASE,'keep',KEEP),'note',old)
    c=Trace(bytearray(s)).boot()
    assert abi(c,0,path='note')==(0,0) and seek(c,pos)==(0,0)
    c.trace=[];assert write(c,payload)==(len(payload),0)
    trace=c.trace;c.trace=None;verify(c,expected(old,pos,payload,len(payload)))
    # Every committed delta advances the durable prefix. AC stages the
    # entire request remaining after previous units (or whole promotion).
    done=cuts=repeats=boots=0;markers=[]
    for off,val in trace:
        s[off]=val
        if off==MARK and val in (0xab,0xac):
            markers.append(val)
            done+=s[0x1e0a] if val==0xab else len(payload)-done
            want=expected(old,pos,payload,done)
            replay=recover(s,True);verify(replay,want)
            verify(CPU(bytearray(s)).boot(),want);boots+=1
            interrupted=bytearray(s)
            for a,b in replay.trace:
                interrupted[a]=b;verify(recover(interrupted),want);repeats+=1
            # Reject damaged redo, invalid owner/block and corrupted
            # untouched payload / staged block, without writing SRAM.
            for at in (0x1e06,0x1e07,0x1e08,0x1e0e):
                bad=bytearray(s);bad[at]^=0x80
                d=recover(bad);assert d.m[0xcb27] and d.m[0xcb19] and d.sram==bad
            # Correctly checksummed but semantically invalid journal inputs.
            rid=next(i for i,(name,_,_) in inspect(replay.sram)[0].items() if name=='keep')
            variants=[(0x1e06,255),(0x1e06,rid),(0x1e07,0)]
            if val==0xab:variants += [(0x1e0a,0),(0x1e0a,225),(0x1e09,255),(0x1e0c,2)]
            else:variants += [(0x1e08,s[0x1e07]),(0x1e08,255)]
            for at,value in variants:
                if s[at]==value:continue
                bad=bytearray(s);bad[at]=value
                body=bad[0x1e06:0x1e0e]+bad[0x1e0f:0x1e0f+bad[0x1e0a]] if val==0xab else bad[0x1e06:0x1e09]
                bad[0x1e0e]=sum(body)&255
                d=recover(bad);assert d.m[0xcb27] and d.sram==bad,(val,at,value)
            bad=bytearray(s)
            if val==0xab:
                # Outside delta, but within result length.
                start=bad[0x1e08]+256*bad[0x1e09]
                n=bad[0x1e0a];size=bad[0x1e0b]+256*bad[0x1e0c]
                unchanged=0 if start else start+n
                if unchanged<size:
                    bad[addr(bad[0x1e07])+5+unchanged]^=1
                else:bad[0x1e0f]^=1
            else:bad[addr(bad[0x1e07])+5]^=1
            d=recover(bad);assert d.m[0xcb27] and d.sram==bad
        verify(recover(s),expected(old,pos,payload,done));cuts+=1
    assert done==len(payload) and s==c.sram
    print('PASS',len(old),pos,len(payload),[hex(x) for x in markers],cuts,repeats,boots,flush=True)
    return cuts,repeats,boots
def main():
    total=[0]*3
    for old,pos,payload in [
        (b'',0,data(48)),(data(47),12,data(255)),(data(47),47,b'!'),
        (data(300),20,b'\x00\xff'*17),(data(504),30,data(255)[::-1]),
        (data(250),249,data(11)),(data(504),504,data(255)),
        (data(504),490,data(255)),(data(810),499,b'Z'*255),
        (data(8010),8010,b'X'*100),
    ]:
        total=[a+b for a,b in zip(total,test_case(old,pos,payload))]
    # Full pool: overwrite without requiring a spare; partial append
    # returns the committed count, leaves file position at that prefix.
    s=import_file(BASE,'note',data(500));c=CPU(bytearray(s)).boot()
    assert abi(c,0,path='note')==(0,0)
    c.sram[MAP:MAP+240]=b'\1'*240
    assert seek(c,20)==(0,0) and write(c,b'Z'*255)==(255,0)
    assert seek(c,500)==(0,0) and write(c,b'abcde')==(4,0)
    assert write(c,b'!')==(255,1) and read(c,1)==b''
    assert seek(c,500)==(0,0) and read(c,5)==b'abcd'
    assert not c.sram[MARK] and sum(c.sram[MAP:MAP+240])==240
    print('PASS total',total,'(write cuts, replay cuts, full boots), full pool')
if __name__=='__main__':main()
