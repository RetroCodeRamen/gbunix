"""Actual machine-code transaction and path lifecycle regressions."""
from tools.version import VERSION as _TV, BANNER as _TB, BOOT_VERSION as _BV
from pathlib import Path
from tests.test import CPU
from tests.test_slice import abi
from tests.test_chains import read,seek
from tools.save_tool import inspect,import_file,DIRMAP,flag_offset,FACTORY_END,N
from tests.test_replace import Trace,recover,replace
from kernel.overlay import MARK
from kernel.state import GROUP_ACTIVE,CURRENT_PID,TERMINAL_PID
from kernel import proctable as T
from kernel.streams import OUT as STREAM_OUT
from tools.benchmark_maintenance import Bench

def call(c,slot,path,second=None):
    for at,word in [(0xc900,path),(0xc920,second if isinstance(second,str) else None)]:
        if word is not None:c.m[at:at+len(word)+1]=word.encode()+bytes(1)
    sp=c.sp
    if second is not None:c.push(0xc920 if isinstance(second,str) else second)
    c.push(0xc900);c.push(0xff80);c.pc=slot;c.until(0xff80,maxsteps=10000000)
    c.sp+=4 if second is not None else 2
    assert c.sp==sp and c.bank==0 and c.rombank==1
    return c.pair(1)

def content(c,path):
    f,e=abi(c,0,path=path)
    if e:return None
    b=bytearray()
    while True:
        d=read(c,255,f)
        if not d:break
        b.extend(d)
    assert abi(c,3,fd=f)==(0,0)
    return bytes(b)

def valid(c):
    assert not inspect(c.sram)[2],inspect(c.sram)[2]

