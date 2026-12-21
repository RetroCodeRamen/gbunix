"""V11 M4a: signals between independently compiled SDCC programs.

Real ROM, real timer IRQs (tests/preempt_harness.IrqCPU) and actual GBX
images imported into GBUFS on the 128 KiB and mirrored 32 KiB profiles.
The leader is the session root; every worker is an ordinary preemptible
dynamic child. Covers, through the public SDK macros only:

* root and self protection, invalid signal/mask, wrong generation, reaped
  identity;
* a worker that catches SIGTERM and polls with sig_pending() exits on its
  own terms (77);
* a worker blocked in recv_wait() keeps its wait when a caught SIGTERM
  arrives, then receives its mail and sees the pending bit (59);
* a preempted CPU-bound worker that catches but never polls: SIGINT twice
  escalates to 130; SIGTERM then SIGKILL gives 137;
* the reused descriptor starts a new program with an empty catch mask and
  default actions (spawn clears the signal byte);
* Start+Select on a catching foreground program is recorded (it exits 66
  after polling); a second deliberate chord ends a non-polling one with 130.

Usage: python -m tests.test_signals_native <sdcc>"""
import sys
from tests.preempt_harness import IrqCPU
from tests.preempt_sources import SRC, COMMON, compile_all
from tests.test_stack import start
from tools.save_tool import import_file
from kernel import proctable as T
from kernel.state import TERMINAL_PID, STACK_FAULT

SRC['sigpoll'] = (False, COMMON + r'''
int main(void){int p;if(sig_catch(SIGF_TERM))return 1;
 for(;;){p=sig_pending();if(p==SIGF_TERM)return 77;if(p)return 2;yield();}}''')
SRC['sigrecv'] = (False, COMMON + r'''
int main(void){int r;if(sig_catch(SIGF_TERM))return 1;r=recv_wait();
 return r+(sig_pending()==SIGF_TERM?50:0);}''')
SRC['sigdeaf'] = (False, COMMON + 'int main(void){if(sig_catch(SIGF_INT|SIGF_TERM))return 1;for(;;);}\n')
SRC['sigfg'] = (False, COMMON + r'''
int main(void){if(sig_catch(SIGF_INT))return 1;for(;;)if(sig_pending()==SIGF_INT)return 66;}''')
SRC['siglead'] = (True, COMMON + r'''
static int c,g,q,f;
static int caught(int p,int m){while(proc_info(p,PROC_SIGNALS)!=m){if(proc_info(p,PROC_STATE)<=0)return 1;yield();}return 0;}
int main(void){
 g=proc_info(1,PROC_GENERATION);
 if(proc_signal(1,g,SIGTERM)!=SIG_DENIED||proc_signal(1,g,0)!=SIG_DENIED)return 1;
 if(sig_catch(4)!=SIG_INVALID||sig_catch(SIGF_INT)!=0||sig_catch(0)!=SIGF_INT||sig_pending())return 2;
 c=spawn("/usr/bin/sigpoll");if(c<2)return 3;g=proc_info(c,PROC_GENERATION);
 if(caught(c,SIGF_TERM<<4))return 4;
 if(proc_signal(c,g,7)!=SIG_INVALID||proc_signal(c,g^1,SIGTERM)!=SIG_NOPROC)return 5;
 if(proc_signal(c,g,0)||proc_signal(c,g,SIGTERM))return 6;
 if(waitpid(c)!=77||proc_signal(c,g,0)!=SIG_NOPROC)return 7;
 c=spawn("/usr/bin/sigrecv");if(c<2)return 8;g=proc_info(c,PROC_GENERATION);
 if(caught(c,SIGF_TERM<<4))return 9;
 while(proc_info(c,PROC_STATE)!=4)yield();
 if(proc_signal(c,g,SIGTERM)||proc_info(c,PROC_STATE)!=4||proc_info(c,PROC_SIGNALS)!=((SIGF_TERM<<4)|SIGF_TERM))return 10;
 if(send(c,9)||waitpid(c)!=59)return 11;
 c=spawn("/usr/bin/sigdeaf");if(c<2)return 12;g=proc_info(c,PROC_GENERATION);
 if(caught(c,(SIGF_INT|SIGF_TERM)<<4))return 13;
 if(proc_signal(c,g,SIGINT)||proc_info(c,PROC_STATE)<=0)return 14;
 if(proc_signal(c,g,SIGINT)||waitpid(c)!=130)return 15;
 c=spawn("/usr/bin/sigdeaf");if(c<2)return 16;g=proc_info(c,PROC_GENERATION);
 if(caught(c,(SIGF_INT|SIGF_TERM)<<4))return 17;
 if(proc_signal(c,g,SIGTERM)||proc_info(c,PROC_STATE)<=0)return 18;
 if(proc_signal(c,g,SIGKILL)||waitpid(c)!=137||proc_signal(c,g,SIGKILL)!=SIG_NOPROC)return 19;
 q=spawn("/usr/bin/spin");if(q<2||proc_info(q,PROC_SIGNALS))return 20;
 if(proc_signal(q,proc_info(q,PROC_GENERATION),SIGTERM)||waitpid(q)!=143)return 21;
 f=spawn_fg("/usr/bin/sigfg","");if(f<2||waitpid(f)!=66)return 22;
 f=spawn_fg("/usr/bin/sigdeaf","");if(f<2||waitpid(f)!=130)return 23;
 if(proc_info(0,PROC_SYS_LIVE)!=1)return 24;
 gb_puts("sigleadok");return 0;}''')

