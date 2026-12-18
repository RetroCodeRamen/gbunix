#!/usr/bin/env python3
"""Fresh v10 sample data save; factory applications mount from ROM."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tests.test import CPU
from c_sdk.app_sdk import examples,upper_hook
from tools.save_tool import import_file,inspect
P=Path(__file__).resolve().parents[1]/"dist"
import sys
full="--full" in sys.argv
s=CPU().boot().sram
s=import_file(s,'upper',upper_hook())
s=import_file(s,'identity',b'GBH\x01\xc9')
s=import_file(s,'largecover',examples()['bigdemo'])
s=import_file(s,'sample.txt',b'alpha beta\ngamma delta\nalpha again\nlast line\n')
s=import_file(s,'same.txt',b'alpha beta\ngamma delta\nalpha again\nlast line\n')
s=import_file(s,'other.txt',b'alpha beta\ngamma Zelta\nalpha again\nlast line\n')
s=import_file(s,'repeat.txt',b'alpha\nalpha\nbeta\nalpha\nalpha\n')
s=import_file(s,'words.bin',b'\x00HELLO\xffabc\x00world!\x01')
s=import_file(s,'demo.sh',b'cat sample.txt | grep alpha\nwc < sample.txt\n')
assert not inspect(s)[2]
(P/('gbunix-0.6.5.9.1-full.sav' if full else 'gbunix-0.6.5.9.1-demo.sav')).write_bytes(s)
