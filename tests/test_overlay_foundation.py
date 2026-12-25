"""Actual machine-code overlay install, factory view and destructive reset."""
from tools.version import VERSION as _TV, BANNER as _TB, BOOT_VERSION as _BV
from pathlib import Path
from copy import deepcopy
from tests.test import CPU,sym
from tests.test_slice import abi
from tests.test_chains import read,seek
from tests.test_history import TraceCPU
from tools.benchmark_maintenance import Bench
from tools.save_tool import inspect,import_file
from kernel.state import GROUP_ACTIVE,CURRENT_PID,TERMINAL_PID,RECOVERY_ACTIVE
from kernel import proctable as T
from c_sdk.app_sdk import App,PUTS

def publish(c,src,dst):
    for at,path in ((0xc800,src),(0xc840,dst)):
        c.m[at:at+len(path)+1]=path.encode()+b'\0'
    sp=c.sp;c.push(0xc840);c.push(0xc800);c.push(0xff80);c.pc=0x30c3
    c.until(0xff80);result=c.pair(1);c.sp+=4;assert c.sp==sp
    return result

def bytes_at(c,path):
    # The raw harness reads into kernel scratch at C900, not a native
    # caller buffer. Never overwrite a suspended shell's live state.
    c=deepcopy(c)
    f,e=abi(c,0,path=path);assert not e,(path,f,e)
    out=bytearray()
    while True:
        chunk=read(c,255,f)
        if not chunk:break
        out.extend(chunk)
    assert abi(c,3,fd=f)==(0,0)
    return bytes(out)

def reset_call(c,word):
    sp=c.sp;c.push(word);c.push(0xff80);c.pc=0x3117;c.until(0xff80)
    result=c.pair(1);c.sp+=2;assert c.sp==sp
    return result

blank=bytes(CPU().boot().sram)
old=Path('apps/sdhello').read_bytes()
a=App();a.address(0x21,'msg');a.address(0xcd,PUTS);a.emit(0xaf,0xc9);a.text('msg','NEW APP')
new=a.finish()
assert new!=old
c=CPU(bytearray(blank)).boot()
assert c.command('ls /rom')=='bin/\nboot/\nlib/\netc/\nusr/\ndev/\nproc/'
assert c.command('cd /rom/usr/bin')=='/rom/usr/bin'
assert c.command('cd ../..')=='/rom'
assert c.command('cd ..')=='/'
assert c.command('ls /rom/dev')=='README'
assert c.command('cat /rom/dev/zero')=='File not found.'
assert c.command('ls /rom/proc')=='README'
assert bytes_at(c,'/rom/usr/bin/sdhello')==old
assert c.command('write /rom/boot/version X')=='Read-only ROM.'
assert c.command('mkdir /rom/boot/new')=='Read-only ROM.'
assert c.command('patch restore /rom/boot/version')=='Invalid patch path.'
assert c.command('rm /rom/usr/bin/sdhello')=='Read-only ROM.'
assert c.command('rmdir /rom/usr')=='Read-only ROM.'
assert c.command('rename /rom x').startswith('Invalid path/name.')
assert c.command('cd /rom/boot')=='/rom/boot'
assert c.command('touch new')=='Read-only ROM.'
assert c.command('cd /home')=='/home'
assert c.command('write tmp covered')=='Saved.'
assert c.command('patch stage /boot/version tmp')=='Patch staged.'
assert c.command('patch commit /boot/version')=='Patch active.'
assert bytes_at(c,'/boot/version')==b'covered'
assert bytes_at(c,'/rom/boot/version')==_BV.encode()
f,e=abi(c,0,path='/rom/boot/version');assert not e
assert abi(c,2,fd=f,count=1,payload=b'x')==(255,1)
assert abi(c,5,fd=f)==(255,1)
assert seek(c,3,f)==(0,0) and read(c,6,f)==_BV.encode()[3:9]
assert abi(c,3,fd=f)==(0,0)
assert publish(c,'tmp','/rom/boot/version')==65535
assert publish(c,'tmp','/rom/usr/bin/sdhello')==65535

cuts=0
for dst,original,payload in [('/usr/bin/sdhello',old,new),('/boot/version',_BV.encode(),b'Z'*900)]:
    save=import_file(bytearray(blank),'stage',payload)
    c=TraceCPU(save).boot()
    c.trace=[];assert publish(c,'stage',dst)==0;trace=c.trace;c.trace=None
    assert bytes_at(c,dst)==payload and bytes_at(c,'/rom'+dst)==original
    committed=False
    for at,val,snap in trace:
        if at==0x1e05 and val==0xa7:committed=True
        r=CPU(bytearray(snap)).boot()
        assert bytes_at(r,dst)==(payload if committed else original),(at,val)
        assert bytes_at(r,'/rom'+dst)==original
        assert any(name=='stage' for name,_,_ in inspect(r.sram)[0].values())== (not committed)
        assert not inspect(r.sram)[2] and r.sram[0x1e05]==0
        cuts+=1
    bad=bytearray(next(s for at,v,s in trace if at==0x1e05 and v==0xa7));bad[0x1e12]^=1
    r=CPU(bad).boot();assert r.m[0xcb27] and r.m[0xcb19]