NAMES = {'siglead', 'sigpoll', 'sigrecv', 'sigdeaf', 'sigfg', 'spin'}


class Irq32(IrqCPU):
    def write(self, a, v):
        if 0x4000 <= a < 0x6000:
            v &= 3
        return super().write(a, v)


def sigbyte(c, d):
    return c.wram[6][T.SIGS - 0xd000 + d]


def until(c, pred, limit=12000000):
    for _ in range(limit):
        if pred():
            return
        c.step()
    raise AssertionError(('timeout', hex(c.pc), c.text(), c.r[7], c.m[STACK_FAULT]))


def owner(c):
    d = c.m[TERMINAL_PID] - 1
    return d if 1 <= d < T.NDESC and c.m[T.STATE + d] else None


def run(cls, imgs, label):
    s = cls().boot().sram
    for n, img in imgs.items():
        s = import_file(s, n, img, 117)
    c = cls(bytearray(s)).boot()
    c.period = 1499
    start(c, 'siglead')
    # Catching foreground: one chord is recorded, the program polls and exits 66.
    until(c, lambda: owner(c) is not None and sigbyte(c, owner(c)) == 0x10)
    d = owner(c)
    c.buttons = 0xc0
    until(c, lambda: c.m[T.STATE + d] == 0 or sigbyte(c, d) & 1)
    c.buttons = 0
    until(c, lambda: c.m[T.STATE + d] == 0)
    assert c.m[T.EXIT + d] == 66, c.m[T.EXIT + d]
    # Non-polling catcher: first chord recorded, second (after release) ends it.
    until(c, lambda: owner(c) is not None and sigbyte(c, owner(c)) == 0x30)
    d = owner(c)
    c.buttons = 0xc0
    until(c, lambda: sigbyte(c, d) == 0x31)
    assert c.m[T.STATE + d], 'a caught chord must not end the process'
    c.buttons = 0
    until(c, lambda: not c.m[T.INTERRUPT] & 0x80)                     # release sampled
    for _ in range(20000):
        c.step()
    assert c.m[T.STATE + d] and sigbyte(c, d) == 0x31
    c.buttons = 0xc0
    until(c, lambda: c.pc == 0xff80)
    c.buttons = 0
    assert c.text() == 'sigleadok' and c.m[STACK_FAULT] == 0, (c.text(), c.r[7], c.m[STACK_FAULT])
    print(f'PASS {label}: probe/denials/stale generation, polled SIGTERM 77, blocked receiver keeps '
          f'its wait 59, escalation 130, SIGKILL 137, spawn clears catch mask, Start+Select '
          f'recorded then escalated', flush=True)


if __name__ == '__main__':
    imgs = compile_all(sys.argv[1] if len(sys.argv) > 1 else 'sdcc', names=NAMES)
    run(IrqCPU, imgs, '128K')
    run(Irq32, imgs, '32K')
    print('PASS: V11 M4a native signals on both profiles.')
