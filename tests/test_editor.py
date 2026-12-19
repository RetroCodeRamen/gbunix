"""Native editor permission, record boundary, capacity and cancellation tests."""
from tests.test import CPU,sym
from tools.save_tool import import_file,inspect
from pathlib import Path
import sys

class EditorCPU(CPU):
    def __init__(self,sram,keys):
        super().__init__(bytearray(sram));self.keys=list(keys)
    def step(self):
        if self.pc==sym['stdin_release']:self.buttons=0
        elif self.pc==sym['term_poll']:
            assert self.keys,'Unexpected editor input'
            self.buttons=self.keys.pop(0)
        super().step()
def run(save,path,keys,expected):
    c=EditorCPU(save,keys).boot()
    output=c.command('edit '+path)
    assert expected in output,(path,output,expected)
    assert not c.keys,(path,c.keys)
    assert not inspect(c.sram)[2],inspect(c.sram)[2]
    assert not any(c.m[0xc090:0xc0a0:4])
    return c.sram
def contents(save,path):
    return next(data for name,parent,data in inspect(save)[0].values() if name==path)

s=CPU().boot().sram
for i in range(1,112):
    s=import_file(s,'f%03d'%i,b'abc')
files=inspect(s)[0]
for i in (47,48,111):
    name=files[i][0]
    t=run(s,name,[16,128],'Saved.')
    assert contents(t,name)==b'aabc'
    t=run(s,name,[16,160],'Cancelled.')
    assert bytes(t)==bytes(s)
print('PASS: editor saves and cancels records 47, 48 and 111',flush=True)
for path in ('/rom/boot/version','/rom/usr/bin/hello','/home','/proc/ps','/dev/null','/dev/./zero'):
    assert bytes(run(s,path,[],'Not writable text'))==bytes(s)
blank=CPU().boot().sram
t=run(blank,'new',[16,128],'Saved.')
assert contents(t,'new')==b'a'
assert bytes(run(blank,'new',[16,160],'Cancelled.'))==bytes(blank)
assert bytes(run(s,'new',[16,128],'Save failed'))==bytes(s)
for name,data,expected in [('large',b'x'*201,'File too large'),('binary',b'\x00','Text only')]:
    t=import_file(blank,name,data)
    assert bytes(run(t,name,[],expected))==bytes(t)
full=import_file(blank,'small',b'x'*47)
for name in ('pool1','pool2'):
    full=import_file(full,name,b'x'*(120*504))
assert bytes(run(full,'small',[16,128],'No free blocks'))==bytes(full)
assert bytes(run(full,'new',[16]*48+[128],'No free blocks'))==bytes(full)
t=run(full,'small',[128],'Saved.')
assert contents(t,'small')==b'x'*47
print('PASS: immutable/virtual/directory rejection, create, cancel, record and block exhaustion, size and text bounds',flush=True)

# Simulate an intervening writer after the editor has loaded its copy.
# Different bytes with the same length and sum defeat a checksum-only guard.
class Changed(EditorCPU):
    def step(self):
        if self.pc==sym['term_poll'] and self.keys==[128]:
            self.sram[:]=import_file(blank,'race',b'ba')
        super().step()
for initial in (blank,import_file(blank,'race',b'ab')):
    c=Changed(initial,[16,128]).boot()
    assert 'File changed' in c.command('edit race'),c.text()
    assert contents(c.sram,'race')==b'ba' and not inspect(c.sram)[2]
print('PASS: no stale save over concurrent creation or equal-checksum edits')
# Exercise both 200-byte buffers at the application-bank limit.
limit=import_file(blank,'limit',b'x'*200)
assert contents(run(limit,'limit',[1,32,16,128],'Saved.'),'limit')==b'a'+b'x'*199
print('PASS: editor at maximum text length')
