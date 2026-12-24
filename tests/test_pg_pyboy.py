"""C-054: the shared pager pg, typed and paged on the real joypad.

Under both cartridge profiles, `pg doc` from the G-Shell prompt:
* shows the first 17 screen lines and `--More--` in reverse video on row 17,
  exactly as the screen model below: a 20-character line is one screen
  line, a 30-character line wraps into two, a 0x01 byte shows as '.', an
  empty line stays empty, and a last line without a line feed is shown;
* Down moves one line, Up moves back and stops at the top, A and Right go a
  page forward, Left a page back (and stops at the top), Down at `(END)`
  does nothing, A at `(END)` quits with status 0 and returns to G-Shell;
* B quits from the middle of the file, status 0;
* an empty file shows a blank page and `(END)`;
* `pg nope` prints `open failed`, `pg` alone prints `pg FILE`, both
  status 2, and the screen never opens.
The same pg.c built with gb_console_size = 12 columns x 10 rows (a
stand-in for another console size, as the PC builds it) wraps at 12 and
puts the status on row 9, so pg follows the console size query.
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

SOURCE=[b'A01 short',
        b'A02 '+b'x'*16,          # exactly 20 characters: one screen line
        b'A03 '+b'y'*26,          # 30 characters: wraps into two
        b'A04 dot\x01here',       # non-printable byte shows as '.'
        b'']                      # empty line
SOURCE+=[b'A%02d line'%i for i in range(6,43)]
DOC=b'\n'.join(SOURCE)            # no final line feed
assert len(DOC)<1000

def model(data,cols):
    """Screen lines: wrap at cols, line feed ends a line, dots for bytes
    outside 32..126, a final partial line counts."""
    lines=[];cur='';col=0
    for b in data:
        if b!=10 and col==cols:lines.append(cur);cur='';col=0
        if b==10:lines.append(cur);cur='';col=0;continue
        cur+=chr(b) if 32<=b<=126 else '.';col+=1
    if col:lines.append(cur)
    return lines

def expect(lines,top,rows=18):
    text=rows-1
    out=bytearray(b' '*360)
    for r,l in enumerate(lines[top:top+text]):out[20*r:20*r+len(l)]=l.encode('latin-1')
    s='--More--' if len(lines)>top+text else '(END)'
    out[20*text:20*text+len(s)]=bytes(ord(c)|0x80 for c in s)
    return bytes(out)

LINES=model(DOC,20)
assert len(LINES)==43 and LINES[1]=='A02 '+'x'*16 and LINES[2]=='A03 '+'y'*16 and LINES[3]=='y'*10
assert LINES[4]=='A04 dot.here' and LINES[5]=='' and LINES[-1]=='A42 line'
SMALL=model(DOC,12)

def pg_small():
    """The shared pg.c with another console size, as another edition builds it."""
    with TemporaryDirectory() as td:
        f=Path(td)/'pg12.c'
        f.write_text('#include "gbunix.h"\n#undef gb_console_size\n'
                     '#define gb_console_size(what) ((what)==GB_CONSOLE_COLS?12u:(what)==GB_CONSOLE_ROWS?10u:32u)\n'
                     '#include "%s"\n'%(ROOT/'c_sdk'/'sdcc'/'pg.c').as_posix())
        return build(f,compiler)

def screen_rows(g):
    t=tiles(g)
    rows=[t[20*y:20*y+20].rstrip(b' ') for y in range(2,9)]
    while rows and not rows[-1]:rows.pop()
    return rows

PG12=pg_small()
for suffix in ('','-32k'):
    with TemporaryDirectory() as td:
        f=Path(td)/'pg.gbc'
        f.write_bytes((ROOT/'dist'/('gbunix-'+VERSION+suffix+'.gbc')).read_bytes())
        ram=Path(str(f)+'.ram')
        def start():
            g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
            g.set_emulation_speed(0)
            wait(g,lambda:shell_has(g,'G-Shell ready.') and g.memory[INIT_READY],'G-Shell')
            return g
        g=start();g.stop(save=True)
        data=import_file(ram.read_bytes(),'doc',DOC)
        data=import_file(data,'empty',b'')
        ram.write_bytes(import_local_bin(data,'pg12',PG12))
        g=start()
        state={'done':False}
        polls=[]
        def poll(_):
            if g.memory[CURRENT_PID]==1:state['done']=True
        addr=sym['stdin_poll'];g.hook_register(addr//16384,addr,poll,None)
        g.hook_register(sym['term_poll']//16384,sym['term_poll'],lambda _:polls.append(1),None)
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
            def opened(cmd,screen):
                g.tick(20,False)
                type_command(g,cmd)
                wait(g,lambda:tiles(g)==screen,cmd+' first page',frames=6000)
            def key(name,screen,what):
                """Press at pg's own key wait; then the screen must match."""
                polls.clear()
                wait(g,lambda:bool(polls),'pg waiting for a key ('+what+')',frames=6000)
                g.button(name,8);g.tick(30,False)
                wait(g,lambda:tiles(g)==screen,what,frames=6000)
            def quit(name):
                polls.clear()
                wait(g,lambda:bool(polls),'pg waiting for the quit key',frames=6000)
                state['done']=False
                g.button(name,8)
                wait(g,lambda:state['done'],'pg quit to G-Shell',frames=6000)
                g.tick(20,False)
                assert g.memory[CURRENT_PID]==g.memory[TERMINAL_PID]==1
                assert tiles(g).startswith(b'G-Shell'),tiles(g)

            # Page through the whole file.
            opened('pg doc',expect(LINES,0))
            key('down',expect(LINES,1),'Down one line')
            key('up',expect(LINES,0),'Up one line')
            key('up',expect(LINES,0),'Up stops at the top')
            key('a',expect(LINES,17),'A next page')
            key('left',expect(LINES,0),'Left previous page')
            key('left',expect(LINES,0),'Left stops at the top')
            key('right',expect(LINES,17),'Right next page')
            key('a',expect(LINES,34),'A last page')
            assert tiles(g)[340:345]==bytes(ord(c)|0x80 for c in '(END)'),tiles(g)[340:360]
            key('down',expect(LINES,34),'Down at the end does nothing')
            quit('a')
            status(b'0')
            # B quits from the middle.
            opened('pg doc',expect(LINES,0))
            key('down',expect(LINES,1),'Down one line')
            quit('b')
            status(b'0')
            # Empty file: blank page, (END).
            opened('pg empty',expect([],0))
            quit('b')
            status(b'0')
            # Refused before the screen opens.
            command('pg nope')
            assert after('pg nope')==[b'open failed'],screen_rows(g)
            status(b'2')
            command('pg')
            assert after('pg')==[b'pg FILE'],screen_rows(g)
            status(b'2')
            # Another console size: 12 columns, status on row 9.
            opened('pg12 doc',expect(SMALL,0,rows=10))
            key('a',expect(SMALL,9,rows=10),'pg12 next page')
            quit('b')
            status(b'0')
        finally:g.stop(save=False)
        print('PASS: C-054 pg pages a file (wrap at 20, exact-width line, dot, empty line, no final line feed),'
              ' Down/Up/A/Right/Left, (END), A and B quit status 0, empty file, open failed and pg FILE status 2,'
              ' 12x10 console build follows gb_console_size',suffix or '128K',flush=True)
