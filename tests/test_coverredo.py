"""AD staged-cover publication and AE discard: every completed SRAM store."""
from tools.version import VERSION as _TV, BANNER as _TB, BOOT_VERSION as _BV
from tests.test import CPU
from tests.test_replace import Trace,recover
from tests.test_slice import abi
from tools.save_tool import import_file,inspect,addr
MARK=0x1e05;MAP=0x1c10
PATH='/boot/version'
BASE=CPU().boot().sram
def seed(old):
    s=BASE
    for name,value in [('old',old),('new',bytes((i*19)&255 for i in range(505))),('keep',b'stable')]:
        s=import_file(s,name,value)
    c=CPU(bytearray(s)).boot()
    assert c.command('patch stage '+PATH+' old')=='Patch staged.'
    return c.sram
def validate(c,stage,files,ptr,expected):
    records,blocks,errors=inspect(c.sram);assert not errors,errors
    assert {n:v for n,_,v in records.values()}==files
    assert c.sram[ptr+1]==stage
    assert not c.sram[MARK] and not c.m[0xcb27] and (c.bank,c.rombank)==(0,1)
    if stage:
        result=bytearray();b=stage
        while b:
            p=addr(b);n=c.sram[p]+256*c.sram[p+4];result+=c.sram[p+5:p+5+n];b=c.sram[p+509]
        assert result==expected
def scenario(cmd,s,marker,expected):
    c=Trace(bytearray(s)).boot();files={n:v for n,_,v in inspect(s)[0].values()}
    rid,_=abi(c,6,path=PATH);ptr=0x1f00+2*(rid-112)
    old=c.sram[ptr+1];olddata=files['old'];assert old
    c.trace=[];assert c.command(cmd)==('Patch staged.' if marker==0xad else 'Stage discarded.')
    trace=c.trace;c.trace=None;new=c.sram[ptr+1];validate(c,new,files,ptr,expected)
    committed=False;cuts=repeats=0
    for a,b in trace:
        s[a]=b
        if a==MARK and b==marker:
            committed=True
            verify=recover(s,True);validate(verify,new,files,ptr,expected)
            validate(CPU(bytearray(s)).boot(),new,files,ptr,expected)
            broken=bytearray(s)
            for off,value in verify.trace:
                broken[off]=value;validate(recover(broken),new,files,ptr,expected);repeats+=1
            bad=bytearray(s);bad[0x1e0d]^=1
            d=recover(bad);assert d.m[0xcb27] and d.sram==bad
            if marker==0xad:
                bad=bytearray(s);bad[addr(new)+5]^=1
                d=recover(bad);assert d.m[0xcb27] and d.sram==bad
        validate(recover(s),new if committed else old,files,ptr,expected if committed else olddata);cuts+=1
    assert committed and s==c.sram
    print('PASS',cmd,cuts,'write cuts',repeats,'replay cuts',flush=True)
    return s
def main():
    old=bytes((i*11)&255 for i in range(515));s=seed(old)
    stage=scenario('patch stage '+PATH+' new',bytearray(s),0xad,bytes((i*19)&255 for i in range(505)))
    scenario('patch discard '+PATH,bytearray(s),0xae,b'')
    # Replacement with insufficient spare blocks may not release old stage.
    c=CPU(bytearray(s)).boot();rid,_=abi(c,6,path=PATH);ptr=0x1f00+2*(rid-112)
    original=c.sram[ptr+1];c.sram[MAP:MAP+240]=b'\1'*240
    assert c.command('patch stage '+PATH+' new')=='Patch pool full.'
    assert c.sram[ptr+1]==original and not c.sram[MARK]
    # A valid staged cover can be activated normally and survive a boot.
    c=CPU(bytearray(stage)).boot();assert c.command('patch commit '+PATH)=='Patch active.'
    assert not inspect(c.sram)[2] and not c.sram[MARK]
    # Staging/discard are not activation: preserve active open descriptor
    # identity and a force-original flag set by the real per-path restore.
    c=CPU(bytearray(s)).boot();assert c.command('patch commit '+PATH)=='Patch active.'
    fd,err=abi(c,0,path=PATH);assert not err
    from tests.test_chains import read
    assert read(c,1,fd)==old[:1]
    assert c.command('patch stage '+PATH+' new')=='Patch staged.'
    assert read(c,1,fd)==old[1:2]
    assert c.command('patch discard '+PATH)=='Stage discarded.'
    assert read(c,1,fd)==old[2:3]
    assert abi(c,3,fd=fd)==(0,0)
    b=PATH.encode()+bytes(1);c.m[0xc900:0xc900+len(b)]=b
    c.push(0xc900);c.push(0xff80);c.pc=0x311d;c.until(0xff80);c.sp+=2
    assert c.pair(1)==0
    assert c.command('cat '+PATH)==_BV
    assert c.command('patch stage '+PATH+' new')=='Patch staged.'
    assert c.command('cat '+PATH)==_BV
    assert c.command('patch discard '+PATH)=='Stage discarded.'
    assert c.command('cat '+PATH)==_BV
    print('PASS exhausted stage preserves previous cover; new stage activates')
if __name__=='__main__':main()
