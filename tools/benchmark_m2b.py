"""Compare M1b and M2b using identical fixed images, plus M2b packed GBX5.

Build baseline from git archive 4a7bca3; never change its source.
Usage: python -m tools.benchmark_m2b SDCC BASELINE_DIR
"""
import sys,json,struct
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.benchmark_m1b import SRC,ROOT,side
from c_sdk import gbx
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader

def main():
    compiler=sys.argv[1];base=Path(sys.argv[2]).resolve()
    fixed={};packed={}
    with TemporaryDirectory() as td:
        for name,(leader,text) in SRC.items():
            f=Path(td)/(name+".c");f.write_text(text)
            data=build(f,compiler);data=pack_leader(data) if leader else data
            i=gbx.parse(data);mem=gbx.load(data)
            fixed[name]=b"GBX\x04"+struct.pack("<HBB",len(mem),0,i.kind)+mem
            packed[name]=data
    out={"note":"M1b and M2b fixed: byte-identical D000 execution images, M2b packed: same SDCC build with relocation records, real shared extents."}
    for key,tree,images in [("m1b_fixed",base,fixed),("m2b_fixed",ROOT,fixed),("m2b_packed",ROOT,packed)]:
        out[key]=side(tree,images)
        print(key,json.dumps(out[key]),flush=True)
    (ROOT/"docs/benchmarks/m2b-process-memory.json").write_text(json.dumps(out,indent=2)+"\n")
if __name__=="__main__":main()
