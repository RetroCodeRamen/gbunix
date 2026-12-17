"""Instruction-level tests of the internal terminal service boundary."""
from tests.test import CPU
from kernel.state import SCREEN, SCROLL, COLS, OUTPUT_ROWS, VISIBLE_OUTPUT_ROWS

c=CPU().boot()
c.runfunc('clearout')
assert bytes(c.m[SCROLL:SCROLL+COLS*OUTPUT_ROWS])==b' '*(COLS*OUTPUT_ROWS)
assert not c.m[0xc01d] and not c.m[0xc01e]
c.runfunc('console_up');assert c.c
c.runfunc('console_down');assert c.c
# Full buffer, bounds and current per-command behavior.
for i in range(OUTPUT_ROWS):
 for ch in f'line {i:02d}':
  c.r[7]=ord(ch);c.runfunc('putc')
 c.r[7]=10;c.runfunc('putc')
assert c.m[0xc01d]==OUTPUT_ROWS
for i in range(OUTPUT_ROWS-VISIBLE_OUTPUT_ROWS):
 c.runfunc('console_down');assert not c.c
c.runfunc('console_down');assert c.c
c.runfunc('viewrender')
assert 'line 25' in c.text() and 'line 31' in c.text()
c.runfunc('console_up');assert not c.c
c.runfunc('viewrender');assert 'line 24' in c.text()
c.runfunc('console_tail');assert c.m[0xc01e]==25
c.runfunc('clearout');c.runfunc('viewrender');assert not c.text()
print('PASS: console clear, output capacity, viewport bounds, tail and rendering.')
