"""Byte-cut tests on the actual replacement syscall and boot replay code."""
from tests.test import CPU
from tools.save_tool import inspect, import_file, addr

from kernel.replace import MARKER

J = MARKER - 0xa000
BASE = CPU().boot().sram

class Trace(CPU):
    trace = None
    def write(self, a, v):
        super().write(a, v)
        if self.trace is not None and self.enabled and 0xa000 <= a < 0xc000:
            self.trace.append((8192*self.bank+a-0xa000, v & 255))

def replace(c, name, data, expected=None):
    path = name.encode()+b'\0'
    c.m[0xc800:0xc800+len(path)] = path
    c.wram[c.wbank][0:len(data)] = data
    length = 0xfffe if expected is None else 0xffff if expected is False else len(expected)
    if isinstance(expected, bytes):
        c.wram[c.wbank][512:512+length] = expected
    sp = c.sp
    for word in (length,0xd200,len(data),0xd000,0xc800):
        c.push(word)
    c.push(0xff80)
    c.pc = 0x30f9
    c.until(0xff80, maxsteps=6000000)
    c.sp += 10
    assert c.sp == sp and c.bank == 0 and c.rombank == 1
    return c.pair(1)

def verify(s, expected, other=b'unrelated'*11):
    records, blocks, errors = inspect(s)
    assert not errors, errors
    files = {n:d for n,_,d in records.values()}
    assert files.get('note') == expected, (files.get('note'), expected)
    assert files['keep'] == other
    assert len(files) == 1 + (expected is not None)
    assert s[J] == 0
    return len(blocks)

def recover(s, trace=False):
    # Fresh registers, WRAM and SP for each cut. Enter the actual boot
    # replay routine after SRAM geometry has been established. Also test
    # the complete boot path at commit edges and during interrupted replay.
    d = Trace(bytearray(s))
    d.enabled = True
    d.sp = 0xd000
    d.m[0xcb7e] = s[6] or 241
    if trace:
        d.trace = []
    d.runfunc('publish_replay')
    assert (d.bank,d.rombank,d.sp) == (0,1,0xd000)
    return d

def scenarios():
    for old,new in [(None,b''),(None,b'abc'),(None,bytes(range(224))),
                    (b'alpha',b'aalpha'),(b'x'*47,b'a'+b'x'*47),
                    (b'old'*40,b'new'*60),(b'O'*505,b'Z'*47),
                    (b'X'*1033,b'Y'*200),(b'q'*200,b'')]:
        yield old,new

def run():
    total = repeats = boots = 0
    for old,new in scenarios():
        s = import_file(BASE,'keep',b'unrelated'*11)
        if old is not None:
            s = import_file(s,'note',old)
        c = Trace(bytearray(s)).boot()
        c.trace = []
        expect = False if old is None else old if len(old)<=224 else None
        assert replace(c,'note',new,expect) == 0
        verify(c.sram,new)
        committed = False
        for i,(offset,value) in enumerate(c.trace):
            s[offset] = value
            if offset == J and value == 0xa6:
                assert not committed
                committed = True
                branch = bytearray(s)
                replay = recover(s,True)
                assert replay.trace == c.trace[i+1:]
                for a,b in replay.trace:
                    branch[a] = b
                    verify(recover(branch).sram,new)
                    repeats += 1
                verify(CPU(bytearray(s)).boot().sram,new)
                boots += 1
            verify(recover(s).sram,new if committed else old)
            if (i == 0 or i == len(c.trace)-2 or
                    i+1 < len(c.trace) and c.trace[i+1] == (J,0xa6)):
                verify(CPU(bytearray(s)).boot().sram,new if committed else old)
                boots += 1
            total += 1
        assert committed and s == c.sram
        print('PASS: old/new',None if old is None else len(old),len(new),
              'SRAM writes',len(c.trace),flush=True)
    print('PASS:',total,'save cuts,',repeats,'replay cuts,',boots,'full boots',flush=True)

def failures():
    s = import_file(BASE,'note',b'ab')
    c = Trace(bytearray(s)).boot()
    for name,data,expected,code in [
        ('note',b'a',b'ba',65533),('note',b'',False,65533),
        ('new',b'',b'',65533),('note',b'x'*225,None,65535),
        ('note',b'x',b'q'*225,65535),('/dev/zero',b'',None,65535),
        ('/rom/boot/version',b'',None,65535),('/home',b'',None,65535),
        ('/proc/1/new',b'',None,65535),('bad\x01name',b'',None,65535),
        ('missing/no',b'',None,65535),('a'*12,b'',None,65535)]:
        c.trace = []
        assert replace(c,name,data,expected) == code,name
        assert c.trace == [] and c.sram == s,name
    # Fully occupied pool. A new allocation fails before journal preparation.
    s = import_file(import_file(s,'pool1',b'x'*60480),'pool2',b'y'*60480)
    c = Trace(bytearray(s)).boot()
    c.trace = []
    assert replace(c,'note',b'x'*48) == 65534 and not c.trace
    assert replace(c,'pool1',b'y'*224) == 0
    files,blocks,errors = inspect(c.sram)
    assert not errors and len(blocks) == 121
    assert next(data for n,_,data in files.values() if n=='pool1') == b'y'*224
    # Existing block corruption must fail before the old chain is freed.
    c.sram[addr(1)+5] ^= 1
    c.trace = []
    assert replace(c,'pool1',b'a') == 65535 and not c.trace
    print('PASS: conflict, invalid path, bounds, full volume, chained reclaim, corrupt old file')

if __name__ == '__main__':
    run()
    failures()

# Bounded atomic creation must permit newly writable ordinary mounts.
for mount in ('bin','boot','lib'):
    c=CPU().boot();assert replace(c,'/'+mount+'/extra',b'yes')==0
    assert c.command('cat /'+mount+'/extra')=='yes' and not inspect(c.sram)[2]
    assert replace(c,'/rom/'+mount+'/extra',b'no')==65535
print('PASS: atomic replacement in all ordinary factory mounts; /rom refused.')
