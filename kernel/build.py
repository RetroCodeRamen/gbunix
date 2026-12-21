#!/usr/bin/env python3
"""GB/UNIX alpha: deterministic SM83 ROM builder, no external assembler needed.
All kernel instructions are assembled by the tiny label-aware emitter below.
"""
from kernel.state import BACKGROUND_ACTIVE, SCREEN, SCROLL, validate
from pathlib import Path
import struct
P=Path(__file__).resolve().parents[1]; DIST=P/"dist"; DIST.mkdir(exist_ok=True)
from kernel.rompack import plan,pack,SERVICE_OFFSET,SERVICE_CAPACITY
import json
validate()
ROM_SIZE,_,FACTORY_MANIFEST=plan(P/"apps")
R=bytearray([0]*ROM_SIZE); pc=0x150; labels={}; fix=[]; fix8=[]; occupied=bytearray(ROM_SIZE)
# Size first with absolute jumps. Only symbolic jumps within a contiguous
# emission section may shrink. Keep ABI slots, interrupt vector, timing
# sensitive extensions (including IR) and service code in their original form.
sizing=globals().get('_sizing',False)
if not sizing:
 import runpy
 plan_result=runpy.run_module('kernel.build',init_globals={'_sizing':True})
 short=plan_result['eligible']
branches=[]
section=0
sections={}
relative={}
def org(x):
 global pc,section
 section+=1
 pc=x
def label(n):
 assert n not in labels,n; labels[n]=pc; sections[n]=section
def emit(*v):
 global pc; end=pc+len(v); assert sizing or ((end<=32768 or SERVICE_OFFSET<=pc<end<=SERVICE_OFFSET+SERVICE_CAPACITY) and not any(occupied[pc:end])),f"ROM emission overlap at {pc:04x}..{end:04x}"; occupied[pc:end]=bytes([1])*len(v); R[pc:end]=bytes(v); pc=end
def word(v):
 if isinstance(v,str): fix.append((pc,v)); emit(0,0)
 else: emit(v&255,v>>8)
JR={0xc3:0x18,0xc2:0x20,0xca:0x28,0xd2:0x30,0xda:0x38}
def op16(o,v):
 if o in JR and isinstance(v,str):
  idx=len(branches)
  branches.append((section,pc,o,v))
  if not sizing and idx in short:
   assert short[idx]==(section,o,v)
   relative[pc+1]=section
   fix.append((pc+1,v))
   emit(JR[o],0)
   return
 emit(o); word(v)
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
# CP with the low or high byte of a label's final CPU address (resolved with
# the 16-bit fixups). Lets fixed-ROM code compare a stacked PC against a
# label using A alone.
def cplo(n): fix8.append((pc+1,n,0)); emit(0xfe,0)
def cphi(n): fix8.append((pc+1,n,1)); emit(0xfe,0)
def zero(): emit(0xaf)
from kernel.messages import MESSAGES,build_messages
banked_text={}
def string(n,s):
 if n in MESSAGES:
  assert n not in banked_text
  banked_text[n]=s
 else:
  label(n); emit(*s.encode('ascii'),0)
def printstr(n):
 if n in MESSAGES:
  ld(MESSAGES.index(n)); call('message')
 else:
  hl(n); call('puts')
def copy(n,d): hl(n); de(d); call('copyz')
LEN=0xc000; CUR=0xc001; MODE=0xc002; PREV=0xc003; KEYS=0xc004; OUT=0xc005; ARG=0xc006; CONTENT=0xc008; TOUCH=0xc00a; SCRIPT=0xc00b; SCRIPT_PTR=0xc00c; SCRIPT_BUF=0xc300; CMD=0xc020; REC=0xa010; STRIDE=64; N=112; ROOT=255; CWD=0xc00e; PARENT=0xc00f; IDX=0xc010; TARGET=0xc011; OP=0xc012; PATHPTR=0xc013; TMP=0xc015; COUNT=0xc016; FDNUM=0xc017; FDBUF=0xc018; FDLEN=0xc01a; FDENT=0xc01b; NAME=0xc080; FDS=0xc090; IOBUF=0xc0a0; ROW=0xc01d; VIEW=0xc01e; EXTEND=0xc01f
# SRAM metadata remains at the v2 offsets; v3 stores payload in four 64-byte
# blocks reserved per slot (256 bytes, including NUL), starting at A700.
DATA=0xa700; IOBUF=0xc700; TOTAL=0 # finalized below
COMMANDS=['help','ls','cat','write','touch','rm','echo','pwd','mem','ver','clear','stat','run','cd','mkdir','rmdir','abi','help2','append','mount','help3','rename']
romnodes=[]
def node(name,parent=ROOT,kind=2,text=''):
 i=N+len(romnodes); romnodes.append((name,parent,kind,text)); return i
BIN=node('bin'); BOOT=node('boot'); LIB=node('lib'); ETC=node('etc'); USR=node('usr'); USRBIN=node('bin',USR); DEV=node('dev'); PROC=node('proc')
for command in COMMANDS: node(command,BIN,1,'builtin '+command)
node('version',BOOT,1,'GB/UNIX 0.7.4')
node('kernel.info',BOOT,1,'SM83 ROM kernel; ABI 5')
node('abi',LIB,1,'CALL $3000; 106 entry points; ABI 5')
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
# Synthetic read-only directory aliases, no duplicate factory file payloads.
# Static factory README files are visible; generated /dev and /proc nodes are not.
ROMVIEW=TOTAL
VIEW_TOTAL=ROMVIEW+9
assert VIEW_TOTAL<ROOT
# IDs derived from deterministic archive order, never from writable lookup.
FACTORY_IDS={f['name']:FSTART+i for i,f in enumerate(FACTORY_MANIFEST['files'])}
RECOVERY_ID=FACTORY_IDS['recovery']
GSH_ID=FACTORY_IDS['gsh']
def factory_entry(name):
 f=next(f for f in FACTORY_MANIFEST['files'] if f['name']==name)
 return struct.pack('<12sIHH',name.encode(),f['offset'],f['bytes'],0)
RECOVERY_IMAGE=(P/'apps'/'recovery').read_bytes()
assert RECOVERY_IMAGE[6]==0 and RECOVERY_IMAGE[7]&127==1
RECOVERY_HEADER=16 if RECOVERY_IMAGE[3]==5 else 8
RECOVERY_SIZE=int.from_bytes(RECOVERY_IMAGE[4:6],'little')
RECOVERY_SUM1=RECOVERY_SUM2=0
for b in RECOVERY_IMAGE[RECOVERY_HEADER:RECOVERY_HEADER+RECOVERY_SIZE]:
 RECOVERY_SUM1=(RECOVERY_SUM1+b)&255
 RECOVERY_SUM2=(RECOVERY_SUM2+RECOVERY_SUM1)&255
