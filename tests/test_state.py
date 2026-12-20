"""Shared ownership fields and console bounds, checked against the actual ROM."""
from kernel import state as s
from kernel import proctable as T
from tests.test import CPU

s.validate()
assert s.COLS * s.OUTPUT_ROWS == 640
assert s.COLS * s.SCREEN_ROWS == 360
c=CPU().boot()
for field in (s.GROUP_ACTIVE,s.BACKGROUND_ACTIVE,s.FOREGROUND_ATTACHED,s.NATIVE_ACTIVE,*range(T.BANKOWN,T.BANKOWN+len(T.POOL_BANKS))):
    assert c.m[field]==0,hex(field)
# Exercise the shared terminal ownership policy across modes.
for group,pid,active,owner,allowed in [(0,0,0,0,False),(0,0,1,0,True),(1,1,1,1,True),(1,2,1,1,False),(1,0,1,0,False),(1,1,0,1,False),(1,2,1,2,True),(1,1,1,2,False)]:
    c.m[s.GROUP_ACTIVE]=group
    c.m[s.CURRENT_PID]=pid
    c.m[s.NATIVE_ACTIVE]=active
    c.m[s.TERMINAL_PID]=owner
    before=bytes(c.m[s.SCREEN:s.SCREEN+360])
    c.runfunc('term_clear')
    assert (not c.c)==allowed,(group,pid,active)
    if not allowed:assert bytes(c.m[s.SCREEN:s.SCREEN+360])==before
print('PASS: shared fixed WRAM ranges, boot ownership flags and terminal access matrix.')
