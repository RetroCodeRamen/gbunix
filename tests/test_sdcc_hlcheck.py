"""SDCC 4.6.2 dead-HL clobber: detection, rejection and the nine-task leader.

Root cause of the M2c3 "six spawns" observation. The leader
    int p[8],i; for(i=0;i<8;++i){p[i]=spawn((i&1)?A:B); ...}
is miscompiled by SDCC 4.6.2 SM83 (with or without the kernel: it also
happens with an ordinary extern function). HL holds &p[i] across the
ternary, `ldhl sp,#n` reloads HL with &i to test i&1, and spawn's result
is stored into i. With PIDs 2..7 the loop ends after six spawns, and p[]
is never written. The kernel wrote nothing into the frame, and static
storage is not affected.

This test checks:
  1. The scanner on hand-written basic blocks (positive and negative cases).
  2. Real SDCC: the defective source is refused by c_sdk.sdcc_build with
     MiscompileError, and the scanner names the dead address computation in
     the --no-peep listing.
  3. The same nine-descriptor workload as a leader with a static table and
     as a leader with a stack-local table (call argument hoisted): both
     spawn eight children, have all NDESC descriptors live at once, see
     eight distinct child PIDs and collect every exit status.
"""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from c_sdk import sdcc_hlcheck as H
from c_sdk.sdcc_build import build, MiscompileError, run
from c_sdk.process_sdk import pack_leader
from kernel import proctable as T
from tests.test import CPU, sym
from tests.test_stack import start
from tools.save_tool import import_file

compiler = sys.argv[1] if len(sys.argv) > 1 else 'sdcc'

# 1. Scanner on synthetic blocks.
bad = '_main::\n\tld\thl, #0\n\tadd\thl, sp\n\tadd\thl, bc\n\tldhl\tsp,\t#18\n\tld\ta, (hl)\n'
assert [(f, d) for f, _, d, _ in H.scan(bad)] == [('_main', 'add\thl, bc')], H.scan(bad)
ok_cases = [
    '_f::\n\tadd\thl, bc\n\tpush\thl\n\tldhl\tsp,\t#4\n',         # used by push
    '_f::\n\tadd\thl, bc\n\tld\ta, (hl)\n\tldhl\tsp,\t#4\n',        # used through (hl)
    '_f::\n\tadd\thl, bc\n00101$:\n\tldhl\tsp,\t#4\n',              # label ends block
    '_f::\n\tadd\thl, bc\n\tcall\t_g\n\tld\thl, #1\n',              # call ends block
    '_f::\n\tld\tl, a\n\tld\th, #0\n\tadd\thl, hl\n\tld\tc, l\n',   # partial writes used
    '_f::\n\tpop\thl\n\tpop\thl\n',                                 # discarding pops
    '_f::\n\tld\ta, (hl+)\n\tldhl\tsp,\t#2\n',                      # dead post-increment
    '_f::\n\tld\thl, #3\n\tld\tc, l\n\tld\thl, #4\n',               # read via ld c,l
]
for case in ok_cases:
    assert not H.scan(case), (case, H.scan(case))

COMMON = '#include "process.h"\n#include "gbunix.h"\n'
DEFECT = COMMON + r'''
int main(void){int p[8],i,s=0;
 for(i=0;i<8;++i){p[i]=spawn((i&1)?"/usr/bin/hd":"/usr/bin/hw");if(p[i]<0)return 1;}
 for(i=0;i<8;++i)s+=waitpid(p[i]);
 return s;}
'''
# The checks below run in the leader itself: it reports a distinct code for
# each failure, so the exit text tells which property broke.
BODY = r'''
 for(i=0;i<8;++i){p[i]=SPAWN;if(p[i]<2)return 1;}
 if(proc_info(0,PROC_SYS_LIVE)!=%(ndesc)d)return 4;
 if(spawn("/usr/bin/hw")!=SPAWN_NODESC)return 5;
 for(i=0;i<8;++i)for(j=0;j<i;++j)if(p[i]==p[j])return 6;
 for(i=0;i<32;++i)if(yield())return 2;
 for(i=0;i<8;++i)s+=waitpid(p[i]);
 if(s!=4*7+4*6)return 3;
 if(proc_info(0,PROC_SYS_LIVE)!=1)return 7;
 gb_puts(NAME);return 0;}
''' % {'ndesc': T.NDESC}
LEADERS = {
    'hstatic': COMMON + 'static int p[8],i,j,s;\n#define NAME "hstaticok"\n'
               '#define SPAWN spawn((i&1)?"/usr/bin/hd":"/usr/bin/hw")\nint main(void){' + BODY,
    'hlocal': COMMON + '#define NAME "hlocalok"\n#define SPAWN spawn(n)\n'
              'int main(void){int p[8],i,j,s=0;const char *n;\n'
              ' for(i=0;i<8;++i){n=(i&1)?"/usr/bin/hd":"/usr/bin/hw";p[i]=spawn(n);if(p[i]<2)return 1;}\n'
              + BODY.split('\n', 2)[2],
}
WORKERS = {
    'hw': COMMON + 'int main(void){int i;for(i=0;i<32;++i)if(yield())return 9;return 7;}\n',
    'hd': COMMON + r'''
static int deep(int n){volatile char b[150];int i;for(i=0;i<150;i+=30)b[i]=n;
 if(yield())return -1;return b[0]+b[120]-n;}
int main(void){int i;for(i=0;i<32;++i)if(deep(i)!=i)return 9;return 6;}
''',
}
assert T.NDESC == 9

with TemporaryDirectory() as td:
    f = Path(td) / 'defect.c'
    f.write_text(DEFECT)
    # 2. The unoptimised listing shows the dead address computation.
    flags = [compiler, '-msm83', '--sdcccall', '0', '--nostdlib', '--no-std-crt0',
             '-I' + str(Path(__file__).resolve().parents[1] / 'c_sdk/sdcc')]
    run(flags + ['--no-peep', '-S', str(f), '-o', str(Path(td) / 'np.asm')], td)
    found = H.scan((Path(td) / 'np.asm').read_text())
    assert [x[0] for x in found] == ['_main'] and 'add' in found[0][2] and 'ldhl' in found[0][3], found
    try:
        build(f, compiler)
    except MiscompileError as e:
        assert 'defect.c' in str(e) and '_main' in str(e), e
    else:
        raise AssertionError('defective image was packaged')
    # 3. Real runs.
    s = CPU().boot().sram
    for name, text in {**LEADERS, **WORKERS}.items():
        f = Path(td) / (name + '.c')
        f.write_text(text)
        img = build(f, compiler)
        s = import_file(s, name, pack_leader(img) if name in LEADERS else img, 117)

for name in LEADERS:
    c = CPU(bytearray(s)).boot()
    spawns = []
    start(c, name)
    while c.pc != 0xff80:
        if c.pc == sym['sd_spawn']:
            spawns.append(c.pc)
        c.step()
        assert len(spawns) < 64
    assert c.text() == name + 'ok', (name, c.text())
    assert len(spawns) == 9, (name, len(spawns))  # eight + the refused ninth
    print(name, 'eight spawns, all', T.NDESC, 'descriptors live, all collected')
print('sdcc hl check ok')