assert len(romnodes)<=64 and TOTAL<ROOT
# v5: separate journal and three retained cover pointers per ROM node.
JOURNAL=0xbe06; HISTORY=0xbd10; SAFE=0xcb19; HISTSEL=0xcb1a; HSTATE=0xcb20; HVICTIM=0xcb25; HINDEX=0xcb26; JFAULT=0xcb27
# 240 allocatable 512-byte blocks in SRAM banks 1..15. Bank 0 stays metadata.
CAPEND=0xcb7e; CAPBANKS=0xcb7f; MAP=0xbc10; PATCH=0xbf00; CACHE=0xcd00; DLENHI=0xcb51; DLEN=0xcb00; SLOT=0xcb01; DID=0xcb02; DBASE=0xcb03; DOFF=0xcb04; OLD_SLOT=0xcb05; PATCHID=0xcb06; SOURCE=0xcb07; PMODE=0xcb08; PNEW=0xcb09; POLD=0xcb0a; CHECK=0xcb0b; SAVELEN=0xcb0c; MIGIDX=0xcb0d; IRMODE=0xcb0e; BASECHK=0xcb0f

from kernel.kernel_boot import build_kernel_boot; build_kernel_boot(globals())
from kernel.shell_ui import build_shell_ui; build_shell_ui(globals())
# Read joypad: four low bits directions, four high bits buttons.
label('joy'); ld(0x20); ldhput(0); ldhget(0); ldhget(0); ldhget(0); emit(0x2f,0xe6,0x0f,0x47); ld(0x10); ldhput(0); ldhget(0); ldhget(0); ldhget(0); emit(0x2f,0xe6,0x0f,0xcb,0x37,0xb0,0x47); ld(0x30); ldhput(0); emit(0x78); ret()
# Copy null-terminated string, including terminator (for data, not screen).
label('copyz'); label('copyloop'); emit(0x2a,0x12,0x13,0xb7); jnz('copyloop'); ret()