# A live peer with a descriptor refuses publication; no mapper/metadata change.
c=CPU(import_file(bytearray(blank),'stage',new)).boot()
# Descriptor 0 (PID 1, root) is a peer whose saved FD table holds an open
# descriptor; descriptor 1 (PID 2, bank 2) is current and owns the terminal.
c.m[GROUP_ACTIVE]=1;c.m[CURRENT_PID]=2;c.m[TERMINAL_PID]=2
for d,pid,bank in ((0,1,1),(1,2,2)):
    c.m[T.FLAGS+d]=T.F_USED;c.m[T.STATE+d]=T.S_READY;c.m[T.PID+2*d]=pid;c.m[T.BANK+d]=bank
c.wbank=2;c.wram[6][T.fds(0)-0xd000]=1
before=bytes(c.sram);assert publish(c,'stage','/usr/bin/sdhello')==65535
assert bytes(c.sram)==before and (c.rombank,c.bank,c.wbank)==(1,0,2)

# Real native installer launched as G-Shell child, including raw data option.
c=Bench(import_file(import_file(bytearray(blank),'stage',new),'bad',b'GBX\4bad')).boot()
c.start_gsh();c.submit('install bad /usr/bin/sdhello')
assert 'Invalid GBX' in c.text() and bytes_at(c,'/usr/bin/sdhello')==old
c.submit('install stage /usr/bin/sdhello');assert 'Installed' in c.text()
c.submit('sdhello');assert 'NEW APP' in c.text()
c.submit('sdcp /rom/usr/bin/sdhello copy');assert bytes_at(c,'copy')==old
c.submit('install -r copy /usr/bin/sdhello');assert 'Installed' in c.text()
assert bytes_at(c,'/usr/bin/sdhello')==old
assert not inspect(c.sram)[2]

# Ordinary boot observes installed system shell; explicit factory stays trusted.
c=CPU(import_file(bytearray(blank),'stage',new)).boot();assert publish(c,'stage','/usr/bin/gsh')==0
r=Bench(bytearray(c.sram));r.until(sym['main'],maxsteps=6000000);assert r.m[0xc9da]==7

class ResetTrace(Bench):
    def __init__(self,*args):self.reset_trace=None;super().__init__(*args)
    def write(self,a,v):
        super().write(a,v)
        if self.reset_trace is not None and self.enabled and self.bank==0 and a in (0xa000,0xa001,0xa006,0xa010,0xbfff):
            self.reset_trace.append((a,v,bytes(self.sram)))

s=import_file(import_file(bytearray(c.sram),'user',b'personal'*100),'init.conf',b'shell=recovery',115)
c=ResetTrace(s).boot()
assert reset_call(c,0x4652)==65535
c.seed('recovery');c.push(0xff80);c.pc=sym['execute'];c.until(sym['stdin_poll'],maxsteps=6000000)
assert c.m[RECOVERY_ACTIVE]
before=bytes(c.sram);c.submit('reset');assert bytes(c.sram)==before
assert reset_call(c,0)==65535 and bytes(c.sram)==before
c.reset_trace=[];c.seed('reset erase');c.pc=sym['stdin_submit'];c.until(sym['boot'],maxsteps=6000000)
c.buttons=32;c.until(sym['main'],maxsteps=6000000)
trace=c.reset_trace;c.reset_trace=None
assert not inspect(c.sram)[0] and not inspect(c.sram)[1] and not inspect(c.sram)[2]
assert c.sram[:4]==b'GBU\12' and c.sp==0xd000 and not c.m[RECOVERY_ACTIVE]
# Every sampled reset phase after invalidation independently reinitializes.
assert trace[0][:2]==(0xa000,0)
for at,val,snap in trace:
    r=CPU(bytearray(snap)).boot();assert not inspect(r.sram)[0] and not inspect(r.sram)[1] and not inspect(r.sram)[2],(at,val)
print(f'PASS: {cuts} per-write publish cuts, {len(trace)} reset boundaries, factory-only traversal/read/seek, descriptor and mutation protection, grouped installer, canonical boot and explicit destructive recovery.')
