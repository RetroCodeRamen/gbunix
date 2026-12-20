"""Actual SM83 extent selection, fragmented capacity and ownership boundaries."""
from tests.test import CPU
from kernel import proctable as T
from kernel.state import GROUP_ACTIVE,CURRENT_PID

c=CPU().boot()
def extent(d,bank,lo,hi):
    c.m[T.BANK+d]=bank
    c.m[T.XBASE+d]=lo
    c.m[T.XLAST+d]=hi
    c.m[T.STATE+d]=T.S_READY
    c.m[T.FLAGS+d]=T.F_USED

def fit(n):
    c.r[1]=n-1
    c.runfunc('ext_fit')
    return None if c.c else (c.r[0],c.r[7])

extent(0,1,0,255)
extent(1,2,0,63)
extent(2,2,128,191)
extent(3,3,0,255)
extent(4,4,0,255)
c.m[T.LEASES+3]=T.LEASE|1
# 128 free granules, but no 65-granule contiguous span.
c.runfunc('ext_free');assert c.pair(2)==128
assert fit(65) is None
assert fit(64)==(2,64)
assert fit(1)==(2,64)
# A released extent joins adjacent gaps; lease is never a candidate.
c.m[T.BANK+2]=0
c.runfunc('ext_free');assert c.pair(2)==192
assert fit(192)==(2,64)
assert fit(193) is None
# Actual pointer validator; inclusive byte boundaries and overflow.
extent(2,2,128,191)
c.m[GROUP_ACTIVE]=1;c.m[CURRENT_PID]=3;c.wbank=2
def allowed(addr,length):
    c.setpair(2,addr);c.setpair(0,length);c.runfunc('own_range')
    assert c.pair(2)==addr and c.pair(0)==length
    return not c.c
for addr,length,ok in [(0xd800,1024,True),(0xdbff,1,True),(0xdbff,0,True),
                       (0xd7ff,1,False),(0xdc00,0,False),(0xdbff,2,False),
                       (0xd800,1025,False),(0xd800,65535,False),(0xffff,2,False)]:
    assert allowed(addr,length)==ok,(hex(addr),length)
c.m[CURRENT_PID]=255
assert not allowed(0xd800,1)
print('PASS: actual extent first-fit, fragmentation despite aggregate free bytes, coalesced holes, workspace exclusion, owner-range boundaries and invalid descriptor rejection.')

# The scheduler accepts legal separated extents, rejects overlap, inverted
# bounds, and an executable that conflicts with a live workspace lease.
from copy import deepcopy
from tests.test import sym
c.m[CURRENT_PID]=3
c.runfunc('check_slots')
for addr,value in ((T.XBASE+2,63),(T.XLAST+2,127),(T.LEASES,T.LEASE|1)):
    bad=deepcopy(c);bad.m[addr]=value
    bad.push(0xff80);bad.pc=sym['check_slots']
    bad.until(sym['scheduler_fault'])
print('PASS: scheduler detects overlapping, inverted and lease-conflicting live extents.')

# The actual loader rejects malformed relocation tables even when a short
# read-ahead has consumed the physical EOF, including an extra buffered byte.
from c_sdk.app_sdk import App,PUTS
from c_sdk import gbx
from tools.save_tool import import_file
a=App();a.address(0x21,'msg');a.address(0xcd,PUTS);a.emit(0xaf,0xc9);a.text('msg','GBX5 OK')
good=a.finish();h=gbx.parse(good);start=16+len(h.payload)
def edit(pos,b):
    data=bytearray(good);data[pos:pos+len(b)]=b;return bytes(data)
cases=[good[:-1],good+b'X',edit(start,b'\x00\xc0'),edit(start,b'\xff\x3f'),
       edit(17,b'\x00\xc0'),edit(10,b'\x01\x00')]
save=CPU().boot().sram
save=import_file(save,'relgood',good,117)
for n,b in enumerate(cases):save=import_file(save,'relbad%d'%n,b,117)
c=CPU(save).boot()
for n in range(len(cases)):
    assert c.command('relbad%d'%n).startswith('Invalid executable.'),(n,c.text())
    assert c.command('relgood')=='GBX5 OK'
print('PASS: actual loader rejects malformed record kind/site/target/entry, truncation and buffered trailing bytes.')