from kernel.console_core import build_console_core; build_console_core(globals())
# String comparison HL vs DE, Z on equality.
label('strcmp'); emit(0x1a,0xbe); jnz('strcmpdone'); emit(0xb7); jz('strcmpdone'); emit(0x23,0x13); jp('strcmp'); label('strcmpdone'); ret()
from kernel.shell_dispatch import build_shell_dispatch; build_shell_dispatch(globals())
# A=VFS ID -> HL=name, DE=parent offset (kind follows), BC preserved.
# Mutable and synthesized records retain their full 64-byte layout.
label('record'); cp(N); jnc('romrecord'); de(REC)
emit(0x6f,0x26,0,0x29,0x29,0x29,0x29,0x29,0x29,0x19); de(62); ret()
label('romrecord'); cp(ROMVIEW); jnc('view_record'); cp(FSTART); jnc('factory_record'); cp(USRBIN+1); jc('ordinary_dir_record'); label('legacy_record')
emit(0xd6,N,0x6f,0x26,0,0x29,0x29,0x29,0x29); de('rom_records'); emit(0x19); de(14); ret()
label('view_record'); emit(0xd6,ROMVIEW,0x6f,0x26,0,0x29,0x29,0x29,0x29); de('view_records'); emit(0x19); de(14); ret()
# A directory alias -> underlying immutable parent ID (ROOT or BIN..USRBIN).
label('view_base'); cp(ROMVIEW); jz('view_base_root'); emit(0xd6,ROMVIEW+1,0xc6,BIN); ret()
label('view_base_root'); ld(ROOT); ret()
# Only IDs in [N,FSTART) have a bank-1 handler/text pointer at byte 12.
label('legacy_text'); call('legacy_body'); emit(0x23,0x23); ret()
label('legacy_body'); call('record'); de(12); emit(0x19,0x2a,0x66,0x6f); ret()
# A=VFS ID -> HL=cache or ROM data; DLEN=length; bank 0 restored.
label('data'); put(DID); cp(FSTART); jnc('factory_large_data'); cp(VSTART); jnc('virtual_data'); cp(N); jnc('romdata'); call('record'); de(12); emit(0x19,0x7e,0xb7); jnz('loadblock'); get(DID); jp('inline_load')
label('romdata'); get(DID); call('overlay_flag'); cp(2); jz('factorydata'); get(SAFE); emit(0xb7); jnz('factorydata'); get(DID); call('patchaddr'); emit(0x7e,0xb7); jz('factorydata'); call('loadblock'); get(DID); call('validatecover'); jc('factorydata'); hl(CACHE); ret()
label('factorydata'); zero(); put(SLOT); put(DLENHI); get(DID); call('legacy_text'); emit(0xe5); call('strlen'); put(DLEN); emit(0xe1); ret()
# Bounded NUL length for legacy data and ROM text. A=count, max 255.
label('strlen'); emit(0x06,0); label('strlenloop'); emit(0x7e,0xb7); jz('strlendone'); emit(0x23,0x04,0x78); cp(255); jc('strlenloop'); label('strlendone'); emit(0x78); ret()
# A=block ID 1..240 -> HL=512-byte block in selected SRAM bank. All other routines restore bank 0.
label('blockaddr'); emit(0x3d,0x47,0xe6,0xf0,0xcb,0x37,0x3c); put(0x4000); emit(0x78,0xe6,15,0x87,0xc6,0xa0,0x67,0x2e,0); ret()
label('mapaddr'); emit(0x3d,0x5f,0x16,0); hl(MAP); emit(0x19); ret()
label('findfree'); ld(1); label('findfree_at'); call('capcheck'); jnc('alloc_full'); emit(0x47); call('mapaddr'); label('allocloop'); emit(0x7e,0xb7); jz('allocfound'); emit(0x23,0x04,0x78); call("capcheck"); jc('allocloop'); label('alloc_full'); emit(0x37); ret(); label('allocfound'); emit(0x78,0xb7); ret();
# block header: length, owner (ROM ID for cover, zero for ordinary), checksum, reserved; payload at +4.
# v8 block: len low, owner, checksum, base fingerprint, len high, 504 data, link, complement, reserved.
label('loadblock'); put(SLOT); emit(0xb7); jz('emptyblock'); call("capcheck"); jnc('emptyblock'); call('mapaddr'); emit(0x7e); cp(1); jnz('emptyblock'); label('load_staged_block'); get(SLOT); call('blockaddr'); emit(0x2a); put(DLEN); emit(0x2a); put(DBASE); emit(0x2a); put(CHECK); emit(0x2a); put(BASECHK); emit(0x2a); put(DLENHI); cp(2); jnc('loadinvalid'); emit(0x47,0xb7); jz('load_length_ok'); get(DLEN); cp(249); jnc('loadinvalid'); label('load_length_ok'); de(CACHE); get(DLEN); emit(0x4f,0x78,0xb1); jz('loadend'); label('loadloop'); emit(0x2a,0x12,0x13,0x0b,0x78,0xb1); jnz('loadloop'); label('loadend'); zero(); emit(0x12); put(0x4000); hl(CACHE); ret()
label('loadinvalid'); zero(); put(0x4000); label('emptyblock'); zero(); put(DLEN); put(DLENHI); put(DBASE); put(CHECK); put(BASECHK); put(SLOT); put(CACHE); hl(CACHE); ret()
label('checkcache'); hl(CACHE); get(DLENHI); emit(0x47); get(DLEN); emit(0x4f,0x78,0xb1); jz('checkdone'); zero(); label('checkloop'); emit(0x86,0x23,0x57,0x0b,0x78,0xb1,0x7a); jnz('checkloop'); label('checkdone'); ret()
label('saveblock'); zero(); put(DBASE); put(BASECHK); label('savecover'); call('checkcache'); put(CHECK); get(SLOT); call('blockaddr'); get(DLEN); emit(0x22); get(DBASE); emit(0x22); get(CHECK); emit(0x22); get(BASECHK); emit(0x22); get(DLENHI); emit(0x22,0x47); de(CACHE); get(DLEN); emit(0x4f,0x78,0xb1); jz('saveend'); label('saveloop'); emit(0x1a,0x13,0x22,0x0b,0x78,0xb1); jnz('saveloop'); label('saveend'); zero(); put(0x4000); ret()
# Patch metadata indexed by stable ROM record ID, active then staged block IDs.
label('patchaddr'); emit(0xd6,N,0x87,0x5f,0x16,0); hl(PATCH); emit(0x19); ret()
# Directory write policy: SRAM directories, root, and selected writable mounts.
label('writable_parent'); get(PARENT); cp(ROOT); jz('parentok'); cp(N); jc('parentok'); cp(BIN); jz('parentok'); cp(BOOT); jz('parentok'); cp(LIB); jz('parentok'); cp(ETC); jz('parentok'); cp(USR); jz('parentok'); cp(USRBIN); jz('parentok'); cp(DEV); jz('parentok'); cp(PROC); jz('parentok'); emit(0x37); ret(); label('parentok'); emit(0xb7); ret()
# FD write policy: reject ROM before any offset or payload changes.
label('fdwritable'); get(JFAULT); emit(0xb7); jnz('syserr'); call('fdget'); jc('syserr'); emit(0x23,0x7e); cp(N); jnc('syserr'); emit(0xb7); ret()
# Lookup NAME within PARENT. A=index or 255; HL record on success.
# Search the 64-byte SRAM records once. B is the ID, C the first name
# byte. Comparing parent and full name is only necessary for candidates.
# Listing shares this walk to suppress writable shadows without touching IDX.
label('lookup_sram'); get(NAME); emit(0x4f,0x06,0); hl(REC); de(64)
label('sram_candidate'); emit(0x79,0xbe); jnz('sram_next')
emit(0xe5); de(62); emit(0x19); get(PARENT); emit(0xbe,0xe1); jnz('sram_skip')
emit(0xe5); de(NAME); call('strcmp'); emit(0xe1,0x78,0xc8)
label('sram_skip'); de(64)
label('sram_next'); emit(0x19,0x04,0x78); cp(N); jc('sram_candidate')
ld(ROOT); ret()
label('lookup'); get(PARENT); cp(ROOT); jz('lookup_root'); cp(ROMVIEW); jnc('lookup_view'); jp('lookup_merged')
label('lookup_root'); hl(NAME); de('rom_view_name'); call('strcmp'); jnz('lookup_merged'); ld(ROMVIEW); ret()
label('lookup_view'); cp(VIEW_TOTAL); jnc('look_miss'); emit(0xf5); call('view_base'); put(PARENT); call('lookup_base'); emit(0x47,0xf1); put(PARENT); emit(0x78)
# The first eight original ROM directory IDs map to their alias counterparts.
cp(BIN); jc('lookup_view_done'); cp(PROC+1); jc('lookup_view_dir'); cp(VSTART); jc('lookup_view_done'); cp(FSTART); jc('look_miss')
label('lookup_view_done'); ret()
label('lookup_view_dir'); emit(0xd6,BIN,0xc6,ROMVIEW+1); ret()
label('lookup_merged'); call('lookup_sram'); cp(ROOT); jnz('binding_id'); call('lookup_base'); cp(ROOT); emit(0xc8); emit(0xf5); call('overlay_flag'); emit(0xe6,1); cp(1); jp('lookup_flag')
label('lookup_base')
# No immutable children of writable directories, and the factory archive
# is the only immutable content under /usr/bin. Avoid the full legacy walk.
get(PARENT); cp(N); jc('look_miss'); cp(USRBIN); jz('factory_lookup')
# Walk dense 16-byte legacy records directly. Compare full strings and
# parents only when the first byte matches. BC is the index/first byte.
get(NAME); emit(0x4f,0x06,N); hl('rom_records'); de(16)
label('legacy_candidate'); emit(0x79,0xbe); jnz('legacy_next')
emit(0xe5); de(14); emit(0x19); get(PARENT); emit(0xbe,0xe1); jnz('legacy_skip')
emit(0xe5); de(NAME); call('strcmp'); emit(0xe1,0x78,0xc8)
label('legacy_skip'); de(16)
label('legacy_next'); emit(0x19,0x04,0x78); cp(FSTART); jc('legacy_candidate')
jp('look_miss')
# Factory records all live under /usr/bin. A build-time first-byte index
# skips impossible matches. Always validate the real record before use.
label('factory_lookup'); hl('factory_initials'); emit(0x06,FSTART)
label('factory_candidate'); get(NAME); emit(0xbe); jnz('factory_next')
emit(0xe5,0x78); call('record'); de(NAME); call('strcmp'); emit(0xe1,0x78,0xc8)
label('factory_next'); emit(0x23,0x04,0x78); cp(TOTAL); jc('factory_candidate')
label('look_miss'); ld(ROOT); ret()
label('factory_initials'); emit(*(ord(f['name'][0]) for f in FACTORY_MANIFEST['files']))
# A=index -> A=type or 2 for root.
label('type'); cp(ROOT); jz('typeroot'); call('record'); emit(0x19,0x23,0x7e); ret(); label('typeroot'); ld(2); ret()
label('parentof'); cp(ROOT); jz('parentroot'); call('record'); emit(0x19,0x7e); ret(); label('parentroot'); ld(ROOT); ret()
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
label('create'); get(JFAULT); emit(0xb7); jnz('createfail'); call('writable_parent'); jc('createfail'); call('freefile'); jc('createfail'); put(TARGET); zero(); put(SLOT); label('create_meta'); get(TARGET); call('record'); emit(0xe5,0x23,0x54,0x5d); hl(NAME+1); call('copyz'); emit(0xe1); de(12); emit(0x19); zero(); emit(0x22,0x22,0x22); de(47); emit(0x19); get(PARENT); emit(0x22); get(OP); emit(0x77); get(TARGET); call('record'); get(NAME); emit(0x77); get(TARGET); emit(0xb7); ret(); label('createfail'); emit(0x37); ret()
label('do_cd'); call('getarg'); call('resolve'); jc('notfound'); put(TARGET); call('type'); cp(2); jnz('notdir'); get(TARGET); put(CWD); jp('do_pwd')
# Recursively print parent names (bounded by record count; valid tree has no cycles).
label('do_pwd'); label('console_pwd'); get(CWD); cp(ROOT); jnz('pwdchild'); ld(47); call('putc'); ret(); label('pwdchild'); call('printpath'); ret()
label('printpath'); cp(ROOT); jz('pathdone'); put(TARGET); emit(0x47); emit(0xc5); call('parentof'); call('printpath'); ld(47); call('putc'); emit(0xc1,0x78); call('record'); call('puts'); label('pathdone'); ret()
label('do_ls'); call('getarg'); call('resolve'); jc('notfound'); call('console_list_index'); jnc('ls_shell_ok'); jp('notdir'); label('ls_shell_ok'); ret(); label('console_list'); call('resolve'); jc('syserr'); label('console_list_index'); put(TARGET); call('type'); cp(2); jnz('syserr'); get(TARGET); put(PARENT); zero(); put(COUNT); put(IDX)
# Keep the validated record across shadow checks. No second ROMFS
# mapping is needed to obtain its name or type. NAME is shared scratch.
label('lsloop'); get(IDX); call('record'); emit(0x7e,0xb7); jz('lsnext'); get(IDX); cp(N); jnc('ls_not_binding'); emit(0xe5,0x19,0x23,0x7e,0xe1); cp(2); jnz('ls_not_binding'); emit(0xe5,0xd5); de(12); emit(0x19,0x7e,0xd1,0xe1,0xb7); jnz('lsnext'); label('ls_not_binding')
emit(0xe5,0x19); get(PARENT); cp(ROOT); jz('ls_parent_cmp'); cp(ROMVIEW); jc('ls_parent_cmp')
# In the factory view, synthesized directory records retain alias parents;
# original files use the base parent. Never list writable or live dirs here.
get(IDX); cp(ROMVIEW); jnc('ls_alias_parent'); cp(N); jc('ls_parent_no'); cp(VSTART); jc('ls_alias_file'); cp(FSTART); jc('ls_parent_no'); label('ls_alias_file')
emit(0x23,0x7e,0x2b); cp(2); jz('ls_parent_no')
get(PARENT); call('view_base'); jp('ls_parent_cmp')
label('ls_alias_parent'); get(PARENT)
label('ls_parent_cmp'); emit(0xbe,0xe1); jnz('lsnext'); jp('ls_parent_yes')
label('ls_parent_no'); emit(0xe1); jp('lsnext')
label('ls_parent_yes')
get(IDX); cp(N); jc('lsvisible'); cp(ROMVIEW); jnc('lsvisible'); get(PARENT); call('writable_parent'); jc('lsvisible')
label('lsmerged'); emit(0xe5,0xd5); get(IDX); call('overlay_flag'); cp(3); jz('ls_binding_visible'); cp(1); jnz('ls_unmasked'); emit(0xd1,0xe1); jp('lsnext'); label('ls_binding_visible'); emit(0xd1,0xe1); jp('lsvisible'); label('ls_unmasked'); emit(0xd1,0xe1,0xe5,0xd5); de(NAME); call('copyz'); call('lookup_sram')
emit(0xd1,0xe1); cp(ROOT); jnz('lsnext')
label('lsvisible'); get(COUNT); cp(255); jnz('ls_emit'); zero(); ret()
label('ls_emit'); emit(0x3c); put(COUNT)
emit(0xe5,0x19,0x23,0x7e,0xe1,0xf5); call('puts'); emit(0xf1); cp(2); jnz('lsline')
ld(47); call('putc'); label('lsline'); ld(10); call('putc')
label('lsnext'); get(IDX); emit(0x3c); put(IDX); cp(FSTART); jnz('ls_limit'); get(PARENT); cp(USRBIN); jz('ls_factory_range'); cp(ROMVIEW+1+USRBIN-BIN); jz('ls_factory_range'); ld(ROMVIEW); put(IDX); jp('ls_limit'); label('ls_factory_range'); get(IDX); label('ls_limit'); cp(VIEW_TOTAL); jc('lsloop'); label('ls_finish'); get(COUNT); cp(255); jnz('ls_count'); emit(0x37); ret(); label('ls_count'); emit(0xb7); jnz('lsdone'); printstr('empty'); label('lsdone'); zero(); ret()
label('do_mkdir'); get(JFAULT); emit(0xb7); jnz('historyblocked'); call('getarg'); emit(0x7e,0xb7); jz('badname'); call('resolve'); jnc('exists'); get(TMP); cp(1); jnz('badname'); call('writable_parent'); jc('readonly'); ld(2); put(OP); call('create'); jc('full'); printstr('saved'); ret()
label('do_rm'); get(BACKGROUND_ACTIVE); emit(0xb7); jnz('bg_restricted'); get(JFAULT); emit(0xb7); jnz('historyblocked'); call('mutation_guard'); jc('busy'); call('getarg'); call('resolve'); jc('notfound'); put(TARGET); call('type'); cp(1); jnz('isdir'); call('writable_parent'); jc('readonly'); ld(1); put(0xbe09); call('getarg'); call('overlay_path'); jc('readonly'); printstr('removed'); ret()
label('do_rmdir');get(BACKGROUND_ACTIVE);emit(0xb7);jnz('bg_restricted');get(JFAULT);emit(0xb7);jnz('historyblocked');call('getarg');call('overlay_rmdir');jnc('rmdir_removed')
for code,dest in [(1,'notfound'),(2,'busy'),(3,'notdir'),(4,'notempty')]:
 cp(code);jz(dest)
