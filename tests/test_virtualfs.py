"""Real SDCC device descriptors, live proc files, font equivalence and storage accounting."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from tests.test import CPU,rom
from kernel.font import tiles
from tools.save_tool import import_file,inspect
from c_sdk.sdcc_build import build
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
src=r"""
#include <unistd.h>
#include <stdio.h>
#include <string.h>
static unsigned char b[605];
int main(void){
 int fd,i,n;
 if(gb_raw_canwrite("/dev/null")!=1||gb_raw_canwrite("/dev/zero")!=1||gb_raw_canwrite("/proc/meminfo")!=0||gb_raw_canwrite("missing")!=-1)return 1;
 fd=open("/dev/zero",O_RDWR|O_CREAT|O_APPEND|O_TRUNC);if(fd<3)return 2;
 memset(b,0xa5,sizeof b);
 if(read(fd,b+1,600)!=600||b[0]!=0xa5||b[601]!=0xa5)return 3;
 for(i=1;i<=600;++i)if(b[i])return 4;
 if(read(fd,b,0)||write(fd,b,600)!=600||truncate(fd)||close(fd))return 5;
 fd=open("/dev/null",O_RDWR);if(fd<3)return 6;
 if(read(fd,b,600)||write(fd,b,600)!=600||close(fd))return 7;
 if(open("/proc/meminfo",O_WRONLY)!=-1||open("/proc/ps",O_RDWR|O_CREAT)!=-1||open("/proc/2",O_RDONLY)!=-1)return 8;
 fd=open("/proc/cpuinfo",O_RDONLY);if(fd<3)return 9;
 if(read(fd,b,5)!=5||memcmp(b,"CPU: ",5))return 10;
 n=read(fd,b,600);if(n<=0||memcmp(b,"SM83",4)||read(fd,b,1)!=0)return 11;
 if(seek(fd,0)||read(fd,b,9)!=9||memcmp(b,"CPU: SM83",9)||write(fd,b,1)!=-1||close(fd))return 12;
 fd=gb_raw_open("/proc/1/status");if(fd<0)return 13;
 if(gb_raw_write(fd,b,1)!=-1||gb_raw_truncate(fd)!=-1||gb_raw_close(fd))return 14;
 puts("Virtual FS OK");return 0;
}
"""
with TemporaryDirectory() as td:
 p=Path(td)/'vfs.c';p.write_text(src);app=build(p,compiler)
c=CPU().boot()
assert c.m[0x8000:0x9000]==tiles()
c=CPU(import_file(c.sram,'vfstest',app,117)).boot()
before=bytes(c.sram)
assert c.command('vfstest')=='Virtual FS OK',c.text()
assert bytes(c.sram)==before
assert f'ROM: {len(rom)//1024:05d} KiB' in c.command('cat /proc/rominfo')
assert f'Banks: {len(rom)//16384:05d}' in c.text()
files,blocks,errors=inspect(c.sram);assert not errors
assert 'Used: %05d'%len(blocks) in c.command('cat /proc/meminfo')
assert 'Free: %05d'%(240-len(blocks)) in c.text()
assert 'R used: 00002' in c.text()
assert c.command('write /dev/null hello')=='Saved.'
assert c.command('append /dev/zero hello')=='Saved.'
assert c.command('cat /dev/null')==''
assert 'Infinite device.' in c.command('cat /dev/zero')
assert c.command('write /proc/ps x')=='Read-only ROM.'
assert bytes(c.sram)==before
# Independent live status and process table, not cached SRAM text.
s=import_file(c.sram,'topworker',Path('apps/topworker').read_bytes(),117)
c=CPU(s).boot()
# One line per held identity: PID PPID state bank name; no empty rows.
assert c.command('ps')=='PID PPID S B NAME\n1 0 R 1 shell',c.text()
assert c.command('bg /usr/bin/topworker')=='Started PID 2'
c.runfunc('bg_tick')
assert '2 0 L 2 topworker' in c.command('ps')
assert 'State: L' in c.command('cat /proc/2/status') and 'Turns: 00001' in c.text()
assert c.command('kill 2')=='Job terminated.'
assert 'State: X' in c.command('cat /proc/2/status')
assert '2 0 X 0 topworker' in c.command('ps')  # finished parentless job, bank released
assert c.command('bgstop')=='Background stopped.'
assert c.command('cat /proc/ps')=='PID PPID S B NAME\n1 0 R 1 shell',c.text()
assert not inspect(c.sram)[2]
print('PASS: compact font equivalence, live CPU/ROM/memory/process files, chunked native reads/EOF/seek, device permission probes, 600-byte zero/null I/O, shell safeguards, live status and unchanged SRAM.')