old=Path('apps/gsh').read_bytes()
version=_BV.encode()
blank=bytes(CPU().boot().sram)
c=CPU(bytearray(blank)).boot()
assert call(c,0x3120,'/usr/bin/gsh',0)==0
assert read(c,255,0)==old[:255] and seek(c,0,0)==(0,0)
assert abi(c,2,fd=0,count=2,payload=b'ZZ')==(2,0)
assert abi(c,3,fd=0)==(0,0)
assert content(c,'/usr/bin/gsh')==b'ZZ'+old[2:]
assert content(c,'/rom/usr/bin/gsh')==old
assert call(c,0x311a,'/usr/bin/gsh')==0 and content(c,'/usr/bin/gsh') is None
assert call(c,0x311d,'/usr/bin/gsh')==0 and content(c,'/usr/bin/gsh')==old
assert call(c,0x3123,'/usr/bin/gsh','newshell')==0
assert content(c,'/usr/bin/gsh') is None and content(c,'/usr/bin/newshell')==old
assert call(c,0x311d,'/usr/bin/gsh')==0
assert call(c,0x3123,'/usr','system')==0
assert content(c,'/usr/bin/gsh') is None and content(c,'/system/bin/gsh')==old
assert content(c,'/rom/usr/bin/gsh')==old
assert c.command('cd /system/bin')=='/system/bin'
assert call(c,0x3123,'.','apps')==0 and c.command('pwd')=='/system/apps'
assert call(c,0x311d,'/system/bin')==0 and c.command('pwd')=='/system/bin'
assert call(c,0x311d,'/usr')==0 and c.command('pwd')=='/usr/bin'
assert call(c,0x311a,'/rom/usr/bin/gsh')==65535
assert call(c,0x311d,'/rom/usr/bin/gsh')==65535
assert call(c,0x3120,'/rom/usr/bin/gsh',1)==65535
assert call(c,0x3123,'/rom/usr','sys')==65535
assert call(c,0x3123,'/usr','rom')==65535
assert call(c,0x311a,'/dev/zero')==65535
assert call(c,0x3123,'/proc','system')==65535
valid(c);c=CPU(c.sram).boot();assert content(c,'/usr/bin/gsh')==old
# Last factory entry (shutdown since C-055; pg in C-054; notesmenu in 0.7.5) spills into BDDB; BFFF remains probe
# scratch. Boot and factory-view reads must respect the same persistent visibility flag without using it as probe scratch.
assert call(c,0x311a,'/usr/bin/shutdown')==0 and c.sram[flag_offset(FACTORY_END-1)]==1
c=CPU(c.sram).boot()
assert c.sram[flag_offset(FACTORY_END-1)]==1 and content(c,'/usr/bin/shutdown') is None
assert content(c,'/rom/usr/bin/shutdown')==Path('apps/shutdown').read_bytes()
assert call(c,0x311d,'/usr/bin/shutdown')==0 and c.sram[flag_offset(FACTORY_END-1)]==2
valid(c)
assert replace(c,'/boot/version',b'wrong',b'not same')==65533
assert replace(c,'/boot/version',b'edited',version)==0
assert content(c,'/boot/version')==b'edited'
assert call(c,0x311d,'/boot/version')==0 and content(c,'/boot/version')==version
# Full-pool truncation without materializing the original executable.
s=import_file(import_file(bytearray(blank),'pool1',b'x'*60480),'pool2',b'y'*60480)
c=CPU(s).boot()
assert call(c,0x3120,'/usr/bin/gsh',0)==65535
assert not any(c.m[0xc090:0xc0a0:4]) and content(c,'/usr/bin/gsh')==old
assert call(c,0x3120,'/usr/bin/gsh',1)==0
assert abi(c,3,fd=0)==(0,0) and content(c,'/usr/bin/gsh')==b''
valid(c)
# Restore must not overwrite a newly reused name.
c=CPU(bytearray(blank)).boot();assert call(c,0x3123,'/boot','startup')==0
assert c.command('mkdir /boot')=='Saved.'
assert call(c,0x311d,'/startup')==65535 and content(c,'/startup/version')==version
assert c.command('rmdir /boot')=='Removed.'
assert call(c,0x311d,'/startup')==0 and content(c,'/boot/version')==version
valid(c)
# Empty factory and ordinary directories; restoration is per path, not recursive.
c=CPU(bytearray(blank)).boot()
assert call(c,0x3126,'/boot')==65535
assert call(c,0x311a,'/boot/version')==0 and call(c,0x311a,'/boot/kernel.info')==0
assert call(c,0x3126,'/boot')==0 and content(c,'/boot/version') is None
empty_boot=CPU(bytearray(c.sram)).boot().sram
assert call(c,0x311d,'/boot')==0 and call(c,0x311d,'/boot/version')==0
assert content(c,'/boot/version')==version
assert c.command('mkdir empty')=='Saved.'
assert c.command('cd empty')=='/home/empty' and call(c,0x3126,'.')==65535
assert c.command('cd ..')=='/home' and call(c,0x3126,'empty')==0
assert call(c,0x3126,'/proc')==65535 and call(c,0x3126,'/rom')==65535
assert c.command('write /dev/README updated')=='Saved.'
assert content(c,'/dev/README')==b'updated'
assert content(c,'/rom/dev/README')==b'Character devices: null, zero.'
assert call(c,0x311d,'/dev/README')==0
valid(c)
c=CPU(import_file(bytearray(blank),'note',b'abc')).boot()
assert abi(c,0,path='note')==(0,0)
assert call(c,0x311a,'note')==65535
assert abi(c,3,fd=0)==(0,0)
# Descriptor 1 publishes while descriptor 0 holds an open saved FD.
c.m[GROUP_ACTIVE]=1;c.m[CURRENT_PID]=2;c.m[TERMINAL_PID]=2;c.wbank=2
c.m[T.FLAGS+0]=T.F_USED;c.m[T.FLAGS+1]=T.F_USED;c.m[T.BANK+1]=2;c.wram[6][T.fds(0)-0xd000]=1
assert call(c,0x311a,'note')==65535 and c.wbank==2
c.wram[6][T.fds(0)-0xd000]=0
# A foreground child may remove an unrelated empty directory even while
# ancestors wait, but never a live saved CWD, an unstarted peer, the
# monitor return CWD or active CWD. Scan must restore app WRAM mapping.
c=CPU(bytearray(blank)).boot()
assert c.command('mkdir locked')=='Saved.'
locked=call(c,0x3078,'/home/locked')
assert 0<=locked<112
# Descriptor 3 runs; 0..2 are suspended ancestors/peers. Every descriptor
# is scanned, including ones beyond the historical four.
c.m[GROUP_ACTIVE]=1;c.m[CURRENT_PID]=4;c.m[TERMINAL_PID]=4
c.m[0xc684]=4;c.m[0xc00e]=4;c.wbank=4
for d,st in enumerate((T.S_WAIT,T.S_RECV,T.S_SLEEP,T.S_READY)):
    c.m[T.FLAGS+d]=T.F_USED;c.m[T.STATE+d]=st
for d in range(T.NDESC):c.wram[6][T.cwd(d)-0xd000]=4
c.wram[6][T.cwd(1)-0xd000]=locked
assert call(c,0x3126,'/home/locked')==65535 and c.wbank==4
c.wram[6][T.cwd(1)-0xd000]=4
far=T.NDESC-1
c.m[T.FLAGS+far]=T.F_USED;c.m[T.STATE+far]=T.S_SLEEP;c.wram[6][T.cwd(far)-0xd000]=locked
assert call(c,0x3126,'/home/locked')==65535 and c.wbank==4
c.m[T.FLAGS+far]=0;c.m[T.STATE+far]=0;c.wram[6][T.cwd(far)-0xd000]=4
c.m[T.STATE+1]=T.S_NEW
assert call(c,0x3126,'/home/locked')==65535 and c.wbank==4
c.m[T.STATE+1]=T.S_SLEEP;c.m[0xc684]=locked
assert call(c,0x3126,'/home/locked')==65535 and c.wbank==4
c.m[0xc684]=4;c.m[0xc00e]=locked
assert call(c,0x3126,'/home/locked')==65535 and c.wbank==4
c.m[0xc00e]=4
# Redirect endpoint must block mutation; unrelated console output position
# must not. This catches globals().update(g) shadowing streams.OUT with C005.
c.m[STREAM_OUT]=4;c.m[0xc005]=0
assert call(c,0x3126,'/home/locked')==65535 and c.wbank==4
c.m[STREAM_OUT]=0;c.m[0xc005]=6
assert call(c,0x3126,'/home/locked')==0 and c.wbank==4
assert call(c,0x3078,'/home/locked')==65535 and c.wbank==4
valid(c)
print('PASS: nested rmdir live/saved CWD, unstarted peers and WRAM restoration',flush=True)
# A deleted factory target can be installed again without a ROM rebuild.
new=Path('apps/hello').read_bytes()
c=CPU(import_file(bytearray(blank),'stage',new)).boot()
assert call(c,0x311a,'/usr/bin/sdhello')==0
assert call(c,0x30c3,'stage','/usr/bin/sdhello')==0
assert content(c,'stage') is None and content(c,'/usr/bin/sdhello')==new
assert c.command('sdhello')=='Hello from GBX!'
assert content(c,'/rom/usr/bin/sdhello')==Path('apps/sdhello').read_bytes()
assert call(c,0x311d,'/usr/bin/sdhello')==0
assert c.command('sdhello')=='Hello from SDCC!'
valid(c)
print('PASS: copy-up, suffix preservation, deletion, restore, stable directory identity, CAS, full pool, descriptor guards and reinstall of a tombstoned native application',flush=True)

