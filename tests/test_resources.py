"""Native SDCC and real emulator tests of WRAM ownership and leases."""
from tools.capture_screenshots import boot_recovery
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,shutil
from tests.test import CPU
from tools.save_tool import import_file,inspect
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
from tests.test_bankhooks import invoke
from pyboy import PyBoy
from tools.capture_screenshots import wait,tiles,type_command,shell_has
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
common=r'''
#include "memory.h"
#include "process.h"
#include "gbunix.h"
static unsigned char buf[255];
'''
single=common+r'''
int main(void){
 int i,j,b,m;
 if(mem_info(0)!=MEM_KERNEL||mem_info(1)!=MEM_CODE||mem_info(7)!=MEM_HOOK||mem_info(13)!=-1||mem_info(256)!=-1)return 1;
 m=mem_info(MEM_STACK_MARGIN);if(m<=0||m>255)return 2;
 for(i=2;i<=6;++i){
  if(mem_info(i)!=MEM_FREE||bank_alloc()!=i||mem_info(i)!=MEM_WORKSPACE)return 3;
  for(j=0;j<255;++j)buf[j]=i+j;
  if(bank_write(i,3841,buf,255)!=255)return 4;
  for(j=0;j<255;++j)buf[j]=0;
  if(bank_read(i,3841,buf,255)!=255)return 5;
  for(j=0;j<255;++j)if(buf[j]!=(unsigned char)(i+j))return 6;
 }
 if(bank_alloc()!=-1||mem_info(MEM_BANK5_OWNER)!=1)return 7;
 if(bank_read(2,4095,buf,2)!=-1||bank_read(2,0,buf,256)!=-1||bank_read(256,0,buf,1)!=-1||bank_read(2,0,(void*)0xcfff,1)!=-1)return 8;
 if(bank_free(5)||mem_info(5)!=MEM_FREE||mem_info(MEM_BANK5_OWNER)||bank_free(5)!=-1||bank_alloc()!=5)return 9;
 if(bank_read(5,3841,buf,255)!=255)return 10;
 for(j=0;j<255;++j)if(buf[j])return 11;
 gb_puts("Workspace OK");return 0;
}
'''
worker=common+r'''
int main(void){
 int i;
 if(bank_alloc()!=5)return 9;
 if(mem_info(5)!=MEM_WORKSPACE||mem_info(MEM_BANK5_OWNER)!=getpid())return 10;
 if(bank_alloc()!=4||mem_info(MEM_BANK4_OWNER)!=getpid())return 11;
 if(bank_read(5,4090,buf,6)!=6)return 11;
 for(i=0;i<6;++i)if(buf[i])return 12;
 for(i=0;i<6;++i)buf[i]=70+i;
 if(bank_write(5,4090,buf,6)!=6||bank_write(4,4090,buf,6)!=6)return 13;
 if(recv_wait()!=77)return 14;
 if(bank_read(5,4090,buf,6)!=6||bank_read(4,4090,buf,6)!=6)return 15;
 for(i=0;i<6;++i)if(buf[i]!=70+i)return 16;
 return 7; /* implicit lease release on exit */
}
'''
root=common+r'''
int main(void){
 int i;
 if(mem_info(1)!=MEM_TASK||mem_info(2)!=MEM_FREE||mem_info(5)!=MEM_FREE||mem_info(6)!=MEM_CONTEXT)return 1;
 if(spawn("/usr/bin/wsworker")!=2||yield())return 2;
 if(mem_info(5)!=MEM_WORKSPACE||mem_info(MEM_BANK5_OWNER)!=2||mem_info(MEM_BANK4_OWNER)!=2||bank_read(5,0,buf,1)!=-1||bank_write(4,0,buf,1)!=-1||bank_free(4)!=-1)return 3;
 if(bank_alloc()!=3||mem_info(MEM_BANK3_OWNER)!=1||bank_alloc()!=-1||spawn("/usr/bin/wsworker")!=-1)return 4;
 buf[0]=42;if(bank_write(3,0,buf,1)!=1||spawn("/usr/bin/wsworker")!=-1||bank_read(3,0,buf,1)!=1||buf[0]!=42)return 5;
 if(bank_free(3)||spawn("/usr/bin/wsworker")!=3||waitpid(3)!=9)return 6;
 if(proc_kill(2)||waitpid(2)!=143||mem_info(5)!=MEM_FREE||mem_info(MEM_BANK5_OWNER)||mem_info(MEM_BANK4_OWNER))return 7;
 if(bank_alloc()!=5||bank_alloc()!=4||bank_alloc()!=3||bank_alloc()!=2||bank_alloc()!=-1||spawn("/usr/bin/wsworker")!=-1)return 8;
 if(bank_read(4,4090,buf,6)!=6)return 9;
 for(i=0;i<6;++i)if(buf[i])return 10;
 if(bank_free(4)||spawn("/usr/bin/wsworker")!=4||waitpid(4)!=9)return 11;
 if(bank_free(2)||bank_free(3)||bank_free(5)||spawn("/usr/bin/wsworker")!=2||yield())return 12;
 if(mem_info(MEM_BANK5_OWNER)!=2||send(2,77)||waitpid(2)!=7)return 13;
 if(mem_info(5)!=MEM_FREE||mem_info(4)!=MEM_FREE||bank_alloc()!=5)return 14;
 gb_puts("Group lease OK");return 0;
}
'''
attached=common+r'''
int main(void){
 if(getpid()!=1)return 1;
 if(mem_info(MEM_BANK5_OWNER)==2){
  if(bank_alloc()!=3||bank_alloc()!=-1||bank_free(5)!=-1||bank_free(4)!=-1)return 2;
  gb_puts("Worker owns bank");return 0;
 }
 if(bank_alloc()!=5||mem_info(MEM_BANK5_OWNER)!=1)return 3;
 gb_puts("Root owns bank");return 0;
}
'''
with TemporaryDirectory() as td:
 p=Path(td);s=CPU().boot().sram
 for name,src,group in [('wstest',single,False),('wsworker',worker,False),('wsroot',root,True),('wsattach',attached,False)]:
  f=p/(name+'.c');f.write_text(src);b=build(f,compiler)
  s=import_file(s,name,pack_leader(b) if group else b,117)
 c=CPU(s).boot()
 assert c.command('pages').startswith('Banks: KS.....H\nB5 owner: 0'),c.text()
 assert c.command('wstest')=='Workspace OK',c.text()
 assert c.m[0xcb70]==0 and c.m[0xcb7d]==0 and c.wbank==1
 assert c.command('wsroot')=='Group lease OK',c.text()
 assert c.m[0xcb7d]==0 and c.wbank==1 and c.m[0xc680]==0
 assert c.command('bg /usr/bin/wsworker')=='Started PID 2';c.runfunc('bg_tick')
 assert c.command('pages').startswith('Banks: KST.DDXH\nB5 owner: 2'),c.text()
 assert c.command('wsattach')=='Worker owns bank',c.text()
 assert c.m[0xcb7d]==2
 assert c.command('kill 2')=='Job terminated.';assert c.m[0xcb7d]==0
 assert c.command('wsattach')=='Root owns bank',c.text();assert c.m[0xcb7d]==0
 assert c.command('bg /usr/bin/wsworker')=='Started PID 2';c.runfunc('bg_tick')
 assert c.m[0xcb7d]==2
 assert c.command('bgstop')=='Background stopped.';assert c.m[0xcb7d]==0
 assert c.command('pages').startswith('Banks: KS.....H\nB5 owner: 0')
 assert not inspect(c.sram)[2]
 print('PASS: native SDCC five-bank allocation, 255-byte copies and bounds, live bank roles and stack sample, dynamic task leases, cross-task rejection, kill/exit/foreground return/bgstop cleanup and zeroed reuse.',flush=True)
 rom=p/'workspace.gbc';shutil.copyfile('dist/gbunix-0.6.5.8.2.7.gbc',rom);Path(str(rom)+'.ram').write_bytes(s)
 g=PyBoy(str(rom),window='null',cgb=True,sound_emulated=False)
 try:
  g.set_emulation_speed(0);boot_recovery(g);wait(g,lambda:tiles(g).startswith(b'GB/UNIX 0.6.5.8.2.7'),'boot')
  for cmd,expected in [('wstest','Workspace OK'),('wsroot','Group lease OK'),('bg /usr/bin/wsworker','Started PID 2'),('pages','B5 owner: 2'),('wsattach','Worker owns bank'),('kill 2','Job terminated.'),('wsattach','Root owns bank'),('bgstop','Background stopped.'),('pages','Banks: KS.....H')]:
   g.tick(30,False);type_command(g,cmd);wait(g,lambda:shell_has(g,expected),cmd)
  assert g.memory[0xcb7d]==0
 finally:g.stop(save=False)
 print('PASS: PyBoy real CGB mapping, native dynamic bank lease contention, shell inspection and release.',flush=True)
