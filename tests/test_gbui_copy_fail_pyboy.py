"""Real filecopy failure after partial staging; no destination or leaked blocks."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test import CPU,P
from kernel.state import TERMINAL_PID,STACK_FAULT
from tools.capture_screenshots import wait,tiles,tap,type_command,shell_has
from tools.save_tool import import_file,inspect,capacity
def row(g,n):
    a=0x9c00+32*n
    return bytes(g.memory[0,a:a+20])
def screen(g,pid,title):
    try:
        wait(g,lambda:g.memory[TERMINAL_PID]==pid and g.memory[0xff40]&8
             and row(g,0).strip().startswith(title),str(title))
    except AssertionError:
        print("screen diagnostic",pid,title,g.memory[TERMINAL_PID],g.memory[0xc681],hex(g.memory[0xff40]),row(g,0),xy(g),g.memory[STACK_FAULT],flush=True)
        raise
    g.tick(35,False)
    assert not g.memory[STACK_FAULT]
def xy(g):return g.memory[0xfe01]-8,g.memory[0xfe00]-16
def point(g,x,y):
    for axis,value in enumerate((x,y)):
        for _ in range(36):
            d=value-xy(g)[axis]
            if not d:break
            key=('left','right','up','down')[axis*2+(d>0)]
            n=min(abs(d),8);g.button(key,n);g.tick(n+4,False)
        assert xy(g)[axis]==value,(xy(g),x,y)
def click(g,x,y):
    point(g,x,y);tap(g,'a');g.tick(35,False)
def text(g,pid,marker):
    wait(g,lambda:g.memory[TERMINAL_PID]==pid and not g.memory[0xff40]&8 and marker in tiles(g),repr(marker))
    g.tick(30,False)
def submit(g,cmd):
    g.tick(30,False);type_command(g,cmd)
def modal(g,marker):
    wait(g,lambda: marker in row(g,7),repr(marker))
    g.tick(15,False)
    assert not g.memory[STACK_FAULT]
def ack(g):click(g,80,84)

with TemporaryDirectory() as td:
    td=Path(td)
    payload=bytes(range(256))*3
    for suffix in ('','-32k'):
        save=bytearray(CPU().boot().sram)
        if suffix:save=save[:32768];save[6]=49
        save=import_file(save,'source',payload)
        # Leave exactly one block: a partial stage must be written before failure.
        # Every filler is within the 65,520-byte file limit.
        remaining=capacity(save)-len(inspect(save)[1])-1
        i=0
        while remaining:
            blocks=min(remaining,120)
            save=import_file(save,'fill%d'%i,b'F'*(504*blocks))
            remaining-=blocks;i+=1
        before,used,errors=inspect(save)
        assert not errors and len(used)==capacity(save)-1
        f=td/('copyfail'+suffix+'.gbc')
        f.write_bytes((P/f'dist/gbunix-{_TV}{suffix}.gbc').read_bytes())
        ram=Path(str(f)+'.ram');ram.write_bytes(save)
        g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False);g.set_emulation_speed(0)
        try:
            wait(g,lambda:shell_has(g,'G-Shell ready.'),'shell')
            submit(g,'filecopy /home/source')
            text(g,2,b'Copy to: /path')
            type_command(g,'/home/dst')
            screen(g,2,b'Copy file')
            modal(g,b'Create new file?');click(g,40,84)
            modal(g,b'Copy refused');ack(g)
            text(g,1,b'G-Shell')
            assert not g.memory[STACK_FAULT]
        finally:g.stop(save=True)
        after,allocated,errors=inspect(ram.read_bytes())
        assert not errors,errors
        assert before==after and used==allocated,(before.keys(),after.keys(),len(used),len(allocated))
        assert not any(n in ('dst','.gbcopy') for n,p,d in after.values())
        print('PASS partial staging on nearly full SRAM: source intact, no destination, no leaked block',suffix or '128k',flush=True)
