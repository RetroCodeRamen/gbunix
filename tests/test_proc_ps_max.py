"""Maximum /proc/ps: every descriptor held, five-digit PIDs and long names.

The /proc/ps producer writes into the bounded 255-byte CACHE, so its NAME
column is a 9-character basename. The full launch path stays available per
PID through proc_namechar. This test fills all NDESC descriptors (root plus
NDESC-1 independently compiled children), and the children get the highest
PIDs. Every identity must appear exactly once, with its parent, bank and
truncated name; the full names must come back intact.
"""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
from kernel import proctable as T
from kernel.virtualfs import PS_NAME, PS_LINE
from tests.test import CPU, sym
from tests.proctable_view import Table
from tests.test_stack import start
from tools.save_tool import import_file, inspect

compiler = sys.argv[1] if len(sys.argv) > 1 else 'sdcc'
KIDS = T.NDESC - 1
BASE = 32767 - KIDS + 1          # children take the top KIDS PIDs
NAMES = ['longworker%d' % (i + 1) for i in range(KIDS)]
assert all(len(n) == 11 for n in NAMES)

leader = r'''
#include "process.h"
#include <unistd.h>
static int kids[%(kids)d];
static char buf[300];
int main(void){
 int i,j,n,fd,p;
 char path[21];
 for(i=0;i<20;i++)path[i]="/usr/bin/longworker0"[i];path[20]=0;
 for(i=0;i<%(kids)d;i++){path[19]='1'+i;if((kids[i]=spawn(path))<2)return 1;}
 if(yield())return 2;
 fd=open("/proc/ps",O_RDONLY);if(fd<0)return 3;
 n=read(fd,buf,sizeof buf);close(fd);if(n<=0||n>=255)return 4;
 fd=open("psout",O_WRONLY|O_CREAT|O_TRUNC);if(fd<0||write(fd,buf,n)!=n||close(fd))return 5;
 n=0;
 for(i=0;i<%(kids)d;i++){
  for(j=0;j<38;j++){p=proc_namechar(kids[i],j);if(p<0)return 6;if(!p)break;buf[n++]=p;}
  buf[n++]='\n';
 }
 fd=open("names",O_WRONLY|O_CREAT|O_TRUNC);if(fd<0||write(fd,buf,n)!=n||close(fd))return 7;
 for(i=0;i<%(kids)d;i++)if(send(kids[i],40+i)||waitpid(kids[i])!=40+i)return 8;
 return 0;
}
''' % {'kids': KIDS}
worker = '#include "process.h"\nint main(void){return recv_wait();}\n'

s = CPU().boot().sram
with TemporaryDirectory() as td:
    f = Path(td) / 'task.c'
    f.write_text(leader)
    s = import_file(s, 'psmax', pack_leader(build(f, compiler)), 117)
    f.write_text(worker)
    data = build(f, compiler)
    for n in NAMES:
        s = import_file(s, n, data, 117)

c = CPU(s).boot()
start(c, 'psmax')
c.until(sym['sd_spawn'])
c.m[T.NEXT_PID] = BASE & 255; c.m[T.NEXT_PID + 1] = BASE >> 8
c.until(0xff80, maxsteps=30000000)
assert c.text() == '', c.text()
files = {n: data for n, _, data in inspect(c.sram)[0].values()}
assert not inspect(c.sram)[2]
ps, names = files[b'psout' if b'psout' in files else 'psout'], files[b'names' if b'names' in files else 'names']

# Producer bound: header plus NDESC maximum-width rows stays under CACHE.
assert len(ps) < 255 and len('PID PPID S B NAME\n') + T.NDESC * PS_LINE < 255, len(ps)
lines = ps.decode().split('\n')
assert lines[0] == 'PID PPID S B NAME' and lines[-1] == '', lines
rows = [l.split() for l in lines[1:-1]]
assert len(rows) == T.NDESC, rows
pids = [int(r[0]) for r in rows]
assert sorted(pids) == [1] + list(range(BASE, BASE + KIDS)), pids
banks = {}
for r in rows:
    pid, ppid, state, bank, name = int(r[0]), int(r[1]), r[2], int(r[3]), r[4]
    if pid == 1:
        continue
    assert ppid == 1 and len(r[0]) == 5, r
    assert name == 'longworker'[:PS_NAME], r      # bounded column, no overflow
    assert 2 <= bank <= 5, r
    banks.setdefault(bank, []).append(pid)
assert sum(map(len, banks.values())) == KIDS
# Full identities: the saved launch path keeps the whole 11-byte basename.
got = names.decode().split('\n')[:-1]
assert got == ['/usr/bin/' + n for n in NAMES], got
# Every descriptor is released after the collected exits.
assert not Table(c).descriptors()
print('PASS: /proc/ps with all %d descriptors, PIDs %d-%d, %d-column names in %d bytes; full names via proc_namechar'
      % (T.NDESC, BASE, BASE + KIDS - 1, PS_NAME, len(ps)), flush=True)
