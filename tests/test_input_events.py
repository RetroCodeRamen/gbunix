"""Actual input ABI, foreground ownership, normalization, and one shared history."""
from tests.test import CPU
from kernel.input import *
from kernel.state import GROUP_ACTIVE,CURRENT_PID,TERMINAL_PID,NATIVE_ACTIVE
from kernel import proctable as T

c=CPU().boot()
DST=0xdff6
c.m[NATIVE_ACTIVE]=c.m[GROUP_ACTIVE]=c.m[CURRENT_PID]=c.m[TERMINAL_PID]=1
c.m[T.BANK]=1;c.m[T.XBASE]=0;c.m[T.XLAST]=255;c.m[T.STATE]=T.S_READY;c.m[T.FLAGS]=T.F_USED
c.buttons=0;c.runfunc('input_reset')
def call(name,*args):
    sp=c.sp;maps=(c.rombank,c.wbank,c.bank,c.vbank)
    for a in reversed(args):c.push(a)
    c.runfunc(name);c.sp+=2*len(args)
    assert c.sp==sp and maps==(c.rombank,c.wbank,c.bank,c.vbank)
    return c.pair(1)
def event(mode,buttons,x=0,y=0):
    c.buttons=buttons;c.wram[1][-SIZE:]=bytes([0xa5]*5+[x,y]+[0xa5]*3)
    assert call('sd_input_read',mode,DST)==0
    return tuple(c.wram[1][-SIZE:])
def pad(held,pressed,released):
    return (SOURCE_PAD,held,pressed,released,0,0,0,0,0,0)

assert event(PAD,0)==pad(0,0,0)
assert event(PAD,17)==pad(17,17,0)
assert event(PAD,17)==pad(17,0,0)
assert event(PAD,16)==pad(16,0,1)
assert event(PAD,32)==pad(32,32,16)
assert event(PAD,0)==pad(0,0,32)
# Valid final byte DFFF, invalid pointers, high mode byte, invalid state,
# no destination writes or consumed history on any rejected call.
c.buttons=16
before=bytes(c.wram[1]);prev=c.m[0xc003];oam=bytes(c.m[0xfe00:0xfea0])
for mode,ptr in ((3,DST),(256,DST),(65535,DST),(0,0xcfff),(0,0xe000),(0,DST+1),(1,0xffff),(2,0)):
    assert call('sd_input_read',mode,ptr)==65535
assert bytes(c.wram[1])==before and c.m[0xc003]==prev and bytes(c.m[0xfe00:0xfea0])==oam
c.m[TERMINAL_PID]=2
assert call('sd_input_read',PAD,DST)==65535 and call('sd_keyboard_show')==65535
assert bytes(c.wram[1])==before and c.m[0xc003]==prev
c.m[TERMINAL_PID]=1
lcd=c.m[0xff40];c.m[0xff40]=0
assert call('sd_input_read',PAD,DST)==65535
c.m[0xff40]=lcd
assert event(PAD,16)==pad(16,16,0)
# Legacy edge poll and new event consume one history, never duplicate press.
assert call('sd_poll')==0
c.buttons=0;assert call('sd_poll')==0
c.buttons=32;assert call('sd_poll')==32
assert event(PAD,32)==pad(32,0,0)
# Owner switch resets to physical held state, not zero: held launch key
# doesn't become a fresh action in child or restored foreground parent.
c.buttons=16;c.runfunc('stdin_reset');assert event(PAD,16)==pad(16,0,0)
assert event(PAD,0)==pad(0,0,16);assert event(PAD,16)==pad(16,16,0)
# Keyboard producer translates the same physical sample to ASCII/control.
c.m[0xc001]=c.m[0xc002]=0
event(TEXT,0)
assert event(TEXT,16)[4]==ord('q')
assert event(TEXT,16)[4]==0
# Other fresh buttons must not repeat an already-held character.
assert event(TEXT,17)[4]==0 and c.m[0xc001]==1
c.m[0xc001]=0
event(TEXT,0)
assert event(TEXT,1)[4]==0 and c.m[0xc001]==1
event(TEXT,0);assert event(TEXT,16)[4]==ord('w')
event(TEXT,0);assert event(TEXT,64)[4]==0 and c.m[0xc002]==1
event(TEXT,0);assert event(TEXT,16)[4]==ord('W')
for mask,key in ((32,BACK),(128,ENTER),(160,CANCEL),(36,SCROLL_UP),(40,SCROLL_DOWN),(68,HISTORY_UP),(72,HISTORY_DOWN)):
    event(TEXT,0);assert event(TEXT,mask)[4]==key,(mask,key)
before=bytes(c.m[0xc100:0xc100+220]);assert call('sd_keyboard_show')==0
assert bytes(c.m[0xc100:0xc100+220])==before
assert bytes(c.m[0xc100+220:0xc100+240]).startswith(b'[ABC]')
# Pointer uses identical snapshot, logical down/up, visible hotspot, bounds.
event(PAD,0)
assert call('sd_gfx_show',1)==0
assert event(POINTER,17,159,143)==(SOURCE_PAD,17,17,0,0,159,143,16,16,0)
assert c.m[0xfe00:0xfe04]==bytes((159,167,255,8))
assert event(POINTER,17,0,0)==(SOURCE_PAD,17,0,0,0,0,0,16,0,0)
assert event(POINTER,32,32,34)==(SOURCE_PAD,32,32,17,0,32,34,32,32,16)
c.buttons=128
assert call('sd_pointer',32,34)==128
assert event(POINTER,128,32,34)==(SOURCE_PAD,128,0,0,0,32,34,128,0,0)
for x,y in ((160,0),(0,144),(255,255)):
    c.wram[1][-SIZE:]=bytes([0xa5]*5+[x,y]+[0xa5]*3)
    before=bytes(c.wram[1]);prev=c.m[0xc003];oam=bytes(c.m[0xfe00:0xfea0])
    assert call('sd_input_read',POINTER,DST)==65535
    assert bytes(c.wram[1])==before and c.m[0xc003]==prev and bytes(c.m[0xfe00:0xfea0])==oam
assert call('sd_gfx_show',0)==0
assert call('sd_input_read',POINTER,DST)==65535
print('PASS: shared button edges/releases, held handoff suppression, raw wrappers, ASCII/control keyboard, pointer logical events/OAM, bounds, inactive owner and unchanged mappings.')
