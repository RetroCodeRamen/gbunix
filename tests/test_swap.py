"""V11 M3: actual SRAM-backed suspend/resume of live SDCC processes.

Real emitted kernel, real timer preemption (IrqCPU), independently compiled
SDCC GBX5 workloads, on the 128 KiB profile and the mirrored 32 KiB profile.
The worker keeps mutable globals, a heap allocation reached through a
pointer, a stack array and a register probe that is interrupted at arbitrary
instructions; it exits with a nonzero code the moment anything differs, so
the final status 143 (killed by the leader) proves every check passed after
every suspend/resume cycle.

Usage: python -m tests.test_swap [sdcc] [--measure]"""
import sys
from statistics import median
from tests.preempt_harness import IrqCPU
from tests.preempt_sources import SRC, COMMON, PROBE, compile_all
from tests.test_stack import start
from tests.test import sym
from tools.save_tool import import_file, inspect, capacity
from kernel import proctable as T
from kernel.state import STACK_FAULT, CURRENT_PID

MAP = 0x1c10
SD_SWAP = 0x3138

# sys_alloc (ABI 3033): BC = size -> HL pointer or 0/carry.
HALLOC = r'''
static void *halloc(unsigned int n) __naked {
 (void)n;
__asm
	ldhl	sp, #2
	ld	c, (hl)
	inc	hl
	ld	b, (hl)
	call	0x3033
	ld	d, h
	ld	e, l
	ret
__endasm;
}
'''
SRC['swork'] = (False, COMMON + PROBE + HALLOC + r'''
static unsigned char data[640];
static unsigned char *volatile heap;
static unsigned char *volatile ptr;
static volatile unsigned int iter;
int main(void){unsigned char local[32];unsigned int i,k;int r;
 heap=(unsigned char*)halloc(300);if(!heap)return 60;
 for(i=0;i<640;++i)data[i]=(unsigned char)(i*7+3);
 for(i=0;i<300;++i)heap[i]=(unsigned char)(i^0xc3);
 ptr=data+600;
 for(i=0;i<32;++i)local[i]=(unsigned char)(i^0x5a);
 if(send(proc_info(getpid(),PROC_PARENT),1))return 61;
 for(k=0;;++k){
  seed=(unsigned char)(k*37+11);probe();r=check(seed);if(r)return r;
  for(i=0;i<640;++i)if(data[i]!=(unsigned char)(i*7+3))return 50;
  for(i=0;i<300;++i)if(heap[i]!=(unsigned char)(i^0xc3))return 53;
  if(*ptr!=(unsigned char)(600*7+3))return 51;
  for(i=0;i<32;++i)if(local[i]!=(unsigned char)(i^0x5a))return 52;
  ++iter;
 }}
''')
SRC['swnap'] = (False, COMMON + 'int main(void){if(sleep_ticks(200))return 9;return 5;}\n')
SRC['swlease'] = (False, COMMON + '#include "memory.h"\n'
                  'int main(void){if(bank_alloc()<0)return 9;for(;;);}\n')
