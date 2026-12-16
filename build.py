#!/usr/bin/env python3
"""GB/UNIX alpha: deterministic SM83 ROM builder, no external assembler needed.
All kernel instructions are assembled by the tiny label-aware emitter below.
"""
from pathlib import Path
import struct
P=Path(__file__).resolve().parent
R=bytearray([0]*32768); pc=0x150; labels={}; fix=[]
def org(x):
 global pc; pc=x
def label(n):
 assert n not in labels,n; labels[n]=pc
def emit(*v):
 global pc; R[pc:pc+len(v)]=bytes(v); pc+=len(v)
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
LEN=0xc000; CUR=0xc001; MODE=0xc002; PREV=0xc003; KEYS=0xc004; OUT=0xc005; ARG=0xc006; CONTENT=0xc008; TOUCH=0xc00a; SCRIPT=0xc00b; SCRIPT_PTR=0xc00c; SCRIPT_BUF=0xc060; CMD=0xc020; SCREEN=0xc100; REC=0xa010; STRIDE=64
# Boot: disable interrupts, wait for VBlank before switching LCD off.
label('boot'); emit(0xf3); op16(0x31,0xd000); ldhget(0x40); emit(0xe6,0x80); jz('lcd_off'); label('boot_wait'); ldhget(0x44); cp(144); jc('boot_wait'); zero(); ldhput(0x40)
label('lcd_off'); zero(); ldhput(0x0f); ldhput(0xff); ldhput(0x42); ldhput(0x43); ldhput(0x4f); ldhput(0x70); ld(0xe4); ldhput(0x47)
# Color palette: warm cream, mint, forest, near black. DMG ignores CGB registers.
ld(0x80); ldhput(0x68)
for v in [0xff,0x77,0xd5,0x4e,0x29,0x25,0x83,0x0c]: ld(v); ldhput(0x69)
# Clear VRAM maps and load 4096-byte tile font.
hl(0x8000); de('font'); bc(4096); label('fontloop'); emit(0x1a,0x13,0x22,0x0b,0x78,0xb1); jnz('fontloop')
hl(0x9800); bc(2048); label('mapclear'); zero(); emit(0x22,0x0b,0x78,0xb1); jnz('mapclear')
# CGB attribute map must start with palette 0 and no tile attributes.
ld(1); ldhput(0x4f); hl(0x9800); bc(2048); label('attrclear'); zero(); emit(0x22,0x0b,0x78,0xb1); jnz('attrclear'); zero(); ldhput(0x4f)
hl(0xc000); bc(0x300); label('wclear'); zero(); emit(0x22,0x0b,0x78,0xb1); jnz('wclear')
# Enable cartridge SRAM; initialize only on missing signature.
ld(0x0a); put(0x0000); zero(); put(0x4000)
get(0xa000); cp(0x47); jnz('initfs'); get(0xa001); cp(0x42); jnz('initfs'); get(0xa002); cp(0x55); jnz('initfs'); get(0xa003); cp(1); jz('fsready')
label('initfs'); hl(REC); bc(4*STRIDE); label('fsclear'); zero(); emit(0x22,0x0b,0x78,0xb1); jnz('fsclear')
for i,v in enumerate([0x47,0x42,0x55,1]): ld(v); put(0xa000+i)
label('fsready'); hl(SCREEN); bc(360); label('screenclear'); ld(32); emit(0x22,0x0b,0x78,0xb1); jnz('screenclear')
copy('banner',SCREEN); copy('rule',SCREEN+20); copy('controls1',SCREEN+320); copy('controls2',SCREEN+340); printstr('welcome'); call('drawui'); call('render'); ld(0x91); ldhput(0x40)
# Wait once per frame; use rising button edges.
label('main'); label('wait_visible'); ldhget(0x44); cp(144); jnc('wait_visible'); label('wait_blank'); ldhget(0x44); cp(144); jc('wait_blank'); call('joy'); put(KEYS); emit(0x47); get(PREV); emit(0x2f,0xa0,0x4f,0x78); put(PREV); emit(0x79,0xb7); jz('main'); emit(0x47)
# B+Select clears command (check current held keys, when a new key is pressed).
get(KEYS); emit(0xe6,0x60); cp(0x60); jnz('notclear'); zero(); put(LEN); put(CMD); jp('refresh')
label('notclear'); emit(0x78,0xe6,0x80); jnz('key_start'); emit(0x78,0xe6,0x40); jnz('key_select'); emit(0x78,0xe6,0x20); jnz('key_b'); emit(0x78,0xe6,0x10); jnz('key_a'); emit(0x78,0xe6,0x01); jnz('key_right'); emit(0x78,0xe6,0x02); jnz('key_left'); emit(0x78,0xe6,0x04); jnz('key_up'); emit(0x78,0xe6,0x08); jnz('key_down'); jp('main')
label('key_right'); get(CUR); emit(0x3c); cp(40); jnz('savecur'); zero(); jp('savecur')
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
label('drawui'); hl(SCREEN+180); emit(0x06,40); label('promptclear'); ld(32); emit(0x22,0x05); jnz('promptclear'); ld(36); put(SCREEN+180); hl(CMD); de(SCREEN+182); call('copyz'); get(LEN); emit(0x5f,0x16,0); hl(SCREEN+182); emit(0x19,0x36,95)
# status line mode
copy('status0',SCREEN+220); get(MODE); emit(0xb7); jz('drawkeys'); cp(1); jz('statusupper'); copy('status2',SCREEN+220); jp('drawkeys'); label('statusupper'); copy('status1',SCREEN+220)
label('drawkeys'); call('keyboard'); de(SCREEN+240); emit(0x06,0); label('drawkeyloop'); emit(0x2a); cp(32); jnz('keyvisible'); ld(95); label('keyvisible'); emit(0x4f); get(CUR); emit(0xb8,0x79); jnz('drawnormal'); emit(0xc6,128); label('drawnormal'); emit(0x12,0x13); ld(32); emit(0x12,0x13,0x04,0x78); cp(40); jnz('drawkeyloop'); ret()
# Copy 20 columns x 18 rows into 32-column hardware map, wait while PPU mode 3.
label('render'); hl(SCREEN); de(0x9800); emit(0x06,18); label('renderrow'); emit(0x0e,20); label('rendercol'); label('vrwait'); ldhget(0x41); emit(0xe6,3); cp(2); jnc('vrwait'); emit(0x2a,0x12,0x13,0x0d); jnz('rendercol'); emit(0x7b,0xc6,12,0x5f,0x7a,0xce,0,0x57,0x05); jnz('renderrow'); ret()
# Output terminal: 7 rows, wrap at 20, truncate after 140 characters.
label('clearout'); zero(); put(OUT); hl(SCREEN+40); emit(0x06,140); label('outclearloop'); ld(32); emit(0x22,0x05); jnz('outclearloop'); ret()
label('puts'); emit(0x2a,0xb7); jz('putsdone'); emit(0xe5); call('putc'); emit(0xe1); jp('puts'); label('putsdone'); ret()
label('putc'); cp(10); jz('newline'); emit(0x47); get(OUT); cp(140); jnc('putdone'); emit(0x5f,0x16,0); hl(SCREEN+40); emit(0x19,0x70); get(OUT); emit(0x3c); put(OUT); label('putdone'); ret()
label('newline'); get(OUT); cp(140); jnc('putdone'); emit(0x47); label('mod20'); cp(20); jc('moddone'); emit(0xd6,20); jp('mod20'); label('moddone'); emit(0xb7); jnz('newadvance'); emit(0x78,0xb7); jnz('putdone'); zero(); label('newadvance'); emit(0x4f,0x78,0x91,0xc6,20); put(OUT); ret()
# String comparison HL vs DE, Z on equality.
label('strcmp'); emit(0x1a,0xbe); jnz('strcmpdone'); emit(0xb7); jz('strcmpdone'); emit(0x23,0x13); jp('strcmp'); label('strcmpdone'); ret()
# Parse command in-place. ARG points to argument text (possibly empty).
label('execute'); call('clearout'); label('dispatch'); hl(CMD); label('split'); emit(0x7e,0xb7); jz('savearg'); cp(32); jz('splitspace'); emit(0x23); jp('split'); label('splitspace'); emit(0x36,0,0x23); label('skipspaces'); emit(0x7e); cp(32); jnz('savearg'); emit(0x23); jp('skipspaces'); label('savearg'); emit(0x7d); put(ARG); emit(0x7c); put(ARG+1)
for c in ['help','ls','cat','write','touch','rm','echo','pwd','mem','ver','clear','stat','run']:
 hl(CMD); de('cmd_'+c); call('strcmp'); jz('do_'+c)
