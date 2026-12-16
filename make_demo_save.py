#!/usr/bin/env python3
"""Generate a fresh v7 save using the actual ROM boot and offline installer."""
from pathlib import Path
from test import CPU
from app_sdk import examples,upper_hook
from save_tool import import_file, inspect
s=CPU().boot().sram
for name, data in examples().items(): s=import_file(s,name,data,53)
s=import_file(s,'upper',upper_hook())
s=import_file(s,'identity',b'GBH\x01\xc9')
s=import_file(s,'largecover',examples()['bigdemo'])
assert not inspect(s)[2]
Path(__file__).with_name('gbunix-0.3.2-demo.sav').write_bytes(s)
