"""Exercise the real init supervisor and independently compiled GBX clients."""
from pathlib import Path
import sys,tempfile
from kernel.state import (INIT_REASON,INIT_EXIT,INIT_READY,INIT_SWITCH,INIT_CHAIN,
    WORKSPACE_OWNER,WORKSPACE_EXTRA,TERMINAL_PID,FG_PENDING,PROC_UNREAPED,
    GROUP_ACTIVE,HIST_COUNT,CURRENT_PID)
from kernel.processes import SLOTS,fds
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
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
    assert not any(c.m[0xc090:0xc0a0:4]) and not any(c.m[WORKSPACE_EXTRA:WORKSPACE_EXTRA+3])
    assert not any(c.m[x] for x in (WORKSPACE_OWNER,FG_PENDING,PROC_UNREAPED))
    assert not any(c.wram[6][fds(0)-0xd000:fds(0)-0xd000+64])
    for state,sp,ex,mail,full,*_ in SLOTS[1:]:
        assert not any(c.m[x] for x in (state,sp+1,mail,full))
    if running:
        assert c.m[INIT_REASON]==2 and c.m[HIST_COUNT]==0
    else:assert c.sp==0xd000

c=boot()
sp=c.sp
c.submit('cd /usr/bin')
for i in range(3):c.submit('topworker &')
assert all(c.m[r[0]] for r in SLOTS)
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
    c.submit('wait 2')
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
