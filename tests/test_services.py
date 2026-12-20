"""Banked leaf services: real mapper state, stack ABI and forced IRQ boundaries."""
import json
from pathlib import Path
from tests.test import CPU,rom,sym
from kernel.services import ENTRIES,validate_references
from kernel.rompack import SERVICE_BANK,SERVICE_OFFSET,SERVICE_CAPACITY
from kernel.state import GROUP_ACTIVE,CURRENT_PID,NATIVE_ACTIVE,TERMINAL_PID
from kernel import proctable as T
ROOT=Path(__file__).resolve().parents[1]
layout=json.loads((ROOT/'dist/SERVICE-LAYOUT.json').read_text())
assert layout['bank']==SERVICE_BANK and layout['offset']==SERVICE_OFFSET
assert layout['emitted_bytes']+layout['free_bytes']==SERVICE_CAPACITY
assert sym['clock_irq']<0x4000
assert int.from_bytes(rom[0x51:0x53],'little')==sym['clock_irq']
assert all(sym[x]<0x4000 for x in ENTRIES)
assert all(0x4000<=layout['symbols']['service_'+x]<0x8000 for x in ENTRIES)
assert all(b==255 for b in rom[SERVICE_OFFSET+layout['emitted_bytes']:SERVICE_OFFSET+SERVICE_CAPACITY])
# Build validator rejects direct resident-to-service and unsafe service-to-resident/nested edges.
for pos,target in [(0x1000,'body'),(SERVICE_OFFSET+1,'mapped'),(SERVICE_OFFSET+1,'nested'),(SERVICE_OFFSET+1,'fixed')]:
    try:
        validate_references([(pos,target)],{'body':SERVICE_OFFSET,'mapped':0x5000,'nested':0x150,'fixed':0x180},SERVICE_OFFSET,SERVICE_OFFSET+10,0x200,0x250)
    except AssertionError: pass
    else: raise AssertionError((pos,target))

class InterruptCPU(CPU):
    def __init__(self):
        self.inject=False
        self.irq_count=0
        self.maps=[]
        super().__init__()
    def write(self,a,v):
        if self.inject and 0x2000<=a<0x4000:self.maps.append((a,v))
        super().write(a,v)
    def step(self):
        super().step()
        if self.inject and self.rombank==SERVICE_BANK:
            pc,sp=self.pc,self.sp
            regs=tuple(self.r);flags=(self.z,self.n,self.h,self.c)
            maps=(self.rombank,self.wbank,self.bank)
            self.push(pc);self.pc=0x50
            for _ in range(1000):
                if self.pc==pc and self.sp==sp:break
                super().step()
            else:raise AssertionError('IRQ failed to return')
            assert tuple(self.r)==regs and (self.z,self.n,self.h,self.c)==flags
            assert (self.rombank,self.wbank,self.bank)==maps
            self.irq_count+=1
c=InterruptCPU().boot()
c.inject=True
for a,v in ((GROUP_ACTIVE,1),(CURRENT_PID,1),(NATIVE_ACTIVE,1),(TERMINAL_PID,1)):
    c.m[a]=v
c.wbank=4;c.bank=13
before=bytes(c.sram)
def invoke(name,*args):
    sp=c.sp;start=len(c.maps);irq=c.irq_count
    for arg in reversed(args):c.push(arg)
    c.runfunc(name);c.sp+=2*len(args)
    assert c.sp==sp and (c.rombank,c.wbank,c.bank)==(1,4,13)
    assert c.maps[start:]==[(0x2000,SERVICE_BANK),(0x3000,0),(0x2000,1),(0x3000,0)]
    assert c.irq_count>irq
    return c.pair(1)
invoke('color_init')
assert not any(c.m[0xca00:0xcab4])
assert invoke('sd_rowcolor',3,6)==0
assert c.m[0xca00+30:0xca00+40]==bytes([0x66])*10
assert invoke('sd_cellcolor',3,1,2)==0
assert c.m[0xca00+30]==0x26
for args in [(18,0,0),(0,20,0),(0,0,8),(256,0,0),(0,256,0),(0,0,256)]:
    assert invoke('sd_cellcolor',*args)==65535
