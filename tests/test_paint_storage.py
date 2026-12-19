"""Drive the compiled Paint GBX against full, changed and existing GBUFS files."""
from tests.test import CPU,sym
from tools.benchmark_maintenance import Bench
from tools.save_tool import import_file,inspect

blank=CPU().boot().sram
prior=b'GBP1'+bytes([255])*64
other=b'GBP1'+bytes(range(64))
name='paint.gfx'

def launch(s):
    c=Bench(bytearray(s))
    c.until(sym['stdin_poll'])
    c.submit('paint','term_poll')
    assert c.m[0xff40]&8
    return c

def press(mask,leave=False):
    assert c.pc==sym['term_poll']
    c.buttons=mask
    c.until(sym['term_pressed'])
    c.buttons=0
    c.until(sym['stdin_poll' if leave else 'term_poll'])
    assert bool(c.m[0xff40]&8)!=leave

def files():
    entries,_,errors=inspect(c.sram)
    assert not errors,errors
    return {n:d for n,p,d in entries.values() if p==4}

def failed_save():
    before=files()
    press(16)
    preview=c.vram1[128:192]
    press(128)
    press(16)
    assert c.m[0x9e20:0x9e34]==b'Save failed! ST Menu'
    assert c.vram1[128:192]==preview and files()==before
    press(128)
    press(32,True)
    assert files()==before

c=launch(blank)
# Publish a valid file between the absent check and the first save.
c.sram[:]=import_file(c.sram,name,other)
failed_save()
assert files()[name]==other
full=import_file(blank,'first',bytes(504*120))
full=import_file(full,'second',bytes(504*120))
c=launch(full)
failed_save()
assert name not in files()
c=launch(import_file(blank,name,prior))
press(16)
press(128)
press(16,True)
assert files()[name]==prior[:18]+b'\xfe\xfe'+prior[20:]
print('PASS Paint creation conflict, full block pool, live error, discard and replacing existing art')
