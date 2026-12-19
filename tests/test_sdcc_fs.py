"""Real SDCC argv, numeric descriptors, binary transfers and FUZIX sum."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from tests.test import CPU,sym
from tools.save_tool import import_file,inspect
from c_sdk.sdcc_build import build
P=Path(__file__).resolve().parent.parent
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
sources={'sdargs':'sdcc/args.c','sdcp':'sdcc/copy.c','sdwc':'ports/wc.c','sdcmp':'ports/cmp.c','sum':'sdcc/ports/sum.c'}
s=CPU().boot().sram
for name,src in sources.items():
    app=build(P/'c_sdk'/src,compiler,True)
    assert app==(P/'apps'/name).read_bytes(),name
    s=import_file(s,name,app,117)
binary=bytes(i%256 for i in range(1300))
for n,b in [('a',b'one two\nthree\nlast'),('big',b'one two\n'*80+b'end'),('empty',b''),('binary',binary),('other',binary[:700]+b'!'+binary[701:])]:
    s=import_file(s,n,b)
def checksum(b):
    crc=0
    for c in b:crc=(((crc>>1)|((crc&1)<<15))+c)&65535
    return f'{crc:05d}{(len(b)+511)//512:6d}'
c=CPU(s).boot()
cases=[('sdargs','1\nsdargs'),('sdargs one   two','3\nsdargs\none\ntwo'),('/usr/bin/sdargs hello','2\n/usr/bin/sdargs\nhello'),('sdwc a','2 4 18'),('sdwc big','80 161 643'),('sdwc empty','0 0 0'),('sdwc missing','Cannot open file\nExit: 0x02'),('sdcp binary copy','Copied.'),('sdcmp binary copy','Files are identical'),('sdcmp binary other','Differ at byte 700\nExit: 0x01'),('sdcp binary copy','Destination exists\nExit: 0x02'),('sdcp binary ./binary','Destination exists\nExit: 0x02'),('sdcp binary /boot/version','Destination exists\nExit: 0x02'),('sum binary',checksum(binary)),('sum empty',checksum(b'')),('sum missing',"sum: can't open miss\ning\nExit: 0x01")]
for cmd,exp in cases:
    print(cmd,flush=True);got=c.command(cmd);assert got==exp,(cmd,repr(got),repr(exp))
    assert not any(c.m[0xc090:0xc0a0:4]) and c.wbank==1 and c.bank==0 and c.sram[4]==0
files,_,errors=inspect(c.sram);assert not errors
assert any(n=='copy' and data==binary for n,p,data in files.values())
assert CPU(c.sram).boot().command('sdcmp binary copy')=='Files are identical'
print('PASS: 16 SDCC utility cases, exact binary copy and reboot',flush=True)
# Independently compile a larger binary transfer: 600 bytes in a single C call.
program=r'''
#include <unistd.h>
#include <stdio.h>
static unsigned char b[600];
int main(int argc,char **argv){
    unsigned int i;int fd;
    if(argc!=2)return 1;
    fd=open(argv[1],O_RDWR|O_CREAT|O_TRUNC);if(fd<3)return 2;
    for(i=0;i<600;i++)b[i]=(unsigned char)i;
    if(write(fd,b,600)!=600)return 3;
    if(seek(fd,0)||read(fd,b,600)!=600)return 4;
    for(i=0;i<600;i++)if(b[i]!=(unsigned char)i)return 5;
    if(read(fd,b,1)!=0||seek(fd,601)!=-1)return 6;
    if(read(fd,b,32768u)!=-1)return 7;
    if(close(fd)||close(fd)!=-1)return 8;
    puts("600 bytes OK");return 0;
}
'''
mode_program=r'''
#include <unistd.h>
#include <stdio.h>
static char b[8];
int main(int argc,char **argv){
    int fd,i,a[4];
    if(argc!=2)return 1;
    if(open("/rom/boot/version",O_WRONLY)!=-1)return 2;
    if(open(argv[1],O_RDONLY|O_TRUNC)!=-1)return 3;
    fd=open(argv[1],O_RDONLY);if(fd<3)return 4;
    if(write(fd,"X",1)!=-1||truncate(fd)!=-1||close(fd))return 5;
    fd=open(argv[1],O_WRONLY|O_TRUNC);if(fd<3)return 6;
    if(read(fd,b,1)!=-1||write(fd,"AB",2)!=2||close(fd))return 7;
    fd=open(argv[1],O_WRONLY|O_APPEND);if(fd<3)return 8;
    if(seek(fd,0)||write(fd,"C",1)!=1||close(fd))return 9;
    fd=open(argv[1],O_RDONLY);if(fd<3)return 10;
    if(read(fd,b,8)!=3||b[0]!='A'||b[1]!='B'||b[2]!='C'||close(fd))return 11;
    for(i=0;i<4;i++){a[i]=open(argv[1],O_RDONLY);if(a[i]!=i+3)return 12;}
    if(open(argv[1],O_RDONLY)!=-1)return 13;
    for(i=0;i<4;i++)if(close(a[i]))return 14;
    puts("Modes OK");return 0;
}
'''
with TemporaryDirectory() as td:
    for name,src,expected in [('roundtrip',program,'600 bytes OK'),('modes',mode_program,'Modes OK')]:
        f=Path(td)/'source.c';f.write_text(src)
        app=build(f,compiler,True)
        c=CPU(import_file(c.sram,name,app,117)).boot()
        got=c.command(name+' target');assert got==expected,(name,got)
        files,_,errors=inspect(c.sram);assert not errors
        exp=bytes(i%256 for i in range(600)) if name=='roundtrip' else b'ABC'
        assert any(n=='target' and data==exp for n,p,data in files.values())
print('PASS: independent SDCC 600-byte binary read/write, seek, EOF, bounds, access modes, append, truncate, ROM protection and descriptor exhaustion',flush=True)
class InputCPU(CPU):
    def __init__(self,sram,keys):super().__init__(sram);self.keys=list(keys)
    def step(self):
        if self.pc==sym['stdin_release']:self.buttons=0
        elif self.pc==sym['stdin_poll']:self.buttons=self.keys.pop(0)
        super().step()
g=InputCPU(c.sram,[16,128,160]).boot()
got=g.command('sum -');assert got.endswith(checksum(b'q\n')),(got,checksum(b'q\n'))
assert not g.keys
print('PASS: upstream sum adaptation reads interactive stdin until EOF.')
