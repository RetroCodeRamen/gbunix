#!/usr/bin/env python3
"""Build the freestanding and argv SDCC applications using a real SM83 compiler."""
from pathlib import Path
import argparse
from sdcc_build import build
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--sdcc',default='sdcc')
args=p.parse_args()
for src,dst in [('hello','sdhello'),('initialized','sddata'),('termdemo','termdemo')]:
    data=build(ROOT/'sdcc'/(src+'.c'),args.sdcc)
    (ROOT.parent/'apps'/dst).write_bytes(data)
    print(dst,len(data),'bytes')

for src,dst in [('sdcc/args.c','sdargs'),('sdcc/copy.c','sdcp'),('ports/wc.c','sdwc'),('ports/cmp.c','sdcmp'),('sdcc/ports/sum.c','sum')]:
    data=build(ROOT/src,args.sdcc,True)
    (ROOT.parent/'apps'/dst).write_bytes(data)
    print(dst,len(data),'bytes')

for src,dst,argv in [('sdcc/streamtest.c','sdstream',False),('sdcc/formattest.c','sdfmt',False),('sdcc/edit.c','edit',True),('ports/uniq.c','sduniq',True)]:
    data=build(ROOT/src,args.sdcc,argv)
    (ROOT.parent/'apps'/dst).write_bytes(data)
    print(dst,len(data),'bytes')

# Each process is separately linked at D000. Group packer pads bank one.
import sys
sys.path.insert(0,str(ROOT.parent))
from c_sdk.process_sdk import pack_group,unpack
root,peer=(unpack(build(ROOT/'sdcc'/('proc_'+name+'.c'),args.sdcc)) for name in ('root','peer'))
group=pack_group(root,peer)
(ROOT.parent/'apps'/'procdemo').write_bytes(group)
print('procdemo',len(group),'bytes')

from c_sdk.process_sdk import pack_leader
for src,dst,argv in [('recovery.c','recovery',False),('install.c','install',True),('desk.c','desk',False),('files.c','files',False),('fileview.c','fileview',False),('fileops.c','fileops',False),('filecopy.c','filecopy',False),('guidemo.c','guidemo',False),('paint.c','paint',False),('sort.c','sort',False),('sh.c','sh',False),('ls.c','ls',False),('pwd.c','pwd',False),('cat.c','cat',False),('echo.c','echo',False),('gsh.c','gsh',False),('gbtop.c','gbtop',False),('gbtop_worker.c','topworker',False)]:
    data=build(ROOT/'sdcc'/src,args.sdcc,argv)
    if dst in ('gbtop','gsh','sh','desk','files'):data=pack_leader(data)
    (ROOT.parent/'apps'/dst).write_bytes(data)
    print(dst,len(data),'bytes')

from tools.build_hwtest import build_apps
build_apps(args.sdcc)
