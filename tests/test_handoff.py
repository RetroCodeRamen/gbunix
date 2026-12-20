"""Exercise the real init supervisor and independently compiled GBX clients."""
from pathlib import Path
import sys,tempfile
from kernel.state import (INIT_REASON,INIT_EXIT,INIT_READY,INIT_SWITCH,INIT_CHAIN,
    TERMINAL_PID,GROUP_ACTIVE,HIST_COUNT,CURRENT_PID)
from kernel import proctable as T
from tests.proctable_view import Table
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
from c_sdk import gbx
from tools.benchmark_maintenance import Bench
from tools.save_tool import import_file,inspect
from tests.test import sym

def boot(save=None,until='stdin_poll'):
    c=Bench(save)
    c.until(sym[until],maxsteps=6000000)
    return c

def clean(c,running):
    assert (c.rombank,c.wbank,c.bank)==(1,1,0)
    assert not c.m[INIT_SWITCH] and not c.sram[4] and not inspect(c.sram)[2]
    for addr in (GROUP_ACTIVE,INIT_READY,CURRENT_PID,TERMINAL_PID):
        assert c.m[addr]==running,(hex(addr),c.m[addr])
    # Loader closes its descriptor by clearing byte zero of each 4-byte slot.
    t=Table(c)
    assert not any(c.m[0xc090:0xc0a0:4]) and not any(t.bank_owners().values())
    assert not any(c.wram[6][T.fds(0)-0xd000:T.fds(0)-0xd000+16*T.NDESC])
    # Only the restarted shell (descriptor 0) may remain.
    assert t.descriptors()==([0] if running else [])
    for d in range(1,T.NDESC):
        assert not any(c.m[a+d] for a in (T.STATE,T.SPL,T.MAIL,T.FULL,T.FLAGS))
    if running:
        assert c.m[INIT_REASON]==2 and c.m[HIST_COUNT]==0
    else:assert c.sp==0xd000

fixed=gbx.pack(gbx.load(Path("apps/topworker").read_bytes()),kind=1)
c=boot(import_file(Bench().boot().sram,"topworker",fixed,117))
sp=c.sp
c.submit('cd /usr/bin')
for i in range(4):c.submit('topworker &')
t=Table(c);assert len(t.live())==5 and not t.free_banks()
for i in range(7):
    metrics=c.submit('restart' if i%2==0 else 'restart /usr/bin/gsh')
    clean(c,1)
    assert c.sp==sp and c.m[INIT_CHAIN]==1 and c.m[0xc00e]==4
    print('restart',i,metrics)
c.submit('restart relative')
assert 'Restart denied' in c.text()
c.submit('restart /boot/version');assert c.text().startswith('Factory recovery');c.submit('exit','main')
clean(c,0)
assert c.m[INIT_REASON]==6
c=boot()
c.submit('restart','init_loaded')
assert c.sram[4]==0xa5 and not c.m[INIT_READY]
assert boot(bytearray(c.sram)).m[INIT_REASON]==8

# Inject a complete config at an idle prompt to prove restart rereads it.
for config,reason in [(b'shell=recovery',4),(b'shell=relative',5),(b'shell=/missing',6)]:
    c=boot()
    c.sram[:]=import_file(c.sram,'init.conf',config,115)
    c.submit('restart')
    assert c.text().startswith('Factory recovery')
    c.submit('exit','main')
    clean(c,0)
    assert c.m[INIT_REASON]==reason
# A manual launch has no supervisor return frame.
c=Bench().boot()
c.start_gsh()
c.submit('restart')
assert 'Restart denied' in c.text() and c.m[INIT_REASON]==3
c.seed('exit')
c.pc=sym['stdin_submit']
c.until(0xff80)
clean(c,0)

def native(name,body,leader=True):
    source=Path(td,name+'.c')
    source.write_text('#include "gbunix.h"\n#include "process.h"\n#include "memory.h"\n#include <unistd.h>\nint main(void){'+body+'}\n')
    image=build(source,sys.argv[1] if len(sys.argv)>1 else 'sdcc')
    return pack_leader(image) if leader else image

with tempfile.TemporaryDirectory() as td:
    blank=boot().sram
    alt=native('alt','if(gb_init_ready())return 98;return 42;')
    s=import_file(blank,'alt',alt,117)
    c=boot(s)
    c.submit('restart /usr/bin/alt','main')
    clean(c,0)
    assert c.m[INIT_REASON]==7 and c.m[INIT_EXIT]==42
    assert boot(bytearray(c.sram)).m[INIT_READY]==1  # one-shot, no persistent config
    for bad in (b'GBX',alt[:-1],alt+b'!'):
        c=boot(import_file(blank,'alt',bad,117))
        c.submit('restart /usr/bin/alt');assert c.text().startswith('Factory recovery');c.submit('exit','main')
        clean(c,0)
        assert c.m[INIT_REASON]==6
    loop=native('loop','gb_init_ready();gb_init_switch(INIT_RESTART,0);return 99;')
    c=boot(import_file(import_file(blank,'gsh',loop,117),'init.conf',b'shell=/usr/bin/gsh',115));assert c.text().startswith('Factory recovery');c.submit('exit','main')
    clean(c,0)
    assert c.m[INIT_REASON]==10 and c.m[INIT_CHAIN]==3
    denied=native('denied','''
        if(gb_init_switch(INIT_REPLACE,"/usr/bin/gsh")!=-1 ||
           gb_init_switch(INIT_RECOVER,0)!=-1)return 91;
        return gb_init_switch(INIT_CAN_RESTART,0)==0?17:18;''',leader=False)
    s=import_file(blank,'denied',denied,117)
    c=boot(s)
    c.submit('denied')
    c.submit('status')
    assert c.text().endswith('17'),c.text()
    c.submit('denied &')
    # The job's PID is whatever the kernel assigned; read it back.
    import re
    job=re.findall(r'(\d+) started',c.text())[-1]
    assert int(job)>2  # PID 2 was consumed by the foreground run
    c.submit('wait '+job)
    c.submit('status')
    assert c.text().endswith('18'),c.text()
    root=native('root','''
        if(gb_init_switch(INIT_RESTART,0)!=-1||gb_init_ready())return 90;
        if(gb_init_switch(257,0)!=-1||gb_init_switch(4,0)!=-1||
           gb_init_switch(INIT_REPLACE,(char *)0xcfff)!=-1||
           gb_init_switch(INIT_REPLACE,(char *)0xe000)!=-1||
           gb_init_switch(INIT_REPLACE,"/a b")!=-1||
           gb_init_switch(INIT_REPLACE,"/1234567890123456789012345678901234567")!=-1)return 91;
        *((volatile char *)0xdfff)='/';
        if(gb_init_switch(INIT_REPLACE,(char *)0xdfff)!=-1)return 92;
        if(open("/boot/version",0)<0||bank_alloc()<0)return 93;
        gb_init_switch(INIT_RECOVER,0);return 94;''')
    c=boot(import_file(import_file(blank,'gsh',root,117),'init.conf',b'shell=/usr/bin/gsh',115));assert c.text().startswith('Factory recovery');c.submit('exit','main')
    clean(c,0)
    assert c.m[INIT_REASON]==9,(c.m[INIT_REASON],c.m[INIT_EXIT])
print('PASS: repeated full-group handoff, pre-ready reset, one-shot alternate, malformed GBX, child rights, unattended limit, bounds, workspace and FD reclamation')
