"""V11 M3: fault injection around actual suspend/resume (both SRAM profiles).

The harness perturbs only what a real failure would: the write-block flag,
a pending redo marker, a descriptor's segment bits, one SRAM write during
the copy (a bad cell), one payload byte or one map entry of a suspended
image (decay, or an offline map rebuild). The leader asserts the exact
result codes; the worker self-checks its whole image continuously, so its
survival after a refused or rolled-back suspend proves nothing changed.

Usage: python -m tests.test_swap_faults [sdcc]"""
import sys
from tests.preempt_sources import SRC, COMMON
from tests.test_swap import SwapCPU, images, base_save, MAP
from tests.test_stack import start
from tools.save_tool import inspect, addr
from kernel import proctable as T
from kernel.state import STACK_FAULT

JFAULT = 0xcb27
MARKER = 0x1e05          # SRAM offset of the redo marker 0xBE05

SRC['swfault'] = (True, COMMON + r'''
static int w,g,f,t,i,d;
#define CHK(c,n) do{if(!(c))return (n);}while(0)
static int alive(int q){return proc_info(q,PROC_STATE)>0;}
static int resident(void){return proc_info(w,PROC_STATE)!=PROC_STATE_SUSPENDED&&
 proc_info(w,PROC_BANK)>0&&proc_info(0,PROC_SYS_BACKING)==0&&proc_info(0,PROC_SYS_SUSPENDED)==0;}
int main(void){
 w=spawn("/usr/bin/swork");CHK(w>=2,1);CHK(recv_wait()==1,2);
 g=proc_info(w,PROC_GENERATION);
 CHK(proc_suspend(w,g)==SWAP_BUSY,3);         /* 0: volume write-blocked */
 CHK(resident(),4);
 CHK(proc_suspend(w,g)==SWAP_BUSY,5);         /* 1: redo marker pending */
 CHK(proc_suspend(w,g)==SWAP_UNSUPPORTED,6);  /* 2: GBX6 segment bits */
 CHK(proc_suspend(w,g)==SWAP_WRITEFAIL,7);    /* 3: one SRAM write corrupted */
 CHK(resident(),8);
 d=proc_info(w,PROC_DISPATCHES);while(proc_info(w,PROC_DISPATCHES)<d+3)yield();CHK(alive(w),9);
 f=spawn_fg("/usr/bin/orph","");CHK(f>=2,10);
 while(proc_info(0,PROC_SYS_LIVE)<4)yield();
 for(t=proc_next(0);t>0;t=proc_next(t))if(proc_info(t,PROC_PARENT)==f)break;
 CHK(t>0,11);
 CHK(proc_suspend(f,proc_info(f,PROC_GENERATION))==SWAP_UNSUPPORTED,12); /* 4: ancestor */
 CHK(proc_suspend(t,proc_info(t,PROC_GENERATION))==SWAP_UNSUPPORTED,13); /* 5: terminal owner */
 CHK(proc_kill_gen(f,proc_info(f,PROC_GENERATION))==0&&waitpid(f)==143,14);
 while(proc_info(0,PROC_SYS_LIVE)>2)yield();
 CHK(alive(w),15);
 CHK(proc_suspend(w,g)==0,16);                /* 6: then a payload byte decays */
 CHK(proc_resume(w,g)==SWAP_LOST,17);         /* 7 */
 CHK(proc_info(0,PROC_SYS_BACKING)==0&&proc_info(0,PROC_SYS_SUSPENDED)==0,18);
 CHK(waitpid(w)==139,19);
 w=spawn("/usr/bin/swork");CHK(w>=2,20);CHK(recv_wait()==1,21);g=proc_info(w,PROC_GENERATION);
 CHK(proc_suspend(w,g)==0,22);                /* 8: then a map entry is lost */
 CHK(proc_resume(w,g)==SWAP_LOST,23);         /* 9 */
 CHK(waitpid(w)==139,24);
 CHK(proc_info(0,PROC_SYS_BACKING)==0&&proc_info(0,PROC_SYS_LIVE)==1,25);
 gb_puts("swfaultok");return 0;}
''')


def suspended_record(c):
    d = next(d for d in range(T.NDESC) if c.m[T.STATE + d] & T.S_SUSPENDED)
    o = T.SWAPS - 0xd000 + 16 * d
    rec = c.wram[6][o:o + 16]
    return d, rec[6:6 + rec[3]]


