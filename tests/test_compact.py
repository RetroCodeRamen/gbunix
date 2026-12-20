"""Cross-release ROM directory, mapper and cover compatibility."""
import json
from tests.test import P, CPU, rom, sym
from tools.save_tool import N, ROMRECS, decode_rom_records, inspect
from kernel.messages import MESSAGES
from kernel.rompack import SERVICE_OFFSET
from kernel.state import SCROLL, CONSOLE_SESSION

old=(P/'dist/gbunix-0.6.5.8.2.6.gbc').read_bytes()
layout=json.loads((P/'dist/KERNEL-LAYOUT.json').read_text())
service=json.loads((P/'dist/SERVICE-LAYOUT.json').read_text())
assert layout['mapped']['legacy_directory_bytes']<2048
assert len(ROMRECS)==64 and sym['rom_records']==0x4000
# Repacking updated apps changes subsequent physical offsets.
# Preserve all factory IDs and compare every other GBX byte for byte.
import struct
from c_sdk.cc import compile_file
from c_sdk.app_sdk import pack_banked
previous=(P/'dist/gbunix-0.6.5.9.gbc').read_bytes()
def factory(image):
    assert image[0x8000:0x8008]==b'RFS1'+struct.pack('<HH',49 if image is old else 64 if image is rom else 55,20)
    for i in range(49 if image is old else 64 if image is rom else 55):
        name,offset,size,_=struct.unpack_from('<12sIHH',image,0x8008+i*20)
        yield name.rstrip(b'\0'),image[offset:offset+size]
for (name,data),(original,payload) in zip(factory(previous),factory(old)):
    assert name==original
    if name not in (b'gbtop',b'gsh',b'grep',b'head',b'wc',b'uniq',b'sdwc',b'sduniq'):assert data==payload
# V11 M1a recompiled every argv_start.h/shell_args.h user against the
# gb_startup_arg (312F) startup contract; all other entries stay identical.
M1A_STARTUP=(b'cat',b'echo',b'edit',b'filecopy',b'fileops',b'files',b'fileview',b'install',b'ls',b'paint',
             b'sdargs',b'sdcmp',b'sdcp',b'sduniq',b'sdwc',b'sh',b'sort',b'sum')
# V11 M1b intentionally recompiled the process-table clients: logical-PID
# enumeration (desk, gbtop, gsh) and PID-agnostic helpers.
M1B_PROCESS=(b'desk',b'diagpeer',b'gbtop',b'gsh',b'topworker',b'tracepool')
# Require identical IDs and reproduce both compiler variants for changed GBX.
sources={p.stem.encode():p for d in ('examples','ports') for p in (P/'c_sdk'/d).glob('*.c')}
for (name,data),(original,payload) in zip(list(factory(rom))[:55],factory(previous),strict=True):
    assert name==original
    if name==b'cbank':
        def link(relax):
            return pack_banked([compile_file(P/'c_sdk/banked_examples'/(n+'.c'),
                    overlay=i!=0,relax=relax)[8:] for i,n in enumerate(('main','second','third'))])
        assert data==link(True) and payload==link(False)
    elif name in sources:
        assert data==compile_file(sources[name]) and payload==compile_file(sources[name],relax=False)
        assert len(data)<=len(payload)
    elif name in (b'gsh',b'sh',b'edit',b'sdcmp',b'sdcp',b'sdstream',b'sduniq',b'sdwc',b'sum',b'topworker',b'diagdisk',b'hwtest',b'tracepool')+M1A_STARTUP+M1B_PROCESS:
        # Intentional recompile against the writable-open SDK. Archive must
        # still contain exactly the current independently linked executable.
        assert data==(P/'apps'/name.decode()).read_bytes()
    else:
        assert data==payload,name
assert [n for n,_ in list(factory(rom))[55:]]==[b'desk',b'paint',b'recovery',b'install',b'files',b'fileview',b'fileops',b'filecopy',b'guidemo']
font=json.loads((P/'dist/ROM-MANIFEST.json').read_text())['font_offset']
assert rom[font:font+1024]==old[0x24000:0x24400]
assert rom[font+1024:SERVICE_OFFSET]==bytes([255])*(SERVICE_OFFSET-font-1024)
c=CPU().boot()
def invoke(name,ident):
    c.r[7]=ident
    c.runfunc(name)
    assert c.rombank==1
    return c.pair(2)

