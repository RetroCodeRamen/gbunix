"""C-053: ls lists names in columns, typed on the real joypad.

Under both cartridge profiles:
* `ls d` at the G-Shell prompt (apple, b/, cherry, d: one row would be
  exactly 20 cells, which is refused) shows 2 rows x 2 columns filled top
  to bottom, equal to the layout model applied to the `ls -l d` names, every
  line shorter than 20 cells;
* `ls -l d` on screen, and `ls / > FILE`, keep one name per line (the old
  bytes); the redirected default equals `ls -l /` byte for byte;
* `ls / | cat > FILE` and `ls /usr/bin | cat > FILE` give the 20-column
  layout (a pipe is not told from the console); / uses several columns;
* the same ls.c built with gb_console_size(GB_CONSOLE_COLS) = 80 (the PC
  width) gives the 80-column layout for /usr/bin and one row for /;
* an empty folder prints (empty), status 0; a missing path prints ls
  failed, status 2;
* ls is no longer a G-Shell built-in: with /usr/bin/ls removed the name is
  Command not found; restore brings the columns back.
"""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tools.capture_screenshots import tiles,type_command,wait,shell_has
from tools.save_tool import import_local_bin,inspect
from tools.version import VERSION
from kernel.state import CURRENT_PID,TERMINAL_PID,INIT_READY
from c_sdk.sdcc_build import build
from tests.test import sym

ROOT=Path(__file__).resolve().parents[1]
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'

