#!/usr/bin/env python3
"""GB/UNIX alpha: deterministic SM83 ROM builder, no external assembler needed.
All kernel instructions are assembled by the tiny label-aware emitter below.
"""
from pathlib import Path
import struct
P=Path(__file__).resolve().parent
from rompack import plan,pack
import json
ROM_SIZE,_,FACTORY_MANIFEST=plan(P/"apps")
R=bytearray([0]*32768); pc=0x150; labels={}; fix=[]; occupied=bytearray(32768)
def org(x):
 global pc; pc=x
def label(n):
 assert n not in labels,n; labels[n]=pc
def emit(*v):
 global pc; end=pc+len(v); assert end<=32768 and not any(occupied[pc:end]),f"ROM emission overlap at {pc:04x}..{end:04x}"; occupied[pc:end]=bytes([1])*len(v); R[pc:end]=bytes(v); pc=end
def word(v):
 if isinstance(v,str): fix.append((pc,v)); emit(0,0)
 else: emit(v&255,v>>8)
def op16(o,v): emit(o); word(v)
def jp(n): op16(0xc3,n)
def jz(n): op16(0xca,n)
def jnz(n): op16(0xc2,n)
def jc(n): op16(0xda,n)
def jnc(n): op16(0xd2,n)
def call(n): op16(0xcd,n)
def hl(v): op16(0x21,v)
def de(v): op16(0x11,v)
def bc(v): op16(0x01,v)
def ld(v): emit(0x3e,v)
def get(a): op16(0xfa,a)
def put(a): op16(0xea,a)
def ldhget(a): emit(0xf0,a)
def ldhput(a): emit(0xe0,a)
def cp(v): emit(0xfe,v)
def ret(): emit(0xc9)
def zero(): emit(0xaf)
def string(n,s): label(n); emit(*s.encode('ascii'),0)
def printstr(n): hl(n); call('puts')
def copy(n,d): hl(n); de(d); call('copyz')
LEN=0xc000; CUR=0xc001; MODE=0xc002; PREV=0xc003; KEYS=0xc004; OUT=0xc005; ARG=0xc006; CONTENT=0xc008; TOUCH=0xc00a; SCRIPT=0xc00b; SCRIPT_PTR=0xc00c; SCRIPT_BUF=0xc300; CMD=0xc020; SCREEN=0xc100; REC=0xa010; STRIDE=64; N=112; ROOT=255; CWD=0xc00e; PARENT=0xc00f; IDX=0xc010; TARGET=0xc011; OP=0xc012; PATHPTR=0xc013; TMP=0xc015; COUNT=0xc016; FDNUM=0xc017; FDBUF=0xc018; FDLEN=0xc01a; FDENT=0xc01b; NAME=0xc080; FDS=0xc090; IOBUF=0xc0a0; ROW=0xc01d; VIEW=0xc01e; SCROLL=0xc400; EXTEND=0xc01f
# SRAM metadata remains at the v2 offsets; v3 stores payload in four 64-byte
# blocks reserved per slot (256 bytes, including NUL), starting at A700.
DATA=0xa700; IOBUF=0xc700; TOTAL=0 # finalized below
COMMANDS=['help','ls','cat','write','touch','rm','echo','pwd','mem','ver','clear','stat','run','cd','mkdir','rmdir','abi','help2','append','mount','help3','rename']
romnodes=[]
def node(name,parent=ROOT,kind=2,text=''):
 i=N+len(romnodes); romnodes.append((name,parent,kind,text)); return i
BIN=node('bin'); BOOT=node('boot'); LIB=node('lib'); ETC=node('etc'); USR=node('usr'); USRBIN=node('bin',USR); DEV=node('dev'); PROC=node('proc')
for command in COMMANDS: node(command,BIN,1,'builtin '+command)
node('version',BOOT,1,'GB/UNIX alpha 0.6.9')
node('kernel.info',BOOT,1,'SM83 ROM kernel; ABI 4')
node('abi',LIB,1,'CALL $3000; 71 entry points; ABI 4')
node('README',DEV,1,'Character devices: null, zero.')
node('README',PROC,1,'Live kernel and process views.')
# Append new ROM records only: existing ROM directory and file IDs stay stable.
COMMANDS += ['patch','ir','help4','df','path','help5']
for command in COMMANDS[-6:]: node(command,BIN,1,'builtin '+command)
COMMANDS += ['filter','pages','bg','jobs','kill','bgstop']
for command in COMMANDS[-6:]: node(command,BIN,1,'builtin '+command)
HOOKID=node('putc.hook',LIB,1,'Factory terminal identity')
COMMANDS += ['ps']
node('ps',BIN,1,'builtin ps')
VSTART=N+len(romnodes)
DEVNULL=node('null',DEV,1)
DEVZERO=node('zero',DEV,1)
CPUINFO=node('cpuinfo',PROC,1)
MEMINFO=node('meminfo',PROC,1)
SCHEDINFO=node('schedstat',PROC,1)
PSINFO=node('ps',PROC,1)
STATUS_IDS=[]
for pid in range(1,5):
 d=node(str(pid),PROC)
 STATUS_IDS.append(node('status',d,1))
ROMINFO=node('rominfo',PROC,1)
FSTART=N+len(romnodes)
TOTAL=FSTART+len(FACTORY_MANIFEST["files"])
assert len(romnodes)<=64 and TOTAL<ROOT
# v5: separate journal and three retained cover pointers per ROM node.
JOURNAL=0xbd00; HISTORY=0xbd10; SAFE=0xcb19; HISTSEL=0xcb1a; HSTATE=0xcb20; HVICTIM=0xcb25; HINDEX=0xcb26; JFAULT=0xcb27
# 240 allocatable 512-byte blocks in SRAM banks 1..15. Bank 0 stays metadata.
CAPEND=0xcb7e; CAPBANKS=0xcb7f; MAP=0xbc10; PATCH=0xbf00; CACHE=0xcd00; DLENHI=0xcb51; DLEN=0xcb00; SLOT=0xcb01; DID=0xcb02; DBASE=0xcb03; DOFF=0xcb04; OLD_SLOT=0xcb05; PATCHID=0xcb06; SOURCE=0xcb07; PMODE=0xcb08; PNEW=0xcb09; POLD=0xcb0a; CHECK=0xcb0b; SAVELEN=0xcb0c; MIGIDX=0xcb0d; IRMODE=0xcb0e; BASECHK=0xcb0f

