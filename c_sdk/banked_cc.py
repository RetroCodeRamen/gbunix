#!/usr/bin/env python3
"""Build explicitly banked C applications; each translation unit has its own main."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pathlib import Path
import argparse
from cc import compile_file
from c_sdk.app_sdk import pack_banked
from c_sdk.process_sdk import unpack as unpack_fixed

def compile_banked(sources):
    if not 1<=len(sources)<=6:raise ValueError('Need 1..6 C sources')
    return pack_banked([unpack_fixed(compile_file(p,overlay=i!=0)) for i,p in enumerate(sources)])

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);p.add_argument('sources',type=Path,nargs='+');a=p.parse_args()
    a.output.write_bytes(compile_banked(a.sources)); print(a.output)
if __name__=='__main__':main()
