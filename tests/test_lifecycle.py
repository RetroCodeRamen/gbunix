"""Native foreground lifecycle and parent/child regression."""
from pathlib import Path
import sys,tempfile
from tests.test import CPU
from tools.save_tool import import_file,inspect
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
root=r"""
#include <stdio.h>
#include <unistd.h>
#include <string.h>
#include "process.h"
#include "gbunix.h"
static char arg[38]="alpha beta";
int main(void){
 int fd,p,i;char ch;
 if(getpid()!=1||proc_info(1,PROC_PARENT)!=0)return 1;
 fd=open("sample",O_RDONLY);if(fd!=3)return 2;
 if(spawn("/usr/bin/grand")!=-1)return 19;
 if(spawn_fg("missing","")!=SPAWN_NOTFOUND||spawn_fg("invalid","")!=-1||gb_rowcolor(0,1))return 3;
 if(spawn_fg("/usr/bin/child","12345678901234567890123456789012345678")!=-1)return 4;
 for(i=0;i<2;i++){
  arg[0]='a';p=spawn_fg("/usr/bin/child",arg);
  if(p!=2||proc_info(p,PROC_PARENT)!=1||gb_rowcolor(0,1)!=-1)return 5;
  arg[0]='z';
  if(waitpid(p)!=42||gb_rowcolor(0,1)||proc_info(p,PROC_FDS)!=0)return 6;
 }
 if(read(fd,&ch,1)!=1||ch!='A'||close(fd))return 7;
 p=spawn_fg("/usr/bin/child","alpha beta");
 if(p!=2||proc_kill(p)||waitpid(p)!=143||gb_rowcolor(0,1))return 8;
 if(spawn("/usr/bin/idle")!=2||spawn("/usr/bin/idle")!=3||spawn("/usr/bin/idle")!=4)return 9;
 if(spawn_fg("/usr/bin/child","alpha beta")!=-1||gb_rowcolor(0,1))return 10;
 for(i=2;i<=4;i++)if(proc_kill(i)||waitpid(i)!=143)return 11;
 puts("Parent resumed OK");return 0;
}
"""
child=r"""
#include <stdio.h>
#include <unistd.h>
#include <string.h>
#include "process.h"
#include "gbunix.h"
int main(int argc,char **argv){
 int fd,p;
 if(argc!=3||strcmp(argv[0],"/usr/bin/child")||strcmp(argv[1],"alpha")||strcmp(argv[2],"beta")||argv[3])return 12;
 if(proc_info(getpid(),PROC_PARENT)!=1||gb_rowcolor(0,2)||waitpid(1)!=-1)return 13;
 fd=open("sample",O_RDONLY);if(fd!=3)return 14;
 if(spawn_fg("missing","nested")!=SPAWN_NOTFOUND||gb_rowcolor(0,2))return 15;
 p=spawn_fg("/usr/bin/grand","nested");
 if(p!=3||gb_rowcolor(0,2)!=-1||waitpid(p)!=23||gb_rowcolor(0,2))return 16;
 if(proc_info(getpid(),PROC_FDS)!=1)return 17;
 puts("Child resumed");return 42;
}
"""
grand=r"""
#include <string.h>
#include "process.h"
#include "gbunix.h"
int main(int argc,char **argv){
 if(argc!=2||strcmp(argv[1],"nested")||proc_info(getpid(),PROC_PARENT)!=2||gb_rowcolor(0,3))return 18;
 return 23;
}
"""
idle=r"""
#include "process.h"
int main(void){return recv_wait();}
"""
with tempfile.TemporaryDirectory() as td:
 def app(src,argv=False,leader=False):
  f=Path(td)/'app.c';f.write_text(src);b=build(f,compiler,argv);return pack_leader(b) if leader else b
 s=CPU().boot().sram
 for name,b,par in [('leader',app(root,leader=True),117),('child',app(child,True),117),('grand',app(grand,True,True),117),('idle',app(idle),117),('sample',b'ABC',4),('invalid',b'NO FILE!',4)]:
  s=import_file(s,name,b,par)
c=CPU(s).boot()
got=c.command('leader');assert got=='Child resumed\nChild resumed\nParent resumed OK',got
assert c.sp==0xd000 and c.wbank==1 and not c.m[0xc680] and not c.m[0xc9ac] and not c.m[0xc9ae] and not any(c.m[0xc090:0xc0a0])
assert not inspect(c.sram)[2]
assert c.command('echo recovered')=='recovered'
print('PASS: native parent/child/grandchild, bounded copied arguments, foreground handoff, status, invalid launch, descriptor cleanup, forced exit, full slots and shell recovery.')
