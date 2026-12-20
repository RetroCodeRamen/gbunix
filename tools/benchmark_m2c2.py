"""Compare identical GBX5 images on M2c1 and M2c2."""
import sys,json
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.benchmark_m1b import SRC,ROOT,side
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader

def main():
    images={}
    with TemporaryDirectory() as td:
        for name,(leader,src) in SRC.items():
            f=Path(td)/(name+'.c');f.write_text(src)
            data=build(f,sys.argv[1])
            images[name]=pack_leader(data) if leader else data
    out={}
    for key,tree in [('m2c1',Path(sys.argv[2]).resolve()),('m2c2_fast',ROOT)]:
        out[key]=side(tree,images)
        print(key,json.dumps(out[key]),flush=True)
    (ROOT/'docs/benchmarks/m2c2-fast-contexts.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':main()
