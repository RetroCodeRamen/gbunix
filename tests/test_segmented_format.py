"""Host format/placement tests; not a claim of GBX6 kernel-loader support."""
from pathlib import Path
from c_sdk import gbx, segmented as s
from c_sdk.app_sdk import App
from c_sdk.banked_sdk import demo
from c_sdk.banked_cc import compile_banked

ROOT=Path(__file__).resolve().parents[1]
sources=[ROOT/'c_sdk/banked_examples'/n for n in ('main.c','second.c','third.c')]
images={'fardemo':demo(True),'cbank':compile_banked(sources,True)}

def reject(fn, *args, **kwargs):
    try: fn(*args, **kwargs)
    except (gbx.GBXError,s.AdmissionError): return
    raise AssertionError('invalid input accepted')

for name, data in images.items():
    members=s.parse(data)
    assert len(members)==3 and s.pack(members)==data
    assert data==(ROOT/'apps'/name).read_bytes()
    for n in range(len(data)):
        reject(s.parse,data[:n])
    reject(s.parse,data+b'\0')
    reject(s.parse,data[:5]+b'\1'+data[6:])
    reject(s.parse,data[:8]+b'\0\0'+data[10:])
    reject(s.pack,[members[0],gbx.pack(b'\xc9',reloc=False)])
    occupied=tuple(s.Extent(b,0,7) for b in (2,3,4))
    before=tuple(occupied)
    loaded=s.load(data,occupied=occupied,leases=(5,),slots=3)
    extents=tuple(e for e,_ in loaded)
    assert occupied==before
    assert len(set(e.bank for e in extents))==3
    for i,((e,mem),member) in enumerate(zip(loaded,members),1):
        assert e.start>0 and e.bank in (2,3,4)
        assert mem==gbx.load(member,e.address).ljust(e.granules*16,b'\0')
        assert s.target(data,extents,i,gbx.BASE)==(e.bank,e.address)
        reject(s.target,data,extents,i,gbx.BASE+1)
        reject(s.target,data,extents,i,gbx.BASE+len(gbx.parse(member).payload))
    for i in (0,4,258):
        reject(s.target,data,extents,i,gbx.BASE)
    reject(s.plan,data,occupied=occupied,leases=(5,),slots=2)
    reject(s.plan,data,leases=(2,3,4,5))
    root=s.plan(data,root=True,leases=(5,))
    assert root[0]==s.Extent(1,0,256)
    assert len(set(e.bank for e in root))==3
    # Even when only one pool bank is available, disjoint logical segments
    # can share it if their total extent size fits; no ownership is lost.
    same=s.plan(data,leases=(3,4,5))
    assert {e.bank for e in same}=={2}
    assert all(a.end<=b.start or b.end<=a.start for i,a in enumerate(same) for b in same[i+1:])
    print(name,'PASS',len(data),'stored bytes;',sum(e.granules*16 for e in extents),'child extent bytes')

# Fragmentation, full bank and one-past-end target/descriptor bounds.
a=App();a.emit(0xc9);member=a.finish(mem_len=2048);pair=s.pack([member,member])
reject(s.plan,pair,occupied=(s.Extent(2,127,1),),leases=(3,4,5))
assert s.plan(pair,leases=(3,4,5))==(s.Extent(2,0,128),s.Extent(2,128,128))
reject(s.plan,pair,occupied=(s.Extent(2,0,10),s.Extent(2,9,10)))
print('PASS: malformed images, exact independent relocation, admission and logical FAR_CALL translation')

# Execute independently linked native code at displaced bases using the
# existing ROM's real CPU/VFS/console code. Only FAR_CALL is intercepted
# by a host trampoline; this proves images, not kernel integration.
from tests.test import CPU,sym
from kernel.state import NATIVE_ACTIVE
def execute_model(name,data):
    cpu=CPU().boot()
    assert cpu.command('write sample.txt abcde')=='Saved.'
    occupied=tuple(s.Extent(b,0,7) for b in (2,3,4))
    extents=[]
    for e,mem in s.load(data,occupied=occupied,slots=3,root=True):
        if e.bank != 1:cpu.wram[e.bank][:112]=b'\xa5'*112
        cpu.wram[e.bank][e.start*16:e.end*16]=mem
        extents.append(e)
    # Real standalone workspace routines must not lease code banks.
    cpu.m[NATIVE_ACTIVE]=1
    cpu.m[0xcb6c]=sum(1<<(e.bank-2) for e in extents if e.bank != 1)
    cpu.m[0xcb70]=cpu.m[0xcb6c]
    cpu.m[0xcc40:0xcc46]=b'hello\0'
    cpu.setpair(2,0xcc40)
    cpu.sp=0xd000
    root_return,far_return=0xff80,0xff81
    cpu.push(root_return)
    cpu.wbank=extents[0].bank
    cpu.pc=extents[0].address
    stack=[]
    transitions=[]
    output=[]
    for _ in range(2000000):
        if cpu.pc==root_return: break
        if cpu.pc==sym['api_putc']:output.append(chr(cpu.r[7]))
        if cpu.pc==0x3045:
            try: bank,addr=s.target(data,extents,cpu.r[0],cpu.pair(2))
            except gbx.GBXError:
                cpu.c=1;cpu.pc=cpu.pop();continue
            stack.append(cpu.wbank)
            transitions.append((cpu.wbank,bank))
            cpu.push(far_return);cpu.wbank=bank;cpu.pc=addr
        elif cpu.pc==far_return:
            cpu.wbank=stack.pop();cpu.c=0;cpu.pc=cpu.pop()
        else: cpu.step()
    else: raise AssertionError('native candidate did not return')
    assert cpu.r[7]==0 and cpu.wbank==extents[0].bank and not stack,(name,cpu.r[7],cpu.wbank,transitions,stack,cpu.text())
    assert transitions==[(1,2),(2,3)],transitions
    assert all(cpu.wram[e.bank][:112]==b'\xa5'*112 for e in extents if e.bank!=1)
    out=''.join(output)
    assert 'Bank 1 restored' in out or 'C bank 1 restored' in out,out
    print(name,'PASS actual SM83 overlay code at nonzero bases; host-model far-call trampoline')
for name,data in images.items():execute_model(name,data)
