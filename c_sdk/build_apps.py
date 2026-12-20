#!/usr/bin/env python3
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pathlib import Path
from cc import compile_file
from c_sdk import gbx
ROOT=Path(__file__).resolve().parent
OUT=ROOT.parent/'apps'
OUT.mkdir(exist_ok=True)
for p in sorted([*ROOT.joinpath('examples').glob('*.c'),*ROOT.joinpath('ports').glob('*.c')]):
    data=compile_file(p); (OUT/p.stem).write_bytes(data)
    image=gbx.parse(data)
    print(f'{p.stem:10s} {len(data):4d} B file, {image.mem_len:4d} B runtime code/data, {4096-image.mem_len:4d} B standalone heap limit')

from banked_cc import compile_banked
from c_sdk.banked_sdk import demo
(OUT/"fardemo").write_bytes(demo(True))
(OUT/"cbank").write_bytes(compile_banked([ROOT/"banked_examples"/n for n in ("main.c","second.c","third.c")],segmented=True))