jp('readonly')
label('rmdir_removed');printstr('removed');ret()
# Rename a writable record within its existing parent. Also allows recovery of
# v2 root names that happen to shadow newly introduced ROM mount names.
label('do_rename'); get(BACKGROUND_ACTIVE); emit(0xb7); jnz('bg_restricted'); get(JFAULT); emit(0xb7); jnz('historyblocked'); call('getarg'); emit(0x7e,0xb7); jz('badname'); label('ren_split'); emit(0x7e,0xb7); jz('badname'); cp(32); jz('ren_space'); emit(0x23); jp('ren_split'); label('ren_space'); emit(0x36,0,0x23,0x54,0x5d,0xd5); call('getarg'); emit(0xd1); call('overlay_rename'); jc('badname'); printstr('renamed'); ret()
label('do_cat'); call('getarg'); call('sys_open'); jc('notfound'); put(COUNT)
get(COUNT);emit(0x47);call('fdget');emit(0x23,0x7e);cp(DEVZERO);jz('cat_zero'); label('cat_chunk'); get(COUNT); emit(0x47); hl(IOBUF); emit(0x0e,255); call('sys_read'); jc('cat_error'); put(0xcb4f); emit(0xb7); jz('cat_close'); emit(0x5f,0x16,0); hl(IOBUF); emit(0x19); zero(); emit(0x77); hl(IOBUF); call('puts'); get(0xcb4f); cp(255); jz('cat_chunk'); jp('cat_close')
label('cat_zero');printstr('zero_msg');jp('cat_close'); label('cat_error'); printstr('missing'); label('cat_close'); get(COUNT); emit(0x47); call('sys_close'); ret()
# Shell writer resolves path then opens existing or creates. append is mode 2, write 1, touch 0.
label('do_touch'); get(JFAULT); emit(0xb7); jnz('historyblocked'); zero(); jp('writemode'); label('do_write'); get(JFAULT); emit(0xb7); jnz('historyblocked'); ld(1); jp('writemode'); label('do_append'); get(JFAULT); emit(0xb7); jnz('historyblocked'); ld(2)
label('writemode'); put(TOUCH); call('getarg'); emit(0x7e,0xb7); jz('badname'); label('wsplit'); emit(0x7e,0xb7); jz('wend'); cp(32); jz('wspace'); emit(0x23); jp('wsplit'); label('wspace'); emit(0x36,0,0x23); label('wend'); emit(0x7d); put(CONTENT); emit(0x7c); put(CONTENT+1); call('getarg'); call('resolve'); jnc('wexists'); get(TMP); cp(1); jnz('badname'); call('writable_parent'); jc('readonly'); ld(1); put(OP); call('create'); jc('full'); label('wexists'); cp(ROOT); jz('isdir'); cp(DEVNULL); jz('wdevice'); cp(DEVZERO); jz('wdevice'); cp(N); jc('wdevice'); emit(0xf5); call('overlay_eligible'); jc('wreadonly'); emit(0xf1); label('wdevice'); put(TARGET); call('type'); cp(1); jnz('isdir'); get(TOUCH); emit(0xb7); jz('wsaved'); get(TOUCH); cp(1); jz('wtrunc'); zero(); jp('wopen'); label('wtrunc'); ld(1); label('wopen'); put(0xc0a0); call('getarg'); call('sys_create_mode'); jc('full'); put(COUNT); get(TOUCH); cp(1); jnz('wappend'); jp('wdata'); label('wappend'); get(COUNT); emit(0x47); call('sys_end'); jc('wfailed'); label('wdata'); call('getcontent'); emit(0x06,0); label('wlen'); emit(0x2a,0xb7); jz('wlenend'); emit(0x04); jp('wlen'); label('wlenend'); emit(0x48,0x79); put(0xcb50); call('getcontent'); get(COUNT); emit(0x47); call('sys_write'); jc('wfailed'); emit(0x47); get(0xcb50); emit(0xb8); jnz('wfailed'); put(TOUCH); get(COUNT); emit(0x47); call('sys_close'); jp('wsaved'); label('wreadonly'); emit(0xf1); jp('readonly'); label('wfailed'); get(COUNT); emit(0x47); call('sys_close'); jp('full'); label('wsaved'); printstr('saved'); ret()
for n,msg in [('notfound','missing'),('badname','badnametext'),('full','fulltext'),('notdir','notdirtext'),('isdir','isdirtext'),('exists','existtext'),('busy','busytext'),('notempty','notemptytext'),('readonly','readonlytext')]: label(n); printstr(msg); ret()
label('do_stat');call('record_count');call('printnum8'); printstr('stattext'); ret()
# Stable call ABI, all registers volatile. fd entry: active,index,offset,reserved.
# open HL=path -> A=fd 0..3, carry error. No create; regular files only.
label('sys_open'); call('resolve'); jc('syserr'); label('openindex'); put(TARGET); call('type'); cp(1); jnz('syserr'); ld(1); put(0xcc9b); get(TARGET); cp(N); jc('fdopen_scan'); cp(FSTART); jnc('fdopen_scan'); get(PARENT); cp(ROOT); jz('fdopen_cover'); cp(ROMVIEW); jnc('fdopen_scan'); label('fdopen_cover'); get(TARGET); call('data'); get(SLOT); emit(0x3c); put(0xcc9b); label('fdopen_scan'); hl(FDS); emit(0x06,0); label('fdopenloop'); emit(0x7e,0xb7); jz('fdopenfound'); de(4); emit(0x19,0x04,0x78); cp(4); jc('fdopenloop'); jp('syserr'); label('fdopenfound'); get(0xcc9b); emit(0x22); get(TARGET); emit(0x22); zero(); emit(0x22,0x77,0x78,0xb7); ret()
# B=fd -> HL=fd entry, carry on error.
label('fdget'); emit(0x78); cp(4); jnc('syserr'); emit(0x87,0x87,0x5f,0x16,0); hl(FDS); emit(0x19,0x7e,0xb7); jz('syserr'); emit(0xb7); ret()
label('sys_close'); call('fdget'); jc('syserr'); zero(); emit(0x77); ret()
# Internal: save pointer to offset byte, HL = data + current offset; A=offset.
label('legacy_fddata'); cp(N); jc('data'); cp(VSTART); jnc('data'); put(DID); jp('factorydata')
label('path_data'); emit(0x47); get(PARENT); cp(ROOT); jz('path_data_merged'); cp(ROMVIEW); jc('path_data_merged'); emit(0x78); jp('legacy_fddata')
label('path_data_merged'); emit(0x78); jp('data')
label('fddata'); call('fdget'); jc('syserr'); emit(0x23,0x46,0x23,0x7d); put(FDENT); emit(0x7c); put(FDENT+1); emit(0x7e); put(FDNUM); emit(0x78); call('legacy_fddata'); get(FDNUM); emit(0x47); get(DLEN); emit(0xb8); jc('syserr'); emit(0x58,0x16,0,0x19); get(FDNUM); emit(0xb7); ret()
label('fdstore'); get(FDENT); emit(0x6f); get(FDENT+1); emit(0x67); get(FDNUM); emit(0x77); ret()
label('sys_read'); emit(0xc5,0xe5); call('fdget'); jc('read_bad_args'); emit(0x23,0x7e); cp(DEVZERO); jz('zero_read_args'); cp(FSTART); jnc('factory_read_args'); call('chain_kind'); emit(0xe1,0xc1); jc('chain_read'); jp('legacy_read'); label('read_bad_args'); emit(0xe1,0xc1); jp('syserr'); label('legacy_read'); emit(0x7d); put(FDBUF); emit(0x7c); put(FDBUF+1); emit(0x79); put(FDLEN); call('fddata'); jc('syserr'); get(FDBUF); emit(0x5f); get(FDBUF+1); emit(0x57); emit(0x06,0); label('readloop'); get(FDLEN); emit(0xb8); jz('readend'); get(FDNUM); emit(0x4f); get(DLEN); emit(0xb9); jz('readend'); emit(0x2a,0x12,0x13,0x04); get(FDNUM); emit(0x3c); put(FDNUM); jp('readloop'); label('readend'); call('fdstore'); emit(0x78,0xb7); ret()
# Binary-safe write with preflight capacity, preserve suffix, explicit EOF.
label('sys_write'); jp('device_write')
label('sys_truncate'); jp('device_truncate')
label('sys_end'); emit(0xc5); call('fdget'); jc('end_bad_args'); emit(0x23,0x7e); cp(FSTART); jnc('factory_end_args'); call('chain_kind'); emit(0xc1); jc('chain_end'); jp('legacy_end'); label('end_bad_args'); emit(0xc1); jp('syserr')
label('legacy_end'); call('fdget'); jc('syserr'); emit(0x23,0x46,0x23,0xe5,0x78); call('legacy_fddata'); get(DLEN); emit(0xe1,0x22); zero(); emit(0x77); ret()
# create-or-open, mkdir, chdir: HL=path. C=carry on error.
label('sys_create'); zero(); put(0xc0a0); label('sys_create_mode'); get(JFAULT); emit(0xb7); jnz('syserr'); emit(0x7e,0xb7); jz('syserr'); call('resolve'); jc('cremissing'); cp(DEVNULL); jz('openindex'); cp(DEVZERO); jz('openindex'); cp(N); jnc('copyup'); jp('create_existing'); label('cremissing'); get(TMP); cp(1); jnz('syserr'); # reserve capacity before creating a file
hl(FDS); emit(0x06,4); label('crefdloop'); emit(0x7e,0xb7); jz('crefdok'); de(4); emit(0x19,0x05); jnz('crefdloop'); jp('syserr'); label('crefdok'); ld(1); put(OP); call('create'); jc('syserr'); jp('openindex')
label('create_existing'); call('openindex'); jc('syserr'); emit(0x47); get(0xc0a0); emit(0xb7,0x78,0xc8); emit(0xc5); call('sys_truncate'); emit(0xc1); jc('create_trunc_fail'); emit(0x78,0xb7); ret(); label('create_trunc_fail'); call('sys_close'); jp('syserr')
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
from kernel.extensions import build_extensions
resume_pc=pc; org(0x3140); build_extensions(globals()); assert sizing or pc<0x4000,hex(pc); extensions_end=pc; org(resume_pc)
# Static strings.
for n,s in {
'oldsave1':'Save/RAM mismatch.', 'oldsave2':'Use a fresh save.', 'oldsave3':'Old data unchanged.', 'banner':'GB/UNIX 0.7.4','rule':'-------------------',
'controls1':'A:TYPE B:DEL ST:RUN','controls2':'SEL:PAGE B+UD:SCROL',
'welcome':'GB/UNIX ready.\nType help or help3.\nROM + SRAM VFS.\nD-pad selects keys.\nB+UP/DN scroll.\nSTART runs command.',
'helptext':'ls cat PATH rm PATH\nwrite PATH TEXT\ntouch PATH/run PATH\necho TEXT pwd mem\nstat ver clear abi\nhelp2: directories\nSTART runs command',
'homestr':'home','dot':'.','dotdot':'..','abitext':'ABI 5: CALL $3000\nOpen/read/write\nClose/end/truncate\nCreate/mkdir/chdir\nSee SDK document.','help2text':'cd PATH / pwd\nmkdir PATH / rmdir\nappend PATH TEXT\nls [PATH] / abi\nPaths: / . ..\nstat mem ver clear', 'notdirtext':'Not a directory.','isdirtext':'Is a directory.','existtext':'Already exists.','busytext':'Directory busy.','notemptytext':'Directory not empty.','memtext':'CGB WRAM: 32 KiB\ncat /proc/meminfo\nfor cartridge RAM','vertext':'GB/UNIX 0.7.4\nSM83 native kernel\nUnix-inspired shell','unknown':'Unknown command.\nType help.','empty':'(empty)','removed':'Removed.','missing':'File not found.','badnametext':'Invalid path/name.\nName max 11 chars.','fulltext':'File slots full.' ,'readonlytext':'Read-only ROM.','scriptlongtext':'Script command >37B.','renamed':'Renamed.','romruntext':'ROM command record.\nUse command name.','mounttext':'GBUFS: editable root\n/rom: factory files\n/dev /proc: virtual\nRoot: merged','help3text':'mount: storage map\nls /dev /proc\ncat /proc/meminfo\nps: process table\nFiles: chained blocks\nhelp4: patch / IR'  ,'help4text':'patch stage DST SRC\npatch commit PATH\npatch history PATH\npatch rollback P N\npatch restore PATH\npatch safe / normal\nir send/recv FILE\ndf: block usage\nhelp5: native apps','saved':'Saved.','nested':'Nested run blocked.','stattext':'/112 records used.\nNames: 11 chars max.\nData: up to 65520B.'}.items(): string(n,s)
from kernel.sram_geometry import build_sram_geometry; build_sram_geometry(globals())
# Builders run with globals().update(build globals); a build-level name
# equal to a process-table array would silently replace it in every module.
import kernel.proctable as _pt
_clash={n for n in dir(_pt) if n.isupper() and n in globals() and globals()[n]!=getattr(_pt,n)}
assert not _clash, ('process table names shadowed by build globals', _clash)
BANK1_SIGNATURE=romnodes[0][0].encode('ascii').ljust(12,b'\0')[:2]  # first bytes of rom_records (0x4000, bank 1)
from kernel.blocking import build_blocking; build_blocking(globals()); from kernel.stdin import build_readline; build_readline(globals()); from kernel.init import build_init; build_init(globals()); from kernel.supervisor import build_supervisor; build_supervisor(globals()); from kernel.spawn import build_spawn_identity; build_spawn_identity(globals()); from kernel.clock import build_clock_irq; build_clock_irq(globals()); from kernel.processes import build_slot_checks; build_slot_checks(globals(),0); from kernel.processes import build_process_leaves; build_process_leaves(globals()); fixed_cursor=pc
# Immutable IDs have a 16-byte index and a tightly packed body pool.
# Keep the historical ID order for parent links, overlays and save tools.
org(0x4000); label('rom_records')
assert len(romnodes)==64
for i,(name,parent,kind,text) in enumerate(romnodes):
 name=name.encode('ascii')
 assert 0<len(name)<=11 and b'\0' not in name
 emit(*name.ljust(12,b'\0'))
 word('legacy_body_'+str(i) if text else 'legacy_empty')
 emit(parent,kind)
