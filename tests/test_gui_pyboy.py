"""Real native file picker, child lifecycle, controls and both CGB save profiles."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from pyboy import PyBoy
from c_sdk.sdcc_build import build
from tests.test import CPU,P
from kernel.state import TERMINAL_PID,STACK_FAULT
from tools.capture_screenshots import wait,tiles,tap,type_command,shell_has,capture
from tools.save_tool import import_file,inspect
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
probe=r'''
#include "ui.h"
#include <string.h>
static char chosen[38]="unchanged";
int main(void){
    int k;
    if(ui_start())return 1;
    if(ui_label(18,0,1,"x",0)!=-1 || ui_label(0,19,2,"x",0)!=-1 ||
       ui_label(0,0,0,"x",0)!=-1 || ui_label(0,0,1,"x",8)!=-1)return 2;
    if(ui_label(0,0,20,"01234567890123456789",1)||
       ui_label(0,3,4,"abcdefgh",2)||ui_label(1,0,20,"Picker probe",1))return 3;
    do{k=ui_poll();}while(k>=0&&!(k&GB_POINTER_PRIMARY));
    ui_end();
    if(k<0 || ui_pick("relative",chosen)!=-1||strcmp(chosen,"unchanged"))return 4;
    if(ui_pick("/home",chosen)||strcmp(chosen,"/home/note.txt"))return 5;
    if(ui_pick("/rom",chosen)!=1||strcmp(chosen,"/home/note.txt"))return 6;
    gb_puts("Picker client OK");return 0;
}
'''
runner=r'''
#include "gbunix.h"
int main(void){
    const char *msg="Run probe OK";unsigned i=0;
    gb_clear();while(*msg)gb_cell(0,i++,*msg++);gb_refresh();
    gb_key();return 0;
}
'''
def row(g,n):
    a=0x9c00+32*n
    return bytes(g.memory[0,a:a+20])
def screen(g,pid,title):
    wait(g,lambda:g.memory[TERMINAL_PID]==pid and g.memory[0xff40]&8
         and row(g,0).strip().startswith(title),str(title))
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
def choose(g,name):
    for _ in range(28):
        for i in range(4,13):
            if row(g,i).strip()==name:
                click(g,20,8*i+4)
                assert row(g,14).strip()==name
                return
        assert row(g,13)[13:].strip()==b'Next >',(name,row(g,13))
        assert (g.memory[1,0x9c00+32*13+13]&7)==2,(name,row(g,13))
        click(g,136,108)
    raise AssertionError(name)
def open_selected(g):click(g,38,124)
def go(g,name):choose(g,name);open_selected(g)
def close(g):click(g,137,4)
def path(g,name):assert row(g,2).strip()==name,(row(g,2),name)
def text(g,pid,marker):
    wait(g,lambda:g.memory[TERMINAL_PID]==pid and not g.memory[0xff40]&8 and marker in tiles(g),repr(marker))
    g.tick(30,False)
def submit(g,cmd):
    g.tick(30,False);type_command(g,cmd)
(P/'docs/screenshots/0.7.4').mkdir(parents=True,exist_ok=True)
with TemporaryDirectory() as td:
    td=Path(td);p=td/'pickprobe.c';p.write_text(probe)
    app=build(p,compiler)
    p=td/'runprobe.c';p.write_text(runner);run=build(p,compiler)
    c=CPU().boot()
    for cmd in ('mkdir abcdefghijk','cd abcdefghijk','mkdir abcdefghijk','cd abcdefghijk','mkdir abcdefghijk','cd /home'):
        assert 'Invalid' not in c.command(cmd),cmd
    s=c.sram
    for name,data in [('note.txt',b'hello\nworld'),('binary',b'\x00\xff'),('runprobe',run),('badapp',b'GBX\x04\xff\xff\x00\x01'),('pickprobe',app)]+[(f'z{i:02}',b'x') for i in range(12)]:
        s=import_file(s,name,data)
    assert not inspect(s)[2]
    for suffix in ('','-32k'):
        f=td/('gui'+suffix+'.gbc');f.write_bytes((P/f'dist/gbunix-{_TV}{suffix}.gbc').read_bytes())
        ram=Path(str(f)+'.ram');save=bytearray(s[:32768] if suffix else s)
        if suffix:save[6]=49
        assert not inspect(save)[2];ram.write_bytes(save)
        g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False);g.set_emulation_speed(0)
        try:
            wait(g,lambda:shell_has(g,'G-Shell ready.'),'shell')
            submit(g,'desk');screen(g,2,b'\x02Apps Places System')
            click(g,64,4);click(g,66,20);screen(g,3,b'Files');path(g,b'/home')
            if not suffix:capture(g,P/'docs/screenshots/0.7.4','files',lambda:True)
            choose(g,b'note.txt')
            # Hold A while moving to Open; no new action until release/repress.
            g.button_press('a');g.tick(15,False)
            point(g,38,124);assert g.memory[TERMINAL_PID]==3
            g.button_release('a');g.tick(10,False);tap(g,'a')
            screen(g,4,b'File preview');assert b'hello' in row(g,3) and b'world' in row(g,4)
            if not suffix:capture(g,P/'docs/screenshots/0.7.4','file-preview',lambda:True)
            click(g,35,124);text(g,4,b'GB/UNIX EDIT')
            tap(g,'a');tap(g,'start');screen(g,3,b'Files');path(g,b'/home')
            go(g,b'binary');screen(g,4,b'File preview')
            assert row(g,3).startswith(b'..') and (g.memory[1,0x9c00+32*15]&7)==0
            click(g,35,124);assert g.memory[TERMINAL_PID]==4
            tap(g,'b');screen(g,3,b'Files')
            go(g,b'runprobe');screen(g,4,b'File preview');assert b'GBX executable' in row(g,2)
            click(g,35,124);text(g,4,b'Run probe OK')
            tap(g,'b');screen(g,3,b'Files')
            go(g,b'badapp');screen(g,4,b'File preview');click(g,35,124)
            screen(g,3,b'Files');assert b'Unable to open' in row(g,7)
            click(g,80,84);screen(g,3,b'Files')
            # Paginate and return, then navigate the read-only factory view.
            choose(g,b'z11');click(g,20,108);assert b'z11' not in b''.join(row(g,j) for j in range(4,13))
            click(g,132,12);path(g,b'/');go(g,b'rom/');path(g,b'/rom')
            go(g,b'boot/');path(g,b'/rom/boot');go(g,b'version');screen(g,4,b'File preview')
            assert _TB.encode() in row(g,3) and (g.memory[1,0x9c00+32*15]&7)==0
            tap(g,'b');screen(g,3,b'Files');path(g,b'/rom/boot')
            close(g);screen(g,2,b'\x02Apps Places System')
            tap(g,'b');assert g.memory[TERMINAL_PID]==2
            click(g,124,4);click(g,90,52);text(g,1,b'G-Shell')
            # Long path must not overrun the 38-byte returned path.
            submit(g,'files /home/abcdefghijk/abcdefghijk');screen(g,2,b'Files')
            go(g,b'abcdefghijk/');assert b'Path too long' in row(g,16)
            close(g);text(g,1,b'G-Shell')
            submit(g,'/home/pickprobe');screen(g,2,b'012abcd7890123456789')
            assert row(g,0)==b'012abcd7890123456789'
            tap(g,'a');screen(g,2,b'Files');go(g,b'note.txt')
            screen(g,2,b'Files');path(g,b'/rom');close(g)
            wait(g,lambda:shell_has(g,'Picker client OK'),'independent picker return')
            assert not g.memory[0xff40]&8 and not g.memory[0xff40]&2
            assert not g.memory[STACK_FAULT]
        finally:g.stop(save=True)
        files,_,errors=inspect(ram.read_bytes());assert not errors,errors
        assert next(data for name,parent,data in files.values() if name=='note.txt' and parent==4)==b'ahello\nworld'
        assert next(data for name,parent,data in files.values() if name=='binary')==b'\x00\xff'
        print('PASS native Files: nested navigation, paging, held click, editor and executable launches at four slots, failed launch notice, read-only factory view, long path, independent picker controls/cancel and saved edit',suffix or '128k',flush=True)