# Boot: disable interrupts, wait for VBlank before switching LCD off.
label('boot'); emit(0xf3); op16(0x31,0xd000); ldhget(0x40); emit(0xe6,0x80); jz('lcd_off'); label('boot_wait'); ldhget(0x44); cp(144); jc('boot_wait'); zero(); ldhput(0x40)
label('lcd_off'); zero(); ldhput(0x0f); ldhput(0xff); ldhput(0x42); ldhput(0x43); ldhput(0x4f); ldhput(0x70); ld(0xe4); ldhput(0x47)
# Color palette: warm cream, mint, forest, near black. DMG ignores CGB registers.
ld(0x80); ldhput(0x68)
call("color_init")
# Clear VRAM maps and load 4096-byte tile font.
hl(0x8000); de('font'); bc(1024); label('fontloop'); emit(0x1a,0x13,0x22,0x22,0x0b,0x78,0xb1); jnz('fontloop')
de('font'); bc(1024); label('fontinverse'); emit(0x1a,0x13,0x2f,0x22,0x22,0x0b,0x78,0xb1); jnz('fontinverse')
hl(0x9800); bc(2048); label('mapclear'); zero(); emit(0x22,0x0b,0x78,0xb1); jnz('mapclear')
# CGB attribute map must start with palette 0 and no tile attributes.
ld(1); ldhput(0x4f); hl(0x9800); bc(2048); label('attrclear'); zero(); emit(0x22,0x0b,0x78,0xb1); jnz('attrclear'); zero(); ldhput(0x4f)
hl(0xc000); bc(0x300); label('wclear'); zero(); emit(0x22,0x0b,0x78,0xb1); jnz('wclear')
# Enable cartridge SRAM; initialize only on missing signature.
ld(0x0a); put(0x0000); ld(1); put(0x2000); zero(); put(0x3000); put(0x4000)
call('sram_detect'); jc('oldsave'); get(0xa000); cp(0x47); jnz('initfs'); get(0xa001); cp(0x42); jnz('initfs'); get(0xa002); cp(0x55); jnz('initfs'); get(0xa003); cp(10); jnz('oldsave'); call('capacity_marker'); emit(0x47); get(0xa006); emit(0xb8); jnz('oldsave'); jp('fsready')
label('initfs'); hl(0xa000); bc(8192); label('fsclear'); zero(); emit(0x22,0x0b,0x78,0xb1); jnz('fsclear'); copy('homestr',REC+4*STRIDE); ld(ROOT); put(REC+4*STRIDE+62); ld(2); put(REC+4*STRIDE+63)
for i,v in enumerate([0x47,0x42,0x55,10]): ld(v); put(0xa000+i)
call('capacity_marker'); put(0xa006)
label('fsready'); call('boot_begin'); call('history_boot'); call('publish_replay'); call('app_boot'); call('factory_init'); call('boot_guard'); ld(4); put(CWD); hl(SCREEN); bc(360); label('screenclear'); ld(32); emit(0x22,0x0b,0x78,0xb1); jnz('screenclear')
copy('banner',SCREEN); copy('rule',SCREEN+20); copy('controls1',SCREEN+320); copy('controls2',SCREEN+340); call('clearout'); printstr('welcome'); get(SAFE); emit(0xb7); jz('bootnormalmsg'); printstr('safebanner'); label('bootnormalmsg'); call('drawui'); call('render'); ld(0x91); ldhput(0x40)
call('boot_success')
# Incompatible signed saves are never silently reformatted.
jp('main'); label('oldsave'); hl(SCREEN); bc(360); label('oldscreen'); ld(32); emit(0x22,0x0b,0x78,0xb1); jnz('oldscreen'); copy('banner',SCREEN); copy('oldsave1',SCREEN+40); copy('oldsave2',SCREEN+60); copy('oldsave3',SCREEN+80); call('render'); ld(0x91); ldhput(0x40); label('oldsavehalt'); jp('oldsavehalt')
# Wait once per frame; use rising button edges.
label('main'); call('bg_tick'); label('wait_visible'); ldhget(0x44); cp(144); jnc('wait_visible'); label('wait_blank'); ldhget(0x44); cp(144); jc('wait_blank'); call('joy'); put(KEYS); emit(0x47); get(PREV); emit(0x2f,0xa0,0x4f,0x78); put(PREV); emit(0x79,0xb7); jz('main'); emit(0x47)
# B+Select clears command (check current held keys, when a new key is pressed).
get(KEYS); emit(0xe6,0x60); cp(0x60); jnz('notclear'); zero(); put(LEN); put(CMD); jp('refresh')
label('notclear'); get(KEYS); emit(0xe6,0x24); cp(0x24); jz('scrollup'); get(KEYS); emit(0xe6,0x28); cp(0x28); jz('scrolldown'); emit(0x78,0xe6,0x80); jnz('key_start'); emit(0x78,0xe6,0x40); jnz('key_select'); emit(0x78,0xe6,0x20); jnz('key_b'); emit(0x78,0xe6,0x10); jnz('key_a'); emit(0x78,0xe6,0x01); jnz('key_right'); emit(0x78,0xe6,0x02); jnz('key_left'); emit(0x78,0xe6,0x04); jnz('key_up'); emit(0x78,0xe6,0x08); jnz('key_down'); jp('main')
label('scrollup'); get(VIEW); emit(0xb7); jz('main'); emit(0x3d); put(VIEW); jp('refresh'); label('scrolldown'); get(VIEW); cp(25); jnc('main'); emit(0xc6,7,0x47); get(ROW); emit(0xb8); jc('main'); get(VIEW); emit(0x3c); put(VIEW); jp('refresh'); label('key_right'); get(CUR); emit(0x3c); cp(40); jnz('savecur'); zero(); jp('savecur')
label('key_left'); get(CUR); emit(0xb7); jnz('leftdec'); ld(40); label('leftdec'); emit(0x3d); jp('savecur')
label('key_up'); get(CUR); cp(10); jnc('upsub'); emit(0xc6,40); label('upsub'); emit(0xd6,10); jp('savecur')
label('key_down'); get(CUR); emit(0xc6,10); cp(40); jc('savecur'); emit(0xd6,40); label('savecur'); put(CUR); jp('refresh')
label('key_select'); get(MODE); emit(0x3c); cp(3); jnz('savemode'); zero(); label('savemode'); put(MODE); jp('refresh')
label('key_b'); get(LEN); emit(0xb7); jz('main'); emit(0x3d); put(LEN); emit(0x5f,0x16,0); hl(CMD); emit(0x19); zero(); emit(0x77); jp('refresh')
label('key_a'); get(LEN); cp(37); jnc('main'); call('keyboard'); get(CUR); emit(0x5f,0x16,0,0x19,0x7e,0x47); get(LEN); emit(0x5f,0x16,0); hl(CMD); emit(0x19,0x78,0x22); zero(); emit(0x77); get(LEN); emit(0x3c); put(LEN); jp('refresh')
label('key_start'); call('execute'); zero(); put(LEN); put(CMD); label('refresh'); call('drawui'); call('render'); jp('main')
# Read joypad: four low bits directions, four high bits buttons.
label('joy'); ld(0x20); ldhput(0); ldhget(0); ldhget(0); ldhget(0); emit(0x2f,0xe6,0x0f,0x47); ld(0x10); ldhput(0); ldhget(0); ldhget(0); ldhget(0); emit(0x2f,0xe6,0x0f,0xcb,0x37,0xb0,0x47); ld(0x30); ldhput(0); emit(0x78); ret()
# Copy null-terminated string, including terminator (for data, not screen).
label('copyz'); label('copyloop'); emit(0x2a,0x12,0x13,0xb7); jnz('copyloop'); ret()
# Screen string: copyz writes trailing zero (blank tile).
label('keyboard'); get(MODE); emit(0xb7); jz('kb0'); cp(1); jz('kb1'); hl('keys2'); ret(); label('kb0'); hl('keys0'); ret(); label('kb1'); hl('keys1'); ret()
label('drawui'); call('viewrender'); hl(SCREEN+180); emit(0x06,40); label('promptclear'); ld(32); emit(0x22,0x05); jnz('promptclear'); ld(36); put(SCREEN+180); hl(CMD); de(SCREEN+182); call('copyz'); get(LEN); emit(0x5f,0x16,0); hl(SCREEN+182); emit(0x19,0x36,95)
# status line mode
copy('status0',SCREEN+220); get(MODE); emit(0xb7); jz('drawkeys'); cp(1); jz('statusupper'); copy('status2',SCREEN+220); jp('drawkeys'); label('statusupper'); copy('status1',SCREEN+220)
label('drawkeys'); call('keyboard'); de(SCREEN+240); emit(0x06,0); label('drawkeyloop'); emit(0x2a); cp(32); jnz('keyvisible'); ld(95); label('keyvisible'); emit(0x4f); get(CUR); emit(0xb8,0x79); jnz('drawnormal'); emit(0xc6,128); label('drawnormal'); emit(0x12,0x13); ld(32); emit(0x12,0x13,0x04,0x78); cp(40); jnz('drawkeyloop'); ret()
# Copy 20 columns x 18 rows into 32-column hardware map, wait while PPU mode 3.
label('render'); hl(SCREEN); de(0x9800); emit(0x06,18); label('renderrow'); emit(0x0e,20); label('rendercol'); label('vrwait'); ldhget(0x41); emit(0xe6,3); cp(2); jnc('vrwait'); emit(0x2a,0x12,0x13,0x0d); jnz('rendercol'); emit(0x7b,0xc6,12,0x5f,0x7a,0xce,0,0x57,0x05); jnz('renderrow'); ret()
# 32-line output buffer, 7 visible lines. New command resets viewport.
label('clearout'); zero(); put(OUT); put(ROW); put(VIEW); hl(SCROLL); bc(640); label('outclearloop'); ld(32); emit(0x22,0x0b,0x78,0xb1); jnz('outclearloop'); ret()
# A=row, HL=scroll row address; B preserved.
label('rowaddr'); hl(SCROLL); emit(0xb7); jz('rowdone'); de(20); label('rowloop'); emit(0x19,0x3d); jnz('rowloop'); label('rowdone'); ret()
label('viewrender'); get(VIEW); call('rowaddr'); de(SCREEN+40); emit(0x06,140); label('viewcopy'); emit(0x2a,0x12,0x13,0x05); jnz('viewcopy'); ret()
label('puts'); emit(0x2a,0xb7); jz('putsdone'); emit(0xe5); call('putc'); emit(0xe1); jp('puts'); label('putsdone'); ret()
label('putc'); cp(10); jz('newline'); emit(0x47); get(ROW); cp(32); jnc('putdone'); call('rowaddr'); get(OUT); emit(0x5f,0x16,0,0x19,0x70); get(OUT); emit(0x3c); cp(20); jz('nextrow'); put(OUT); label('putdone'); ret()
label('newline'); get(OUT); emit(0xb7); jz('putdone'); label('nextrow'); zero(); put(OUT); get(ROW); cp(32); jnc('putdone'); emit(0x3c); put(ROW); ret()
# String comparison HL vs DE, Z on equality.
label('strcmp'); emit(0x1a,0xbe); jnz('strcmpdone'); emit(0xb7); jz('strcmpdone'); emit(0x23,0x13); jp('strcmp'); label('strcmpdone'); ret()
# Parse command in-place. ARG points to argument text (possibly empty).
label('execute'); call('clearout'); call('dispatch'); jp('viewrender'); label('dispatch'); hl(CMD); label('split'); emit(0x7e,0xb7); jz('savearg'); cp(32); jz('splitspace'); emit(0x23); jp('split'); label('splitspace'); emit(0x36,0,0x23); label('skipspaces'); emit(0x7e); cp(32); jnz('savearg'); emit(0x23); jp('skipspaces'); label('savearg'); emit(0x7d); put(ARG); emit(0x7c); put(ARG+1)
jp('vfs_dispatch')
label('getarg'); get(ARG); emit(0x6f); get(ARG+1); emit(0x67); ret()
label('getcontent'); get(CONTENT); emit(0x6f); get(CONTENT+1); emit(0x67); ret()
for c,s in [('help','helptext'),('mem','memtext'),('ver','vertext'),('abi','abitext'),('help2','help2text'),('mount','mounttext'),('help3','help3text'),('help4','help4text')]: label('do_'+c); printstr(s); ret()
label('do_clear'); call('clearout'); ret()
label('do_echo'); call('getarg'); call('puts'); ret()
# Record: name[12], legacy/ROM inline text[50], parent index, type (1 file,2 dir).
# Root is virtual index 255. Empty record iff first name byte is zero.
# A=index -> HL=record. B/C preserved; DE clobbered.
label('record'); cp(N); jnc('romrecord'); de(REC); jp('recordaddr')
label('romrecord'); cp(FSTART); jnc('factory_record'); emit(0xd6,N); de('rom_records')
label('recordaddr'); emit(0x6f,0x26,0,0x29,0x29,0x29,0x29,0x29,0x29,0x19); ret()
# A=VFS ID -> HL=cache or ROM data; DLEN=length; bank 0 restored.
label('data'); put(DID); cp(FSTART); jnc('factory_large_data'); cp(VSTART); jnc('virtual_data'); cp(N); jnc('romdata'); call('record'); de(12); emit(0x19,0x7e,0xb7); jnz('loadblock'); get(DID); jp('inline_load')
label('romdata'); get(SAFE); emit(0xb7); jnz('factorydata'); get(DID); call('patchaddr'); emit(0x7e,0xb7); jz('factorydata'); call('loadblock'); get(DID); call('validatecover'); jc('factorydata'); hl(CACHE); ret()
label('factorydata'); zero(); put(SLOT); put(DLENHI); get(DID); call('record'); de(12); emit(0x19,0xe5); call('strlen'); put(DLEN); emit(0xe1); ret()
# Bounded NUL length for legacy data and ROM text. A=count, max 255.
label('strlen'); emit(0x06,0); label('strlenloop'); emit(0x7e,0xb7); jz('strlendone'); emit(0x23,0x04,0x78); cp(255); jc('strlenloop'); label('strlendone'); emit(0x78); ret()
# A=block ID 1..240 -> HL=512-byte block in selected SRAM bank. All other routines restore bank 0.
label('blockaddr'); emit(0x3d,0x47,0xe6,0xf0,0xcb,0x37,0x3c); put(0x4000); emit(0x78,0xe6,15,0x87,0xc6,0xa0,0x67,0x2e,0); ret()
label('mapaddr'); emit(0x3d,0x5f,0x16,0); hl(MAP); emit(0x19); ret()
label('alloc'); get(CAPEND); cp(1); jz('alloc_full'); hl(MAP); emit(0x06,1); label('allocloop'); emit(0x7e,0xb7); jz('allocfound'); emit(0x23,0x04,0x78); call("capcheck"); jc('allocloop'); label('alloc_full'); emit(0x37); ret(); label('allocfound'); emit(0x36,1,0x78); put(0xcb4e); call('blockaddr'); de(509); emit(0x19); zero(); emit(0x22,0x2f,0x77); zero(); put(0x4000); get(0xcb4e); emit(0xb7); ret()
label('freeblock'); emit(0xb7); jz('freeblockdone'); call("capcheck"); jnc('freeblockdone'); call('mapaddr'); zero(); emit(0x77); label('freeblockdone'); ret()
# block header: length, owner (ROM ID for cover, zero for ordinary), checksum, reserved; payload at +4.
# v8 block: len low, owner, checksum, base fingerprint, len high, 504 data, link, complement, reserved.
label('loadblock'); put(SLOT); emit(0xb7); jz('emptyblock'); call("capcheck"); jnc('emptyblock'); call('mapaddr'); emit(0x7e,0xb7); jz('emptyblock'); get(SLOT); call('blockaddr'); emit(0x2a); put(DLEN); emit(0x2a); put(DBASE); emit(0x2a); put(CHECK); emit(0x2a); put(BASECHK); emit(0x2a); put(DLENHI); cp(2); jnc('loadinvalid'); emit(0x47,0xb7); jz('load_length_ok'); get(DLEN); cp(249); jnc('loadinvalid'); label('load_length_ok'); de(CACHE); get(DLEN); emit(0x4f,0x78,0xb1); jz('loadend'); label('loadloop'); emit(0x2a,0x12,0x13,0x0b,0x78,0xb1); jnz('loadloop'); label('loadend'); zero(); emit(0x12); put(0x4000); hl(CACHE); ret()
label('loadinvalid'); zero(); put(0x4000); label('emptyblock'); zero(); put(DLEN); put(DLENHI); put(DBASE); put(CHECK); put(BASECHK); put(SLOT); put(CACHE); hl(CACHE); ret()
label('checkcache'); hl(CACHE); get(DLENHI); emit(0x47); get(DLEN); emit(0x4f,0x78,0xb1); jz('checkdone'); zero(); label('checkloop'); emit(0x86,0x23,0x57,0x0b,0x78,0xb1,0x7a); jnz('checkloop'); label('checkdone'); ret()
label('saveblock'); zero(); put(DBASE); put(BASECHK); label('savecover'); call('checkcache'); put(CHECK); get(SLOT); call('blockaddr'); get(DLEN); emit(0x22); get(DBASE); emit(0x22); get(CHECK); emit(0x22); get(BASECHK); emit(0x22); get(DLENHI); emit(0x22,0x47); de(CACHE); get(DLEN); emit(0x4f,0x78,0xb1); jz('saveend'); label('saveloop'); emit(0x1a,0x13,0x22,0x0b,0x78,0xb1); jnz('saveloop'); label('saveend'); zero(); put(0x4000); ret()
# Patch metadata indexed by stable ROM record ID, active then staged block IDs.
label('patchaddr'); emit(0xd6,N,0x87,0x5f,0x16,0); hl(PATCH); emit(0x19); ret()
# Directory write policy: SRAM directories, root, and selected writable mounts.
label('writable_parent'); get(PARENT); cp(ROOT); jz('parentok'); cp(N); jc('parentok'); cp(ETC); jz('parentok'); cp(USR); jz('parentok'); cp(USRBIN); jz('parentok'); emit(0x37); ret(); label('parentok'); emit(0xb7); ret()
# FD write policy: reject ROM before any offset or payload changes.
label('fdwritable'); get(JFAULT); emit(0xb7); jnz('syserr'); call('fdget'); jc('syserr'); emit(0x23,0x7e); cp(N); jnc('syserr'); emit(0xb7); ret()
# Lookup NAME within PARENT. A=index or 255; HL record on success.
label('lookup'); zero(); put(IDX); label('lookloop'); get(IDX); call('record'); emit(0x7e,0xb7); jz('looknext'); emit(0xe5); de(62); emit(0x19,0x46); get(PARENT); emit(0xb8,0xe1); jnz('looknext'); de(NAME); emit(0xe5); call('strcmp'); emit(0xe1); jz('lookfound'); label('looknext'); get(IDX); emit(0x3c); put(IDX); cp(FSTART); jnz('look_limit'); get(PARENT); cp(USRBIN); jnz('look_miss'); get(IDX); label('look_limit'); cp(TOTAL); jc('lookloop'); label('look_miss'); ld(ROOT); ret(); label('lookfound'); get(IDX); ret()
# A=index -> A=type or 2 for root.
label('type'); cp(ROOT); jz('typeroot'); call('record'); de(63); emit(0x19,0x7e); ret(); label('typeroot'); ld(2); ret()
label('parentof'); cp(ROOT); jz('parentroot'); call('record'); de(62); emit(0x19,0x7e); ret(); label('parentroot'); ld(ROOT); ret()
# resolve: HL=NUL path, A=index (root=255), carry on failure; PARENT/NAME describe final component even if missing.
# Missing final component: carry set, TMP=1. Invalid/intermediate missing: TMP=0.
label('resolve'); zero(); put(TMP); get(CWD); put(PARENT); emit(0x7e); cp(47); jnz('resloop'); ld(ROOT); put(PARENT); emit(0x23)
label('resloop'); emit(0x7e,0xb7); jz('rescurrent'); cp(47); jz('resslash'); de(NAME); emit(0x06,0)
label('rescopy'); emit(0x7e,0xb7); jz('resend'); cp(47); jz('resend'); cp(32); jz('resbad'); emit(0x12,0x13,0x23,0x04,0x78); cp(12); jnc('resbad'); jp('rescopy')
label('resend'); zero(); emit(0x12); emit(0x7d); put(PATHPTR); emit(0x7c); put(PATHPTR+1)
hl(NAME); de('dot'); call('strcmp'); jz('resdot'); hl(NAME); de('dotdot'); call('strcmp'); jz('resdotdot'); call('lookup'); cp(ROOT); jz('resmissing'); jp('resfound')
label('resdot'); get(PARENT); jp('resfound'); label('resdotdot'); get(PARENT); call('parentof')
label('resfound'); put(TARGET); call('pathptr'); emit(0x7e,0xb7); jz('resfinal'); get(TARGET); call('type'); cp(2); jnz('resbad'); get(TARGET); put(PARENT); call('pathptr'); emit(0x23); jp('resloop')
label('resmissing'); call('pathptr'); emit(0x7e,0xb7); jnz('resbad'); ld(1); put(TMP); label('resbad'); emit(0x37); ret()
label('resslash'); emit(0x23); jp('resloop'); label('rescurrent'); get(PARENT); emit(0xb7); ret(); label('resfinal'); get(TARGET); emit(0xb7); ret()
label('pathptr'); get(PATHPTR); emit(0x6f); get(PATHPTR+1); emit(0x67); ret()
label('freefile'); zero(); put(IDX); label('freeloop'); get(IDX); call('record'); emit(0x7e,0xb7); jz('freefound'); get(IDX); emit(0x3c); put(IDX); cp(N); jc('freeloop'); emit(0x37); ret(); label('freefound'); get(IDX); emit(0xb7); ret()
# create after failed resolve, OP=type. A=index, carry on failure.
label('create'); get(JFAULT); emit(0xb7); jnz('createfail'); call('writable_parent'); jc('createfail'); call('freefile'); jc('createfail'); put(TARGET); zero(); put(SLOT); label('create_meta'); get(TARGET); call('record'); emit(0xe5,0x54,0x5d); hl(NAME); call('copyz'); emit(0xe1); de(12); emit(0x19); zero(); emit(0x22,0x22,0x22); de(47); emit(0x19); get(PARENT); emit(0x22); get(OP); emit(0x77); get(TARGET); emit(0xb7); ret(); label('createfail'); emit(0x37); ret()
label('do_cd'); call('getarg'); call('resolve'); jc('notfound'); put(TARGET); call('type'); cp(2); jnz('notdir'); get(TARGET); put(CWD); jp('do_pwd')
# Recursively print parent names (bounded by record count; valid tree has no cycles).
label('do_pwd'); get(CWD); cp(ROOT); jnz('pwdchild'); ld(47); call('putc'); ret(); label('pwdchild'); call('printpath'); ret()
label('printpath'); cp(ROOT); jz('pathdone'); put(TARGET); emit(0x47); emit(0xc5); call('parentof'); call('printpath'); ld(47); call('putc'); emit(0xc1,0x78); call('record'); call('puts'); label('pathdone'); ret()
label('do_ls'); call('getarg'); call('resolve'); jc('notfound'); put(TARGET); call('type'); cp(2); jnz('notdir'); get(TARGET); put(PARENT); zero(); put(COUNT); put(IDX)
label('lsloop'); get(IDX); call('record'); emit(0x7e,0xb7); jz('lsnext'); emit(0xe5); de(62); emit(0x19,0x46); get(PARENT); emit(0xb8,0xe1); jnz('lsnext'); get(IDX); cp(N); jc('lsvisible'); get(PARENT); cp(ROOT); jz('lsmerged'); cp(USRBIN); jnz('lsvisible'); label('lsmerged'); get(IDX); put(EXTEND); call('record'); de(NAME); call('copyz'); get(EXTEND); cp(FSTART); jc('ls_legacy_lookup'); call('factory_shadow'); jp('ls_lookup_done'); label('ls_legacy_lookup'); call('lookup'); label('ls_lookup_done'); emit(0x47); get(EXTEND); put(IDX); emit(0xb8); jnz('lsnext'); call('record'); jp('lsprint'); label('lsvisible'); get(IDX); call('record'); label('lsprint'); get(COUNT); emit(0x3c); put(COUNT); call('puts'); get(IDX); call('type'); cp(2); jnz('lsline'); ld(47); call('putc'); label('lsline'); ld(10); call('putc'); label('lsnext'); get(IDX); emit(0x3c); put(IDX); cp(FSTART); jnz('ls_limit'); get(PARENT); cp(USRBIN); jnz('ls_finish'); get(IDX); label('ls_limit'); cp(TOTAL); jc('lsloop'); label('ls_finish'); get(COUNT); emit(0xb7); jnz('lsdone'); printstr('empty'); label('lsdone'); ret()
label('do_mkdir'); get(JFAULT); emit(0xb7); jnz('historyblocked'); call('getarg'); emit(0x7e,0xb7); jz('badname'); call('resolve'); jnc('exists'); get(TMP); cp(1); jnz('badname'); call('writable_parent'); jc('readonly'); ld(2); put(OP); call('create'); jc('full'); printstr('saved'); ret()
label('do_rm'); get(0xc6d0);emit(0xb7);jnz('bg_restricted'); get(JFAULT); emit(0xb7); jnz('historyblocked'); call('getarg'); call('resolve'); jc('notfound'); cp(ROOT); jz('isdir'); cp(N); jnc('readonly'); put(TARGET); call('type'); cp(1); jnz('isdir'); jp('remove')
label('do_rmdir'); get(0xc6d0);emit(0xb7);jnz('bg_restricted'); get(JFAULT); emit(0xb7); jnz('historyblocked'); call('getarg'); call('resolve'); jc('notfound'); cp(ROOT); jz('busy'); cp(4); jz('busy'); cp(N); jnc('readonly'); put(TARGET); emit(0x47); get(CWD); emit(0xb8); jz('busy'); get(TARGET); call('type'); cp(2); jnz('notdir'); zero(); put(IDX)
label('rdloop'); get(IDX); call('record'); emit(0x7e,0xb7); jz('rdnext'); de(62); emit(0x19,0x46); get(TARGET); emit(0xb8); jz('notempty'); label('rdnext'); get(IDX); emit(0x3c); put(IDX); cp(N); jc('rdloop')
label('remove'); get(TARGET); call('type'); cp(1); jnz('remove_meta'); get(TARGET); call('record'); de(12); emit(0x19,0x7e); call('chain_free'); label('remove_meta'); get(TARGET); call('record'); zero(); emit(0x77); # invalidate all open handles on unlink (shell has none)
hl(FDS); emit(0x06,16); label('fdreset'); zero(); emit(0x22,0x05); jnz('fdreset'); printstr('removed'); ret()
# Rename a writable record within its existing parent. Also allows recovery of
# v2 root names that happen to shadow newly introduced ROM mount names.
label('do_rename'); get(0xc6d0);emit(0xb7);jnz('bg_restricted'); get(JFAULT); emit(0xb7); jnz('historyblocked'); call('getarg'); emit(0x7e,0xb7); jz('badname')
label('ren_split'); emit(0x7e,0xb7); jz('badname'); cp(32); jz('ren_space'); emit(0x23); jp('ren_split')
label('ren_space'); emit(0x36,0,0x23,0x7d); put(CONTENT); emit(0x7c); put(CONTENT+1); call('getarg'); call('resolve'); jc('notfound'); cp(ROOT); jz('busy'); cp(4); jz('busy'); cp(N); jnc('readonly'); put(TOUCH); call('parentof'); put(PARENT); call('getcontent'); de(NAME); emit(0x06,0)
label('ren_copy'); emit(0x7e,0xb7); jz('ren_end'); cp(32); jz('badname'); cp(47); jz('badname'); emit(0x12,0x13,0x23,0x04,0x78); cp(12); jnc('badname'); jp('ren_copy')
label('ren_end'); emit(0x78,0xb7); jz('badname'); zero(); emit(0x12); hl(NAME); de('dot'); call('strcmp'); jz('badname'); hl(NAME); de('dotdot'); call('strcmp'); jz('badname'); call('lookup'); cp(ROOT); jnz('exists'); get(TOUCH); call('record'); emit(0x54,0x5d); hl(NAME); call('copyz'); printstr('renamed'); ret()
label('do_cat'); call('getarg'); call('sys_open'); jc('notfound'); put(COUNT)
get(COUNT);emit(0x47);call('fdget');emit(0x23,0x7e);cp(DEVZERO);jz('cat_zero'); label('cat_chunk'); get(COUNT); emit(0x47); hl(IOBUF); emit(0x0e,255); call('sys_read'); jc('cat_error'); put(0xcb4f); emit(0xb7); jz('cat_close'); emit(0x5f,0x16,0); hl(IOBUF); emit(0x19); zero(); emit(0x77); hl(IOBUF); call('puts'); get(0xcb4f); cp(255); jz('cat_chunk'); jp('cat_close')
label('cat_zero');printstr('zero_msg');jp('cat_close'); label('cat_error'); printstr('missing'); label('cat_close'); get(COUNT); emit(0x47); call('sys_close'); ret()
# Shell writer resolves path then opens existing or creates. append is mode 2, write 1, touch 0.
label('do_touch'); get(JFAULT); emit(0xb7); jnz('historyblocked'); zero(); jp('writemode'); label('do_write'); get(JFAULT); emit(0xb7); jnz('historyblocked'); ld(1); jp('writemode'); label('do_append'); get(JFAULT); emit(0xb7); jnz('historyblocked'); ld(2)
label('writemode'); put(TOUCH); call('getarg'); emit(0x7e,0xb7); jz('badname'); label('wsplit'); emit(0x7e,0xb7); jz('wend'); cp(32); jz('wspace'); emit(0x23); jp('wsplit'); label('wspace'); emit(0x36,0,0x23); label('wend'); emit(0x7d); put(CONTENT); emit(0x7c); put(CONTENT+1); call('getarg'); call('resolve'); jnc('wexists'); get(TMP); cp(1); jnz('badname'); call('writable_parent'); jc('readonly'); ld(1); put(OP); call('create'); jc('full'); label('wexists'); cp(ROOT); jz('isdir'); cp(DEVNULL); jz('wdevice'); cp(DEVZERO); jz('wdevice'); cp(N); jnc('readonly'); label('wdevice'); put(TARGET); call('type'); cp(1); jnz('isdir'); get(TOUCH); emit(0xb7); jz('wsaved'); call('getarg'); call('sys_open'); jc('notfound'); put(COUNT); get(TOUCH); cp(1); jnz('wappend'); get(COUNT); emit(0x47); call('sys_truncate'); jc('wfailed'); jp('wdata'); label('wappend'); get(COUNT); emit(0x47); call('sys_end'); jc('wfailed'); label('wdata'); call('getcontent'); emit(0x06,0); label('wlen'); emit(0x2a,0xb7); jz('wlenend'); emit(0x04); jp('wlen'); label('wlenend'); emit(0x48,0x79); put(0xcb50); call('getcontent'); get(COUNT); emit(0x47); call('sys_write'); jc('wfailed'); emit(0x47); get(0xcb50); emit(0xb8); jnz('wfailed'); put(TOUCH); get(COUNT); emit(0x47); call('sys_close'); jp('wsaved'); label('wfailed'); get(COUNT); emit(0x47); call('sys_close'); jp('full'); label('wsaved'); printstr('saved'); ret()
for n,msg in [('notfound','missing'),('badname','badnametext'),('full','fulltext'),('notdir','notdirtext'),('isdir','isdirtext'),('exists','existtext'),('busy','busytext'),('notempty','notemptytext'),('readonly','readonlytext')]: label(n); printstr(msg); ret()
label('do_stat'); zero(); put(IDX); put(COUNT); label('statloop'); get(IDX); call('record'); emit(0x7e,0xb7); jz('statnext'); get(COUNT); emit(0x3c); put(COUNT); label('statnext'); get(IDX); emit(0x3c); put(IDX); cp(N); jc('statloop'); get(COUNT); call('printnum8'); printstr('stattext'); ret()
# Stable call ABI, all registers volatile. fd entry: active,index,offset,reserved.
# open HL=path -> A=fd 0..3, carry error. No create; regular files only.
label('sys_open'); call('resolve'); jc('syserr'); label('openindex'); put(TARGET); call('type'); cp(1); jnz('syserr'); ld(1); put(0xcc9b); get(TARGET); cp(N); jc('fdopen_scan'); cp(FSTART); jnc('fdopen_scan'); call('data'); get(SLOT); emit(0x3c); put(0xcc9b); label('fdopen_scan'); hl(FDS); emit(0x06,0); label('fdopenloop'); emit(0x7e,0xb7); jz('fdopenfound'); de(4); emit(0x19,0x04,0x78); cp(4); jc('fdopenloop'); jp('syserr'); label('fdopenfound'); get(0xcc9b); emit(0x22); get(TARGET); emit(0x22); zero(); emit(0x22,0x77,0x78,0xb7); ret()
# B=fd -> HL=fd entry, carry on error.
label('fdget'); emit(0x78); cp(4); jnc('syserr'); emit(0x87,0x87,0x5f,0x16,0); hl(FDS); emit(0x19,0x7e,0xb7); jz('syserr'); emit(0xb7); ret()
label('sys_close'); call('fdget'); jc('syserr'); zero(); emit(0x77); ret()
# Internal: save pointer to offset byte, HL = data + current offset; A=offset.
label('fddata'); call('fdget'); jc('syserr'); emit(0x23,0x46,0x23,0x7d); put(FDENT); emit(0x7c); put(FDENT+1); emit(0x7e); put(FDNUM); emit(0x78); call('data'); get(FDNUM); emit(0x47); get(DLEN); emit(0xb8); jc('syserr'); emit(0x58,0x16,0,0x19); get(FDNUM); emit(0xb7); ret()
label('fdstore'); get(FDENT); emit(0x6f); get(FDENT+1); emit(0x67); get(FDNUM); emit(0x77); ret()
label('sys_read'); emit(0xc5,0xe5); call('fdget'); jc('read_bad_args'); emit(0x23,0x7e); cp(DEVZERO); jz('zero_read_args'); cp(FSTART); jnc('factory_read_args'); call('chain_kind'); emit(0xe1,0xc1); jc('chain_read'); jp('legacy_read'); label('read_bad_args'); emit(0xe1,0xc1); jp('syserr'); label('legacy_read'); emit(0x7d); put(FDBUF); emit(0x7c); put(FDBUF+1); emit(0x79); put(FDLEN); call('fddata'); jc('syserr'); get(FDBUF); emit(0x5f); get(FDBUF+1); emit(0x57); emit(0x06,0); label('readloop'); get(FDLEN); emit(0xb8); jz('readend'); get(FDNUM); emit(0x4f); get(DLEN); emit(0xb9); jz('readend'); emit(0x2a,0x12,0x13,0x04); get(FDNUM); emit(0x3c); put(FDNUM); jp('readloop'); label('readend'); call('fdstore'); emit(0x78,0xb7); ret()
# Binary-safe write with preflight capacity, preserve suffix, explicit EOF.
label('sys_write'); jp('device_write')
label('sys_truncate'); jp('device_truncate')
label('sys_end'); emit(0xc5); call('fdget'); jc('end_bad_args'); emit(0x23,0x7e); cp(FSTART); jnc('factory_end_args'); call('chain_kind'); emit(0xc1); jc('chain_end'); jp('legacy_end'); label('end_bad_args'); emit(0xc1); jp('syserr')
label('legacy_end'); call('fdget'); jc('syserr'); emit(0x23,0x46,0x23,0xe5,0x78); call('data'); get(DLEN); emit(0xe1,0x22); zero(); emit(0x77); ret()
# create-or-open, mkdir, chdir: HL=path. C=carry on error.
label('sys_create'); get(JFAULT); emit(0xb7); jnz('syserr'); emit(0x7e,0xb7); jz('syserr'); call('resolve'); jc('cremissing'); cp(DEVNULL); jz('openindex'); cp(DEVZERO); jz('openindex'); cp(N); jnc('syserr'); jp('openindex'); label('cremissing'); get(TMP); cp(1); jnz('syserr'); # reserve capacity before creating a file
hl(FDS); emit(0x06,4); label('crefdloop'); emit(0x7e,0xb7); jz('crefdok'); de(4); emit(0x19,0x05); jnz('crefdloop'); jp('syserr'); label('crefdok'); ld(1); put(OP); call('create'); jc('syserr'); jp('openindex')
label('sys_mkdir'); get(JFAULT); emit(0xb7); jnz('syserr'); emit(0x7e,0xb7); jz('syserr'); call('resolve'); jnc('syserr'); get(TMP); cp(1); jnz('syserr'); ld(2); put(OP); call('create'); jc('syserr'); zero(); ret()
label('sys_chdir'); call('resolve'); jc('syserr'); put(TARGET); call('type'); cp(2); jnz('syserr'); get(TARGET); put(CWD); zero(); ret()
label('syserr'); ld(255); emit(0x37); ret()
# Run a stored semicolon-delimited shell script, copied to WRAM before execution.
# No recursive run, so the one script buffer cannot be overwritten by nested calls.
label('do_run'); get(SCRIPT); emit(0xb7); jz('runok'); printstr('nested'); ret()
label('runok'); call('getarg'); call('resolve'); jc('notfound'); cp(N); jnc('romrun'); put(TARGET); call('type'); cp(1); jnz('isdir'); get(TARGET); call('data'); jc('largeunsupported'); call('single_only'); jc('largeunsupported'); hl(CACHE); de(SCRIPT_BUF); call('copyz'); ld(1); put(SCRIPT); hl(SCRIPT_BUF)
label('scriptnext'); emit(0x7e,0xb7); jz('scriptdone'); cp(32); jz('scriptskip'); cp(59); jz('scriptskip'); de(CMD); emit(0x06,0)
label('scriptcopy'); emit(0x7e,0xb7); jz('scriptendcmd'); cp(59); jz('scriptendcmd'); emit(0x12,0x13,0x23,0x04,0x78); cp(38); jnc('scriptlong'); jp('scriptcopy')
label('scriptendcmd'); zero(); emit(0x12,0x7e,0xb7); jz('scriptptr'); emit(0x23)
label('scriptptr'); emit(0x7d); put(SCRIPT_PTR); emit(0x7c); put(SCRIPT_PTR+1); call('dispatch'); ld(10); call('putc'); get(SCRIPT_PTR); emit(0x6f); get(SCRIPT_PTR+1); emit(0x67); jp('scriptnext')
label('scriptskip'); emit(0x23); jp('scriptnext'); label('scriptlong'); printstr('scriptlongtext'); label('scriptdone'); zero(); put(SCRIPT); ret()
label('romrun'); printstr('romruntext'); ret()
from extensions import build_extensions
resume_pc=pc; org(0x3100); build_extensions(globals()); assert pc<0x4000,hex(pc); extensions_end=pc; org(resume_pc)
# Static strings.
for c in COMMANDS: string('cmd_'+c,c)
for n,s in {
'oldsave1':'Save/RAM mismatch.', 'oldsave2':'Use a fresh save.', 'oldsave3':'Old data unchanged.', 'banner':'GB/UNIX ALPHA 0.6.9','rule':'-------------------',
'controls1':'A:TYPE B:DEL ST:RUN','controls2':'SEL:PAGE B+UD:SCROL',
'status0':'[abc]  KEYBOARD     ','status1':'[ABC]  KEYBOARD     ','status2':'[!?#]  KEYBOARD     ',
'keys0':'qwertyuiop'+'asdfghjkl '+'zxcvbnm.,/'+'1234567890',
'keys1':'QWERTYUIOP'+'ASDFGHJKL '+'ZXCVBNM.,/'+'1234567890',
'keys2':'!@#$%^&*()'+'-_=+[]{}; '+'\'":<>?\\|`~'+'0123456789',
'welcome':'GB/UNIX ready.\nType help or help3.\nROM + SRAM VFS.\nD-pad selects keys.\nB+UP/DN scroll.\nSTART runs command.',
'helptext':'ls cat PATH rm PATH\nwrite PATH TEXT\ntouch PATH/run PATH\necho TEXT pwd mem\nstat ver clear abi\nhelp2: directories\nSTART runs command',
'homestr':'home','dot':'.','dotdot':'..','abitext':'ABI 4: CALL $3000\nOpen/read/write\nClose/end/truncate\nCreate/mkdir/chdir\nSee SDK document.','help2text':'cd PATH / pwd\nmkdir PATH / rmdir\nappend PATH TEXT\nls [PATH] / abi\nPaths: / . ..\nstat mem ver clear', 'notdirtext':'Not a directory.','isdirtext':'Is a directory.','existtext':'Already exists.','busytext':'Directory busy.','notemptytext':'Directory not empty.','memtext':'CGB WRAM: 32 KiB\ncat /proc/meminfo\nfor cartridge RAM','vertext':'GB/UNIX alpha 0.6.9\nSM83 native kernel\nUnix-inspired shell','unknown':'Unknown command.\nType help.','empty':'(empty)','removed':'Removed.','missing':'File not found.','badnametext':'Invalid path/name.\nName max 11 chars.','fulltext':'File slots full.' ,'readonlytext':'Read-only ROM.','scriptlongtext':'Script command >37B.','renamed':'Renamed.','romruntext':'ROM command record.\nUse command name.','mounttext':'ROM: /bin /boot /lib\nROM: /dev /proc\nSRAM: /home /etc\nSRAM: /usr /usr/bin\nRoot: merged','help3text':'mount: storage map\nls /dev /proc\ncat /proc/meminfo\nps: process table\nFiles: chained blocks\nhelp4: patch / IR'  ,'help4text':'patch stage DST SRC\npatch commit PATH\npatch history PATH\npatch rollback P N\npatch restore PATH\npatch safe / normal\nir send/recv FILE\ndf: block usage\nhelp5: native apps','saved':'Saved.','nested':'Nested run blocked.','stattext':'/112 records used.\nNames: 11 chars max.\nData: up to 65520B.'}.items(): string(n,s)
# Boot-only SRAM geometry detection. Tags and originals in fixed WRAM; interrupts off.
# Both endpoints must agree; no writes to filesystem metadata until probe restores them.
label('sram_detect'); hl(0xa00f); call('sram_probe'); jc('sram_bad'); put(CAPBANKS)
hl(0xbfff); call('sram_probe'); jc('sram_bad'); emit(0x47); get(CAPBANKS); emit(0xb8); jnz('sram_bad')
# Header caps the usable capacity because flashcart save export may honor it.
get(0x0149); cp(3); jnz('sram_header_full'); get(CAPBANKS); cp(5); jc('sram_header_full'); ld(4); put(CAPBANKS)
label('sram_header_full'); get(CAPBANKS); emit(0x3d,0xcb,0x37,0x3c); put(CAPEND); zero(); ret()
label('sram_bad'); emit(0x37); ret()
label('capacity_marker'); get(CAPEND); cp(241); jnz('capacity_small'); zero(); label('capacity_small'); ret()
label('capcheck'); emit(0xe5); hl(CAPEND); emit(0xbe,0xe1); ret()
label('sd_capacity'); get(CAPEND); emit(0x3d,0x5f,0x16,0); ret()
# HL = mapped probe address, A = count 1/4/8/16; carry if unsupported.
label('sram_probe'); de(0xc700); emit(0x06,0)
label('sram_save'); emit(0x78); put(0x4000); emit(0x7e,0x12,0x13,0x04,0xcb,0x60); jz('sram_save')
emit(0x06,0); label('sram_tag'); emit(0x78); put(0x4000); emit(0xc6,0x50,0x77,0x04,0xcb,0x60); jz('sram_tag')
zero(); put(0x4000); emit(0x7e,0x47); ld(0x5f); emit(0x90,0x4f)
# C = bank mask; B = index; D = base tag of last mirrored group.
cp(0); jz('sram_mask_ok'); cp(3); jz('sram_mask_ok'); cp(7); jz('sram_mask_ok'); cp(15); jnz('sram_invalid')
label('sram_mask_ok'); ld(0x5f); emit(0x91,0x57,0x06,0)
label('sram_verify'); emit(0x78); put(0x4000); emit(0xa1,0x82,0xbe); jnz('sram_invalid'); emit(0x04,0xcb,0x60); jz('sram_verify'); jp('sram_restore')
label('sram_invalid'); emit(0x0e,0xff)
label('sram_restore'); de(0xc700); emit(0x06,0)
label('sram_restore_loop'); emit(0x78); put(0x4000); emit(0x1a,0x77,0x13,0x04,0xcb,0x60); jz('sram_restore_loop')
de(0xc700); emit(0x06,0)
label('sram_restore_check'); emit(0x78); put(0x4000); emit(0x1a,0xbe); jz('sram_restore_next'); emit(0x0e,0xff)
label('sram_restore_next'); emit(0x13,0x04,0xcb,0x60); jz('sram_restore_check')
zero(); put(0x4000); emit(0x79,0x3c); jz('sram_bad'); emit(0xb7); ret()