def snapshot(s):
    files,blocks,errors=inspect(s);assert not errors,errors
    return ({(name,parent):data for name,parent,data in files.values()},set(blocks),bytes(s[DIRMAP:DIRMAP+6]),bytes(s[flag_offset(i)] for i in range(N,FACTORY_END)))

def cuts(s,fn,label):
    c=Trace(bytearray(s)).boot();start=bytearray(c.sram);before=snapshot(start);c.trace=[]
    assert fn(c)==0,label
    after=snapshot(c.sram);trace=c.trace;c.trace=None
    committed=False;count=0;replays=0
    for a,b in trace:
        start[a]=b
        if a==MARK-0xa000 and b==0xa8:
            committed=True;redo=recover(start,True);rs=bytearray(start)
            for ra,rb in redo.trace:
                rs[ra]=rb;assert snapshot(recover(rs).sram)==after,(label,'redo',ra,rb)
                replays+=1
            assert snapshot(CPU(bytearray(start)).boot().sram)==after
        assert snapshot(recover(start).sram)==(after if committed else before),(label,a,b)
        count+=1
    assert committed and bytes(start)==bytes(c.sram)
    print('PASS:',label,count,'write cuts',replays,'redo cuts',flush=True)
    return count,replays,c.sram

c=CPU(bytearray(blank)).boot();assert call(c,0x311a,'/boot/version')==0 and call(c,0x311a,'/boot/kernel.info')==0
empty_dir=bytes(c.sram)
results=[]
for label,s,fn in [
    ('inline copy up',blank,lambda c:call(c,0x3120,'/boot/version',0)),
    ('block copy up',blank,lambda c:call(c,0x3120,'/usr/bin/sdhello',0)),
    ('multi-block copy up',blank,lambda c:call(c,0x3120,'/usr/bin/gsh',0)),
    ('factory truncate',blank,lambda c:call(c,0x3120,'/usr/bin/gsh',1)),
    ('factory unlink',blank,lambda c:call(c,0x311a,'/boot/version')),
    ('spill flag unlink',blank,lambda c:call(c,0x311a,'/usr/bin/guidemo')),
    ('shadow unlink',import_file(bytearray(blank),'version',b'x'*900,113),lambda c:call(c,0x311a,'/boot/version')),
    ('factory rename',blank,lambda c:call(c,0x3123,'/usr/bin/sdhello','renamed')),
    ('directory rename',blank,lambda c:call(c,0x3123,'/boot','startup')),
    ('directory remove',empty_dir,lambda c:call(c,0x3126,'/boot')),
    ('ordinary rename',import_file(bytearray(blank),'note',b'x'*900),lambda c:call(c,0x3123,'note','new')),
    ('ordinary truncate',import_file(bytearray(blank),'note',b'x'*900),lambda c:(abi(c,0,path='note'),abi(c,5,fd=0)[0])[1]),
]:
    n,r,saved=cuts(s,fn,label);results.append((n,r))
    if label=='directory rename':
        n,r,_=cuts(saved,lambda c:call(c,0x311d,'/boot'),'directory restore');results.append((n,r))
    if label=='shadow unlink':
        n,r,_=cuts(saved,lambda c:call(c,0x311d,'/boot/version'),'factory restore');results.append((n,r))
print('PASS:',sum(x[0] for x in results),'A8 write boundaries,',sum(x[1] for x in results),'repeated redo boundaries',flush=True)
c=Bench().boot();c.start_gsh()
for line in ['echo updated > /boot/version','rename /boot/version vv','rm /boot/vv','restore /boot/version','rename /boot startup','restore /boot','mkdir empty','rmdir empty']:
    c.submit(line)
    assert 'failed' not in c.text().lower(),(line,c.text())
assert content(c,'/boot/version')==version
valid(c)
print('PASS: real G-Shell redirect, rename, unlink and restore',flush=True)
