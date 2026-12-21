"""V11 M3b: automatic admission and restore of live SDCC processes.

Real emitted kernel, real timer preemption (IrqCPU), independently compiled
SDCC GBX5 workloads, 128 KiB profile and mirrored 32 KiB profile.

Four ~3 KiB workers fill pool banks 2..5 (one per bank). Each keeps 2,600
bytes of BSS in a known pattern and exits nonzero the moment it differs, so
a worker that keeps answering (or is killed with 143) proved its image
survived every suspension. The leader (session root) checks:

* default off: a spawn that does not fit returns -4/-5 and nothing moves;
  a non-root child cannot enable the policy;
* automatic admission: with the policy on, the spawn succeeds; exactly one
  process (the blocked receiver, preferred over running workers) is
  suspended and the new image takes its bank;
* mail sent while it is suspended is kept; nothing restores it while the
  range is taken; when the admitted process is killed and reaped, the very
  same waitpid returns with the victim restored to its exact bank/address
  and generation, no backing left; it then receives the mail, checks its
  image and replies;
* manual isolation: an explicitly suspended worker stays T across releases
  and boundaries, and resumes explicitly;
* a victim killed while auto-suspended frees its backing at once;
* policy off again restores -4/-5 behaviour;
* ENOSPC variant (6 free blocks): the spawn keeps -4/-5, no backing leaks,
  the would-be victim stays resident and answers.

A process is left auto-suspended at exit; teardown reclaims it. The volume
is checked clean afterwards.

Usage: python -m tests.test_swap_auto [sdcc] [--measure]"""
import sys
from statistics import median
from tests.preempt_sources import SRC, COMMON
from tests.test_stack import start
from tests.test import sym
from tests.test_swap import SwapCPU, base_save, filled, images
from tools.save_tool import inspect
from kernel import proctable as T
from kernel.state import STACK_FAULT