assert pc<0x2000,hex(pc)
# Real, immutable ROM directory and file records, outside the kernel and font.
org(0x4000); label('rom_records')
for name,parent,kind,text in romnodes:
 executable=parent==BIN and name in COMMANDS
 command=name
 name=name.encode('ascii'); text=text.encode('ascii'); assert 0<len(name)<=11 and len(text)<=47
 emit(*name.ljust(12,b'\0'),*text.ljust(48,b'\0'))
 word('do_'+command if executable else 0); emit(parent,kind)
assert pc<=0x5000,hex(pc)
# History routines in permanently mapped ROM bank 1 for this release.
org(0x5000); from history import build_history; build_history(globals()); from chains import build_chains; build_chains(globals()); from native import build_native; build_native(globals()); from bankhooks import build_bankhooks; build_bankhooks(globals()); from covers import build_covers; build_covers(globals()); from stdin import build_stdin; build_stdin(globals()); from terminal import build_terminal; build_terminal(globals()); from sdccfs import build_sdccfs; build_sdccfs(globals()); from processes import build_processes; build_processes(globals()); from monitor import build_monitor; build_monitor(globals()); from spawn import build_spawn; build_spawn(globals()); from color import build_color; build_color(globals()); from clock import build_clock; build_clock(globals()); from blocking import build_blocking; build_blocking(globals()); from procview import build_procview; build_procview(globals()); from romfs import build_romfs; build_romfs(globals()); assert pc<0x8000,hex(pc)
# 8x8 original bitmap font, generated from compact hand-authored 5x7 glyphs.
from font import tiles
org(0x2000); from background import build_background; build_background(globals())
from virtualfs import build_virtualfs; build_virtualfs(globals()); from resources import build_resources; build_resources(globals()); assert pc<=0x2c00,hex(pc)
org(0x2c00); label('font'); emit(*tiles()[0:2048:2])
org(0x3000); label('abi_table');
for n in ['sys_open','sys_read','sys_write','sys_close','sys_end','sys_truncate','resolve','api_putc','api_puts','sys_create','sys_mkdir','sys_chdir','viewrender','render','ir_sample','ir_led','sys_seek','sys_alloc','sys_bank_alloc','sys_bank_free','sys_bank_read','sys_bank_write','stdin_char','sys_farcall','term_clear','term_cell','term_refresh','term_key','term_clear','term_sdcc_cell','term_refresh','term_sdcc_key','sd_open','sd_create','sd_close','sd_read','sd_write','sd_seek','sd_end','sd_truncate','sd_resolve','proc_yield','proc_pid','proc_send','proc_recv','proc_status','proc_exit','sd_yield','sd_pid','sd_send','sd_recv','sd_status','sd_info','sd_kill','sd_storage','sd_poll','sd_spawn','sd_rowcolor','sd_recv_wait','sd_waitpid','sd_sleep','sd_cellcolor','sd_namechar','sd_canwrite','sd_rom_read','sd_publish','sd_meminfo','sd_bankalloc','sd_bankfree','sd_bankread','sd_bankwrite','sd_capacity']:
 jp(n)
