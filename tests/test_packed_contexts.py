"""Exercise the actual emitted allocator with mixed live sizes and churn."""
import random
from tests.test import CPU,sym
from kernel import proctable as T

class CountCPU(CPU):
    steps=0
    def step(self):
        self.steps+=1
        super().step()

def main():
    c=CountCPU().boot();c.wbank=6
    c.m[T.SPL:T.SPL+T.NDESC]=bytes(T.NDESC)
    pool=c.wram[6]; sentinel=bytes(pool[T.SAVED_FDS-0xd000:])
    sps=[0]*T.NDESC; records=[b'']*T.NDESC
    rng=random.Random(0x4742)
    def change(d,sp):
        c.r[1]=d;c.r[7]=sp;c.steps=0;c.runfunc('stack_resize');cost=c.steps
        sps[d]=sp
        assert c.r[0]==sp and c.r[1]==d
        off=T.stack_record_offset(sps,d)
        assert c.pair(2)==T.STACKS+off
        records[d]=bytes([sp])+rng.randbytes(T.stack_record_bytes(sp)-1) if sp else b''
        pool[off:off+len(records[d])]=records[d]
        want=b''.join(records)
        assert pool[:len(want)]==want
        assert pool[T.SAVED_FDS-0xd000:]==sentinel
        assert list(c.m[T.SPL:T.SPL+T.NDESC])==sps
        for k,s in enumerate(sps):
            if s:
                c.r[1]=k;c.runfunc('stack_locate')
                assert c.r[0]==s and c.pair(2)==T.STACKS+T.stack_record_offset(sps,k)
        return cost
    for d in range(T.NDESC):change(d,T.STACK_MIN_SP)
    assert sum(map(len,records))==T.NDESC*248
    # Maximum compaction: all eight following records at their deepest
    # allowed SP. Compare to unchanged-size save and deep last-slot locate.
    shrink=change(0,0)
    grow=change(0,T.STACK_MIN_SP)
    stable=change(0,T.STACK_MIN_SP)
    c.r[1]=T.NDESC-1;c.steps=0;c.runfunc('stack_locate')
    print(f'Allocator instructions: max-tail shrink={shrink}, grow={grow}, unchanged={stable}, last locate={c.steps}')
    for d in range(T.NDESC):change(d,T.STACK_MAX_SP)
    for _ in range(200):change(rng.randrange(T.NDESC),rng.choice([0,rng.randint(10,248)]))
    for d in reversed(range(T.NDESC)):change(d,0)
    change(3,220);change(T.NDESC-1,100)
    pool[T.stack_record_offset(sps,T.NDESC-1)] ^= 1
    before=bytes(pool);c.r[1]=3;c.r[7]=30;c.pc=sym['stack_resize']
    c.until(sym['stack_fault'])
    assert pool==before and list(c.m[T.SPL:T.SPL+T.NDESC])==sps
    print('PASS: 200 seeded resizes, worst-case admission, locate, compaction, release, corruption before movement')
if __name__=='__main__':main()
