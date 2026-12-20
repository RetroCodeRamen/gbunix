"""Boot supervisor: real native execution, strict config, safe fallback."""
from pathlib import Path
from tempfile import TemporaryDirectory
from tests.test import CPU,sym
from tools.benchmark_maintenance import Bench
from tools.save_tool import import_file,inspect
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
from kernel.state import INIT_CAPS,INIT_LAYOUT,INIT_REASON,INIT_EXIT,INIT_READY,GROUP_ACTIVE,TERMINAL_PID
import sys
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
def blank():return CPU().boot().sram
def config(s,data):return import_file(s,'init.conf',data,115)
def recover(s,reason,buttons=0,exitcode=255):
 c=Bench(s);c.buttons=buttons
 if reason in (4,5,6,8) and not buttons&32:
  if buttons:
   c.until(sym['stdin_release'],maxsteps=6000000);c.buttons=0
  c.until(sym['stdin_poll'],maxsteps=6000000)
  assert c.text()=='Factory recovery\nhelp / exit'
  c.submit('exit','main')
 else:c.until(sym['main'],maxsteps=4000000)
 assert c.m[INIT_REASON]==reason,(reason,c.m[INIT_REASON],c.text())
 assert c.m[INIT_EXIT]==exitcode and c.m[INIT_CAPS]==c.m[INIT_LAYOUT]==0
 assert not c.m[GROUP_ACTIVE] and not c.m[TERMINAL_PID]
 assert c.wbank==1 and c.sp==0xd000 and not any(c.m[0xc090:0xc0a0])
 assert not inspect(c.sram)[2]
 c.buttons=0
 assert c.command('echo recovery')=='recovery'
 return c
c=CPU();c.until(sym['stdin_poll'],maxsteps=4000000)
assert c.m[INIT_REASON]==2 and c.m[GROUP_ACTIVE]==1 and c.m[TERMINAL_PID]==1
assert c.text()=='G-Shell ready.\nhelp / exit' and c.m[INIT_LAYOUT]==0
assert c.sram[4]==0 and c.sram[5]==0 and c.m[INIT_READY]==1
# Power cycle after the first prompt is ready starts normally.
r=CPU(bytearray(c.sram));r.until(sym['stdin_poll'],maxsteps=4000000)
assert r.m[INIT_REASON]==2 and r.m[INIT_READY]==1
# Reset before readiness retains the existing native startup safety marker.
r=CPU();r.until(sym['init_loaded'],maxsteps=4000000)
assert r.sram[4]==0xa5 and r.m[INIT_READY]==0
c=recover(bytearray(r.sram),8);assert c.m[0xcb19]==1 and c.sram[4]==0
recover(blank(),3,32)
recover(blank(),8,192)
for val in (b'shell=recovery',b'shell=recovery\n',b'shell=recovery\r\n'):
 recover(config(blank(),val),4)
for val in (b'',b'shell=',b'bad=/usr/bin/gsh',b'shell=relative',b'shell=/usr/bin/gsh\x00',b'shell=/usr/bin/gsh\n\n',b'shell=/usr/bin/gsh\x00\n',b'shell=/usr/bin/gsh extra',b'shell=/'+b'a'*38,b'shell=/'+b'a'*200):
 recover(config(blank(),val),5)
for path in (b'/usr/bin/missing',b'/home',b'/bin/echo'):
 recover(config(blank(),b'shell='+path),6)
with TemporaryDirectory() as td:
 f=Path(td)/'alternate.c';f.write_text("""
#include <stdio.h>
#include "process.h"
#include "gbunix.h"
int main(void){
 if(getpid()!=1||proc_info(2,PROC_STATE)!=-1||proc_next(1)!=-1||gb_init_info(INIT_REASON)!=INIT_RUNNING
 ||gb_init_info(INIT_CAPS)||gb_init_info(INIT_LAYOUT)||gb_init_info(INIT_EXIT)!=255
 ||gb_init_info(INIT_READY)!=0||gb_init_info(5)!=-1||gb_init_info(256)!=-1)return 99;
 if(gb_init_ready()||gb_init_info(INIT_READY)!=1||gb_init_ready())return 98;
 puts("Alternate shell");return 42;
}
""")
 app=pack_leader(build(f,compiler))
 s=import_file(blank(),'alt',app,117)
 recover(config(s,b'shell=/usr/bin/alt\r\n'),7,exitcode=42)
 shadow=import_file(blank(),'gsh',app,117)
 recover(bytearray(shadow),7,exitcode=42)
 c=CPU(config(shadow,b'shell=factory'));c.until(sym['stdin_poll'],maxsteps=6000000)
 assert c.text().startswith('G-Shell ready.')
 recover(config(shadow,b'shell=/usr/bin/gsh'),7,exitcode=42)
 for bad in (b'NOT GBX',app[:-1],app+b'X'):
  shadow=import_file(blank(),'gsh',bad,117)
  recover(bytearray(shadow),6)
  c=CPU(config(shadow,b'shell=factory'));c.until(sym['stdin_poll'],maxsteps=6000000)
  assert c.m[INIT_READY]==1
  recover(config(shadow,b'shell=/usr/bin/gsh'),6)
c=CPU().boot()
for flags in (0,1,2,3,4,7,31):
 c.r[7]=flags;c.runfunc('init_layout_select');assert c.r[7]==int(flags&3==3)
print('PASS: automatic G-Shell, no init slot, config path and CRLF, alternate shell, editable default, immutable factory override, malformed config/image, missing shell, exit status, reset and manual safe recovery, capability contract.')