org(extensions_end); from rombank import build_rombank; build_rombank(globals()); from romfs import build_romfs_helpers; build_romfs_helpers(globals()); from inlinefs import build_inline; build_inline(globals()); from publish import build_publish; build_publish(globals()); from resources import build_resource_abi; build_resource_abi(globals()); assert pc<0x4000,hex(pc)
org(0x50); jp('clock_irq')
for p,n in fix: R[p:p+2]=struct.pack('<H',labels[n])
# Pack actual factory payload after the fixed kernel banks.
R,manifest=pack(R,P/"apps")
assert len(R)==ROM_SIZE
(P/"ROM-MANIFEST.json").write_text(json.dumps(manifest,indent=2)+"\n")
# Cartridge header: MBC5+RAM+battery, CGB only.
R[0x100:0x104]=bytes([0,0xc3,0x50,0x01]); R[0x104:0x134]=bytes.fromhex('CEED6666CC0D000B03730083000C000D0008111F8889000EDCCC6EE6DDDDD999BBBB67636E0EECCCDDDC999FBBB9333E')
R[0x134:0x143]=b'GBUNIX ALPHA'.ljust(15,b'\0'); R[0x143]=0xc0; R[0x146]=0; R[0x147]=0x1b; R[0x148]=(len(R)//32768).bit_length()-1; R[0x149]=4; R[0x14a]=1; R[0x14b]=0x33; R[0x144:0x146]=b'00'; R[0x14c]=8
R[0x14d]=(-sum(R[0x134:0x14d])-25)&255; total=(sum(R)-R[0x14e]-R[0x14f])&65535; R[0x14e:0x150]=struct.pack('>H',total)
(P/'gbunix-0.6.9.gbc').write_bytes(R); (P/'symbols.txt').write_text('\n'.join(f'{v:04x} {k}' for k,v in labels.items())+'\n'); print('Built',len(R),'bytes')

# Optional explicit 32 KiB save-header profile. Identical kernel and factory archive.
small=bytearray(R);small[0x149]=3
small[0x14d]=(-sum(small[0x134:0x14d])-25)&255
small[0x14e:0x150]=bytes(2)
small[0x14e:0x150]=struct.pack('>H',sum(small)&65535)
(P/'gbunix-0.6.9-32k.gbc').write_bytes(small)
