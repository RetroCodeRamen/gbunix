"""Cross-release ROM directory, mapper and cover compatibility."""
from tools.version import VERSION as _TV, BANNER as _TB, BOOT_VERSION as _BV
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
# The current archive holds 69 programs: notes and notesmenu (0.7.5) are
# appended after guidemo, the shared pager pg (C-054) after notesmenu, and
# reboot and shutdown (C-055) after pg, so every earlier factory ID stays put.
def factory(image):
    assert image[0x8000:0x8008]==b'RFS1'+struct.pack('<HH',49 if image is old else 69 if image is rom else 55,20)
    for i in range(49 if image is old else 69 if image is rom else 55):
        name,offset,size,_=struct.unpack_from('<12sIHH',image,0x8008+i*20)
        yield name.rstrip(b'\0'),image[offset:offset+size]
for (name,data),(original,payload) in zip(factory(previous),factory(old)):
    assert name==original
    if name not in (b'gbtop',b'gsh',b'grep',b'head',b'wc',b'uniq',b'sdwc',b'sduniq'):assert data==payload
# V11 M2 intentionally recompiles all programs under GBX5, not byte
# compatibility with the historic GBX4 archive. Preserve names/IDs and
# reproduce the current host-compiler executables from source.
from c_sdk import gbx
sources={p.stem.encode():p for d in ('examples','ports') for p in (P/'c_sdk'/d).glob('*.c')}
for (name,data),(original,payload) in zip(list(factory(rom))[:55],factory(previous),strict=True):
    assert name==original
    assert data==(P/'apps'/name.decode()).read_bytes()
    if name in (b'cbank',b'fardemo'):
        from c_sdk import segmented
        segmented.parse(data)
        if name==b'cbank':
            from c_sdk.banked_cc import compile_banked
            assert data==compile_banked([P/'c_sdk/banked_examples'/(n+'.c') for n in ('main','second','third')],True)
        else:
            from c_sdk.banked_sdk import demo
            assert data==demo(True)
    else:gbx.parse(data)
    if name in sources:
        assert data==compile_file(sources[name])
assert [n for n,_ in list(factory(rom))[55:]]==[b'desk',b'paint',b'recovery',b'install',b'files',b'fileview',b'fileops',b'filecopy',b'guidemo',b'notes',b'notesmenu',b'pg',b'reboot',b'shutdown']
font=json.loads((P/'dist/ROM-MANIFEST.json').read_text())['font_offset']
assert rom[font:font+1024]==old[0x24000:0x24400]
from kernel.splash_art import BLOB
splash = font+1024
assert rom[splash:splash+len(BLOB)] == BLOB
assert rom[splash+len(BLOB):SERVICE_OFFSET] == bytes([255])*(SERVICE_OFFSET-splash-len(BLOB))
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
        assert data==_BV.encode()
    elif name=='abi' and prior[12:16]==b'CALL':
        # The factory ABI descriptor deliberately states the current
        # system-call ABI (6: direct tier and numbered gate).
        assert data==b'IDs 0-105 $3000+3n, 107+ $313E; ABI 6'
    elif name=='kernel.info':
        assert data==b'SM83 ROM kernel; ABI 6'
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

# A real current-kernel cover survives reboot. Cross-version covers are
# explicitly outside the pre-1.0 compatibility contract.
from tests.test_history import activate
previous=CPU().boot()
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
