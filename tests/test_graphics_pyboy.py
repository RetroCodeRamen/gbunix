"""Real joypad, LCD, cold battery reload and foreground teardown on both ROMs."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from pyboy import PyBoy
from c_sdk.sdcc_build import build
from tests.test import CPU,P,sym
from kernel.state import TERMINAL_PID
from tools.capture_screenshots import tiles,wait,tap,type_command,shell_has,capture
from tools.save_tool import N,inspect,import_file

def boot():
    g=PyBoy(str(path),window='null',cgb=True,sound_emulated=False)
    g.set_emulation_speed(0)
    wait(g,lambda:shell_has(g,'G-Shell ready.'),'shell')
    g.tick(30,False)
    return g

def page(pid,title):
    def visible():
        return (g.memory[TERMINAL_PID]==pid and g.memory[0xff40]&8 and
                bytes(g.memory[0,0x9c00:0x9c14]).strip().startswith(title))
    wait(g,visible,str(title))
    g.tick(30,False)
    assert visible() and not (g.memory[0xff4f]&1)

def text(pid,title):
    wait(g,lambda:g.memory[TERMINAL_PID]==pid and not g.memory[0xff40]&8
         and tiles(g).startswith(title),str(title))
    g.tick(60,False)

def xy():
    return g.memory[0xfe01]-8,g.memory[0xfe00]-16

def point(x,y):
    # Feed real joypad events and stop at the physical OAM hotspot.
    for axis,value in enumerate((x,y)):
        for _ in range(32):
            d=value-xy()[axis]
            if not d:break
            key=('left','right','up','down')[axis*2+(d>0)]
            n=min(abs(d),8)
            g.button(key,n)
            g.tick(n+4,False)
        assert xy()[axis]==value,(xy(),x,y)

def row(y):
    a=0x9c00+32*y
    return bytes(g.memory[0,a:a+20])

def pointer_tests():
    assert xy()==(32,34) and g.memory[0xff40]&2
    for key in ('b','b','select','start','b'):
        tap(g,key)
        assert g.memory[TERMINAL_PID]==2 and g.memory[0xff40]&2
    g.button('left',76);g.button('up',76);g.tick(85,False)
    assert xy()==(0,0)
    g.button('right',95);g.button('down',95);g.tick(100,False)
    assert xy()==(159,143)
    point(65,6);tap(g,'a')
    assert b'Home' in row(2) and b'Programs' in row(4)
    point(72,34);tap(g,'a');g.tick(45,False)
    page(3,b'Files')
    assert b'/usr/bin' in row(2) and b'allocdemo' in row(4)
    if not suffix:capture(g,out,'places',lambda:True)
    point(136,108);tap(g,'a');g.tick(60,False)
    assert b'allocdemo' not in row(4)
    point(136,4);tap(g,'a')
    page(2,b'\x02Apps Places System')
    point(130,5)
    g.button_press('a');g.tick(30,False)
    assert b'Exit to shell' in row(6)
    point(130,53)
    assert g.memory[TERMINAL_PID]==2 and b'Exit to shell' in row(6)
    g.button_release('a');g.tick(8,False)
    if not suffix:capture(g,out,'system',lambda:True)
    tap(g,'b');tap(g,'a')
    assert g.memory[TERMINAL_PID]==2 and b'Exit to shell' not in row(6)
    point(32,34)

def preview():
    return bytes(g.memory[1,0x8080:0x80c0])

def art():
    files,_,errors=inspect(ram.read_bytes())
    assert not errors,errors
    return next(d for n,p,d in files.values() if n=='paint.gfx' and p==4)

def draw():
    # Drive all four quadrants from the joypad. Encode independently of the SDK.
    picture=[
        '     000000     ',
        '   0022222200   ',
        '  022222222220  ',
        ' 02222222222220 ',
        ' 02200222200220 ',
        '0222002222002220',
        '0222222222222220',
        '0222222222222220',
        '0220222222220220',
        '0122022222202210',
        '0112200000022110',
        ' 01122222222110 ',
        ' 01111222211110 ',
        '  011111111110  ',
        '   0011111100   ',
        '     000000     ']
    x=y=7
    expected=bytearray([255]*64)
    for color in range(3):
        if color:tap(g,'select')
        for j,line in enumerate(picture):
            for i in (range(16) if j%2==0 else reversed(range(16))):
                if line[i]!=str(color):continue
                for _ in range(abs(x-i)):tap(g,'left' if x>i else 'right')
                for _ in range(abs(y-j)):tap(g,'up' if y>j else 'down')
                x,y=i,j
                tap(g,'a')
                index=16*(2*(j//8)+i//8)+2*(j%8)
                for plane in (0,1):
                    if not color&(1<<plane):expected[index+plane]^=128>>(i%8)
    assert preview()==expected,(preview(),expected)
    return b'GBP1'+expected

with TemporaryDirectory() as td:
    path=Path(td)/'test.gbc'
    ram=Path(str(path)+'.ram')
    out=P/'docs/screenshots/0.7.4'
    out.mkdir(parents=True,exist_ok=True)
    for suffix in ('','-32k'):
        path.write_bytes((P/f'dist/gbunix-{_TV}{suffix}.gbc').read_bytes())
        ram.unlink(missing_ok=True)
        g=boot()
        try:
            font=bytes(g.memory[0,0x8000:0x9000])
            type_command(g,'desk')
            page(2,b'\x02Apps Places System')
            if not suffix:capture(g,out,'desk',lambda:True)
            pointer_tests()
            desktop=bytes(g.memory[1,0x8000:0x8480])
            tap(g,'a')
            page(3,b'PAINT')
            assert not g.memory[0xff40]&2
            assert preview()==bytes([255])*64
            expected=draw()
            if not suffix:capture(g,out,'paint',lambda:True)
            tap(g,'start');tap(g,'a')
            page(2,b'\x02Apps Places System')
            assert bytes(g.memory[1,0x8000:0x8480])==desktop
            # The Notes icon opens the graphical editor /usr/bin/notes (0.7.5).
            point(30,65);tap(g,'a')
            page(3,b'notes.txt')
            wait(g,lambda:row(14).startswith(b' A Keys'),'notes hint')
            assert row(0).startswith(b' notes.txt ') and not g.memory[0xff40]&2
            g.tick(30,False)
            # Nothing changed: B+Start closes at once, back to the same Desk.
            g.button_press('b');g.button_press('start');g.tick(12,False)
            g.button_release('b');g.button_release('start');g.tick(30,False)
            page(2,b'\x02Apps Places System')
            assert bytes(g.memory[1,0x8000:0x8480])==desktop
            point(30,97);tap(g,'a')
            text(3,b'GBTOP')
            g.button('b',60);g.tick(100,False)
            page(2,b'\x02Apps Places System')
            tap(g,'b')
            assert g.memory[TERMINAL_PID]==2
            point(124,6);tap(g,'a')
            point(90,53);tap(g,'a')
            text(1,b'G-Shell')
            assert not g.memory[0xff40]&2
            assert bytes(g.memory[0,0x8000:0x9000])==font
            type_command(g,'exit');g.tick(80,False)
        finally:g.stop(save=True)
        assert art()==expected
        g=boot()
        try:
            type_command(g,'paint')
            page(2,b'PAINT')
            assert preview()==expected[4:]
            tap(g,'b');assert preview()!=expected[4:]
            tap(g,'start');tap(g,'b')
            text(1,b'G-Shell')
            type_command(g,'exit');g.tick(80,False)
        finally:g.stop(save=True)
        assert art()==expected
        print('PASS Desk, Paint, Notes, Tasks, save, reboot and discard',suffix or '128k',flush=True)

    # A child that returns with its canvas still selected must not strand G-Shell.
    src=Path(td)/'leave.c'
    src.write_text('#include "gfx.h"\nint main(void){gb_gfx_show(1);gb_key();return 0;}\n')
    path.write_bytes((P/('dist/gbunix-'+_TV+'.gbc')).read_bytes())
    save=import_file(CPU().boot().sram,'leave',build(src,sys.argv[1] if len(sys.argv)>1 else 'sdcc'),parent=N+5)
    ram.write_bytes(import_file(save,'paint.gfx',b'GBP1short'))
    g=boot()
    try:
        type_command(g,'leave')
        wait(g,lambda:g.memory[0xff40]&8,'child canvas')
        g.tick(20,False);tap(g,'b')
        text(1,b'G-Shell')
        type_command(g,'paint');g.tick(80,False)
        assert shell_has(g,'Cannot open art')
        type_command(g,'exit');g.tick(80,False)
    finally:g.stop(save=True)
    assert art()==b'GBP1short'
    print('PASS implicit graphics teardown and malformed file preservation')

    # Recover from a foreground owner that never yields after switching maps.
    src.write_text('#include "gfx.h"\nint main(void){gb_gfx_show(1);for(;;){} }\n')
    ram.write_bytes(import_file(CPU().boot().sram,'spin',build(src,sys.argv[1] if len(sys.argv)>1 else 'sdcc'),parent=N+5))
    g=boot()
    try:
        type_command(g,'spin')
        wait(g,lambda:g.memory[0xff40]&8,'stuck graphics child')
        buttons=('a','b','select','start')
        for k in buttons:g.button_press(k)
        wait(g,lambda:shell_has(g,'User break'),'manual recovery',150)
        for k in buttons:g.button_release(k)
        g.tick(30,False)
        assert not g.memory[0xff40]&8 and not g.memory[0xff4f]&1
        assert not g.memory[TERMINAL_PID]
    finally:g.stop(save=True)
    assert not inspect(ram.read_bytes())[2]
    print('PASS graphics owner emergency break into text recovery')