MAP = 0x1c10
BIG = r'''
static unsigned char data[2600];
static int bad(void){unsigned int i;for(i=0;i<2600;++i)if(data[i]!=(unsigned char)(i*13+5))return 1;return 0;}
static void fill(void){unsigned int i;for(i=0;i<2600;++i)data[i]=(unsigned char)(i*13+5);}
'''
# The leader's mailbox holds one message: senders retry (yield) until it is free.
SRC['abig'] = (False, COMMON + BIG + r'''
int main(void){int p=proc_info(getpid(),PROC_PARENT);fill();while(send(p,1))yield();
 for(;;)if(bad())return 50;}
''')
SRC['arecv'] = (False, COMMON + BIG + r'''
int main(void){int m,p=proc_info(getpid(),PROC_PARENT);fill();while(send(p,1))yield();
 for(;;){m=recv_wait();if(bad())return 50;if(m==99)return 7;while(send(p,m+1))yield();}}
''')
SRC['apol'] = (False, COMMON + 'int main(void){return proc_swap_policy(1)==SWAP_DENIED?7:8;}\n')
SRC['alead'] = (True, COMMON + r'''
static int a,b,c,d,n,r,i,g,bank,base,fill;
#define CHK(e,k) do{if(!(e))return (k);}while(0)
#define OK(e,k) do{r=(e);if(r)return (k)*10-r;}while(0)
static int st(int p){return proc_info(p,PROC_STATE);}
static int susp(void){return proc_info(0,PROC_SYS_SUSPENDED);}
static int backing(void){return proc_info(0,PROC_SYS_BACKING);}
static int nofit(int e){return e==SPAWN_NOMEM||e==SPAWN_FRAGMENTED;}
static int zap(int p){return proc_kill_gen(p,proc_info(p,PROC_GENERATION))==0&&waitpid(p)==143;}
int main(void){
 fill=gb_raw_resolve("/home/fill1")>=0;
 CHK(proc_swap_policy(0)==0,1);                      /* off by default */
 n=spawn("/usr/bin/apol");CHK(n>=2,2);CHK(waitpid(n)==7,3);   /* root only */
 a=spawn("/usr/bin/arecv");b=spawn("/usr/bin/abig");c=spawn("/usr/bin/abig");d=spawn("/usr/bin/abig");
 CHK(a>=2&&b>=2&&c>=2&&d>=2,4);
 for(i=0;i<4;++i)CHK(recv_wait()==1,5);
 while(st(a)!=4)yield();                             /* a blocks in recv_wait */
 r=spawn("/usr/bin/abig");CHK(nofit(r),6);          /* policy off: unchanged */
 CHK(susp()==0&&backing()==0&&st(a)==4,7);
 CHK(proc_swap_policy(1)==0&&proc_swap_policy(1)==1,8);
 bank=proc_info(a,PROC_BANK);base=proc_info(a,PROC_BASE);g=proc_info(a,PROC_GENERATION);
 n=spawn("/usr/bin/abig");
 if(fill){
  CHK(nofit(n),9);
  CHK(susp()==0&&backing()==0&&proc_info(a,PROC_BANK)==bank,10);
  CHK(send(a,5)==0&&recv_wait()==6,11);
  CHK(send(a,99)==0&&waitpid(a)==7,12);
  CHK(zap(b)&&zap(c)&&zap(d),13);
  gb_puts("aleadok");return 0;
 }
 CHK(n>=2,14);
 CHK(st(a)==PROC_STATE_SUSPENDED&&proc_info(a,PROC_BANK)==0,15);
 CHK(st(b)!=PROC_STATE_SUSPENDED&&st(c)!=PROC_STATE_SUSPENDED&&st(d)!=PROC_STATE_SUSPENDED,16);
 CHK(susp()==1&&backing()==proc_info(a,PROC_BACKING)&&backing()>=6,17);
 CHK(proc_info(n,PROC_BANK)==bank,18);
 CHK(recv_wait()==1,19);                             /* the admitted image runs */
 CHK(send(a,5)==0,20);                               /* kept while suspended */
 for(i=0;i<6;++i)yield();
 CHK(st(a)==PROC_STATE_SUSPENDED,21);                /* range taken: stays T */
 CHK(zap(n),22);                                     /* reaping is a boundary */
 CHK(st(a)!=PROC_STATE_SUSPENDED,23);
 CHK(proc_info(a,PROC_BANK)==bank&&proc_info(a,PROC_BASE)==base&&proc_info(a,PROC_GENERATION)==g,24);
 CHK(susp()==0&&backing()==0,25);
 CHK(recv_wait()==6,26);                             /* got 5, image intact, replied */
 /* Manual T is never resumed automatically. */
 OK(proc_suspend(b,proc_info(b,PROC_GENERATION)),27);
 n=spawn("/usr/bin/abig");CHK(n>=2,28);CHK(recv_wait()==1,29);   /* fits: no eviction */
 CHK(susp()==1&&st(a)!=PROC_STATE_SUSPENDED,30);
 CHK(zap(n),31);
 for(i=0;i<6;++i)yield();
 CHK(st(b)==PROC_STATE_SUSPENDED,32);
 OK(proc_resume(b,proc_info(b,PROC_GENERATION)),33);
 CHK(susp()==0&&backing()==0,34);
 /* Again: the blocked receiver is the victim; kill it while suspended. */
 while(st(a)!=4)yield();
 n=spawn("/usr/bin/abig");CHK(n>=2,35);CHK(st(a)==PROC_STATE_SUSPENDED,36);CHK(recv_wait()==1,37);
 CHK(proc_kill_gen(a,g)==0&&susp()==0&&backing()==0,38);
 CHK(waitpid(a)==143,39);
 /* Off again: no automatic action. */
 CHK(proc_swap_policy(0)==1,40);
 r=spawn("/usr/bin/abig");CHK(nofit(r)&&susp()==0,41);
 /* On: one running worker is suspended; leave it for teardown. */
 CHK(proc_swap_policy(1)==0,42);
 r=spawn("/usr/bin/abig");CHK(r>=2&&susp()==1,43);
 gb_puts("aleadok");return 0;}
''')

MEASURE = '--measure' in sys.argv
NAMES = ('abig', 'arecv', 'apol', 'alead')


