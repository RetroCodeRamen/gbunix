"""C-054b: pg reads standard input and several files, on the real joypad.

Under both cartridge profiles, from the G-Shell prompt:
* `cat doc | pg` shows the same pages as the file: Down, A, Left, A at
  `(END)` quits, status 0; `pg < doc` opens on the same first page;
* `pg` alone takes typed lines until B+Start, then pages them, and the
  B+Start that ended the input does not quit the pager;
* 2,048 bytes of piped input are paged; one byte more prints
  `Out of memory`, status 1, and the screen never opens;
* `pg one two`: the first file ends with `(END) more files`; B quits without
  opening the second; A opens it, and A at `(END)` quits, status 0;
* a missing file prints `Unable to open` and the other file is still shown,
  before or after it, status 2; a tab shows as one space;
* `ls -l /usr/bin | pg` still launches next to a background job.
The same pg.c built with scripted typed characters (another edition's
gb_key_char): Space pages, Enter moves one line, `b` pages back, an unknown
character is ignored even though its press was Down, `Q` quits.
"""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tools.capture_screenshots import tiles,type_command,wait,shell_has
from tools.save_tool import import_file,import_local_bin
from tools.version import VERSION
from kernel.state import CURRENT_PID,TERMINAL_PID,INIT_READY
from c_sdk.sdcc_build import build
from tests.test import sym

ROOT=Path(__file__).resolve().parents[1]
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'

LINES=['A%02d line'%i for i in range(1,43)]
DOC='\n'.join(LINES).encode()+b'\n'
FULL=b'0123456789abcde\n'*128
assert len(FULL)==2048
FULL_LINES=['0123456789abcde']*128

def expect(lines,top=0,end='(END)'):
    out=bytearray(b' '*360)
    for r,l in enumerate(lines[top:top+17]):out[20*r:20*r+len(l)]=l.encode()
    s='--More--' if len(lines)>top+17 else end
    out[340:340+len(s)]=bytes(ord(c)|0x80 for c in s)
    return bytes(out)

def pg_keys():
    """The shared pg.c with a scripted keyboard, as another edition builds it."""
    with TemporaryDirectory() as td:
        f=Path(td)/'pgkey.c'
        f.write_text('#include "gbunix.h"\n#undef gb_key_char\n'
                     'static const char script[]=" \\rbxQ";\nstatic unsigned char at;\n'
                     'static int typed(void){return script[at]?script[at++]:-1;}\n'
                     '#define gb_key_char() typed()\n'
                     '#include "%s"\n'%(ROOT/'c_sdk'/'sdcc'/'pg.c').as_posix())
        return build(f,compiler)

def screen_rows(g):
    t=tiles(g)
    rows=[t[20*y:20*y+20].rstrip(b' ') for y in range(2,9)]
    while rows and not rows[-1]:rows.pop()
    return rows

