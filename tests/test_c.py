#!/usr/bin/env python3
"""Compile C sources independently and execute their actual GBX code in the ROM harness."""
from pathlib import Path
from tempfile import TemporaryDirectory
from tests.test import CPU
from tools.save_tool import import_file,inspect
from c_sdk.cc import compile_file
P=Path(__file__).resolve().parent.parent
names=['chello','cfile','cblock','wc','cmp','head','grep','true','false']
s=CPU().boot().sram
for name in names:
    src=P/'c_sdk'/('examples' if name.startswith('c') and name!='cmp' else 'ports')/(name+'.c')
    code=compile_file(src);assert code==(P/'apps'/name).read_bytes();s=import_file(s,name,code,117)
for name,data in [('a',b'one two\nthree\nlast'),('b',b'one two\nthree\nlast'),('c',b'one two\nother\nlast'),('empty',b''),('big',b'one two\n'*80+b'end'),('short',b'one two\nthree'),('longline',b'x'*129),('nul',b'x\0y')]:s=import_file(s,name,data)
c=CPU(s).boot()
cases=[('chello','Hello from C!'),('chello hello   world','Hello from C!\nhello\nworld'),('true',''),('false','Exit: 0x01'),('wc a','2 4 18'),('wc empty','0 0 0'),('wc big','80 161 643'),('wc missing','Cannot open file\nExit: 0x02'),('cmp a b','Files are identical'),('cmp a c','Differ at byte 8\nExit: 0x01'),('cmp a short','Different lengths\nExit: 0x01'),('cmp a missing','Cannot open second\nExit: 0x02'),('head -1 a','one two'),('head a','one two\nthree\nlast'),('head -0 a',''),('head -2 big','one two\none two'),('grep two a','one two'),('grep last a','last'),('grep none a','Exit: 0x01'),('grep x longline','Nontext/long line\nExit: 0x02'),('grep x nul','Nontext/long line\nExit: 0x02'),('cfile','C binary I/O OK'),('cblock','600 bytes OK')]
for cmd,expected in cases:
    got=c.command(cmd);assert got==expected,(cmd,got,expected);assert not any(c.m[0xc090:0xc0a0:4]);assert c.sram[4]==0;assert c.wbank==1 and c.bank==0
files,_,errors=inspect(c.sram);assert not errors;assert any(n=='cfile.bin' and b==b'A\0B' for n,p,b in files.values())
assert any(n=='cblock' and b==bytes(i&255 for i in range(600)) for n,p,b in files.values())
assert CPU(c.sram).boot().command('wc a')=='2 4 18'
# Arbitrary independent C compilation, not a prebuilt utility template.
with TemporaryDirectory() as td:
    f=Path(td)/'own.c';f.write_text('#include <stdio.h>\nint sum(int n){int s=0;while(n){s+=n;n--;}return s;} int main(void){print_uint(sum(10));return 0;}')
    data=compile_file(f);c=CPU(import_file(c.sram,'own',data,117)).boot();assert c.command('own')=='55'
    f.write_text('int f(int n){return f(n);} int main(void){return f(1);}')
    try:compile_file(f)
    except ValueError as e:assert 'recursive' in str(e)
    else:raise AssertionError('recursion should reject')
print(f'PASS: {len(names)} independently compiled C GBX apps; {len(cases)} command cases; deterministic recompilation, arguments, file I/O and multi-block counts, binary roundtrip, heap allocation, status, cleanup, reboot, independent user C function, recursion rejection.')