class AutoCPU(SwapCPU):
    """Also measures every swap_auto (spawn admission), swap_restore
    (boundary restore) and swap_boundary (the added syscall-entry hook)."""
    WATCH = ('swap_auto', 'swap_restore', 'swap_boundary')

    def __init__(self, sram=None, mask=None):
        super().__init__(sram, mask)
        self.entry = {sym[n]: n for n in self.WATCH}
        self.open = []
        self.done = {n: [] for n in self.WATCH}

    def step(self):
        if self.pc in self.entry and not any(o['pc'] == self.pc for o in self.open):
            self.open.append(dict(pc=self.pc, name=self.entry[self.pc], ret=self.m[self.sp] | self.m[self.sp + 1] << 8,
                                  sp=self.sp, n=0, low=self.sp, sram_w=0))
        super().step()
        for o in list(self.open):
            o['n'] += 1
            o['low'] = min(o['low'], self.sp)
            if self.pc == o['ret'] and self.sp == o['sp'] + 2:
                o['de'] = self.pair(1); o['carry'] = self.c
                self.done[o['name']].append(o)
                self.open.remove(o)

    def write(self, a, v):
        for o in self.open:
            if 0xa000 <= a < 0xc000:
                o['sram_w'] += 1
        return super().write(a, v)


def run(s, mask, period, label, fill=False):
    c = AutoCPU(bytearray(s), mask=mask).boot()
    c.period = period
    start(c, 'alead')
    for _ in range(120_000_000):
        if c.pc == 0xff80:
            break
        c.step()
    else:
        raise AssertionError(('timeout', hex(c.pc), c.text()))
    assert c.text() == 'aleadok' and c.m[STACK_FAULT] == 0, (label, c.text(), c.m[STACK_FAULT])
    files, claimed, errors = inspect(c.sram)
    assert not errors, errors
    assert 2 not in c.sram[MAP:MAP + 240]
    assert not any(c.m[T.STATE + d] for d in range(T.NDESC))
    auto = c.done['swap_auto']
    ok = [o for o in auto if not o['carry']]
    rest = [o for o in c.done['swap_restore'] if o['de'] == 0]
    if fill:
        assert len(auto) == 1 and not ok, [(o['de'], o['carry']) for o in auto]
        assert not rest
    else:
        # Admissions: the receiver twice and one worker at the end.
        assert len(ok) == 3, [(o['de'], o['carry']) for o in auto]
        assert len(rest) == 1, len(rest)
    low = min(o['low'] for o in auto + c.done['swap_restore']) & 255
    print(f'PASS {label} period {period}: {len(ok)} automatic admissions, {len(rest)} automatic '
          f'restores, {len(c.calls)} explicit proc_swap calls; lowest SP in M3b services CF{low:02X}')
    if MEASURE or period == 1499:
        def stat(xs, key='n'):
            v = [x[key] for x in xs]
            return f'{min(v)}..{max(v)}' if v else '-'
        idle = [o for o in c.done['swap_restore'] if o['de'] == 1]
        print(f'  admission (swap_auto incl. pick + suspend): {stat(ok)} instr, SRAM writes {stat(ok, "sram_w")}')
        print(f'  refused admission (policy on, no space): {stat([o for o in auto if o["carry"]])} instr')
        print(f'  restore (swap_restore incl. resume): {stat(rest)} instr; '
              f'pass with nothing to restore: {stat(idle)} instr')
        quiet = [o['n'] for o in c.done['swap_boundary'] if o['n'] < 50]
        print(f'  swap_boundary with nothing pending (added to yield/sleep/recv_wait/waitpid): '
              f'{min(quiet) if quiet else "-"}..{max(quiet) if quiet else "-"} instr, '
              f'{len(quiet)} of {len(c.done["swap_boundary"])} calls')
        if c.switch:
            print(f'  preemptive context switch (ISR entry..RETI): median {median(c.switch)} instr, '
                  f'{len(c.switch)} samples')
    return c


if __name__ == '__main__':
    compiler = next((a for a in sys.argv[1:] if not a.startswith('--')), 'sdcc')
    imgs = images(compiler, NAMES)
    for mask, label in ((None, '128K'), (3, '32K')):
        s = base_save(mask, imgs)
        assert not inspect(s)[2]
        for period in (397, 1499) if not MEASURE else (1499,):
            run(s, mask, period, label)
        run(filled(s, 6), mask, 1499, label + ' with 6 free blocks (ENOSPC)', fill=True)
    print('PASS: V11 M3b automatic admission, exact restore, manual isolation, kill, '
          'policy off, ENOSPC rollback, teardown reclaim on both profiles.')