SRC['swlead'] = (True, COMMON + r'''
static int w,g,r,x,i,k,base,bank,bytes,blocks,d,fill;
static unsigned int before;
#define CHK(c,n) do{if(!(c))return (n);}while(0)
#define OK(e,n) do{r=(e);if(r)return (n)*10-r;}while(0)
static int alive(int p){int s=proc_info(p,PROC_STATE);return s>0;}
int main(void){
 fill=gb_raw_resolve("/home/fill1")>=0;
 w=spawn("/usr/bin/swork");CHK(w>=2,1);
 CHK(recv_wait()==1,2);
 for(i=0;i<4;++i)yield();
 g=proc_info(w,PROC_GENERATION);bytes=proc_info(w,PROC_BYTES);
 base=proc_info(w,PROC_BASE);bank=proc_info(w,PROC_BANK);
 before=proc_info(0,PROC_SYS_FREE_BYTES);
 /* Refusals change nothing. */
 CHK(proc_swap(w,g,3)==SWAP_INVALID,3);
 CHK(proc_suspend(w,g+1)==SWAP_NOPROC,4);
 CHK(proc_suspend(getpid(),proc_info(getpid(),PROC_GENERATION))==SWAP_DENIED,5);
 CHK(proc_resume(w,g)==SWAP_BUSY,6);
 CHK(proc_info(0,PROC_SYS_BACKING)==0&&proc_info(0,PROC_SYS_SUSPENDED)==0,7);
 if(fill){
  CHK(proc_suspend(w,g)==SWAP_NOSPACE,8);
  CHK(proc_info(w,PROC_STATE)!=PROC_STATE_SUSPENDED&&proc_info(0,PROC_SYS_BACKING)==0,9);
  CHK(gb_unlink("/home/fill1")==0,10);gb_unlink("/home/fill2");
 }
 x=spawn("/usr/bin/swlease");CHK(x>=2,11);
 for(i=0;i<4;++i)yield();
 CHK(alive(x),14);
 CHK(proc_suspend(x,proc_info(x,PROC_GENERATION))==SWAP_UNSUPPORTED,12);
 CHK(proc_kill_gen(x,proc_info(x,PROC_GENERATION))==0&&waitpid(x)==143,13);
 /* Cycles at different preemption points. */
 for(k=0;k<3;++k){
  OK(proc_suspend(w,g),2+k);
  CHK(proc_info(w,PROC_STATE)==PROC_STATE_SUSPENDED,14);
  CHK(proc_info(w,PROC_BANK)==0&&proc_info(w,PROC_BASE)==0&&proc_info(w,PROC_BYTES)==0,15);
  CHK(proc_info(w,PROC_IMAGE)==bytes,16);
  blocks=proc_info(w,PROC_BACKING);CHK(blocks>=1&&blocks<=9,17);
  CHK(proc_info(0,PROC_SYS_BACKING)==blocks&&proc_info(0,PROC_SYS_SUSPENDED)==1,18);
  CHK((unsigned)proc_info(0,PROC_SYS_FREE_BYTES)==before+(unsigned)bytes,19);
  CHK(proc_suspend(w,g)==SWAP_BUSY,20);
  CHK(proc_info(w,PROC_GENERATION)==g,21);
  d=proc_info(w,PROC_DISPATCHES);for(i=0;i<6;++i)yield();
  CHK(proc_info(w,PROC_DISPATCHES)==d,22);
  if(k==1){
   /* Same-address restore is blocked while another image is there. */
   x=spawn("/usr/bin/spin");CHK(x>=2,23);
   CHK(proc_info(x,PROC_BANK)==bank&&proc_info(x,PROC_BASE)==base,24);
   CHK(proc_resume(w,g)==SWAP_ADDRINUSE,25);
   CHK(proc_info(w,PROC_STATE)==PROC_STATE_SUSPENDED&&proc_info(0,PROC_SYS_BACKING)==blocks,26);
   CHK(proc_kill_gen(x,proc_info(x,PROC_GENERATION))==0&&waitpid(x)==143,27);
  }
  OK(proc_resume(w,g),5+k);
  CHK(proc_info(w,PROC_BANK)==bank&&proc_info(w,PROC_BASE)==base&&proc_info(w,PROC_BYTES)==bytes,28);
  CHK(proc_info(0,PROC_SYS_BACKING)==0&&proc_info(0,PROC_SYS_SUSPENDED)==0,29);
  CHK((unsigned)proc_info(0,PROC_SYS_FREE_BYTES)==before,30);
  d=proc_info(w,PROC_DISPATCHES);
  while(proc_info(w,PROC_DISPATCHES)<d+3+k)yield();
  CHK(alive(w),31);
 }
 /* Blocked receiver: mail sent while suspended is kept and delivered. */
 x=spawn("/usr/bin/rw");CHK(x>=2,32);
 for(i=0;i<4;++i)yield();
 OK(proc_suspend(x,proc_info(x,PROC_GENERATION)),9);
 CHK(send(x,42)==0,33);for(i=0;i<4;++i)yield();
 CHK(proc_info(x,PROC_STATE)==PROC_STATE_SUSPENDED,34);
 OK(proc_resume(x,proc_info(x,PROC_GENERATION)),10);
 CHK(waitpid(x)==42,35);
 /* Sleeper: the sleep is paused while suspended, then completes. */
 x=spawn("/usr/bin/swnap");CHK(x>=2,36);yield();
 OK(proc_suspend(x,proc_info(x,PROC_GENERATION)),11);
 for(i=0;i<8;++i)yield();
 OK(proc_resume(x,proc_info(x,PROC_GENERATION)),12);
 CHK(waitpid(x)==5,37);
 /* Kill while suspended: status 143, backing released at once. */
 OK(proc_suspend(w,g),13);
 CHK(proc_kill_gen(w,g)==0,38);
 CHK(proc_info(0,PROC_SYS_BACKING)==0&&proc_info(0,PROC_SYS_SUSPENDED)==0,39);
 CHK(waitpid(w)==143,40);
 CHK(proc_suspend(w,g)==SWAP_NOPROC&&proc_resume(w,g)==SWAP_NOPROC,41);
 /* Slot reuse: the new holder of the descriptor has a new generation. */
 x=spawn("/usr/bin/spin");CHK(x>=2,42);
 CHK(proc_resume(x,g)==SWAP_NOPROC||proc_info(x,PROC_GENERATION)!=g,43);
 OK(proc_suspend(x,proc_info(x,PROC_GENERATION)),14);
 /* Leave it suspended: group teardown must reclaim the backing. */
 CHK(proc_info(0,PROC_SYS_SUSPENDED)==1,44);
 gb_puts("swleadok");return 0;}
''')

