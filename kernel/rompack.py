"""Deterministic mounted ROM archive and bank-aligned boot font.
Bank 2 starts RFS1, count:u16, record size:u16, followed by fixed 20-byte
records (name[12], absolute offset:u32, length:u16, reserved:u16).
"""
from pathlib import Path
import struct,hashlib,json
from kernel.font import tiles

SERVICE_BANK=15
SERVICE_OFFSET=SERVICE_BANK*16384
SERVICE_CAPACITY=16384

def plan(directory):
    apps=[]
    # Append new programs after the historical 49 to keep factory IDs stable.
    extra={'cat','echo','ls','pwd','sh','sort'}
    for p in sorted(Path(directory).iterdir(),key=lambda f:({'recovery':1,'install':2,'files':3,'fileview':4,'fileops':5,'filecopy':6,'guidemo':7}.get(f.name,0),f.name in ('desk','paint'),f.name in extra,f.name)):
        if not p.is_file():continue
        b=p.read_bytes()
        if b[:3]!=b'GBX':continue
        if b[3]==5:
            from c_sdk.gbx import parse
            parse(b)
        elif b[3]==6:
            from c_sdk.segmented import parse
            parse(b)
        else:
            assert b[:4]==b'GBX\x04' and 9<=len(b)<=24584
            assert int.from_bytes(b[4:6],'little')==len(b)-8
        assert 1<=len(p.name.encode('ascii'))<=11
        apps.append((p.name,b))
    assert apps and len(apps)<=255
    pos=32768+8+20*len(apps)
    records=[];payload=bytearray();manifest=[]
    for name,b in apps:
        records.append(struct.pack('<12sIHH',name.encode(),pos,len(b),0))
        manifest.append({'name':name,'offset':pos,'bank':pos//16384,'bank_offset':pos%16384,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
        payload.extend(b);pos+=len(b)
    font_offset=(pos+16383)&~16383
    font=tiles()[0:2048:2]
    assert font_offset+len(font)<=SERVICE_OFFSET, "ROM archive overlaps reserved kernel service bank"
    size=32768
    while size<SERVICE_OFFSET+SERVICE_CAPACITY:size*=2
    assert size<=8*1024*1024
    archive=b'RFS1'+struct.pack('<HH',len(apps),20)+b''.join(records)+payload+b'\xff'*(font_offset-pos)+font
    return size,archive,{'format':'RFS1','index_offset':32768,'index_bytes':8+20*len(apps),'rom_bytes':size,'payload_bytes':len(payload),'padding_bytes':size-pos-len(font)-SERVICE_CAPACITY,'service_bank':SERVICE_BANK,'service_offset':SERVICE_OFFSET,'service_capacity':SERVICE_CAPACITY,'font_offset':font_offset,'font_bytes':len(font),'files':manifest}

def pack(kernel,directory,services=b''):
    assert len(kernel)==32768
    size,archive,manifest=plan(directory)
    assert len(services)<=SERVICE_CAPACITY
    rom=(bytearray(kernel)+archive).ljust(size,b'\xff')
    rom[SERVICE_OFFSET:SERVICE_OFFSET+len(services)]=services
    return rom,manifest

def verify(rom,manifest,directory):
    size,archive,expected=plan(directory)
    assert manifest==expected and len(rom)==size
    assert rom[32768:32768+len(archive)]==archive
    for f in manifest['files']:
        b=rom[f['offset']:f['offset']+f['bytes']]
        assert b==(Path(directory)/f['name']).read_bytes()
        assert hashlib.sha256(b).hexdigest()==f['sha256']
    return len(manifest['files'])