label('legacy_empty'); emit(0,0,0)
for i,(name,parent,kind,text) in enumerate(romnodes):
 executable=parent==BIN and name in COMMANDS
 assert not executable or text
 if not text: continue
 data=text.encode('ascii')
 assert len(data)<=47 and b'\0' not in data
 label('legacy_body_'+str(i))
 word('do_'+name if executable else 0)
 emit(*data,0)
label('rom_view_name'); emit(*b'rom',0)
label('view_records')
for name,parent in [('rom',ROOT)]+[(romnodes[i-N][0],ROMVIEW if i!=USRBIN else ROMVIEW+1+USR-BIN) for i in range(BIN,PROC+1)]:
 emit(*name.encode().ljust(12,b'\0')); word('legacy_empty'); emit(parent,2)
legacy_end=pc
# Resident mapped ROM bank 1 follows the pool without alignment padding.
from kernel.history import build_history; build_history(globals()); from kernel.chains import build_chains; build_chains(globals()); from kernel.native import build_native; build_native(globals()); from kernel.bankhooks import build_bankhooks; build_bankhooks(globals()); from kernel.covers import build_covers; build_covers(globals()); from kernel.terminal import build_terminal; build_terminal(globals()); from kernel.sdccfs import build_sdccfs; build_sdccfs(globals()); from kernel.processes import build_processes; build_processes(globals()); from kernel.contexts import build_contexts; build_contexts(globals()); from kernel.monitor import build_monitor; build_monitor(globals()); from kernel.swap import build_swap_resident; build_swap_resident(globals()); from kernel.spawn import build_spawn; build_spawn(globals()); from kernel.extents import build_extents_resident; build_extents_resident(globals()); from kernel.segments import build_segments, build_segment_loader, build_segment_shell; build_segments(globals()); build_segment_loader(globals()); build_segment_shell(globals()); from kernel.clock import build_clock; build_clock(globals()); from kernel.romfs import build_romfs; build_romfs(globals()); from kernel.resources import build_dynamic_resources; build_dynamic_resources(globals()); from kernel.lifecycle import build_lifecycle; build_lifecycle(globals()); from kernel.resources import build_resources; build_resources(globals()); from kernel.stack import build_stack_resident; build_stack_resident(globals()); from kernel.replace import build_replace; build_replace(globals()); from kernel.streams import build_streams; build_streams(globals()); from kernel.graphics import build_pointer; build_pointer(globals()); from kernel.publish import build_publish; build_publish(globals()); from kernel.overlay import build_overlay; build_overlay(globals()); from kernel.blockredo import build_blockredo_helpers; build_blockredo_helpers(globals()); assert sizing or pc<0x8000,hex(pc)
# Fixed ROM previously occupied by the boot-only font now holds console services.
org(fixed_cursor); from kernel.extents import build_extents_fixed; build_extents_fixed(globals()); from kernel.background import build_background; build_background(globals()); from kernel.signals import build_signals_fixed; build_signals_fixed(globals())
from kernel.virtualfs import build_virtualfs; build_virtualfs(globals()); from kernel.terminal import build_terminal_owner; build_terminal_owner(globals()); from kernel.stack import build_stack_fixed; build_stack_fixed(globals()); from kernel.clock import build_break_sample; build_break_sample(globals()); build_slot_checks(globals(),2)
from kernel.stdin import build_stdin; build_stdin(globals()); from kernel.input import build_input; build_input(globals()); from kernel.console_history import build_console_history; build_console_history(globals()); from kernel.services import build_service_thunks,validate_references; thunk_start=pc; build_service_thunks(globals()); thunk_end=pc; from kernel.overlay import build_overlay_replay; build_overlay_replay(globals()); from kernel.overlay import build_rename_tail; build_rename_tail(globals()); from kernel.overlay import build_rmdir; build_rmdir(globals()); from kernel.chains import build_chain_fixed; build_chain_fixed(globals()); from kernel.blockredo import build_blockredo; build_blockredo(globals()); from kernel.bankhooks import build_bank_bit; build_bank_bit(globals()); assert sizing or pc<=0x3000,hex(pc)
org(0x3000); label('abi_table');
for n in ['sys_open','sys_read','sys_write','sys_close','sys_end','sys_truncate','resolve','api_putc','api_puts','sys_create','sys_mkdir','sys_chdir','viewrender','render','ir_sample','ir_led','sys_seek','sys_alloc','sys_bank_alloc','sys_bank_free','sys_bank_read','sys_bank_write','stdin_char','sys_farcall','term_clear','term_cell','term_refresh','term_key','term_clear','term_sdcc_cell','term_refresh','term_sdcc_key','sd_open','sd_create','sd_close','sd_read','sd_write','sd_seek','sd_end','sd_truncate','sd_resolve','proc_yield','proc_pid','proc_send','proc_recv','proc_status','proc_exit','sd_yield','sd_pid','sd_send','sd_recv','sd_status','sd_info','sd_kill','sd_storage','sd_poll','sd_spawn','sd_rowcolor','sd_recv_wait','sd_waitpid','sd_sleep','sd_cellcolor','sd_namechar','sd_canwrite','sd_rom_read','sd_publish','sd_meminfo','sd_bankalloc','sd_bankfree','sd_bankread','sd_bankwrite','sd_capacity','sd_spawn_fg','sd_chdir','sd_mkdir','sd_console_pwd','sd_console_list','sd_console_reset','sd_console_readline','sd_init_info','sd_init_ready','sd_console_session','sd_kill_gen','sd_replace','sd_init_switch','sd_spawn_writer','sd_bind','sd_dirnext','sd_output_fd','sd_tiles','sd_tile_row','sd_gfx_show','sd_pointer','sd_factory_reset','sd_unlink','sd_restore','sd_openwrite','sd_rename','sd_rmdir','sd_input_read','sd_keyboard_show','sd_startup','sd_proc_next','sd_spawn_stage','sd_swap','sd_signal']:
 jp(n)