PGKEY=pg_keys()
for suffix in ('','-32k'):
    with TemporaryDirectory() as td:
        f=Path(td)/'pgin.gbc'
        f.write_bytes((ROOT/'dist'/('gbunix-'+VERSION+suffix+'.gbc')).read_bytes())
        ram=Path(str(f)+'.ram')
        def start():
            g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
            g.set_emulation_speed(0)
            wait(g,lambda:shell_has(g,'G-Shell ready.') and g.memory[INIT_READY],'G-Shell')
            return g
        g=start();g.stop(save=True)
        data=ram.read_bytes()
        for name,body in (('doc',DOC),('one',b'first\tfile\n'),('two',b'second file\n'),
                          ('full',FULL),('over',FULL+b'x')):
            data=import_file(data,name,body)
        ram.write_bytes(import_local_bin(data,'pgkey',PGKEY))
        g=start()
        state={'done':False,'child':False}
        polls=[]
        def poll(_):
            state['done' if g.memory[CURRENT_PID]==1 else 'child']=True
        addr=sym['stdin_poll'];g.hook_register(addr//16384,addr,poll,None)
        g.hook_register(sym['term_poll']//16384,sym['term_poll'],lambda _:polls.append(1),None)
        try:
            def command(cmd):
                g.tick(20,False)
                type_command(g,cmd)
                state['done']=False
                wait(g,lambda:state['done'],'return '+cmd,frames=9000)
                g.tick(20,False)
                assert g.memory[CURRENT_PID]==g.memory[TERMINAL_PID]==1
            def status(expected):
                command('status')
                assert screen_rows(g)[-1]==expected,(expected,screen_rows(g))
            def after(cmd):
                rows=screen_rows(g)
                i=max(k for k,r in enumerate(rows) if r==b'> '+cmd.encode())
                return rows[i+1:]
            def opened(cmd,screen):
                g.tick(20,False)
                type_command(g,cmd)
                wait(g,lambda:tiles(g)==screen,cmd+' first page',frames=9000)
            def ready(what):
                polls.clear()
                wait(g,lambda:bool(polls),'pg waiting for a key ('+what+')',frames=6000)
            def key(name,screen,what):
                ready(what)
                g.button(name,8);g.tick(30,False)
                wait(g,lambda:tiles(g)==screen,what,frames=6000)
            def quit(name):
                ready('quit')
                state['done']=False
                g.button(name,8)
                wait(g,lambda:state['done'],'pg quit to G-Shell',frames=6000)
                g.tick(20,False)
                assert g.memory[CURRENT_PID]==g.memory[TERMINAL_PID]==1
                assert tiles(g).startswith(b'G-Shell'),tiles(g)

            # A pipe and a redirect.
            opened('cat doc | pg',expect(LINES))
            key('down',expect(LINES,1),'pipe: Down one line')
            key('a',expect(LINES,18),'pipe: A next page')
            key('left',expect(LINES,1),'pipe: Left previous page')
            key('a',expect(LINES,18),'pipe: A again')
            key('a',expect(LINES,35),'pipe: last page')
            quit('a')
            status(b'0')
            opened('pg < doc',expect(LINES))
            quit('b')
            status(b'0')
            # Typed lines, ended by B+Start.
            g.tick(20,False)
            type_command(g,'pg')
            for line in ('typed one','two'):
                state['child']=False
                wait(g,lambda:state['child'],'pg reading typed input',frames=6000)
                g.tick(20,False)
                type_command(g,line)
            state['child']=False
            wait(g,lambda:state['child'],'pg reading more input',frames=6000)
            g.button_press('b');g.button_press('start');g.tick(8,False)
            g.button_release('b');g.button_release('start')
            typed=expect(['typed one','two'])
            wait(g,lambda:tiles(g)==typed,'typed input paged',frames=6000)
            g.tick(60,False)
            assert tiles(g)==typed,'the end-of-input chord must not quit pg'
            quit('b')
            status(b'0')
            # The stdin limit, exactly and one byte over.
            opened('cat full | pg',expect(FULL_LINES))
            quit('b')
            status(b'0')
            command('cat over | pg')
            assert after('cat over | pg')==[b'Out of memory'],screen_rows(g)
            status(b'1')
            # Several files.
            one=expect(['first file'],end='(END) more files')
            two=expect(['second file'])
            opened('pg one two',one)
            quit('b')
            status(b'0')
            opened('pg one two',one)
            key('a',two,'A opens the second file')
            quit('a')
            status(b'0')
            opened('pg nope two',two)
            quit('b')
            assert after('pg nope two')==[b'Unable to open'],screen_rows(g)
            status(b'2')
            opened('pg one nope',one)
            quit('a')
            assert after('pg one nope')==[b'Unable to open'],screen_rows(g)
            status(b'2')
            # Typed characters replace the button bits of their press (Down).
            opened('pgkey doc',expect(LINES))
            key('down',expect(LINES,17),'Space next page')
            key('down',expect(LINES,18),'Enter next line')
            key('down',expect(LINES,1),'b previous page')
            key('down',expect(LINES,1),'x ignored')
            quit('down')
            status(b'0')
            # Memory: G-Shell, sh, ls and pg beside a background job.
            command('topworker &')
            g.tick(20,False)
            type_command(g,'ls -l /usr/bin | pg')
            more=bytes(ord(c)|0x80 for c in '--More--')
            wait(g,lambda:tiles(g)[340:348]==more,'ls -l /usr/bin | pg beside a job',frames=9000)
            quit('b')
            status(b'0')
        finally:g.stop(save=False)
        print('PASS: C-054b pg pages a pipe, a redirect and typed lines (B+Start ends input, not pg), 2048 bytes of stdin'
              ' and Out of memory status 1 at 2049, several files, Unable to open status 2 with the others shown,'
              ' Space/Enter/b/Q typed keys, and ls -l | pg beside a background job',suffix or '128K',flush=True)