def run(s, mask, label):
    c = SwapCPU(bytearray(s), mask=mask).boot()
    c.period = 1499
    saved = {}

    def enter(c, i):
        if i == 0:
            c.m[JFAULT] = 1
        elif i == 1:
            saved['marker'] = c.sram[MARKER]; c.sram[MARKER] = 0xa9
        elif i == 2:
            d = next(d for d in range(1, T.NDESC) if c.m[T.FLAGS + d] & T.F_DYN)
            saved['flags'] = (d, c.m[T.FLAGS + d]); c.m[T.FLAGS + d] |= 0x20
        elif i == 3:
            c.flip_write = (3, 300)          # inside the first block's payload

    def leave(c, a):
        i = len(c.calls) - 1
        # Only reservations, and frees of a lost image's backing, write SRAM.
        assert a['sram_w'] == 0 or i in (3, 6, 7, 8, 9), (i, a)
        if i == 0:
            c.m[JFAULT] = 0
        elif i == 1:
            c.sram[MARKER] = saved['marker']
        elif i == 2:
            d, f = saved['flags']; c.m[T.FLAGS + d] = f
        elif i == 3:
            c.flip_write = None
            # Rolled back: no backing left, image resident and untouched.
            assert 2 not in c.sram[MAP:MAP + 240]
        elif i == 6:
            _, blocks = suspended_record(c)
            c.sram[addr(blocks[-1]) + 5 + 17] ^= 1
        elif i == 8:
            _, blocks = suspended_record(c)
            c.sram[MAP + blocks[0] - 1] = 0
    c.on_enter, c.on_exit = enter, leave
    start(c, 'swfault')
    for _ in range(60_000_000):
        if c.pc == 0xff80:
            break
        c.step()
    else:
        raise AssertionError(('timeout', hex(c.pc), [(a['op'], hex(a['de'])) for a in c.calls],
                              [(d, c.m[T.STATE + d], c.m[T.FLAGS + d], c.m[T.PARENTS + d], c.m[T.EXIT + d])
                               for d in range(T.NDESC) if c.m[T.FLAGS + d]]))
    assert c.text() == 'swfaultok' and c.m[STACK_FAULT] == 0, (label, c.text(), c.m[STACK_FAULT],
                                                             [(a['op'], hex(a['de'])) for a in c.calls])
    codes = [a['de'] for a in c.calls]
    assert codes == [0xfffb, 0xfffb, 0xfffc, 0xfff8, 0xfffc, 0xfffc, 0, 0xfff7, 0, 0xfff7], \
        [hex(x) for x in codes]
    assert not inspect(c.sram)[2] and 2 not in c.sram[MAP:MAP + 240]
    print(f'PASS {label}: write-blocked and redo-pending volumes busy, segment, ancestor and '
          f'terminal-owner refusals, bad SRAM write rolled back with the worker still running, '
          f'decayed payload and lost map entry detected at resume (status 139), volume clean')


def power_cut(s, mask, label, cuts):
    # Remove power after the n-th SRAM write of the first real reservation
    # (tags, claims, payload), then cold-boot that exact save.
    from tests.test import CPU
    from tests.test_swap_storage import Masked
    for n in cuts:
        c = SwapCPU(bytearray(s), mask=mask).boot()
        c.period = 1499
        start(c, 'swlead')
        for _ in range(60_000_000):
            if c.active and c.active['sram_w'] >= n:
                break
            c.step()
        else:
            raise AssertionError(('no reservation reached', n))
        cut = bytes(c.sram)
        # Per block: five tag bytes into a free block, then the claim (map 0 -> 2).
        assert (2 in cut[MAP:MAP + 240]) == (n >= 6) and not inspect(cut)[2]
        r = (Masked(mask, bytearray(cut)) if mask is not None else CPU(bytearray(cut))).boot()
        assert 2 not in r.sram[MAP:MAP + 240] and not inspect(r.sram)[2]
        assert [x for i, x in enumerate(r.sram[MAP:MAP + 240]) if x] == \
            [x for i, x in enumerate(s[MAP:MAP + 240]) if x]
    print(f'PASS {label}: power cut at SRAM writes {cuts} of a live suspend; cold boot reclaims '
          f'every backing block, allocation map identical to before, volume clean')


if __name__ == '__main__':
    compiler = next((a for a in sys.argv[1:] if not a.startswith('--')), 'sdcc')
    imgs = images(compiler, ('swork', 'swfault', 'orph', 'spin', 'swlead', 'swlease', 'rw', 'swnap'))
    for mask, label in ((None, '128K'), (3, '32K')):
        s = base_save(mask, imgs)
        run(s, mask, label)
        power_cut(s, mask, label, (1, 6, 24, 25, 700, 1687))
    print('PASS: V11 M3 failure handling preserves the runnable task and the filesystem.')
