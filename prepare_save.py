#!/usr/bin/env python3
"""Pad a previous raw 8 KiB GB/UNIX battery save to MBC5's 128 KiB size."""
import argparse
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('destination',type=Path);a=p.parse_args()
data=a.source.read_bytes()
if len(data)!=8192 or data[:3]!=b'GBU' or data[3] not in (1,2,3):p.error('Expected a raw 8 KiB GB/UNIX format 1, 2 or 3 save.')
if a.source.resolve()==a.destination.resolve() or a.destination.exists():p.error('Destination must be a different, nonexistent file.')
with a.destination.open('xb') as f:f.write(data.ljust(131072,b'\0'))
print('Padded to 128 KiB; old save unchanged. Boot 0.2.2 to migrate.')