import os
MEASURE = '--measure' in sys.argv
CACHE = os.environ.get('GBUNIX_SDCC_CACHE')


def heap_image(name, compiler):
    # The worker is an ordinary kind-0 image: only those get the raw bump heap.
    import hashlib
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from c_sdk.sdcc_build import build
    text = SRC[name][1]
    key = hashlib.sha256(text.encode()).hexdigest()[:16]
    cached = Path(CACHE) / f'{name}-k0-{key}.gbx' if CACHE else None
    if cached and cached.exists():
        return cached.read_bytes()
    with TemporaryDirectory() as td:
        f = Path(td) / (name + '.c'); f.write_text(text)
        data = build(f, compiler, kind=0)
    if cached:
        cached.write_bytes(data)
    return data


def images(compiler, names):
    out = compile_all(compiler, names=set(names) - {'swork'}, cache=CACHE)
    if 'swork' in names:
        out['swork'] = heap_image('swork', compiler)
    return out


class SwapCPU(IrqCPU):
    """IrqCPU on a (possibly mirrored) cartridge that measures every proc_swap."""
    def __init__(self, sram=None, mask=None):
        super().__init__(sram)
        self.mask = mask
        self.active = None
        self.calls = []
        self.isr_n = None
        self.isr_from = None
        self.switch = []
        self.on_enter = None    # f(cpu, call index) before the service runs
        self.on_exit = None     # f(cpu, call record) after it returns
        self.flip_write = None  # (call index, n): corrupt the n-th SRAM write of that call

    def write(self, a, v):
        if self.mask is not None and 0x4000 <= a < 0x6000:
            v &= self.mask
        if self.active and 0xa000 <= a < 0xc000:
            self.active['sram_w'] += 1
            if self.flip_write == (len(self.calls), self.active['sram_w']):
                v ^= 0x5a
        return super().write(a, v)

    def read(self, a):
        if self.active and 0xa000 <= a < 0xc000:
            self.active['sram_r'] += 1
        return super().read(a)

    def step(self):
        if self.active is None and self.pc == SD_SWAP:
            arg = lambda k: self.m[self.sp + k] | self.m[self.sp + k + 1] << 8
            self.active = dict(ret=arg(0), sp=self.sp, op=arg(6), n=0, sram_w=0, sram_r=0,
                               free=free_bytes(self))
            if self.on_enter:
                self.on_enter(self, len(self.calls))
        was = self.in_isr
        cur = self.m[CURRENT_PID]
        super().step()
        if not was and self.in_isr:
            self.isr_n, self.isr_from = 0, cur
        elif self.in_isr and self.isr_n is not None:
            self.isr_n += 1
        elif was and not self.in_isr and self.isr_n is not None:
            if self.m[CURRENT_PID] != self.isr_from:
                self.switch.append(self.isr_n + 1)
            self.isr_n = None
        if self.active:
            a = self.active
            a['n'] += 1
            if self.pc == a['ret'] and self.sp == a['sp'] + 2:
                a['de'] = self.pair(1)
                a['free_after'] = free_bytes(self)
                self.calls.append(a)
                self.active = None
                if self.on_exit:
                    self.on_exit(self, a)


