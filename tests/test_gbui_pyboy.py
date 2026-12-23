"""GBUI real native controls, modal lifecycle, file operations and saved CWD."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from pyboy import PyBoy
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
from tests.test import CPU,P
from kernel.state import TERMINAL_PID,STACK_FAULT
from tools.capture_screenshots import wait,tiles,tap,type_command,shell_has,capture
from tools.save_tool import import_file,inspect,record,N
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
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
# This is a real native client exercising saved CWD, not a mock state test.
parent_src=r'''
#include "gbunix.h"
#include "process.h"
#include <unistd.h>
int main(void){
    int p;
    if(chdir("/home/locked"))return 1;
    p=spawn_fg("/home/rdchild","");
    if(p<0||waitpid(p))return 2;
    if(gb_raw_resolve("/home/locked")<0||gb_raw_resolve("/home/free")>=0)return 3;
    if(chdir("/home"))return 4;
    gb_puts("CWD guard OK");return 0;
}
'''
child_src=r'''
#include "gbunix.h"
#include "process.h"
#include <unistd.h>
int main(void){
    if(chdir("/home")||gb_rmdir("/home/locked")==0)return 1;
    if(gb_rmdir("/home/free")||getpid()<1)return 2;
    return 0;
}
'''
def modal(g,marker):
    wait(g,lambda: marker in row(g,7),repr(marker))
    g.tick(15,False)
    assert not g.memory[STACK_FAULT]
def ack(g):click(g,80,84)
def tools(g):
    click(g,24,140);screen(g,4,b'File tools')
def prompt(g,title,value):
    text(g,4,title);type_command(g,value)
    g.tick(30,False)
def action(g,r):click(g,76,r*8+4)
def done(g,marker=b'Saved'):
    modal(g,marker);ack(g);screen(g,3,b'Files')
def contains(g,name):
    return any(row(g,i).strip()==name for i in range(4,13))
def to_copy(g,filename):
    choose(g,filename);tools(g);action(g,13)
    text(g,4,b'Copy to: /path')
(P/'docs/screenshots/0.7.4').mkdir(parents=True,exist_ok=True)
with TemporaryDirectory() as td:
    td=Path(td)
    p=td/'rdchild.c';p.write_text(child_src);child=build(p,compiler)
    p=td/'rdparent.c';p.write_text(parent_src);parent=pack_leader(build(p,compiler))
    c=CPU().boot()
    for name in ('locked','free'):
        assert c.command('mkdir '+name)=='Saved.'
    original=b'GBP1'+bytes([255])*64
    payload=bytes(range(256))*3
    s=c.sram
    for name,data in [('source.bin',payload),('art.gfx',original),('.gbcopy',b'keeper'),('rdchild',child),('rdparent',parent)]:
        s=import_file(s,name,data)
    for suffix in ('','-32k'):
        f=td/('gbui'+suffix+'.gbc');f.write_bytes((P/f'dist/gbunix-{_TV}{suffix}.gbc').read_bytes())
        ram=Path(str(f)+'.ram');save=bytearray(s[:32768] if suffix else s)
        if suffix:save[6]=49
        assert not inspect(save)[2];ram.write_bytes(save)
        g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False);g.set_emulation_speed(0)
        try:
            wait(g,lambda:shell_has(g,'G-Shell ready.'),'shell')
            submit(g,'/home/rdparent')
            wait(g,lambda:shell_has(g,'CWD guard OK'),'real blocked parent CWD guard')
            submit(g,'desk');screen(g,2,b'\x02Apps Places System')
            click(g,64,4);click(g,66,20);screen(g,3,b'Files');path(g,b'/home')
            tools(g);action(g,5);prompt(g,b'Name (11 max)','new.txt');done(g)
            assert contains(g,b'new.txt')
            tools(g);action(g,7);prompt(g,b'Name (11 max)','temp');done(g)
            choose(g,b'temp/');tools(g);action(g,11);modal(g,b'Remove empty dir?')
            if not suffix:capture(g,P/'docs/screenshots/0.7.4','file-tools-modal',lambda:True)
            # Out-of-modal close click is consumed; B cancels without deleting.
            close(g);modal(g,b'Remove empty dir?');tap(g,'b')
            screen(g,4,b'File tools');action(g,11);modal(g,b'Remove empty dir?')
            click(g,40,84);done(g)
            assert not contains(g,b'temp/')
            choose(g,b'new.txt');tools(g);action(g,9);prompt(g,b'Rename: new name','renamed');done(g)
            assert contains(g,b'renamed') and not contains(g,b'new.txt')
            # Stage-name conflict must preserve the existing file and not create target.
            to_copy(g,b'source.bin');type_command(g,'/home/copied');screen(g,4,b'Copy file')
            modal(g,b'Invalid or exists');ack(g);screen(g,3,b'Files')
            assert not contains(g,b'copied')
            choose(g,b'.gbcopy');tools(g);action(g,11);modal(g,b'Remove this file?')
            click(g,40,84);done(g)
            to_copy(g,b'source.bin');type_command(g,'/home/copied');screen(g,4,b'Copy file')
            modal(g,b'Create new file?');click(g,40,84);modal(g,b'File copied')
            if not suffix:capture(g,P/'docs/screenshots/0.7.4','copy-done',lambda:True)
            ack(g);screen(g,3,b'Files');assert contains(g,b'copied')
            # A second copy to existing destination must fail without truncation.
            to_copy(g,b'source.bin');type_command(g,'/home/copied');modal(g,b'Invalid or exists')
            ack(g);screen(g,3,b'Files')
            choose(g,b'source.bin');tools(g);action(g,11);modal(g,b'Remove this file?');click(g,40,84);done(g)
            go(g,b'art.gfx');screen(g,4,b'File preview');assert b'GBP1 icon' in row(g,2)
            click(g,38,124);screen(g,4,b'PAINT')
            tap(g,'a');tap(g,'start');tap(g,'a');screen(g,3,b'Files')
            click(g,132,12);path(g,b'/');go(g,b'rom/');go(g,b'boot/');choose(g,b'version');tools(g)
            assert g.memory[1,0x9c00+32*9+2]&7==0 and g.memory[1,0x9c00+32*11+2]&7==0
            action(g,9);screen(g,4,b'File tools');close(g);screen(g,3,b'Files')
            close(g);screen(g,2,b'\x02Apps Places System')
            click(g,124,4);click(g,90,52);text(g,1,b'G-Shell')
            submit(g,'guidemo');screen(g,2,b'GBUI Demo')
            click(g,130,12);screen(g,2,b'GBUI Demo');assert b'Game Boy' in row(g,7)
            click(g,70,12);modal(g,b'Toolkit example')
            if not suffix:capture(g,P/'docs/screenshots/0.7.4','guidemo',lambda:True)
            click(g,138,4);modal(g,b'Toolkit example');tap(g,'b')
            assert b'Game Boy' in row(g,7)
            click(g,24,12);text(g,2,b'Your name (11 max)')
            type_command(g,'GBUI');screen(g,2,b'GBUI Demo');assert b'GBUI' in row(g,7)
            click(g,24,12);text(g,2,b'Your name (11 max)')
            g.button_press('b');g.button('start',8);g.tick(8,False);g.button_release('b');g.tick(20,False)
            screen(g,2,b'GBUI Demo');assert b'GBUI' in row(g,7)
            close(g);text(g,1,b'G-Shell')
            assert not g.memory[STACK_FAULT] and not g.memory[0xff40]&2
        finally:g.stop(save=True)
        entries,_,errors=inspect(ram.read_bytes());assert not errors,errors
        files={n:d for n,owner,d in entries.values() if owner==4}
        assert files['copied']==payload and files['renamed']==b'' and files['art.gfx']!=original
        assert not set(files)&{'source.bin','new.txt','.gbcopy','temp','free'}
        dirs={record(ram.read_bytes(),i)[:12].split(b'\0')[0] for i in range(N) if record(ram.read_bytes(),i)[63]==2}
        assert b'locked' in dirs and b'temp' not in dirs and b'free' not in dirs
        print('PASS GBUI native windows/modal isolation, text entry/cancel, create/rename/rmdir, staged copy/conflicts, content association, readonly, CWD and return',suffix or '128k',flush=True)
