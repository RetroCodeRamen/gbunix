#!/usr/bin/env python3
"""Build the three freestanding SDCC demo programs using a real SM83 compiler."""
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