assert pc<=0x3140,hex(pc)
org(extensions_end); from kernel.rombank import build_rombank; build_rombank(globals()); from kernel.romfs import build_romfs_helpers; build_romfs_helpers(globals()); from kernel.inlinefs import build_inline; build_inline(globals()); from kernel.resources import build_resource_abi; build_resource_abi(globals()); from kernel.sdccfs import build_sdcc_result; build_sdcc_result(globals()); from kernel.replace import build_replace_fixed; build_replace_fixed(globals()); from kernel.overlay import build_overlay_fixed; build_overlay_fixed(globals()); from kernel.overlay import build_rename; build_rename(globals()); assert sizing or pc<0x4000,hex(pc)
org(0x50); jp('clock_irq')
org(SERVICE_OFFSET); from kernel.color import build_color; build_color(globals()); from kernel.procview import build_procview; build_procview(globals()); from kernel.replace import build_replace_service; build_replace_service(globals()); from kernel.virtualfs import build_virtualfs_service; build_virtualfs_service(globals())
build_messages(globals())
from kernel.chains import build_chain_diagnostics; build_chain_diagnostics(globals()); from kernel.blockredo import build_blockredo_service; build_blockredo_service(globals()); from kernel.covers import build_cover_service; build_cover_service(globals())
from kernel.virtualfs import build_virtual_producers; build_virtual_producers(globals())
from kernel.resources import build_resource_query; build_resource_query(globals())
from kernel.extents import build_extents_service; build_extents_service(globals())
from kernel.monitor import build_counts; build_counts(globals())
from kernel.monitor import build_monitor_service; build_monitor_service(globals())
from kernel.swap import build_swap_service; build_swap_service(globals())
from kernel.signals import build_signals_service; build_signals_service(globals())
from kernel.background import build_jobs_service; build_jobs_service(globals())
from kernel.graphics import build_graphics; build_graphics(globals())
from kernel.shell_view import build_shell_view; build_shell_view(globals())
from kernel.sram_geometry import build_sram_probe; build_sram_probe(globals())
service_end=pc
assert SERVICE_OFFSET<service_end<=SERVICE_OFFSET+SERVICE_CAPACITY
if not sizing: validate_references(fix,labels,SERVICE_OFFSET,service_end,thunk_start,thunk_end)
def cpuaddr(addr):
 return addr if addr<0x8000 else 0x4000+(addr-SERVICE_OFFSET)