def layout(names,w):
    """Reference model: fewest rows whose lines (columns padded to the
    longest name + 2, the last one unpadded) are shorter than w."""
    n=len(names);L=[len(x) for x in names]
    for rows in range(1,n+1):
        cols=-(-n//rows)
        wid=[max(L[c*rows:(c+1)*rows])+2 for c in range(cols)]
        if sum(wid)-2<w:break
    out=[]
    for r in range(rows):
        line='';i=r;c=0
        while i<n:
            line+=names[i]
            if i+rows<n:line+=' '*(wid[c]-L[i])
            i+=rows;c+=1
        out.append(line)
    return out

def check_layout(lines,w,label):
    for x in lines:
        assert len(x)<w and x==x.rstrip(' '),(label,x)

def ls80():
    """The shared ls.c with the PC console width, as the PC builds it."""
    with TemporaryDirectory() as td:
        f=Path(td)/'ls80.c'
        f.write_text('#include "gbunix.h"\n#undef gb_console_size\n'
                     '#define gb_console_size(what) 80u\n'
                     '#include "%s"\n'%(ROOT/'c_sdk'/'sdcc'/'ls.c').as_posix())
        return build(f,compiler)

def screen_rows(g):
    t=tiles(g)
    rows=[t[20*y:20*y+20].rstrip(b' ') for y in range(2,9)]
    while rows and not rows[-1]:rows.pop()
    return rows

LS80=ls80()
for suffix in ('','-32k'):
    with TemporaryDirectory() as td:
        f=Path(td)/'ls.gbc'
        f.write_bytes((ROOT/'dist'/('gbunix-'+VERSION+suffix+'.gbc')).read_bytes())
        ram=Path(str(f)+'.ram')
        def start():
            g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
            g.set_emulation_speed(0)
            wait(g,lambda:shell_has(g,'G-Shell ready.') and g.memory[INIT_READY],'G-Shell')
            return g
        g=start();g.stop(save=True)
        ram.write_bytes(import_local_bin(ram.read_bytes(),'ls80',LS80))
        g=start()
        state={'done':False}
        def poll(_):
            if g.memory[CURRENT_PID]==1:state['done']=True
        addr=sym['stdin_poll'];g.hook_register(addr//16384,addr,poll,None)
        try:
            def command(cmd,frames=20000):
                g.tick(20,False)
                type_command(g,cmd)
                state['done']=False
                wait(g,lambda:state['done'],'return '+cmd,frames=frames)
                g.tick(20,False)
                assert g.memory[CURRENT_PID]==g.memory[TERMINAL_PID]==1
            def after(cmd):
                rows=screen_rows(g)
                i=max(k for k,r in enumerate(rows) if r==b'> '+cmd.encode())
                return rows[i+1:]
            def status(expected):
                command('status')
                assert screen_rows(g)[-1]==expected,(expected,screen_rows(g))
            def shown(cmd):
                command(cmd)
                return [r.decode() for r in after(cmd)]

            # Files for the byte checks (read from SRAM at the end).
            command('ls -l / >l1');command('ls / >r1')
            command('ls /|cat >p1')
            command('ls -l /usr/bin >l2')
            command('ls /usr/bin|cat >p20')
            command('ls80 /usr/bin|cat >p80')
            command('ls80 /|cat >q80')
            # Screen: a small folder, columns at 20, one per line with -l.
            command('mkdir d');command('mkdir d/b')
            for name in ('apple','cherry','d'):command('echo 1 >d/'+name)
            names=shown('ls -l d')
            assert sorted(names)==['apple','b/','cherry','d'],names   # '/' marks the folder
            # One row would be exactly 20 cells, which must not be used.
            assert sum(map(len,names))+2*3==20
            cols=shown('ls d')
            assert cols==layout(names,20),(cols,layout(names,20))
            assert len(cols)==2 and all(len(r.split())==2 for r in cols),cols   # 2 rows x 2 columns
            check_layout(cols,20,'ls d')
            status(b'0')
            # Empty folder and missing path.
            command('mkdir e')
            assert shown('ls e')==['(empty)'],screen_rows(g)
            status(b'0')
            assert shown('ls -l e')==[],screen_rows(g)
            assert shown('ls nope')==['ls failed'],screen_rows(g)
            status(b'2')
            # Not a built-in any more: no /usr/bin/ls, no ls.
            command('rm /usr/bin/ls')
            assert shown('ls d')==['Command not found'],screen_rows(g)
            command('restore /usr/bin/ls')
            assert shown('ls d')==cols,screen_rows(g)
        finally:g.stop(save=True)
        files={name:data for name,parent,data in inspect(ram.read_bytes())[0].values() if parent==4}
        l1,l2=files['l1'].decode(),files['l2'].decode()
        roots=l1.split('\n')[:-1]
        assert l1.endswith('\n') and 'home/' in roots and 'usr/' in roots,l1
        assert files['r1']==files['l1'],(files['r1'],files['l1'])
        p1=files['p1'].decode().split('\n')
        assert p1[-1]=='' and p1[:-1]==layout(roots,20),(p1,layout(roots,20))
        check_layout(p1[:-1],20,'p1')
        assert ' ' not in l1+l2,(l1,l2)
        bins=l2.split('\n')[:-1]
        assert 40<len(bins)<=128 and 'ls' in bins and 'cat' in bins,bins
        p20=files['p20'].decode().split('\n')
        assert p20[-1]=='' and p20[:-1]==layout(bins,20),(p20,layout(bins,20))
        check_layout(p20[:-1],20,'p20')
        # Two 9-letter names would need a full 20-cell line, which the
        # console wraps (a blank row), so /usr/bin may be one column at 20;
        # / has short names and must use several columns.
        assert len(p1)-1<len(roots),(p1,roots)
        p80=files['p80'].decode().split('\n')
        assert p80[-1]=='' and p80[:-1]==layout(bins,80),(p80,layout(bins,80))
        check_layout(p80[:-1],80,'p80')
        assert len(p80)<len(p20) and max(map(len,p80))>=60,(len(p80),len(p20))
        q80=files['q80'].decode()
        assert q80==layout(roots,80)[0]+'\n' and len(layout(roots,80))==1,q80
        print('PASS: C-053 ls columns at 20 (screen, pipe) and 80 (PC width build), ls -l and redirect one per line,'
              ' (empty), ls failed, no built-in fallback, restore',suffix or '128K',flush=True)
