"""Circular output, 32 command history slots, draft recall, and session ownership."""
from tests.test import CPU,sym
from kernel.state import *
from kernel.font import tiles
c=CPU().boot()
assert c.m[0x8000:0x9000]==tiles() and c.rombank==1 and c.wbank==1
c.runfunc('clearout')
c.m[CONSOLE_SESSION]=1
def output(s):
 for ch in s:
  c.r[7]=ord(ch);c.runfunc('putc')
def logical_rows():
 h=c.m[CONSOLE_HEAD]
 return [bytes(c.m[SCROLL+20*((h+i)&31):SCROLL+20*((h+i)&31)+20]).decode().rstrip() for i in range(32)]
for i in range(100):output('line %03d\n'%i)
assert logical_rows()==['line %03d'%i for i in range(68,100)]
assert c.m[0xc01d]==32
c.runfunc('console_tail');c.runfunc('viewrender')
assert c.text().splitlines()==['line %03d'%i for i in range(93,100)]
for i in range(25):c.runfunc('console_up')
c.runfunc('console_up');assert c.c
c.runfunc('viewrender');assert c.text().splitlines()==['line %03d'%i for i in range(68,75)]
for i in range(25):c.runfunc('console_down')
c.runfunc('console_down');assert c.c
c.runfunc('clearout');assert c.m[CONSOLE_HEAD]==0 and not any(x!=32 for x in c.m[SCROLL:SCROLL+640])
output('x'*640);assert logical_rows()==['x'*20]*32
output('y');assert logical_rows()==['x'*20]*31+['y']
assert c.m[GROUP_ACTIVE]==0
# Use actual history helpers in a simulated active root; history writes stay above the legacy hook page in bank 7.
c.m[CURRENT_PID]=1;c.m[GROUP_ACTIVE]=1;c.m[0xc953]=1
c.m[HIST_COUNT]=c.m[HIST_NEXT]=c.m[HIST_NAV]=0
def cmd(s):
 b=s.encode();c.m[0xc020:0xc020+len(b)+1]=b+b'\0';c.m[0xc000]=len(b)
def current():return bytes(c.m[0xc020:0xc020+c.m[0xc000]]).decode()
before=bytes(c.wram[6]);hook=bytes(c.wram[7][:0x100]);tail=bytes(c.wram[7][0x5e6:])
for i in range(40):
 cmd('echo %02d'%i);c.runfunc('history_save')
assert c.m[HIST_COUNT]==32 and c.m[HIST_NEXT]==8
cmd('draft');c.runfunc('history_begin')
for i in range(39,7,-1):
 c.runfunc('history_older');assert current()=='echo %02d'%i,(i,current())
c.runfunc('history_older');assert current()=='echo 08'
for i in range(9,40):
 c.runfunc('history_newer');assert current()=='echo %02d'%i
c.runfunc('history_newer');assert current()=='draft'
c.runfunc('history_newer');assert current()=='draft'
assert bytes(c.wram[6])==before and c.wbank==1
assert bytes(c.wram[7][:0x100])==hook and bytes(c.wram[7][0x5e6:])==tail
c.m[CURRENT_PID]=2;cmd('child secret');c.runfunc('history_save');assert c.m[HIST_NEXT]==8
c.runfunc('history_older');assert current()=='child secret'
c.m[CURRENT_PID]=1;c.m[0xc953]=0;cmd('stdin secret');c.runfunc('history_save');assert c.m[HIST_NEXT]==8
# Actual SDCC call(0) wrapper with ownership checks.
def session(value):
 c.push(value);c.runfunc('sd_console_session');result=c.pair(1);c.sp+=2;return result
c.m[NATIVE_ACTIVE]=1;c.m[GROUP_ACTIVE]=1;c.m[CURRENT_PID]=2;c.m[TERMINAL_PID]=2
assert session(1)==65535
c.m[CURRENT_PID]=1;c.m[TERMINAL_PID]=2
assert session(1)==65535
c.m[TERMINAL_PID]=1
assert session(2)==65535 and session(256)==65535
assert session(0)==0 and not c.m[CONSOLE_SESSION]
assert session(1)==0 and c.m[CONSOLE_SESSION]==1 and c.m[HIST_COUNT]==0
print('PASS: 100-line ring, wrap/eviction, viewport bounds, exact-width output, 32-entry history, restored draft, context-bank isolation, child/stream history exclusion.')