def free_bytes(c):
    total = 0
    for bank in T.POOL_BANKS:
        if c.m[T.LEASES + bank - T.POOL_BANKS[0]]:
            continue
        used = sum(c.m[T.XLAST + d] - c.m[T.XBASE + d] + 1 for d in range(T.NDESC)
                   if c.m[T.BANK + d] == bank)
        total += T.BANK_BYTES - 16 * used
    return total


def base_save(mask, imgs):
    s = SwapCPU(mask=mask).boot().sram
    for n, img in imgs.items():
        s = import_file(s, n, img, 117)
    return s


def filled(s, leave):
    # Leave exactly `leave` free blocks with real files (/home/fill1, fill2).
    cap = capacity(s)
    for name in ('fill1', 'fill2'):
        free = sum(1 for i in range(1, cap + 1) if not s[MAP + i - 1])
        need = min(free - leave, 130)
        if need > 0:
            s = import_file(s, name, bytes((i * 13) & 255 for i in range(need * 504)), 4)
    assert sum(1 for i in range(1, cap + 1) if not s[MAP + i - 1]) == leave
    return s


def run(s, mask, period, label):
    c = SwapCPU(bytearray(s), mask=mask).boot()
    c.period = period
    start(c, 'swlead')
    for _ in range(60_000_000):
        if c.pc == 0xff80:
            break
        c.step()
    else:
        raise AssertionError(('timeout', hex(c.pc), c.text()))
    assert c.text() == 'swleadok' and c.m[STACK_FAULT] == 0, (label, c.text(), c.m[STACK_FAULT])
    # Teardown reclaimed the backing of the process left suspended; the
    # volume is consistent and holds no map-2 entries.
    files, claimed, errors = inspect(c.sram)
    assert not errors, errors
    assert 2 not in c.sram[MAP:MAP + 240]
    assert not any(c.m[T.STATE + d] for d in range(T.NDESC))
    ok = [a for a in c.calls if a['de'] == 0]
    sus = [a for a in ok if a['op'] == 1]
    res = [a for a in ok if a['op'] == 2]
    assert len(sus) == 7 and len(res) == 5, (len(sus), len(res))
    worker = sus[:3]
    gain = [a['free_after'] - a['free'] for a in worker]
    assert len(set(gain)) == 1 and gain[0] > 0
    print(f'PASS {label} period {period}: {len(c.calls)} proc_swap calls, '
          f'{len(sus)} suspends, {len(res)} resumes, worker image {gain[0]} B returned to the pool')
    if MEASURE or period == 1499:
        def stat(xs, key):
            v = [x[key] for x in xs]
            return f'{min(v)}..{max(v)}'
        print(f'  worker suspend: {stat(worker, "n")} instr, SRAM writes {stat(worker, "sram_w")}, '
              f'reads {stat(worker, "sram_r")}')
        print(f'  worker resume:  {stat(res[:3], "n")} instr, SRAM writes {stat(res[:3], "sram_w")}, '
              f'reads {stat(res[:3], "sram_r")}')
        refusals = [a for a in c.calls if a['de'] != 0]
        print(f'  refusals: {len(refusals)} calls, {stat(refusals, "n")} instr, '
              f'SRAM writes {stat(refusals, "sram_w")}')
        if c.switch:
            print(f'  preemptive context switch (ISR entry..RETI): median {median(c.switch)} instr, '
                  f'{len(c.switch)} samples')
        print(f'  pool free bytes before/after worker suspend: {worker[0]["free"]} -> '
              f'{worker[0]["free_after"]}')
    return c


if __name__ == '__main__':
    compiler = next((a for a in sys.argv[1:] if not a.startswith('--')), 'sdcc')
    imgs = images(compiler, ('swork', 'swlease', 'swlead', 'spin', 'rw', 'swnap'))
    for mask, label in ((None, '128K'), (3, '32K')):
        s = base_save(mask, imgs)
        assert not inspect(s)[2]
        for period in (397, 1499) if not MEASURE else (1499,):
            run(s, mask, period, label)
        run(filled(s, 6), mask, 1499, label + ' with 6 free blocks (ENOSPC first)')
    print('PASS: V11 M3 suspend/resume preserves data, heap, pointers, stack and registers; '
          'refusals, stale generation, blocked restore, kill, mail, sleep, exhaustion, teardown reclaim.')
