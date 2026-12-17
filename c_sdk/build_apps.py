#!/usr/bin/env python3
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pathlib import Path
from cc import compile_file
ROOT=Path(__file__).resolve().parent
OUT=ROOT.parent/'apps'
OUT.mkdir(exist_ok=True)
for p in sorted([*ROOT.joinpath('examples').glob('*.c'),*ROOT.joinpath('ports').glob('*.c')]):
    data=compile_file(p); (OUT/p.stem).write_bytes(data)
    print(f'{p.stem:10s} {len(data)-8:4d} B native code/data, {4096-(len(data)-8):4d} B heap available')

from banked_cc import compile_banked
from c_sdk.banked_sdk import demo
(OUT/"fardemo").write_bytes(demo())
(OUT/"cbank").write_bytes(compile_banked([ROOT/"banked_examples"/n for n in ("main.c","second.c","third.c")]))
