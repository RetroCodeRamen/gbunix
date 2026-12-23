"""Contract parity rows for G-Shell on the Game Boy (docs/contract/CONTRACT.md).

Closes the GBC test gaps listed under C-030d, through real joypad input to the
factory G-Shell (instruction harness, as C-030d allows for the GBC):

  C-009b  `pwd` at start prints /home; `cd /nope` leaves the CWD unchanged
  C-014c  a failed built-in prints `<command> failed` (`cd failed`, `open failed`)
  C-004b  a failed built-in reports status 2
  C-030d  `sdargs alpha beta` prints argc 3, then argv[0], alpha, beta
  C-015b  editor exit statuses: 0 cancelled, 2 refused, 3 not saved
  C-008d  at 37 characters a further character key is ignored: the screen and
          the submitted line both hold exactly the first 37 characters
"""
import json
from pathlib import Path
from tests.test import CPU,sym,rom
from tools.save_tool import import_file,inspect

ROOT=Path(__file__).resolve().parents[1]
service=json.loads((ROOT/'dist/SERVICE-LAYOUT.json').read_text())
offsets=[service['offset']+service['symbols']['keys'+str(i)]-0x4000 for i in range(3)]
KEYS=[rom[addr:addr+40].decode('ascii') for addr in offsets]
LEN,CMD,SCREEN=0xc000,0xc020,0xc100
START,A,B=128,16,32
LONG='echo '+'q'*35                       # 40 typed characters (C-008d)
assert len(LONG)==40

class ContractCPU(CPU):
    """Types each shell line on the on-screen keyboard; editor keys are fed
    separately at the editor's own poll point."""
    def __init__(self,sram,lines,editor=()):
        super().__init__(sram);self.lines=list(lines);self.editor=list(editor)
        self.typed=[];self.keys=[];self.long=False;self.long_checked=False
    def until(self,addr,maxsteps=20000000):
        return super().until(addr,maxsteps)
    def check_refused_key(self):
        # C-008d: after 40 character keys the buffer, the length and the
        # visible input row (prompt at SCREEN+180, text from +182, cursor
        # '_' after the last character) all hold the first 37 characters.
        want=LONG[:37].encode()
        assert self.m[LEN]==37,self.m[LEN]
        assert bytes(self.m[CMD:CMD+37])==want and self.m[CMD+37]==0
        assert bytes(self.m[SCREEN+182:SCREEN+219])==want,bytes(self.m[SCREEN+180:SCREEN+220])
        assert self.m[SCREEN+219]==95,bytes(self.m[SCREEN+180:SCREEN+220])
        self.long_checked=True
    def step(self):
        if self.pc==sym['stdin_release']:self.buttons=0
        elif self.pc==sym['term_poll']:
            assert self.editor,'Unexpected editor input'
            self.buttons=self.editor.pop(0)
        elif self.pc==sym['stdin_poll']:
            if not self.keys:
                assert self.lines,'Unexpected line input'
                self.typed.append(self.text())
                line=self.lines.pop(0);cur=self.m[0xc001];mode=self.m[0xc002]
                self.long=line==LONG
                if line is None:self.keys=[B|START]
                else:
                    for ch in line:
                        while ch not in KEYS[mode]:
                            self.keys.append(64);mode=(mode+1)%3
                        dest=KEYS[mode].index(ch)
                        while cur!=dest:
                            self.keys.append(1);cur=(cur+1)%40
                        self.keys.append(A)
                    self.keys.append(START)
            if self.long and self.keys==[START]:
                self.check_refused_key();self.long=False
            self.buttons=self.keys.pop(0)
        super().step()

def last(text,n=1):
    return text.split('\n')[-n:]

# Session 1: CWD, failed built-ins, child argv, editor statuses 0 and 2, and
# the 37-character line.
lines=['pwd','cd /nope','pwd','cat /home/nope','status','sdargs alpha beta','status',
       'edit /home','status','edit cn.txt','status',LONG,'exit']
c=ContractCPU(CPU().boot().sram,lines,editor=[B|START]).boot()
result=c.command('gsh')
for cmd,out in zip(lines,c.typed[1:]):print(repr(cmd),repr(out))
assert not c.lines and not c.keys and not c.editor
out=c.typed[1:]                     # out[i] is the screen after lines[i]
assert c.typed[0]=='G-Shell ready.\nhelp / exit',c.typed[0]          # C-011, C-030d
assert out[0].endswith('/home'),out[0]                                # C-009b
assert out[1].endswith('cd failed'),out[1]                            # C-014c
assert out[2].endswith('/home'),out[2]                                # C-009b: unchanged
assert out[3].endswith('open failed'),out[3]                          # C-014c, C-019b
assert out[4].endswith('\n2'),out[4]                                  # C-004b
assert last(out[5],4)[0]=='3' and last(out[5],2)==['alpha','beta'],out[5]   # C-030d argc
assert out[6].endswith('\n0'),out[6]
assert 'Not writable text' in out[7],out[7]                           # C-015b refuse
assert out[8].endswith('\n2'),out[8]                                  # C-015b: 2
assert 'Cancelled.' in out[9],out[9]                                  # C-014c, C-015b
assert out[10].endswith('\n0'),out[10]                                # C-015b: 0
assert c.long_checked                                                 # C-008d screen
flat=out[11].replace('\n','')
assert flat.endswith('> '+LONG[:37]+'q'*32),out[11]                   # C-008d submitted
assert result=='G-Shell closed.',result                               # C-030d exit
assert not inspect(c.sram)[2]
print('PASS: C-009b pwd/cd, C-014c failed built-ins, C-004b status 2, C-030d sdargs argc, C-015b edit 0/2, C-008d 38th key ignored on screen and in the line',flush=True)

# Session 2: every one of the 112 records is used, so a new file cannot be
# saved: the editor prints Save failed and exits 3 (C-015b).
s=CPU().boot().sram
for i in range(1,112):
    s=import_file(s,'f%03d'%i,b'abc')
c=ContractCPU(s,['edit new','status','exit'],editor=[A,START]).boot()
result=c.command('gsh')
for cmd,out in zip(['edit new','status','exit'],c.typed[1:]):print(repr(cmd),repr(out))
assert not c.lines and not c.keys and not c.editor
assert 'Save failed' in c.typed[1],c.typed[1]                         # C-030d editor row
assert c.typed[2].endswith('\n3'),c.typed[2]                          # C-015b: 3
assert result=='G-Shell closed.',result
assert not inspect(c.sram)[2]
print('PASS: C-015b editor save failure exits 3 under G-Shell')
