"""Inventory explicit SDCC negative ADD SP instructions. No call-depth inference."""
import argparse,json,re,shutil,subprocess,tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]/'c_sdk'
def audit(compiler):
    compiler=Path(shutil.which(compiler)).resolve()
    flags=[str(compiler),'-msm83','--sdcccall','0','--nostdlib','--no-std-crt0',
           '-I'+str(ROOT/'sdcc'),'-I'+str(compiler.parent.parent/'include'),'-S']
    argv={'sdcc/args.c','sdcc/copy.c','ports/wc.c','ports/cmp.c','ports/uniq.c','sdcc/ports/sum.c','sdcc/edit.c'}
    rows={}
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)
        for src in sorted([*ROOT.glob('sdcc/*.c'),*ROOT.glob('sdcc/lib/*.c'),*(ROOT/f for f in argv if f.startswith(('ports/','sdcc/ports/')))]):
            key=str(src.relative_to(ROOT))
            if key in argv:
                unit=tmp/'startup.c'
                unit.write_text('#define main gb_user_main\n#include "'+str(src)+'"\n#undef main\n#include "argv_start.h"\n')
            else:unit=src
            subprocess.run(flags+[str(unit),'-o','unit.asm'],cwd=tmp,check=True)
            entries={}
            for line in (tmp/'unit.asm').read_text().splitlines():
                label=re.match(r'^(_\w+)::?$',line)
                if label:name=label[1]
                ins=re.match(r'^\s*add\s+sp,\s*#-(\d+)',line,re.I)
                if ins:entries[name]=max(entries.get(name,0),int(ins[1]))
            rows[key]=entries
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',nargs='?',default='sdcc')
    print(json.dumps(audit(p.parse_args().compiler),indent=2))
