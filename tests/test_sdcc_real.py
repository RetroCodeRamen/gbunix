"""Optional end-to-end SDCC acceptance gate. Never reports PASS without invoking SDCC."""
from pathlib import Path
import shutil, sys
from tests.test import CPU
from tools.save_tool import import_file
from c_sdk.sdcc_build import build
P=Path(__file__).resolve().parent.parent
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'
if not shutil.which(compiler):
    print('SKIP: SDCC unavailable; real compiler integration not validated.')
    sys.exit(77)
for name,expected in [('hello','Hello from SDCC!'),('initialized','Z')]:
    data=build(P/'c_sdk'/'sdcc'/(name+'.c'),compiler)
    c=CPU(import_file(CPU().boot().sram,'sdccapp',data,117)).boot()
    assert c.command('sdccapp')==expected,c.text()
print('PASS: actual SDCC compilation, linking, packaging, native execution, initialized and zero data.')
