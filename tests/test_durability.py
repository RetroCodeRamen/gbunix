"""Power cuts during boot, damaged redo bodies and fail-closed publication."""
from tests.test import CPU, sym
from tests.test_replace import Trace, BASE, J, replace
from tools.save_tool import inspect,import_file,addr,REC,flag_offset,FACTORY_END
from kernel.sram_geometry import PROBE_LO,PROBE_HI
from kernel.replace import DEST,HEAD,RELEASE,LENGTH,PAYLOAD,SUM

def journal_image():
    s = import_file(BASE,'note',b'O'*505)
    c = Trace(bytearray(s)).boot()
    c.trace = []
    assert replace(c,'note',b'N'*224)==0
    for a,v in c.trace:
        s[a]=v
        if (a,v)==(J,0xa6):
            return s
    raise AssertionError('missing commit')

def refuse(s):
    try:
        inspect(s)
    except ValueError as e:
        assert 'journal' in str(e)
    else:
        raise AssertionError('offline checker accepted pending journal')
    c = CPU(bytearray(s)).boot()
    assert c.m[0xcb27] and c.m[0xcb19]
    assert c.command('write nope x').startswith('Journal invalid.')
    assert c.command('patch reset yes').startswith('Journal invalid.')
    assert c.sram==s

def corrupt():
    good = journal_image()
    for i in (DEST,HEAD,RELEASE,LENGTH,PAYLOAD,PAYLOAD+223,SUM,SUM+1):
        bad = bytearray(good)
        bad[i-0xa000] ^= 1
        refuse(bad)
    # A buggy writer with a recomputed checksum must still fail on bounds.
    for i,v in ((DEST,112),(HEAD,0),(HEAD,241),(RELEASE,241),(RELEASE,1)):
        bad = bytearray(good)
        bad[i-0xa000] = v
        x=y=0
        for a in bad[DEST-0xa000:SUM-0xa000]:
            x=(x+a)&255
            y=(y+x)&255
        bad[SUM-0xa000:SUM-0xa000+2]=bytes((x,y))
        refuse(bad)
    # Legacy A5 checksums only protect the four journal fields. A damaged
    # source still needs full validation, even after its name was removed.
    for n in (3,700):
        bad=import_file(import_file(BASE,'out',b'old'),'tmp',b'N'*n)
        head=bad[REC+64+12]
        bad[J-5:J+1]=bytes((1,0,0,head,1+head,0xa5))
        bad[addr(2)+5 if head else REC+64+15]^=1
        refuse(bad)
        bad[REC+64]=0
        refuse(bad)
    print('PASS: 13 malformed A6 records and 4 damaged A5 sources refused without mutation')

def geometry():
    # Fill every bank including the former A00F probe bytes.
    # Every individual metadata/data probe write must
    # be outside the journal and all data, including block links.
    s=import_file(import_file(BASE,'one',b'Z'*60480),'two',b'T'*60480)
    # Final immutable entry must spill, not collide with BFFF probe.
    # Index 132 (shutdown, the 69th program, C-055) is the sixth spill byte, BDDB.
    assert flag_offset(FACTORY_END-1)==0x1ddb
    s[flag_offset(FACTORY_END-1)]=1 # legal hidden factory entry; preserve at EVERY write boundary
    assert not inspect(s)[2]
    c=Trace(bytearray(s))
    c.trace=[]
    c.until(sym['fsready'])
    assert len(c.trace)==64 and c.sram==s
    original=bytes(s)
    for a,v in c.trace:
        assert a%8192 in (PROBE_LO-0xa000,PROBE_HI-0xa000)
        s[a]=v
        assert not inspect(s)[2]
    assert s==original
    print('PASS: all 64 boot probe boundaries with 240 allocated blocks and live spill factory flag')
    for mask in (0,3,7,15):
        class Masked(Trace):
            def write(self,a,v):
                super().write(a,v&mask if 0x4000<=a<0x6000 else v)
        c=Masked().boot()
        assert replace(c,'file',b'i'*47)==0
        c.trace=[]
        assert replace(c,'file',b'j'*224)==(0 if mask else 65534)
        if not mask:
            assert not c.trace
        d=Masked(bytearray(c.sram)).boot()
        files,_,errors=inspect(d.sram)
        assert not errors and files[0][2]==(b'j'*224 if mask else b'i'*47)
    print('PASS: 8/32/64/128 KiB geometries, including inline-only exhaustion')

if __name__=='__main__':
    corrupt()
    geometry()
