"""Independently compiled M2d workloads (SDCC, GBX5), shared by the tests
and tools/benchmark_m2d.py. Leaders are packed as group leaders."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory

COMMON = '#include "process.h"\n#include "gbunix.h"\n#include <unistd.h>\n#include <fcntl.h>\n'

# Register probe. Loads a seed-derived pattern into A, F, B, C, D, E, H, L,
# records SP, pushes all four pairs (snapshot 1), runs a 48-instruction
# window that changes nothing, records SP again and pushes all four pairs
# (snapshot 2). Interrupts may land at any of these instruction boundaries.
NOPS = '\n'.join(['\tnop'] * 48)
PROBE = r'''
static volatile unsigned char seed;
static unsigned char snap[16];
static unsigned int sp0, sp1;
static void probe(void) __naked {
__asm
	ld	a, (_seed)
	ld	b, a
	xor	a, #0x3c
	ld	c, a
	ld	a, (_seed)
	add	a, #0x11
	ld	d, a
	ld	a, (_seed)
	cpl
	ld	e, a
	ld	a, (_seed)
	xor	a, #0xa5
	ld	h, a
	ld	a, (_seed)
	add	a, #0x77
	ld	l, a
	ld	a, (_seed)
	cp	a, #0x80
	ld	(_sp0), sp
	push	af
	push	bc
	push	de
	push	hl
''' + NOPS + r'''
	ld	(_sp1), sp
	push	af
	push	bc
	push	de
	push	hl
	ld	hl, #0
	add	hl, sp
	ld	de, #_snap
	ld	b, #16
00001$:
	ld	a, (hl+)
	ld	(de), a
	inc	de
	dec	b
	jr	nz, 00001$
	add	sp, #16
	ret
__endasm;
}
/* Snapshot order from SP upwards: L H E D C B F A, then the first copy. */
static int check(unsigned char s){
 unsigned char want[8],k;
 want[0]=s+0x77;want[1]=s^0xa5;want[2]=~s;want[3]=s+0x11;want[4]=s^0x3c;want[5]=s;
 want[6]=(s==0x80?0x80:0)|0x40|(s<0x80?0x10:0);want[7]=s;
 if(sp1!=sp0-8)return 20;
 for(k=0;k<8;++k){if(snap[k]!=want[k])return 21+k;if(snap[8+k]!=want[k])return 31+k;}
 return 0;
}
'''

SRC = {
    # Leader-independent workers.
    'spin': (False, COMMON + 'int main(void){for(;;);}\n'),
    'spinfd': (False, COMMON + 'int main(void){int fd=open("/usr/bin/spin",O_RDONLY);if(fd<0)return 1;for(;;);}\n'),
    'preg': (False, COMMON + PROBE + r'''
int main(void){unsigned char canary[8],i;unsigned int n;int r;
 for(i=0;i<8;++i)canary[i]=0x5a^i;
 for(n=0;n<240;++n){seed=(unsigned char)(n*37+11);probe();r=check(seed);if(r)return r;
  for(i=0;i<8;++i)if(canary[i]!=(0x5a^i))return 40;}
 return 0;}
'''),
    # A probe at depth: ~150 bytes of frame below main.
    'pdeep': (False, COMMON + PROBE + r'''
static int deep(unsigned char n){volatile char b[150];unsigned char i;int r;for(i=0;i<150;i+=15)b[i]=n^i;
 seed=n;probe();r=check(n);if(r)return r;for(i=0;i<150;i+=15)if(b[i]!=(char)(n^i))return 41;return 0;}
int main(void){unsigned int n;int r;for(n=0;n<120;++n){r=deep((unsigned char)(n*13+5));if(r)return r;}return 0;}
'''),
    'bw': (False, COMMON + 'int main(void){int i;for(i=0;i<32;++i)if(yield())return 9;return 7;}\n'),
    'bd': (False, COMMON + r'''
static int deep(int n){volatile char b[150];int i;for(i=0;i<150;i+=30)b[i]=n;
 if(yield())return -1;return b[0]+b[120]-n;}
int main(void){int i;for(i=0;i<32;++i)if(deep(i)!=i)return 9;return 6;}
'''),
    'bs': (False, COMMON + 'int main(void){if(sleep_ticks(4))return 9;return 5;}\n'),
    'bz': (False, COMMON + 'int main(void){return 0;}\n'),
    'rw': (False, COMMON + 'int main(void){return recv_wait();}\n'),
    # A foreground child that owns the terminal and runs its own foreground
    # spinner, so killing it orphans a live grandchild.
    'orph': (False, COMMON + r'''
int main(void){int p=spawn_fg("/usr/bin/spin","");if(p<0)return 2;return waitpid(p);}
'''),
    # Nine descriptors: leader + spin, spinfd, two probes, a shallow and a
    # deep yielder, a sleeper and a blocked receiver. Then kills, stale
    # generation, reuse, foreground kill and orphan termination.
    'pmix': (True, COMMON + r'''
static int p[8],i,s,g,q,f;
static const char *const names[8]={"/usr/bin/spin","/usr/bin/preg","/usr/bin/pdeep","/usr/bin/bw",
 "/usr/bin/bd","/usr/bin/bs","/usr/bin/rw","/usr/bin/spinfd"};
static int fail(int c){return c;}
int main(void){
 for(i=0;i<8;++i){p[i]=spawn(names[i]);if(p[i]<2)return fail(1);}
 if(proc_info(0,PROC_SYS_LIVE)!=9)return fail(2);
 if(waitpid(p[1]))return fail(3);
 if(waitpid(p[2]))return fail(4);
 if(send(p[6],42)||waitpid(p[6])!=42)return fail(5);
 if(waitpid(p[3])!=7||waitpid(p[4])!=6||waitpid(p[5])!=5)return fail(6);
 while(proc_info(p[7],PROC_FDS)<=0)yield();
 if(send(p[0],9)||proc_info(p[0],PROC_MAIL)<=0)return fail(7);
 g=proc_info(p[0],PROC_GENERATION);
 if(proc_kill_gen(p[0],g)||waitpid(p[0])!=143)return fail(8);
 if(proc_kill_gen(p[0],g)>=0)return fail(9);
 if(proc_kill_gen(p[7],proc_info(p[7],PROC_GENERATION))||waitpid(p[7])!=143)return fail(10);
 if(proc_info(0,PROC_SYS_LIVE)!=1)return fail(11);
 q=spawn("/usr/bin/bz");if(q<2||proc_info(q,PROC_FDS)||proc_info(q,PROC_MAIL)||waitpid(q))return fail(12);
 f=spawn_fg("/usr/bin/spin","");if(f<2)return fail(13);
 for(i=0;i<4;++i)yield();
 if(proc_kill_gen(f,proc_info(f,PROC_GENERATION))||waitpid(f)!=143)return fail(14);
 f=spawn_fg("/usr/bin/bz","");if(f<2||waitpid(f))return fail(15);
 f=spawn_fg("/usr/bin/orph","");if(f<2)return fail(16);
 while(proc_info(0,PROC_SYS_LIVE)<3)yield();
 if(proc_kill_gen(f,proc_info(f,PROC_GENERATION))||waitpid(f)!=143)return fail(17);
 if(proc_info(0,PROC_SYS_LIVE)!=1)return fail(18);
 gb_puts("pmixok");return 0;}
'''),
    # Wake latency beside a CPU hog: 16 one-tick sleeps while spin runs.
    'sl16': (False, COMMON + 'int main(void){int i;for(i=0;i<16;++i)if(sleep_ticks(1))return 9;return 5;}\n'),
    'pnap': (True, COMMON + r'''
int main(void){int a=spawn("/usr/bin/spin"),b=spawn("/usr/bin/sl16");
 if(a<2||b<2||waitpid(b)!=5)return 1;
 if(proc_kill_gen(a,proc_info(a,PROC_GENERATION))||waitpid(a)!=143)return 2;
 gb_puts("pnapok");return 0;}
'''),
    # Raw SRAM mapper app beside a spinner (diagsram disables IME itself).
    'pdiag': (True, COMMON + r'''
int main(void){int a=spawn("/usr/bin/spin"),b=spawn("/usr/bin/diagsram");
 if(a<2||b<2)return 1;if(waitpid(b))return 2;
 if(proc_kill_gen(a,proc_info(a,PROC_GENERATION))||waitpid(a)!=143)return 3;
 gb_puts("pdiagok");return 0;}
'''),
}


def compile_all(compiler, names=None, cache=None):
    """name -> GBX bytes (leaders packed), compiled once per source text."""
    from c_sdk.sdcc_build import build
    from c_sdk.process_sdk import pack_leader
    out = {}
    with TemporaryDirectory() as td:
        for name, (leader, text) in SRC.items():
            if names and name not in names:
                continue
            key = hashlib.sha256(text.encode()).hexdigest()[:16]
            cached = Path(cache) / f'{name}-{key}.gbx' if cache else None
            if cached and cached.exists():
                out[name] = cached.read_bytes()
                continue
            f = Path(td) / (name + '.c')
            f.write_text(text)
            data = build(f, compiler)
            data = pack_leader(data) if leader else data
            if cached:
                cached.parent.mkdir(parents=True, exist_ok=True)
                cached.write_bytes(data)
            out[name] = data
    return out
