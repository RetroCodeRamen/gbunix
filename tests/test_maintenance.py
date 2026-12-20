"""Direct kernel query matrix, complete mapped-page clear, deep/shallow contexts."""
from tests.test import CPU
from kernel.state import GROUP_ACTIVE,CURRENT_PID,NATIVE_ACTIVE,TERMINAL_PID,IDLE
from kernel import proctable as T
from c_sdk.app_sdk import App
from c_sdk.process_sdk import pack_group
from tools.save_tool import import_file

c=CPU().boot()
def info(pid,field):
    sp=c.sp;c.push(field);c.push(pid);c.runfunc('sd_info');c.sp+=4
    assert c.sp==sp
    return c.pair(1)
def w16(base,d,v):c.m[base+2*d:base+2*d+2]=v.to_bytes(2,'little')
assert info(1,0)==65535
for addr,val in ((GROUP_ACTIVE,1),(CURRENT_PID,1),(NATIVE_ACTIVE,1),(TERMINAL_PID,1)):
    c.m[addr]=val
c.m[IDLE:IDLE+2]=b'\x34\x12'
assert info(0,5)==0x1234 and info(0,6)==0
for field in (0,1,2,3,4,7,8,9):
    assert info(0,field)==65535
# Descriptors hold nonconsecutive logical PIDs; the descriptor index, PID
# and bank are unrelated. Descriptor 0 (the running root) is PID 1.
pids=(1,700,9,32767)
for d,pid in enumerate(pids):
    w16(T.PID,d,pid);c.m[T.FLAGS+d]=T.F_USED|(T.F_OWNED if d else 0)
    c.m[T.PARENTS+d]=0 if d==0 else 1;c.m[T.BANK+d]=(1,4,2,5)[d]
    c.m[T.STATE+d]=T.S_READY;c.m[T.XLAST+d]=255
c.m[T.EPOCH:T.EPOCH+2]=b'\x21\x43'
assert info(0,10)==T.NDESC and info(0,11)==len(pids) and info(0,12)==0x4321 and info(0,13)==1
# Public states: 0 exited, 1 new, 2 running, 3 ready, 4 blocked, 5 waiting for a child, 6 sleeping.
public={0:0,T.S_NEW:1,T.S_READY:3,T.S_RECV:4,T.S_WAIT:5,T.S_SLEEP:6,T.S_READ:4,T.S_WRITE:4}
for d,pid in enumerate(pids):
    w16(T.GEN,d,(pid*3+1)&0x7fff);w16(T.TURN,d,(d+1)*51);w16(T.TICK,d,(d+1)*712)
    c.m[T.FULL+d]=1;c.m[T.EXIT+d]=d+50
    for raw,pub in public.items():
        c.m[T.STATE+d]=raw
        assert info(pid,0)==(2 if d==0 and raw else pub),(pid,raw,info(pid,0))
        assert info(pid,4)==(65535 if raw else d+50)
        assert info(pid,9)==int(d>0 and raw!=0)
    c.m[T.STATE+d]=T.S_READY
    assert info(pid,1)==(d+1)*51 and info(pid,3)==1 and info(pid,5)==(d+1)*712
    assert info(pid,7)==(1 if d else 0) and info(pid,8)==(pid*3+1)&0x7fff
    assert info(pid,10)==(1,4,2,5)[d] and info(pid,11)==0
    c.m[0xc090]=1;c.m[0xc094]=1
    off=T.fds(d)-0xd000
    c.wram[6][off]=1;c.wram[6][off+4]=1;c.wram[6][off+8]=1
    assert info(pid,2)==(2 if d==0 else 3) and c.wbank==1
    assert info(pid,6)==65535 and info(pid,12)==0xd000 and info(pid,13)==4096
# The root waiting on descriptor 2 reports that child's PID.
c.m[T.STATE+0]=T.S_WAIT;c.m[T.WAIT+0]=3;c.m[CURRENT_PID]=2
assert info(1,11)==9 and info(1,0)==5
c.m[CURRENT_PID]=1;c.m[T.STATE+0]=T.S_READY;c.m[T.WAIT+0]=0
for pid in (2,5,10,255,256,32766,65535):
    assert info(pid,0)==65535
for field in (256,65535):
    assert info(1,field)==65535
# Clear exactly one bank, including its final byte, and leave adjacent banks alone.
c.wbank=4;c.wram[4][:]=b'\x5a'*4096;c.wram[3][:]=b'\x33'*4096;c.wram[5][:]=b'\x55'*4096
c.runfunc('clear_mapped_bank')
assert not any(c.wram[4]) and c.wram[3]==b'\x33'*4096 and c.wram[5]==b'\x55'*4096 and c.wbank==4
# Real prelinked native programs with unequal frame depths and distinct values.
# PUSH BC creates 2-byte canaries, restored in ascending B order after yielding.
def image(depth,marker,root):
    a=App()
    a.emit(0x06,depth,0x0e,marker)
    a.label('fill');a.emit(0xc5,0x05);a.address(0xc2,'fill')
    a.address(0xcd,0x307b);a.address(0xda,'fail')
    a.emit(0x06,1)
    a.label('check');a.emit(0xd1,0x7a,0xb8);a.address(0xc2,'fail')
    a.emit(0x7b,0xfe,marker);a.address(0xc2,'fail')
    a.emit(0x04,0x78,0xfe,depth+1);a.address(0xc2,'check')
    if root:
        a.address(0xcd,0x307b);a.address(0xcd,0x3087);a.emit(0xfe,7);a.address(0xc2,'fail')
        a.address(0x21,'msg');a.address(0xcd,0x3018);a.emit(0xaf,0xc9)
    else:a.emit(0x3e,7,0xc9)
    a.label('fail');a.emit(0x3e,99,0xc9)
    if root:a.text('msg','Stack canaries OK')
    return a.raw()
for left,right in ((80,3),(3,80),(80,80)):
    s=import_file(CPU().boot().sram,'deep',pack_group(image(left,0x42,True),image(right,0x81,False)),117)
    c=CPU(s).boot();got=c.command('deep')
    assert got=='Stack canaries OK',(left,right,got)
    assert c.sp==0xd000 and c.wbank==1
print('PASS: all descriptor query fields/states by nonconsecutive PID, system fields, permissions and invalid arguments, full mapped bank clear, deep/shallow context canaries and stack restoration.')
