"""C-052: the G-Shell title bar follows cd, typed on the real joypad.

Under both cartridge profiles, title row 0 (20 cells) reads:
* at start, "G-Shell  " plus the directory pwd prints;
* after cd / then cd /etc: "G-Shell  /" then "G-Shell  /etc";
* a failed cd leaves the title (and the directory) unchanged;
* an 11-character directory fits exactly: "G-Shell  /home/abcde";
* longer ones are trimmed from the left behind "...", keeping the last
  8 characters: "G-Shell  ...e/abcdef", "G-Shell  ...abcdefgh";
* cd with no argument returns to /home and the title follows.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tools.capture_screenshots import tiles,type_command,wait,shell_has
from tools.version import VERSION
from kernel.state import CURRENT_PID,TERMINAL_PID,INIT_READY
from tests.test import sym

def title(g):
    return tiles(g)[:20]

def screen_rows(g):
    t=tiles(g)
    rows=[t[20*y:20*y+20].rstrip(b' ') for y in range(2,9)]
    while rows and not rows[-1]:rows.pop()
    return rows

def cells(text):
    assert len(text)<=20,text
    return text.encode().ljust(20,b' ')

for suffix in ('','-32k'):
    with TemporaryDirectory() as td:
        f=Path(td)/'title.gbc'
        f.write_bytes(Path('dist/gbunix-'+VERSION+suffix+'.gbc').read_bytes())
        g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
        g.set_emulation_speed(0)
        wait(g,lambda:shell_has(g,'G-Shell ready.') and g.memory[INIT_READY],'G-Shell')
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
            def after(cmd):
                rows=screen_rows(g)
                i=max(k for k,r in enumerate(rows) if r==b'> '+cmd.encode())
                return rows[i+1:]
            def expect(text):
                assert title(g)==cells(text),(text,title(g))

            command('pwd')
            start=after('pwd')[0].decode()
            expect('G-Shell  '+start)
            command('cd /')
            expect('G-Shell  /')
            command('cd /etc')
            expect('G-Shell  /etc')
            command('cd /nope')
            assert after('cd /nope')==[b'cd failed'],screen_rows(g)
            expect('G-Shell  /etc')
            command('cd /home')
            expect('G-Shell  /home')
            # 11 characters: exactly the 11 cells after the prefix.
            command('mkdir abcde')
            command('cd abcde')
            expect('G-Shell  /home/abcde')
            # 12 and 14 characters: trimmed from the left behind "...".
            command('cd /home')
            command('mkdir abcdef')
            command('cd abcdef')
            expect('G-Shell  ...e/abcdef')
            command('pwd')
            assert after('pwd')==[b'/home/abcdef'],screen_rows(g)   # pwd stays whole
            command('cd /home')
            command('mkdir abcdefgh')
            command('cd abcdefgh')
            expect('G-Shell  ...abcdefgh')
            command('cd')
            expect('G-Shell  /home')
        finally:g.stop(save=False)
        print('PASS: C-052 G-Shell title follows cd (start, /, /etc, failed cd, exact fit, left trim with ...)',suffix,flush=True)
