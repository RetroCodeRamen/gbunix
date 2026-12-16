#!/usr/bin/env python3
"""Generate a fresh v6 save using the actual ROM boot and offline installer."""
from pathlib import Path
from test import CPU
from app_sdk import examples
from save_tool import import_file, inspect
s=CPU().boot().sram
for name, data in examples().items(): s=import_file(s,name,data,53)
assert not inspect(s)[2]
Path(__file__).with_name('gbunix-0.3.0-demo.sav').write_bytes(s)
