"""Run the emitted SM83 code at the limits, including damaged saved contexts."""
from copy import deepcopy
from tests.test import CPU,sym
from kernel import proctable as T
from kernel.stack import GUARD,IRQ,REGS
from kernel.state import (GROUP_ACTIVE,CURRENT_PID,TERMINAL_PID,NATIVE_ACTIVE,
    STACK_FAULT,STACK_LOW,STACK_PROBE)
PARENTSP=0xc682  # group parent stack pointer (kernel.processes), not a process slot
from tests.proctable_view import Table
from tools.save_tool import import_file,inspect
from c_sdk.process_sdk import pack_group,pack_leader
from c_sdk.app_sdk import App,pack
from tools.benchmark_maintenance import Bench

def task(depth,marker,root):
    a=App()
    # Nested native calls with unequal live stacks, 24 switches and sleep.
    for count in range(depth):
        a.emit(0x01,marker,count,0xc5)
    a.emit(0x06,24)
    a.label('again');a.emit(0xc5);a.address(0xcd,'nested')
    a.emit(0xc1,0x05);a.address(0xc2,'again')
    for count in reversed(range(depth)):
        a.emit(0xc1,0x78,0xfe,count);a.address(0xc2,'fail')
        a.emit(0x79,0xfe,marker);a.address(0xc2,'fail')
    if root:
        a.emit(0x01,2,0,0xc5);a.address(0xcd,0x30b1) # waitpid(2)
        a.emit(0xc1,0x7b,0xfe,7);a.address(0xc2,'fail')
        a.address(0x21,'msg');a.address(0xcd,0x3018);a.emit(0xaf,0xc9)
    else:a.emit(0x3e,7,0xc9)
    a.label('nested');a.address(0xcd,0x308d) # sd_yield
    a.emit(0x01,1,0,0xc5);a.address(0xcd,0x30b4) # sd_sleep(1)
    a.emit(0xc1,0x7a,0xb3);a.address(0xc2,'fail');a.emit(0xc9)
    a.label('fail');a.emit(0x3e,99,0xc9)
    a.text('msg','Stack roundtrip OK')
    return a.raw()

def fixture():
    s=import_file(CPU().boot().sram,'keep',b'original')
    s=import_file(s,'stacks',pack_group(task(96,0x42,True),task(3,0x81,False)),117)
    # A deliberate guard write followed by a no-peer yield or normal RET.
    for name,code in [('guard',b'\xcd\x7b\x30'),('badret',b'')]:
        image=pack(b'\xaf\xea\x02\xcf'+code+b'\xc9')
        s=import_file(s,name,pack_leader(image) if code else image,117)
    return s

def query(c,field):
    sp=c.sp;c.push(field);c.runfunc('sd_meminfo');c.sp+=2
    assert c.sp==sp
    return c.pair(1)

def start(c,cmd):
    c.m[0xc020:0xc021+len(cmd)]=cmd.encode()+b'\0'
    c.push(0xff80);c.pc=sym['execute']

def recovered(c):
    c.until(sym['main'])
    assert c.m[STACK_FAULT]==1 and c.sp==0xd000 and c.m[0xcb19]==1
    assert 'Stack fault' in c.text(),c.text()
    assert (c.bank,c.rombank,c.wbank,c.vbank)==(0,1,1,0)
    assert not any(c.m[a] for a in [GROUP_ACTIVE,CURRENT_PID,TERMINAL_PID,
        NATIVE_ACTIVE,0xffff,0xff07])
    t=Table(c)
    assert not any(c.m[0xc090:0xc0a0])
    assert not t.descriptors() and not any(t.bank_owners().values())
    assert not any(c.m[T.STATE+d] or c.m[T.FULL+d] for d in range(T.NDESC))
    assert c.command('cat keep')=='original' and not inspect(c.sram)[2]
    assert c.m[0xcf00:0xcf04]==b'\xa5'*4