if sizing:
 eligible={i:(sec,op,name) for i,(sec,pos,op,name) in enumerate(branches)
           if sec==sections[name] and 0x150<=pos<0x8000 and not 0x3000<=pos<extensions_end
           and not name.startswith(('clock_','break_','stack_irq','ir_'))
           and -128<=labels[name]-pos-2<=127}
else:
 assert len(relative)==len(short)
 for p,n in fix:
  if p in relative:
   delta=labels[n]-p-1
   assert sections[n]==relative[p] and -128<=delta<=127,(n,delta)
   R[p]=delta&255
  else:
   R[p:p+2]=struct.pack('<H',cpuaddr(labels[n]))
 for p,n,k in fix8:
  R[p]=cpuaddr(labels[n])>>(8*k)&255
# Exact emitter occupancy (includes resident tables, excludes post-written cartridge header).
def layout():
 out={}
 for name,start,end in [('fixed',0x150,0x4000),('mapped',0x4000,0x8000)]:
  free=[];i=start
  while i<end:
   if occupied[i]:i+=1;continue
   j=i
   while i<end and not occupied[i]:i+=1
   free.append({'start':hex(j),'end_exclusive':hex(i),'bytes':i-j})
  out[name]={'capacity_bytes':end-start,'emitted_bytes':sum(occupied[start:end]),'free_bytes':sum(g['bytes'] for g in free),'gaps':free}
 out['mapped']['legacy_directory_bytes']=legacy_end-0x4000
 return out
