"""Direct kernel query matrix, complete mapped-page clear, deep/shallow contexts."""
from tests.test import CPU
from kernel.state import GROUP_ACTIVE,CURRENT_PID,NATIVE_ACTIVE,PARENT_PID,TERMINAL_PID,PROC_GENERATION
from kernel.processes import SLOTS,IDLE,fds
from c_sdk.app_sdk import App
from c_sdk.process_sdk import pack_group
from tools.save_tool import import_file

c=CPU().boot()
def info(pid,field):
    sp=c.sp;c.push(field);c.push(pid);c.runfunc('sd_info');c.sp+=4
    assert c.sp==sp
    return c.pair(1)
assert info(1,0)==65535
for addr,val in ((GROUP_ACTIVE,1),(CURRENT_PID,1),(NATIVE_ACTIVE,1),(TERMINAL_PID,1)):
    c.m[addr]=val
c.m[IDLE:IDLE+2]=b'\x34\x12'
assert info(0,5)==0x1234 and info(0,6)==0
for field in (0,1,2,3,4,7,8,9,10):
    assert info(0,field)==65535
for pid in (1,2,3,4):
    i=pid-1;state,sp,ex,mail,full,ctr,tick=SLOTS[i]
    c.m[PARENT_PID+i]=0 if pid==1 else 1
    c.m[PROC_GENERATION+2*i:PROC_GENERATION+2*i+2]=(pid*123).to_bytes(2,'little')
    c.m[ctr:ctr+2]=(pid*51).to_bytes(2,'little')
    c.m[tick:tick+2]=(pid*712).to_bytes(2,'little')
    c.m[full]=1;c.m[ex]=pid+50
    for raw,public in enumerate((0,1,3,4,5,5,5,5,6)):
        c.m[state]=raw
        assert info(pid,0)==(2 if pid==1 and raw else public),(pid,raw,info(pid,0))
        assert info(pid,4)==(65535 if raw else pid+50)
        assert info(pid,9)==int(pid>1 and raw!=0)
    c.m[state]=2
    assert info(pid,1)==pid*51 and info(pid,3)==1 and info(pid,5)==pid*712
    assert info(pid,7)==int(pid>1) and info(pid,8)==pid*123
    c.m[0xc090]=1;c.m[0xc094]=1
    off=fds(i)-0xd000
    c.wram[6][off]=1;c.wram[6][off+4]=1;c.wram[6][off+8]=1
    assert info(pid,2)==(2 if pid==1 else 3) and c.wbank==1
    assert info(pid,6)==65535 and info(pid,10)==65535
for pid in (5,255,256,65535):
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
print('PASS: all slot query fields/states, permissions and invalid arguments, full mapped bank clear, deep/shallow context canaries and stack restoration.')
