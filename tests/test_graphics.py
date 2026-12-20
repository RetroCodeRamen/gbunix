"""Execute graphics ABI calls at the actual SDCC boundary, including bad requests."""
from tests.test import CPU, P
from kernel.state import GROUP_ACTIVE,CURRENT_PID,TERMINAL_PID,NATIVE_ACTIVE
from kernel import proctable as T
from tools.desk_art import artwork

class Probe(CPU):
    checking=False
    masked=False
    polls=0
    stores=0

    def step(self):
        if self.checking:
            op=self.read(self.pc)
            if op==0xf3:self.masked=True
            if op==0xfb:self.masked=False
        super().step()

    def read(self,a):
        if self.checking and a==0xff41:
            assert self.masked
            self.polls+=1
            return (3,2,0)[(self.polls-1)%3]
        return super().read(a)

    def write(self,a,v):
        if self.checking and 0x8000<=a<0xa000:
            self.stores+=1
            assert self.masked and self.polls==3*self.stores
        if self.checking and 0xfe00<=a<0xfea0:
            assert self.masked and 144<=self.ly<152
        super().write(a,v)

c=Probe().boot()
c.m[NATIVE_ACTIVE]=c.m[GROUP_ACTIVE]=c.m[CURRENT_PID]=c.m[TERMINAL_PID]=1
c.m[T.BANK]=1;c.m[T.XBASE]=0;c.m[T.XLAST]=255;c.m[T.STATE]=T.S_READY;c.m[T.FLAGS]=T.F_USED
c.checking=True
def invoke(name,*args):
    sp=c.sp
    for a in reversed(args):c.push(a)
    c.runfunc('sd_'+name)
    c.sp+=2*len(args)
    assert c.sp==sp and not c.masked and c.vbank==0 and c.rombank==c.wbank==1
    return c.pair(1)

source=bytes(range(128))
c.wram[1][-128:]=source
font=bytes(c.m[0x8000:0x9c00])
assert invoke('tiles',248,8,0xdf80)==0 and c.vram1[3968:4096]==source
assert invoke('tiles',0,1,0xdff0)==0 and c.vram1[:16]==source[-16:]
assert invoke('tile_row',17,19,1,0xdffe)==0
end=0x9c00+17*32+19
assert c.m[end]==126 and c.vram1[end-0x8000]==0x6f
assert invoke('tile_row',0,0,20,0xdf80)==0
assert c.m[0x9c00:0x9c14]==source[:40:2]
assert c.vram1[0x1c00:0x1c14]==bytes(x&0x6f for x in source[1:40:2])
assert c.m[0x8000:0x9c00]==font
lcd=c.m[0xff40]
assert invoke('gfx_show',1)==0 and c.m[0xff40]==lcd|8
assert not any(c.m[0xfe00:0xfea0])
c.buttons=0x19
for x,y in ((0,0),(159,143)):
    assert invoke('pointer',x,y)==0x19 and c.m[0xff40]==lcd|10
    assert c.m[0xfe00:0xfe04]==bytes([16+y,8+x,255,8])
    assert not any(c.m[0xfe04:0xfea0])
c.buttons=0
obj=c.m[0xfe00:0xfe04]
for x,y in ((160,0),(0,144),(256,0),(0,256),(65535,65535)):
    assert invoke('pointer',x,y)==65535
assert invoke('gfx_show',1)==0 and c.m[0xff40]==lcd|8
before=c.stores
for first,n,ptr in [(255,2,0xd000),(0,9,0xd000),(0,0,0xd000),(256,1,0xd000),
                    (0,257,0xd000),(0,8,0xdf81),(0,1,0xcfff),(0,1,0xfffe)]:
    assert invoke('tiles',first,n,ptr)==65535
for args in [(18,0,1,0xd000),(0,20,1,0xd000),(0,19,2,0xd000),(0,1,0,0xd000),
             (0,0,21,0xd000),(0,0,2,0xdffd),(256,0,1,0xd000)]:
    assert invoke('tile_row',*args)==65535
for page in (2,256,65535):assert invoke('gfx_show',page)==65535
for c.m[CURRENT_PID],c.m[NATIVE_ACTIVE] in ((2,1),(1,0)):
    assert invoke('tiles',0,1,0xd000)==invoke('tile_row',0,0,1,0xd000)==65535
    assert invoke('gfx_show',0)==invoke('pointer',2,3)==65535
assert obj==c.m[0xfe00:0xfe04]
assert c.stores==before and c.m[0xff40]==lcd|8
c.checking=False
c.m[CURRENT_PID],c.m[NATIVE_ACTIVE]=2,1
c.runfunc('render')  # Legacy raw text blit must leave the selected page alone.
assert c.m[0xff40]==lcd|8
c.runfunc('term_refresh')
assert c.c and c.m[0xff40]==lcd|8
c.m[CURRENT_PID]=1
assert invoke('pointer',22,22)==0
c.runfunc('term_refresh')
assert not c.c and c.m[0xff40]==lcd
assert invoke('pointer',10,10)==65535
assert artwork()==(P/'c_sdk/sdcc/desk_art.h').read_text()
print('PASS graphics bounds, owner, LCD, VBK, STAT retries, interrupt guards and Desk assets')