for i,rec in enumerate(ROMRECS):
    addr=0x4000+i*64
    prior=old[addr:addr+64]
    name=rec[:12].split(b'\0')[0].decode()
    assert rec[:12]==prior[:12] and rec[62:]==prior[62:]
    handler=int.from_bytes(rec[60:62],'little')
    assert handler==(sym['do_'+name] if any(prior[60:62]) else 0)
    data=rec[12:60].split(b'\0')[0]
    if name=='version':
        assert data==b'GB/UNIX 0.7.4'
    elif name=='abi' and prior[12:16]==b'CALL':
        # The factory ABI descriptor deliberately corrects the stale count.
        assert data==b'CALL $3000; 103 entry points; ABI 4'
    else:
        assert rec[12:60]==prior[12:60]
    ident=N+i
    c.setpair(0,0x59cc)
    assert invoke('record',ident)==0x4000+i*16 and c.pair(1)==14 and c.pair(0)==0x59cc
    invoke('parentof',ident)
    assert c.r[7]==rec[62]
    invoke('type',ident)
    assert c.r[7]==rec[63]
    ptr=invoke('legacy_body',ident)
    assert 0x4400<=ptr<0x4000+layout['mapped']['legacy_directory_bytes']
    assert rom[ptr:ptr+2]==rec[60:62]
    assert invoke('legacy_text',ident)==ptr+2
    invoke('basecheck',ident)
    assert c.r[7]==sum(data)&255
for ident in [0,N-1,*range(N+64,N+64+64)]:
    c.setpair(0,0x59cc)
    invoke('record',ident)
    assert c.pair(1)==62 and c.pair(0)==0x59cc

for address,value in [(0x400c,b'\x00\x80'),(0x400c,b'\x00\x40'),(0x4405,b'x'*48)]:
    damaged=bytearray(rom)
    damaged[address:address+len(value)]=value
    try: decode_rom_records(damaged)
    except ValueError: pass
    else: raise AssertionError(address)

# A real cover committed by the previous kernel must survive an upgrade.
class PreviousCPU(CPU):
    # Private main and execute addresses from the v0.6.5.8.2.6 symbol map.
    def boot(self):
        self.rom=old
        self.m[:32768]=old[:32768]
        self.buttons=32
        self.until(0x0313)
        self.buttons=self.m[0xc003]=0
        return self
    def runfunc(self,name):
        assert name=='execute'
        self.push(0xff80)
        self.pc=0x0636
        self.until(0xff80)

from tests.test_history import activate
previous=PreviousCPU().boot()
activate(previous,'compat','/boot/kernel.info')
saved=bytearray(previous.sram)
assert not inspect(saved)[2]
assert CPU(saved).boot().command('cat /boot/kernel.info')=='compat'

# Compare each table entry through the actual thunk against fixed puts,
# including scroll ring eviction. Invalid indices must leave output alone.
ref=CPU().boot()
c=CPU().boot()
for machine in (c,ref):
    machine.runfunc('clearout')
    machine.m[CONSOLE_SESSION]=1
table=SERVICE_OFFSET+service['symbols']['message_table']-0x4000
for i,name in enumerate(MESSAGES):
    ptr=int.from_bytes(rom[table+2*i:table+2*i+2],'little')
    assert ptr==service['symbols']['message_'+name]
    start=SERVICE_OFFSET+ptr-0x4000
    msg=rom[start:rom.index(0,start,start+256)+1]
    ref.m[0xcd00:0xcd00+len(msg)]=msg
    ref.setpair(2,0xcd00)
    ref.runfunc('puts')
    invoke('message',i)
    assert c.m[SCROLL:SCROLL+640]==ref.m[SCROLL:SCROLL+640],name
for i in (len(MESSAGES),128,255):
    invoke('message',i)
    assert c.m[SCROLL:SCROLL+640]==ref.m[SCROLL:SCROLL+640]
print('PASS: 64 stable IDs, handler and base checks, record boundaries, malformed pointers, cover reboot,',len(MESSAGES),'banked messages')
