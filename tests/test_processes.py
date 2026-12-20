"""Actual cooperative context switches, per-task descriptors/CWD, IPC, exit and reset."""
from pathlib import Path
import sys,tempfile
from tests.test import CPU,sym
from tools.save_tool import import_file,inspect
from c_sdk.process_sdk import pack_group,pack_leader,unpack
from c_sdk.sdcc_build import build
from c_sdk.app_sdk import App,pack
P=Path(__file__).resolve().parent.parent
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
def group(a,b):
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'root.c';q=Path(td)/'peer.c';p.write_text(a);q.write_text(b)
        return pack_group(unpack(build(p,compiler)),unpack(build(q,compiler)))
demo=pack_group(*(unpack(build(P/'c_sdk/sdcc'/f'proc_{n}.c',compiler)) for n in ('root','peer')))
assert pack_leader(build(P/'c_sdk/sdcc/procdemo.c',compiler))==(P/'apps/procdemo').read_bytes()
fresh=CPU().boot()
assert fresh.command('procdemo')=='P1: start\nP2: start\nP2: exit\nP1: reply 43\nP1: peer exit 7',fresh.text()
# The fixed pair remains a separately compiled compatibility/regression fixture.
s=import_file(CPU().boot().sram,'procdemo',demo,117)
c=CPU(s).boot()
assert c.command('procdemo')=='P1: start\nP2: start\nP1: reply 43\nP2: exit\nP1: peer exit 7'
assert c.sp==0xd000 and c.wbank==1 and c.m[0xc680]==0 and not any(c.m[0xc090:0xc0a0])
assert c.command('procdemo').endswith('P1: peer exit 7')
assert c.command('echo shell OK')=='shell OK'
# Independent FDs, offsets, private globals and local stack across repeated yields.
# Use fixed native syscall wrappers for chdir; no nested kernel yields.
root=r'''
#include <stdio.h>
#include <unistd.h>
#include "process.h"
static unsigned char data=11;
int main(void){
    int fd,n;char x;
    fd=open("/home/shared",O_RDONLY);if(fd!=3)return 1;
    if(read(fd,&x,1)!=1||x!='A')return 2;
    for(n=0;n<5;n++){
        data++;if(yield()||data!=12+n||fd!=3)return 3;
    }
    if(read(fd,&x,1)!=1||x!='B')return 4;
    if(close(fd)||peer_status()!=9)return 5;
    puts("P1 fd+stack OK");return 0;
}
'''
peer=r'''
#include <stdio.h>
#include <unistd.h>
#include "process.h"
static unsigned char data=90;
int main(void){
    int fd,n;char x;
    fd=open("/home/shared",O_RDONLY);if(fd!=3)return 1;
    if(read(fd,&x,1)!=1||x!='A')return 2;
    for(n=0;n<4;n++){
        data--;if(yield()||data!=89-n||fd!=3)return 3;
    }
    if(read(fd,&x,1)!=1||x!='B')return 4;
    /* intentionally leave fd open, scheduler must clean it */
    puts("P2 fd+stack OK");return 9;
}
'''
s=import_file(c.sram,'shared',b'ABCDE')
s=import_file(s,'procfd',group(root,peer),117)
c=CPU(s).boot();assert c.command('procfd')=='P2 fd+stack OK\nP1 fd+stack OK',c.text()
assert not any(c.m[0xc090:0xc0a0]) and c.sp==0xd000 and c.wbank==1
# Raw assembly CWD and register preservation, root returns first; peer continues.
a=App();a.address(0x21,'path');a.address(0xcd,0x3021);a.address(0xda,'fail')
a.emit(0x01,0x34,0x12,0x11,0x78,0x56,0x21,0xbc,0x9a)
a.address(0xcd,0x307b)
for op,val in [(0x78,0x12),(0x79,0x34),(0x7a,0x56),(0x7b,0x78),(0x7c,0x9a),(0x7d,0xbc)]:
    a.emit(op,0xfe,val);a.address(0xc2,'fail')
a.address(0x21,'file');a.address(0xcd,0x3000);a.address(0xda,'fail')
a.emit(0x3e,5,0xc9);a.label('fail');a.emit(0x3e,99,0xc9)
a.text('path','/home/sub');a.text('file','inside')
b=App();b.address(0x21,'file');b.address(0xcd,0x3000);b.address(0xda,'fail')
b.address(0xcd,0x307b)
b.address(0xcd,0x3087);b.emit(0xfe,5);b.address(0xc2,'fail')
b.emit(0x06,1,0x3e,1);b.address(0xcd,0x3081);b.address(0xd2,'fail')
b.address(0x21,'msg');b.address(0xcd,0x3018);b.emit(0xaf,0xc9)
b.label('fail');b.emit(0x3e,99,0xc9);b.text('file','shared');b.text('msg','Peer after root')
c=CPU(s).boot();assert c.command('mkdir sub')=='Saved.'
assert c.command('write sub/inside ok')=='Saved.'
s=import_file(c.sram,'procorder',pack_group(a.raw(),b.raw()),117)
c=CPU(s).boot();got=c.command('procorder');assert got=='Peer after root\nExit: 0x05',got
assert c.command('pwd')=='/home' and c.sp==0xd000
# Explicit exit from nested call, outside-group calls and malformed flags.
a=App();a.address(0xcd,'nested');a.emit(0x3e,99,0xc9)
a.label('nested');a.emit(0x3e,6);a.address(0xcd,0x308a);a.emit(0x3e,99,0xc9)
b=App();b.address(0xcd,0x3087);b.emit(0xfe,6);b.address(0xc2,'fail')
b.address(0x21,'msg');b.address(0xcd,0x3018);b.emit(0xaf,0xc9)
b.label('fail');b.emit(0x3e,99,0xc9);b.text('msg','Explicit exit OK')
s=import_file(c.sram,'procexit',pack_group(a.raw(),b.raw()),117)
c=CPU(s).boot();assert c.command('procexit')=='Explicit exit OK\nExit: 0x06',c.text()
for addr in (0x307b,0x307e,0x3081,0x3084,0x3087,0x308a):
    a=App();a.address(0xcd,addr);a.address(0xda,'ok');a.emit(0x3e,1,0xc9);a.label('ok');a.emit(0xaf,0xc9)
    fresh=CPU(import_file(CPU().boot().sram,'outside',a.finish(),117)).boot()
    assert fresh.command('outside')==''
# Reset during a suspended group must enter factory mode.
c=CPU(s).boot();c.m[0xc020:0xc029]=b'procdemo\0'
c.push(0xff80);c.pc=sym['execute'];c.until(sym['switch_new'])
assert c.sram[4]==0xa5
r=CPU(c.sram).boot();assert 'Factory mode: ON.' in r.text();assert r.m[0xc680]==0 and r.sram[4]==0
assert 'Native apps blocked.' in r.command('procdemo')
assert not inspect(r.sram)[2]
print('PASS: actual SDCC task groups, round-robin yields, private code/data/stack/descriptors and CWD, full/empty mailbox semantics, root/peer exit ordering, nested explicit exit, invalid outside calls, repeat launch, reset recovery.')