for args in [(18,0),(0,8),(256,0),(0,256)]:assert invoke('sd_rowcolor',*args)==65535
c.m[TERMINAL_PID]=2
assert invoke('sd_rowcolor',0,1)==65535
c.m[TERMINAL_PID]=1
invoke('color_render')
assert c.vbank==0 and c.vram1[0x1800+3*32:0x1800+3*32+2]==bytes([6,2])
invoke('color_clear')
assert not any(c.m[0xca00:0xcab4])
# Names resolve by logical PID through the table: descriptor 2 holds PID 3000.
ptr=T.path(2)-0xd000;c.wram[6][ptr:ptr+5]=b'hello'
c.m[T.FLAGS+2]=T.F_USED|T.F_DYN;c.m[T.PID+4:T.PID+6]=(3000).to_bytes(2,'little')
assert invoke('sd_namechar',3000,1)==ord('e')
for args in [(2,0),(3,0),(0,0),(5,0),(256,0),(3000,38),(3000,256)]:
    assert invoke('sd_namechar',*args)==65535
c.m[GROUP_ACTIVE]=0
assert invoke('sd_namechar',3000,0)==65535
c.m[T.FLAGS+2]=0;c.m[T.PID+4:T.PID+6]=b'\0\0'
# New bounded numeric output is an interrupt-safe mapped leaf.
c.runfunc('clearout')
for value in (0,9,10,99,100,240,255):
    c.r[7]=value;invoke('printnum8')
    c.r[7]=32;c.runfunc('putc')
c.runfunc('viewrender')
assert c.text().startswith('0 9 10 99 100 240'),c.text()
assert bytes(c.sram)==before
assert c.irq_count>100
print('PASS: six real service entry points; both mapper register writes; stack arguments/results; bounds/ownership; independent SRAM/WRAM; forced timer IRQ after every mapped instruction:',c.irq_count)
# A seventh mapped service runs under a live group, with SRAM bank 0
# selected on entry. Force an IRQ after each instruction including the
# fixed SRAM leaf when a data bank is temporarily visible.
from tests.test_replace import replace
from tools.save_tool import inspect
c.bank=0
c.m[GROUP_ACTIVE]=1
start=c.irq_count
c.maps=[]
assert replace(c,'saved',bytes(range(224)),False)==0
assert c.wbank==4 and c.maps==[(0x2000,SERVICE_BANK),(0x3000,0),(0x2000,1),(0x3000,0)]
assert replace(c,'saved',b'conflict',b'wrong')==65533
assert replace(c,'saved',b'inline',bytes(range(224)))==0
assert c.wbank==4 and c.irq_count>start
files,blocks,errors=inspect(c.sram)
assert not blocks and not errors and next(d for n,_,d in files.values() if n=='saved')==b'inline'
print('PASS: banked replacement, conflict and reclamation, forced IRQs:',c.irq_count-start)

# Force a timer interrupt at every mapped instruction, including ring
# eviction in the fixed console code and both invalid-index return paths.
from kernel.messages import MESSAGES
from kernel.state import CONSOLE_SESSION, SCROLL
c.bank=13
start=c.irq_count
c.m[CONSOLE_SESSION]=1
c.runfunc('clearout')
for _ in range(6):
    c.r[7]=MESSAGES.index('help4text')
    invoke('message')
out=bytes(c.m[SCROLL:SCROLL+640])
assert out.strip()
for i in (len(MESSAGES),255):
    c.r[7]=i
    invoke('message')
    assert c.m[SCROLL:SCROLL+640]==out
print('PASS: banked console output, ring eviction and index bounds, forced IRQs:',c.irq_count-start)

# New diagnostic leaves: interrupt at each instruction with another WRAM
# and SRAM bank visible. No mapper change or call-stack leakage is allowed.
start=c.irq_count
before=bytes(c.sram)
c.m[GROUP_ACTIVE]=1
c.m[CURRENT_PID]=1
# 0xc6d4 selects a descriptor (not a PID). Descriptor 2: blocked receiver;
# descriptor 3: an uncollected zombie; descriptor 5: free.
VPID=0xc6d4
c.m[T.FLAGS+0]=T.F_USED;c.m[T.FLAGS+2]=T.F_USED|T.F_DYN|T.F_OWNED;c.m[T.STATE+2]=T.S_RECV
c.m[T.FLAGS+3]=T.F_USED|T.F_DYN|T.F_OWNED
c.m[T.TURN+4:T.TURN+6]=(0x1357).to_bytes(2,'little')
c.m[T.TICK+4:T.TICK+6]=(0x2468).to_bytes(2,'little')
c.m[VPID]=2
invoke('vpid_state')
assert c.m[0xc6d5]==ord('B')
invoke('vpid_ticks')
assert c.pair(2)==0x2468
invoke('vpid_turns')
assert c.pair(2)==0x1357
c.m[VPID]=3
invoke('vpid_state')
assert c.m[0xc6d5]==ord('Z')
c.m[VPID]=5
invoke('vpid_state')
assert c.m[0xc6d5]==ord('-')
invoke('vpid_ticks')
assert c.pair(2)==0
for d in (0,2,3):c.m[T.FLAGS+d]=0
c.m[T.STATE+2]=0
for value in (0,47,504,65535):
    c.runfunc('vinit')
    c.setpair(2,value)
    invoke('vnumber')
    assert c.m[0xcd00:0xcd05]==f'{value:05d}'.encode()
