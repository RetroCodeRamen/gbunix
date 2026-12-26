"""C-019c: host-C open takes the flag values of c_sdk/sdcc/fcntl.h, typed on
the real joypad under both cartridge profiles.

* c_sdk/include/fcntl.h defines the four supported names with SDCC's values;
* a host-C program sees every unsupported value refused, the old "create" 1
  included, and no file made; O_WRONLY|O_CREAT and O_RDWR|O_CREAT create;
* cfile and cblock (O_RDWR|O_CREAT, read back) and capture (O_WRONLY|O_CREAT)
  leave the right bytes in the save, also when the file already exists;
* the ports that got C-002 portable fixes keep their output and statuses:
  head, tail, wc, cmp, their SDCC twins, strings, true and false.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
from pyboy import PyBoy
from tools.capture_screenshots import tiles,type_command,wait,shell_has
from tools.save_tool import import_file,inspect
from tools.version import VERSION
from kernel.state import CURRENT_PID,INIT_READY
from c_sdk.cc import compile_file
from tests.test import sym

ROOT=Path(__file__).resolve().parents[1]

def names(header):
    text=(ROOT/'c_sdk'/header/'fcntl.h').read_text()
    return {n:int(v) for n,v in re.findall(r'^#define (O_\w+) (\d+)$',text,re.M)}

host,sdcc=names('include'),names('sdcc')
assert set(host)=={'O_RDONLY','O_WRONLY','O_RDWR','O_CREAT'},host
assert all(sdcc[n]==v for n,v in host.items()),(host,sdcc)

FLAGS='''#include <stdio.h>
#include <unistd.h>
#include <fcntl.h>
int refused(int flags) { return open("/home/none",flags)==-1; }
int main(void) {
    int fd; char b[2];
    if(!refused(1) || !refused(2) || !refused(3) || !refused(4)) return 3;
    if(!refused(7) || !refused(8) || !refused(13) || !refused(21) || !refused(-1)) return 4;
    if(open("/home/none",O_RDONLY)!=-1) return 5;
    fd=open("/home/made",O_WRONLY|O_CREAT); if(fd==-1) return 6;
    if(write(fd,"hi",2)!=2) return 7;
    close(fd);
    fd=open("/home/made",O_RDWR|O_CREAT); if(fd==-1) return 8;
    if(read(fd,b,2)!=2 || b[0]!='h' || b[1]!='i') return 9;
    close(fd);
    fd=open("/home/made",O_RDONLY); if(fd==-1) return 10;
    close(fd); puts("flags OK"); return 0;
}
'''
TEXT=b''.join(b'L%02d abcdefghijklmno\n'%i for i in range(1,16))   # 300 bytes: three reads
OTHER=TEXT[:290]+b'X'+TEXT[291:]
# A run of printable bytes across the 128-byte buffer edge, and one too short.
BINARY=b'\xff'*126+b'bound\0abc\0last'

with TemporaryDirectory() as td:
    source=Path(td)/'flags.c';source.write_text(FLAGS)
    program=compile_file(source)

for suffix in ('','-32k'):
    with TemporaryDirectory() as td:
        f=Path(td)/'open.gbc'
        f.write_bytes((ROOT/'dist'/('gbunix-'+VERSION+suffix+'.gbc')).read_bytes())
        ram=Path(str(f)+'.ram')
        def start():
            g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
            g.set_emulation_speed(0)
            wait(g,lambda:shell_has(g,'G-Shell ready.') and g.memory[INIT_READY],'G-Shell')
            return g
        g=start();g.stop(save=True)
        data=import_file(ram.read_bytes(),'flags',program,117)    # /usr/bin
        for name,body in (('text',TEXT),('other',OTHER),('bin',BINARY)):data=import_file(data,name,body)
        ram.write_bytes(data)
        g=start();state={'shell':False,'child':False}
        def poll(_):
            state['shell' if g.memory[CURRENT_PID]==1 else 'child']=True
        addr=sym['stdin_poll'];g.hook_register(addr//16384,addr,poll,None)
        saved=False
        try:
            def rows():
                t=tiles(g)
                r=[t[20*y:20*y+20].rstrip(b' ') for y in range(2,9)]
                while r and not r[-1]:r.pop()
                return r
            def reads(who,what):
                state[who]=False
                wait(g,lambda:state[who],what,frames=9000)
                g.tick(20,False)
            def command(cmd,*last):
                """Run cmd; its last output rows must be `last`."""
                g.tick(20,False);type_command(g,cmd);reads('shell','return '+cmd)
                assert rows()[-len(last):]==[l.encode() for l in last],(cmd,rows())
            def status(cmd,value,*last):
                command(cmd,*last);command('status',str(value))
            status('flags',0,'flags OK')
            for _ in range(2):                          # create, then reopen
                command('cfile','C binary I/O OK')
                command('cblock','600 bytes OK')
            for text in ('longer first','ab'):          # truncated on reopen
                type_command(g,'capture typed');reads('child','capture input')
                assert shell_has(g,'B+START ends input'),rows()
                type_command(g,text);reads('child','second line')
                g.button_press('b');g.button_press('start');g.tick(8,False)
                g.button_release('b');g.button_release('start');reads('shell','capture end')
                assert rows()[-1]==b'Saved.',rows()
            status('true x',0,'> true x')
            status('false x',1,'> false x')
            command('head -8 text','L07 abcdefghijklmno','L08 abcdefghijklmno')
            command('tail -2 text','> tail -2 text','L14 abcdefghijklmno','L15 abcdefghijklmno')
            for wc,cmp in (('wc','cmp'),('sdwc','sdcmp')):
                command(wc+' text','15 30 300')
                command(cmp+' text text','Files are identical')
                status(cmp+' text other',1,'Differ at byte 290')
            command('strings bin','> strings bin','bound','last')
            g.stop(save=True);saved=True
        finally:
            if not saved:g.stop(save=False)
        files,_,errors=inspect(ram.read_bytes());assert not errors,errors
        got={n:bytes(b) for n,p,b in files.values()}
        assert got['cfile.bin']==b'A\0B' and got['cblock']==bytes(i&255 for i in range(600))
        assert got['typed']==b'ab\n' and got['made']==b'hi' and 'none' not in got
        print('PASS: C-019c host-C open flags (1 refused, 5 and 6 create), cfile, cblock and capture files,'
              ' and head, tail, wc, cmp, strings, true and false unchanged',suffix or '128K',flush=True)