get(CMD); emit(0xb7); jz('do_help'); printstr('unknown'); ret()
label('getarg'); get(ARG); emit(0x6f); get(ARG+1); emit(0x67); ret()
label('getcontent'); get(CONTENT); emit(0x6f); get(CONTENT+1); emit(0x67); ret()
for c,s in [('help','helptext'),('pwd','pwdtext'),('mem','memtext'),('ver','vertext')]: label('do_'+c); printstr(s); ret()
label('do_clear'); call('clearout'); ret()
label('do_echo'); call('getarg'); call('puts'); ret()
# findfile: HL=name, returns HL=record and NZ if found; Z if missing.
label('findfile'); de(REC); emit(0x06,4); label('findloop'); emit(0x1a,0xb7); jz('findnext'); emit(0xe5,0xd5,0xc5); call('strcmp'); emit(0xc1,0xd1,0xe1); jz('found'); label('findnext'); emit(0x7b,0xc6,STRIDE,0x5f,0x7a,0xce,0,0x57,0x05); jnz('findloop'); zero(); ret(); label('found'); emit(0x62,0x6b); ld(1); emit(0xb7); ret()
label('freefile'); hl(REC); emit(0x06,4); label('freeloop'); emit(0x7e,0xb7); jz('freefound'); de(STRIDE); emit(0x19,0x05); jnz('freeloop'); zero(); ret(); label('freefound'); ld(1); emit(0xb7); ret()
label('do_ls'); hl(REC); emit(0x06,4,0x0e,0); label('lsloop'); emit(0x7e,0xb7); jz('lsnext'); emit(0x0c,0xe5,0xc5); call('puts'); ld(10); call('putc'); emit(0xc1,0xe1); label('lsnext'); de(STRIDE); emit(0x19,0x05); jnz('lsloop'); emit(0x79,0xb7); jnz('lsdone'); printstr('empty'); label('lsdone'); ret()
label('do_cat'); call('getarg'); call('findfile'); jz('notfound'); de(12); emit(0x19); call('puts'); ret()
label('do_rm'); call('getarg'); call('findfile'); jz('notfound'); zero(); emit(0x77); printstr('removed'); ret()
label('notfound'); printstr('missing'); ret()
# write NAME TEXT / touch NAME. Names 1-11 chars, no slash. Text max 37 by command buffer.
label('do_touch'); ld(1); put(TOUCH); call('getarg'); jp('parsefile')
label('do_write'); zero(); put(TOUCH); call('getarg'); label('parsefile'); emit(0x7e,0xb7); jz('badname'); emit(0x06,0); label('nameloop'); emit(0x7e,0xb7); jz('nameend'); cp(32); jz('namesplit'); cp(47); jz('badname'); emit(0x04,0x78); cp(12); jnc('badname'); emit(0x23); jp('nameloop'); label('namesplit'); emit(0x36,0,0x23); label('nameend'); emit(0x7d); put(CONTENT); emit(0x7c); put(CONTENT+1); call('getarg'); call('findfile'); jz('writenew'); get(TOUCH); emit(0xb7); jz('writefound'); printstr('saved'); ret(); label('writenew'); call('freefile'); jz('full'); label('writefound'); emit(0xe5,0x54,0x5d); call('getarg'); call('copyz'); emit(0xe1); de(12); emit(0x19,0x54,0x5d); call('getcontent'); call('copyz'); printstr('saved'); ret()
label('badname'); printstr('badnametext'); ret(); label('full'); printstr('fulltext'); ret()
label('do_stat'); hl(REC); emit(0x06,4,0x0e,0); label('statloop'); emit(0x7e,0xb7); jz('statnext'); emit(0x0c); label('statnext'); de(STRIDE); emit(0x19,0x05); jnz('statloop'); emit(0x79,0xc6,48); call('putc'); printstr('stattext'); ret()
# Run a stored semicolon-delimited shell script, copied to WRAM before execution.
# No recursive run, so the one script buffer cannot be overwritten by nested calls.
label('do_run'); get(SCRIPT); emit(0xb7); jz('runok'); printstr('nested'); ret()
label('runok'); call('getarg'); call('findfile'); jz('notfound'); de(12); emit(0x19); de(SCRIPT_BUF); call('copyz'); ld(1); put(SCRIPT); hl(SCRIPT_BUF)
label('scriptnext'); emit(0x7e,0xb7); jz('scriptdone'); cp(32); jz('scriptskip'); cp(59); jz('scriptskip'); de(CMD)
label('scriptcopy'); emit(0x7e,0xb7); jz('scriptendcmd'); cp(59); jz('scriptendcmd'); emit(0x12,0x13,0x23); jp('scriptcopy')
label('scriptendcmd'); zero(); emit(0x12,0x7e,0xb7); jz('scriptptr'); emit(0x23)
label('scriptptr'); emit(0x7d); put(SCRIPT_PTR); emit(0x7c); put(SCRIPT_PTR+1); call('dispatch'); ld(10); call('putc'); get(SCRIPT_PTR); emit(0x6f); get(SCRIPT_PTR+1); emit(0x67); jp('scriptnext')
label('scriptskip'); emit(0x23); jp('scriptnext'); label('scriptdone'); zero(); put(SCRIPT); ret()
# Static strings.
for c in ['help','ls','cat','write','touch','rm','echo','pwd','mem','ver','clear','stat','run']: string('cmd_'+c,c)
for n,s in {
'banner':'GB/UNIX  ALPHA 0.1','rule':'-------------------',
'controls1':'A:TYPE B:DEL ST:RUN','controls2':'SEL:PAGE B+SEL:CLR',
'status0':'[abc]  KEYBOARD     ','status1':'[ABC]  KEYBOARD     ','status2':'[!?#]  KEYBOARD     ',
'keys0':'qwertyuiop'+'asdfghjkl '+'zxcvbnm.,/'+'1234567890',
'keys1':'QWERTYUIOP'+'ASDFGHJKL '+'ZXCVBNM.,/'+'1234567890',
'keys2':'!@#$%^&*()'+'-_=+[]{}; '+'\'":<>?\\|`~'+'0123456789',
'welcome':'GB/UNIX ready.\nType help for cmds.\nFiles live in SRAM.\nD-pad selects keys.\nSTART runs command.',
'helptext':'ls cat NAME rm NAME\nwrite NAME TEXT\ntouch NAME/run NAME\necho TEXT pwd mem\nstat ver clear help\nSTART: run command\nSELECT: key page',
'pwdtext':'/home','memtext':'CGB WRAM: 32 KiB\nCart RAM: 8 KiB\nFile slots: 4 x 64B','vertext':'GB/UNIX alpha 0.1\nSM83 native kernel\nUnix-inspired shell','unknown':'Unknown command.\nType help.','empty':'(empty)','removed':'Removed.','missing':'File not found.','badnametext':'Name: 1-11 chars.\nNo spaces or slash.','fulltext':'File slots full.','saved':'Saved.','nested':'Nested run blocked.','stattext':'/4 file slots used.\nNames: 11 chars max.\nData: command limit.'}.items(): string(n,s)
assert pc<0x2000,hex(pc)
# 8x8 original bitmap font, generated from compact hand-authored 5x7 glyphs.
from font import tiles
org(0x2000); label('font'); emit(*tiles())
for p,n in fix: R[p:p+2]=struct.pack('<H',labels[n])
# Cartridge header: 32 KiB MBC5+RAM+battery, CGB compatible.
R[0x100:0x104]=bytes([0,0xc3,0x50,0x01]); R[0x104:0x134]=bytes.fromhex('CEED6666CC0D000B03730083000C000D0008111F8889000EDCCC6EE6DDDDD999BBBB67636E0EECCCDDDC999FBBB9333E')
R[0x134:0x143]=b'GBUNIX ALPHA'.ljust(15,b'\0'); R[0x143]=0x80; R[0x146]=0; R[0x147]=0x1b; R[0x148]=0; R[0x149]=2; R[0x14a]=1; R[0x14b]=0x33; R[0x144:0x146]=b'00'; R[0x14c]=0
R[0x14d]=(-sum(R[0x134:0x14d])-25)&255; total=(sum(R)-R[0x14e]-R[0x14f])&65535; R[0x14e:0x150]=struct.pack('>H',total)
(P/'gbunix-alpha.gbc').write_bytes(R); (P/'symbols.txt').write_text('\n'.join(f'{v:04x} {k}' for k,v in labels.items())+'\n'); print('Built',len(R),'bytes')