if __name__=='__main__':
    base=Bench(fixture()).boot()
    assert query(base,9)==252 and query(base,15)==242
    assert query(base,13)==query(base,24)==65535  # 16..23 are bank owners
    for dist in [4,9,10,11,255]:
        c=deepcopy(base);c.sp=0xcf00+dist+4
        assert query(c,15)==max(dist-10,0)
    c=deepcopy(base);c.reset_metrics()
    assert c.command('stacks')=='Stack roundtrip OK',c.text()
    depth=0xd000-c.min_sp
    assert 200<depth<=252 and c.sp==0xd000 and c.m[STACK_FAULT]==0
    assert query(c,14)==depth,(query(c,14),depth)
    print('Nested sleep/yield peak',depth,'bytes. Saved and restored',c.stack_saved,c.stack_restored)
    for cmd in ('badret','guard'):
        c=deepcopy(base);start(c,cmd);recovered(c)
        c.command('patch normal');assert c.command('sdhello').strip()
    # The root's saved SP is one byte (page CF00 is implied); its bank-6
    # snapshot is the root descriptor's pinned page: [0] mirror, [1]
    # checksum, live bytes at offsets off..255.
    snap=deepcopy(base);start(snap,'stacks');snap.until(sym['switch_new'])
    sp=T.SPL+0;off=snap.m[sp];page=T.stack_page(0)-0xd000
    for kind,idx in [('low',0),('low',9),('low',249),
                     ('low',off+1),('parent',0),('parent',1),('pc',0),('pc',1),
                     *[('guard',i) for i in range(4)],
                     *[('image',i) for i in (0,1,off,off+6,off+7,254,255)]]:
        c=deepcopy(snap)
        if kind=='low':c.m[sp]=idx
        if kind=='parent':c.m[PARENTSP+idx]^=1
        if kind=='pc':c.m[0xcf00+c.m[PARENTSP]+idx]^=1
        if kind=='guard':c.m[0xcf00+idx]^=1
        if kind=='image':c.wram[6][page+idx]^=1
        # A live workspace lease of the root must also be released.
        c.m[T.LEASES+T.POOL_BANKS.index(5)]=T.LEASE|1
        recovered(c)
    # yield_save needs GUARD+IRQ+REGS bytes above CF00 (REGS = 8 since M2d:
    # the unified [PC][AF][HL][BC][DE] frame). The byte below faults.
    LOWEST=0xcf00+GUARD+IRQ+REGS
    for sp in (0xcefe,0xcf00,0xcf0f,LOWEST-1,0xcfff,0xd000):
        c=deepcopy(base);c.sp=sp;c.pc=sym['yield_save']
        before=c.m[0xce00:0xd000];c.until(sym['stack_fault'])
        assert c.sp==sp and before==c.m[0xce00:0xd000]
        assert int.from_bytes(c.m[STACK_PROBE:STACK_PROBE+2],'little')==sp
    for sp in (LOWEST,0xcffe):
        # Descriptor 0 running from its recorded bank 1 (mapping check).
        c=deepcopy(base);c.sp=sp;c.m[CURRENT_PID]=1;c.m[T.BANK+0]=1;c.pc=sym['yield_save']
        # yield_save audits descriptors before saving, then joins the tail after its audit.
        c.until(sym['schedule_audited']);assert c.sp==sp-REGS and c.wram[6][0]==sp-REGS-0xcf00
    # IRQ returns with all mappings intact at exactly 6 bytes above guard.
    c=deepcopy(base);c.sp=0xcf0a;c.rombank=15;c.wbank=6;c.bank=5
    c.runfunc('clock_irq')
    assert (c.sp,c.m[STACK_LOW],c.rombank,c.wbank,c.bank)==(0xcf0a,4,15,6,5)
    c.sp=0xd000;c.rombank=1;assert query(c,14)==252
    for sp in [0xcf09,0xcf02,0xd001,0xcff0]:
        c=deepcopy(base);c.sp=sp;c.rombank=15;c.wbank=6;c.bank=5;c.vbank=1
        if sp==0xcff0:c.m[0xcf03]=0
        save=bytes(c.sram);c.push(0xd100);c.pc=0x50;c.until(sym['stack_halt'])
        assert c.sram==save and c.m[STACK_FAULT]==2 and c.sp==0xd000
        assert (c.rombank,c.bank,c.wbank,c.vbank)==(1,0,1,0)
        assert c.m[0x9800:0x9812]==b'Stack fault! RESET'
    print('PASS: preflight, checksums, bounds, recovery, peak, IRQ headroom and mapped fail-stop.')
