"""Real joypad, LCD, cold battery reload and foreground teardown on both ROMs."""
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
    out=P/'docs/screenshots/0.7.0'
    out.mkdir(parents=True,exist_ok=True)
    for suffix in ('','-32k'):
        path.write_bytes((P/f'dist/gbunix-0.7.0{suffix}.gbc').read_bytes())
        ram.unlink(missing_ok=True)
        g=boot()
        try:
            font=bytes(g.memory[0,0x8000:0x9000])
            type_command(g,'desk')
            page(2,b'GB/UNIX')
            if not suffix:capture(g,out,'desk',lambda:True)
            desktop=bytes(g.memory[1,0x8000:0x8500])
            tap(g,'a')
            page(3,b'PAINT')
            assert preview()==bytes([255])*64
            expected=draw()
            if not suffix:capture(g,out,'paint',lambda:True)
            tap(g,'start');tap(g,'a')
            page(2,b'GB/UNIX')
            assert bytes(g.memory[1,0x8000:0x8500])==desktop
            tap(g,'right');tap(g,'a')
            text(3,b'GB/UNIX EDIT')
            tap(g,'a');tap(g,'start')
            page(2,b'GB/UNIX')
            tap(g,'right');tap(g,'a')
            text(3,b'GBTOP')
            g.button('b',60);g.tick(100,False)
            page(2,b'GB/UNIX')
            tap(g,'b')
            text(1,b'G-Shell')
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
    path.write_bytes((P/'dist/gbunix-0.7.0.gbc').read_bytes())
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
