#!/usr/bin/env python3
"""Fresh v8 save with independent assembly and C applications."""
from pathlib import Path
from test import CPU
from app_sdk import examples,upper_hook
from save_tool import import_file,inspect
P=Path(__file__).resolve().parent
import sys
full="--full" in sys.argv
s=CPU().boot().sram
for name,data in examples().items():
    if full or name not in ("args","allocdemo","bankdemo","bigdemo","filedemo"):s=import_file(s,name,data,53)
for name in ('chello','cfile','cblock','wc','cmp','head','grep','true','false','readline','streamdemo','basename','dirname','capture','fmtdemo','uniq','tail','strings'):
    s=import_file(s,name,(P/'apps'/name).read_bytes(),53)
for name in ('fardemo','cbank','sdhello','sddata','termdemo','sdargs','sdcp','sdwc','sdcmp','sum','sdstream','sdfmt','edit','sduniq','procdemo','gbtop','topworker'):
    if full or name != 'fardemo':s=import_file(s,name,(P/'apps'/name).read_bytes(),53)
s=import_file(s,'upper',upper_hook())
s=import_file(s,'identity',b'GBH\x01\xc9')
s=import_file(s,'largecover',examples()['bigdemo'])
s=import_file(s,'sample.txt',b'alpha beta\ngamma delta\nalpha again\nlast line\n')
if not full:s=import_file(s,'same.txt',b'alpha beta\ngamma delta\nalpha again\nlast line\n')
if not full:s=import_file(s,'other.txt',b'alpha beta\ngamma Zelta\nalpha again\nlast line\n')
s=import_file(s,'repeat.txt',b'alpha\nalpha\nbeta\nalpha\nalpha\n')
s=import_file(s,'words.bin',b'\x00HELLO\xffabc\x00world!\x01')
assert not inspect(s)[2]
(P/('gbunix-0.5.3-full.sav' if full else 'gbunix-0.5.3-demo.sav')).write_bytes(s)
