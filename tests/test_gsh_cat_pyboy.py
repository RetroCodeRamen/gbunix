"""C-041: G-Shell cat shows the whole file, typed on the real joypad.

Under both cartridge profiles:
* a 620-byte file (longer than the old 608-byte cut) shows its last line and
  no Output limit; B+Up scrollback reaches its first line;
* a short file prints as before (non-printable byte as a dot), status 0;
* a missing file prints open failed, status 2;
* a 700-byte file shows its last line through /usr/bin/cat;
* with /usr/bin/cat removed, the recovery built-in still shows the short and
  620-byte files whole, cuts the 700-byte file at the console size
  (20 x 32 = 640 bytes) with Output limit, and still prints open failed;
  restore brings the full program back.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tools.capture_screenshots import tiles,type_command,wait,shell_has
from tools.save_tool import import_file
from tools.version import VERSION
from kernel.state import CURRENT_PID,TERMINAL_PID,INIT_READY
from tests.test import sym

def body(tag,count,dot_first=False):
    rows=[]
    for i in range(1,count+1):
        row='%s%02d abcdefghijklmno'%(tag,i)        # 19 characters, one row
        if dot_first and i==1:row=row[:6]+'\x01'+row[7:]
        rows.append(row+'\n')
    return ''.join(rows).encode('latin-1')

LONG=body('L',31,dot_first=True)    # 620 bytes: > 608, <= 640
BIG=body('B',35)                    # 700 bytes: > 640
SHORT=b'hi\x01there\n'
assert len(LONG)==620 and len(BIG)==700

def ring(g):
    return bytes(g.memory[0xc400:0xc680])

def chord(g,a,b):
    g.button_press(a);g.button_press(b);g.tick(8,False)
    g.button_release(a);g.button_release(b);g.tick(20,False)

def screen_rows(g):
    """Visible output rows 2-8, without the empty cursor rows at the tail."""
    t=tiles(g)
    rows=[t[20*y:20*y+20].rstrip(b' ') for y in range(2,9)]
    while rows and not rows[-1]:rows.pop()
    return rows

for suffix in ('','-32k'):
    with TemporaryDirectory() as td:
        f=Path(td)/'cat.gbc'
        f.write_bytes(Path('dist/gbunix-'+VERSION+suffix+'.gbc').read_bytes())
        ram=Path(str(f)+'.ram')
        def start():
            g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
            g.set_emulation_speed(0)
            wait(g,lambda:shell_has(g,'G-Shell ready.') and g.memory[INIT_READY],'G-Shell')
            return g
        g=start();g.stop(save=True)
        data=import_file(ram.read_bytes(),'long',LONG)
        data=import_file(data,'big',BIG)
        ram.write_bytes(import_file(data,'short',SHORT))
        g=start()
        state={'done':False}
        def poll(_):
            if g.memory[CURRENT_PID]==1:state['done']=True
        addr=sym['stdin_poll'];g.hook_register(addr//16384,addr,poll,None)
        try:
            def command(cmd):
                g.tick(20,False)
                type_command(g,cmd)
                state['done']=False
                wait(g,lambda:state['done'],'return '+cmd,frames=6000)
                g.tick(20,False)
                assert g.memory[CURRENT_PID]==g.memory[TERMINAL_PID]==1
            def status(expected):
                command('status')
                assert screen_rows(g)[-1]==expected,(expected,screen_rows(g))
            def after(cmd):
                rows=screen_rows(g)
                i=max(k for k,r in enumerate(rows) if r==b'> '+cmd.encode())
                return rows[i+1:]

            for mode in ('program','fallback'):
                # Short file: unchanged output, dot for the 0x01 byte.
                command('cat short')
                assert after('cat short')[:1]==[b'hi.there'],(mode,screen_rows(g))
                assert not shell_has(g,'Output limit'),mode
                status(b'0')
                # Missing file.
                command('cat nope')
                assert after('cat nope')==[b'open failed'],(mode,screen_rows(g))
                status(b'2')
                # 620 bytes: whole file, last line on screen, no cut.
                command('cat long')
                assert shell_has(g,'L31 abcdefghijklmno'),(mode,screen_rows(g))
                assert not shell_has(g,'Output limit'),(mode,screen_rows(g))
                assert b'L01 ab.defghijklmno' in ring(g),mode     # console kept the start
                # Scroll back to the start with B+Up, then return to the tail
                # (before more output: the 32-row ring then evicts L01, C-032b).
                for _ in range(40):
                    if shell_has(g,'L01 ab.defghijklmno'):break
                    chord(g,'b','up')
                assert shell_has(g,'L01 ab.defghijklmno'),(mode,'scrollback',screen_rows(g))
                for _ in range(40):chord(g,'b','down')
                status(b'0')
                # 700 bytes.
                command('cat big')
                if mode=='program':
                    assert shell_has(g,'B35 abcdefghijklmno'),screen_rows(g)
                    assert not shell_has(g,'Output limit'),screen_rows(g)
                    command('rm /usr/bin/cat')
                    assert after('rm /usr/bin/cat')==[],screen_rows(g)
                else:
                    rows=screen_rows(g)
                    assert rows[-1]==b'Output limit',rows
                    assert b'B32 abcdefghijklmno' in rows and not shell_has(g,'B33'),rows
                    command('restore /usr/bin/cat')
                    command('cat big')
                    assert shell_has(g,'B35 abcdefghijklmno') and not shell_has(g,'Output limit'),screen_rows(g)
        finally:g.stop(save=False)
        print('PASS: C-041 G-Shell cat whole file (620 and 700 bytes, last line, scrollback start), short file and open failed unchanged, recovery fallback cut at console size 640 bytes, restore',suffix,flush=True)