if not sizing:
 print('Short resident branches:',len(relative))
 (DIST/'KERNEL-LAYOUT.json').write_text(json.dumps(layout(),indent=2)+'\n')
 # Pack actual factory payload after the fixed kernel banks.
 service_bytes=bytes(R[SERVICE_OFFSET:service_end])
 (DIST/'SERVICE-LAYOUT.json').write_text(json.dumps({'bank':SERVICE_OFFSET//16384,'offset':SERVICE_OFFSET,'emitted_bytes':len(service_bytes),'free_bytes':SERVICE_CAPACITY-len(service_bytes),'symbols':{k:cpuaddr(v) for k,v in labels.items() if v>=SERVICE_OFFSET}},indent=2)+'\n')
 from kernel import proctable as _T
 (DIST/'PROCESS-LAYOUT.json').write_text(json.dumps(_T.layout(),indent=2)+'\n')
 R,manifest=pack(R[:32768],P/"apps",service_bytes)
 assert len(R)==ROM_SIZE
 (DIST/"ROM-MANIFEST.json").write_text(json.dumps(manifest,indent=2)+"\n")
 # Cartridge header: MBC5+RAM+battery, CGB only.
 R[0x100:0x104]=bytes([0,0xc3,0x50,0x01]); R[0x104:0x134]=bytes.fromhex('CEED6666CC0D000B03730083000C000D0008111F8889000EDCCC6EE6DDDDD999BBBB67636E0EECCCDDDC999FBBB9333E')
 R[0x134:0x143]=b'GBUNIX ALPHA'.ljust(15,b'\0'); R[0x143]=0xc0; R[0x146]=0; R[0x147]=0x1b; R[0x148]=(len(R)//32768).bit_length()-1; R[0x149]=4; R[0x14a]=1; R[0x14b]=0x33; R[0x144:0x146]=b'00'; R[0x14c]=8
 R[0x14d]=(-sum(R[0x134:0x14d])-25)&255; total=(sum(R)-R[0x14e]-R[0x14f])&65535; R[0x14e:0x150]=struct.pack('>H',total)
 # M2d: the timer ISR proves ROM bank 1 is mapped at 4000 by reading
 # BANK1_SIGNATURE there. That is only a proof if no other bank the MBC5
 # can map at 4000 (bank 0, every other bank, mirrors) holds the same bytes.
 sig=bytes(R[0x4000:0x4000+len(BANK1_SIGNATURE)])
 assert sig==BANK1_SIGNATURE,(sig,BANK1_SIGNATURE)
 for b in range(len(R)//16384):
  if b!=1: assert bytes(R[b*16384:b*16384+len(sig)])!=sig,('bank signature not unique',b)
 (DIST/'gbunix-0.7.4.gbc').write_bytes(R); (DIST/'symbols.txt').write_text('\n'.join(f'{v:04x} {k}' for k,v in labels.items() if v<0x8000)+'\n'); print('Built',len(R),'bytes')

 # Optional explicit 32 KiB save-header profile. Identical kernel and factory archive.
 small=bytearray(R);small[0x149]=3
 small[0x14d]=(-sum(small[0x134:0x14d])-25)&255
 small[0x14e:0x150]=bytes(2)
 small[0x14e:0x150]=struct.pack('>H',sum(small)&65535)
 (DIST/'gbunix-0.7.4-32k.gbc').write_bytes(small)