assert bytes(c.sram)==before
print('PASS: four diagnostic leaves; state, counters, decimal formatting and mapper/IRQ restoration; forced IRQs:',c.irq_count-start)

# AB delta and AD validation are bounded banked leaves. Force IRQs during
# every mapped instruction (including temporarily mapped SRAM data banks).
from tests.test_slice import abi
from tests.test_chains import seek,write,read
c=InterruptCPU().boot();c.wbank=4
assert abi(c,9,path='note')==(0,0)
assert write(c,b'x'*252)==(252,0) and write(c,b'y'*252)==(252,0)
assert seek(c,20)==(0,0)
c.inject=True;start=c.irq_count;sp=c.sp
assert write(c,bytes(range(224)))==(224,0)
assert c.irq_count>start and (c.sp,c.wbank,c.bank,c.rombank)==(sp,4,0,1)
delta_irqs=c.irq_count-start
assert abi(c,3)==(0,0)
start=c.irq_count
assert c.command('patch stage /boot/version note')=='Patch staged.'
assert c.irq_count>start and (c.sp,c.bank,c.rombank)==(sp,0,1)
assert not inspect(c.sram)[2]
print('PASS: forced IRQs during banked delta and prepared-cover validation:',delta_irqs,c.irq_count-start)

# Relocated complete producers and graphics/keyboard leaves in 0.7.2.5.
# Execute with live IRQ injection while ROM, SRAM and WRAM selectors differ.
from tools.save_tool import ROMRECS,N
c=InterruptCPU().boot()
c.inject=True;c.wbank=4;c.bank=13
for a,v in ((GROUP_ACTIVE,1),(CURRENT_PID,1),(NATIVE_ACTIVE,1),(TERMINAL_PID,1)):
    c.m[a]=v
c.wram[4][:16]=bytes(range(16))
start=c.irq_count
assert invoke('sd_tiles',255,1,0xd000)==0
assert c.vram1[4080:4096]==bytes(range(16)) and c.vbank==0
assert invoke('sd_tile_row',2,3,2,0xd000)==0 and c.vbank==0
assert c.m[0x9c00+2*32+3:0x9c00+2*32+5]==bytes((0,2))
assert invoke('sd_gfx_show',1)==0
c.m[0xc001]=0;c.m[0xc002]=0
invoke('keyboard_draw')
assert c.m[0xc100+220:0xc100+225]==b'[abc]'
# Status producer reads the real bank-6 basename and restores former SVBK.
# Descriptor 2 holds PID 4242, child of the root, running from bank 3.
c.m[T.FLAGS+0]=T.F_USED;c.m[T.PID:T.PID+2]=b'\x01\x00';c.m[T.BANK+0]=1
c.m[T.FLAGS+2]=T.F_USED|T.F_DYN|T.F_OWNED;c.m[T.STATE+2]=T.S_RECV;c.m[T.PARENTS+2]=1;c.m[T.BANK+2]=3
c.m[T.PID+4:T.PID+6]=(4242).to_bytes(2,'little')
c.wram[6][T.path(2)-0xd000:T.path(2)-0xd000+9]=b'/bin/foo\0'
idx=next(N+i for i,r in enumerate(ROMRECS) if r[:12].split(b'\0')[0]==b'ps' and r[62]==N+7)
c.m[0xcb02]=idx;invoke('virtual_data')
out=bytes(c.m[0xcd00:0xcdff])
assert b'\n4242 1 B 3 foo' in out and b'\n1 0 R 1 ' in out and c.wbank==4,out
print('PASS: relocated graphics, keyboard and full virtual process producer under forced timer IRQs:',c.irq_count-start)
