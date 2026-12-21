"""M2d timer preemption: kernel-boundary proof and real preempted workloads.

python -m tests.test_preemption SDCC

Instruction harness with interrupt-accurate IME/IF (tests/preempt_harness).
Every image is an independently compiled SDCC GBX5 (tests/preempt_sources).

1. Shadow proof. A workload covering spawn, run, yield, sleep/HALT idle,
   blocking receive and wait, file create/write/read/close, console output,
   kill, exit and reap runs cooperatively. At EVERY instruction boundary
   with IME on, the real ROM ISR is run with the quantum forced due, and
   then all its effects are undone. Its decision must equal the independent
   Python predicate (tests/preempt_harness.expected). A declined interrupt
   must return every register, flag, SP, mapper register and IME unchanged,
   using only the 6-byte PC/AF/HL frame and no CALL. A dispatch must build
   exactly the 10-byte [PC][AF][HL][BC][DE] frame of the interrupted
   registers, with IME off and no CALL before context_save.
   The same check samples a run with real preemption (dispatch-credit paths and
   resumed preempted contexts included).
2. State mutations at an application boundary: wrong SVBK, VBK 1, ROM bank
   15/0, PC outside the extent, non-runnable state, invalid CURRENT_PID,
   no group, and the exact SP headroom boundary.
3. Real preemption. pmix (nine descriptors: infinite loop with no syscalls,
   spinner holding an FD, two register probes, shallow/deep yielders,
   sleeper, blocked receiver) at three timer periods: register probes see
   AF/BC/DE/HL/SP and stack canaries intact, generation-safe kill of the
   spinners, stale-generation refusal, descriptor/FD/mailbox reuse,
   foreground-terminal kill and orphan termination. No interrupt is ever
   taken inside the scheduler's save/restore span.
4. Forced interrupt at every instruction of the probe (shallow and deep).
5. A raw-SRAM-mapper application (diagsram, IME off around SEL) beside a
   spinner: no interrupt is taken while SRAM bank != 0 in application code.
6. Emergency break while an infinite loop is preempted.
"""
import sys, time
from tests.preempt_harness import IrqCPU, expected, frame_regs
from tests.preempt_sources import compile_all, SRC, COMMON
from tests.test import sym
from tests import test as _t
def t_rom(): return _t.rom
from tests.test_stack import start
from tools.save_tool import import_file
from kernel import proctable as T
from kernel.state import GROUP_ACTIVE, CURRENT_PID, STACK_FAULT, TERMINAL_PID
from kernel.stack import GUARD, IRQ, REGS, PREEMPT

compiler = sys.argv[1] if len(sys.argv) > 1 else 'sdcc'
t0 = time.time()

SRC['pshadow'] = (True, COMMON + r'''
static int a,b,c,d,e,fd,n;static char buf[8];
int main(void){
 a=spawn("/usr/bin/pshort");b=spawn("/usr/bin/bw4");c=spawn("/usr/bin/bs");d=spawn("/usr/bin/rw");e=spawn("/usr/bin/rw");
 if(a<2||b<2||c<2||d<2||e<2)return 1;
 fd=open("pfile",O_WRONLY|O_CREAT|O_TRUNC);if(fd<0||write(fd,"preempt",7)!=7||close(fd))return 2;
 if(send(d,3)||waitpid(d)!=3)return 3;
 if(proc_kill_gen(e,proc_info(e,PROC_GENERATION))||waitpid(e)!=143)return 4;
 fd=open("pfile",O_RDONLY);if(fd<0)return 5;n=read(fd,buf,8);close(fd);if(n!=7||buf[6]!='t')return 6;
 if(waitpid(a)||waitpid(b)!=7||waitpid(c)!=5)return 7;
 gb_puts("pshadowok");return 0;}
''')
SRC['pshort'] = (False, SRC['preg'][1].replace('n<240', 'n<6'))
SRC['bw4'] = (False, COMMON + 'int main(void){int i;for(i=0;i<4;++i)if(yield())return 9;return 7;}\n')

imgs = compile_all(compiler)
base_sram = IrqCPU().boot().sram
for name, data in imgs.items():
    base_sram = import_file(base_sram, name, data, 117)


def machine():
    return IrqCPU(bytearray(base_sram)).boot()


def run(name, period=None, limit=60_000_000, hook=None, setup=None):
    c = machine()
    c.period = period
    if setup:
        setup(c)
    start(c, name)
    n = 0
    while c.pc != 0xff80:
        if hook:
            hook(c)
        c.step()
        n += 1
        assert n < limit, (name, 'timeout at %04x' % c.pc)
    assert c.text() == name + 'ok', (name, c.text(), c.m[STACK_FAULT])
    return c, n


# yield_save's first instruction is DI: an interrupt may legally be taken
# just before it executes (kernel PC, so the ISR only accounts). From the
# next instruction to the RETI at proc_pop+4 no interrupt may be taken.
assert t_rom()[sym['yield_save']] == 0xf3
SAVE_SPAN = (sym['yield_save'] + 1, sym['proc_pop'] + 5)
IDLE_RESUME = sym['idle_halt'] + 6   # PC after `xor a; ld (CUR),a; ei; halt` (1+3+1+1 bytes)


def scheduler_span_clean(c):
    """No interrupt taken in yield_save..proc_resume except the idle HALT."""
    bad = [pc for pc in c.irqs if SAVE_SPAN[0] <= pc < SAVE_SPAN[1] and pc != IDLE_RESUME]
    assert not bad, ['%04x' % p for p in bad[:8]]


stats = {'shadow': 0, 'preempt': 0, 'decline': 0, 'kernel': 0}


def shadow_check(c):
    """Probe the ROM ISR at this boundary and compare with the predicate."""
    if not (c.ime and c.m[0xffff] & 4) or c.pc == c.kick_pc:
        return
    want = expected(c)
    sp, regs = c.sp, frame_regs(c)
    outcome, info = c.shadow_isr()
    stats['shadow'] += 1
    assert outcome == ('preempt' if want else 'decline'), ('%04x' % c.pc, outcome, want)
    assert info['calls'] == 0, ('CALL in ISR', '%04x' % c.pc)
    if outcome == 'decline':
        stats['decline'] += 1
        stats['kernel'] += c.pc < 0x8000
        assert info['same'], ('state changed by declined ISR', '%04x' % c.pc)
        assert info['minsp'] == sp - IRQ, ('declined ISR stack use', '%04x' % c.pc, sp - info['minsp'])
    else:
        stats['preempt'] += 1
        assert info['ime'] == 0 and info['sp'] == sp - PREEMPT == info['minsp'], info
        assert info['frame'] == regs, (info['frame'], regs)


# 1. Shadow proof over the cooperative workload, every IME-on boundary.
c, n = run('pshadow', hook=shadow_check)
scheduler_span_clean(c)
assert stats['preempt'] > 500 and stats['kernel'] > 10000, stats
print('shadow (every IME-on boundary): %d instructions, %d probes, %d would dispatch, %d declined (%d in kernel ROM)'
      % (n, stats['shadow'], stats['preempt'], stats['decline'], stats['kernel']))

# Same check sampled over a run with real preemption and dispatch-credit ticks.
k = [0]
def sampled(c):
    k[0] += 1
    if k[0] % 53 == 0:
        shadow_check(c)
before = dict(stats)
c, n = run('pmix', period=1499, hook=sampled)
print('shadow sampled over real preemption: %d probes, %d would dispatch; run had %d dispatches, %d kicks'
      % (stats['shadow'] - before['shadow'], stats['preempt'] - before['preempt'], len(c.preempts), c.kicks))

# 2. Mutations at an application boundary in a preempted probe.
c = machine(); c.period = 997
start(c, 'pmix')
probe_lo = None
while True:
    c.step()
    d = c.m[CURRENT_PID] - 1
    if c.ime and 0 <= d < T.NDESC and 0xd000 <= c.pc < 0xe000 and expected(c) and c.read(c.pc) == 0:
        break   # inside a probe NOP window (or another NOP) of a live task
assert c.shadow_isr()[0] == 'preempt'
def mutated(field, value, want):
    saved = c.regs(), bytes(c.m[0xc000:0xd000])
    if field == 'wbank': c.wbank = value
    elif field == 'vbank': c.vbank = value
    elif field == 'rombank': c.rombank = value
    elif field == 'pc': c.pc = value
    elif field == 'sp': c.sp = value
    else: c.m[field] = value
    got = c.shadow_isr()
    c.setregs(saved[0]); c.m[0xc000:0xd000] = saved[1]
    assert got[0] == want, (field, value, got)
    if want == 'decline':
        assert got[1]['same'], (field, value)
d = c.m[CURRENT_PID] - 1
bank = c.m[T.BANK + d]
mutated('wbank', 6 if bank != 6 else 2, 'decline')
mutated('wbank', 7, 'decline')
mutated('vbank', 1, 'decline')
mutated('rombank', 15, 'decline')
mutated('rombank', 0, 'decline')
mutated('pc', 0xd000 + 16 * c.m[T.XLAST + d] + 16, 'decline' if c.m[T.XLAST + d] < 255 else 'preempt')
if c.m[T.XBASE + d]:
    mutated('pc', 0xd000 + 16 * c.m[T.XBASE + d] - 1, 'decline')
mutated('pc', 0x3000, 'decline')
mutated('pc', 0xc100, 'decline')
mutated(T.STATE + d, T.S_RECV, 'decline')
mutated(T.STATE + d, T.S_WAIT, 'decline')
mutated(CURRENT_PID, 0, 'decline')
mutated(CURRENT_PID, T.NDESC + 1, 'decline')
mutated(GROUP_ACTIVE, 0, 'decline')
# Headroom: dispatch needs SP-6 >= CF00+GUARD+IRQ+4; the saved SP is then
# at least GUARD+IRQ, the pinned-page minimum. Lower SPs keep the 6-byte tick.
lowest = 0xcf00 + GUARD + IRQ + PREEMPT
assert lowest - PREEMPT - 0xcf00 == T.STACK_MIN_SP
mutated('sp', lowest, 'preempt')
mutated('sp', lowest - 1, 'decline')
mutated('sp', 0xcf00 + GUARD + IRQ, 'decline')
print('mutations: wrong SVBK/VBK/ROM bank, PC outside extent, state, identity, group and SP headroom decline')

# 3. Real preemption at three timer periods.
for period in (397, 1499, 4001):
    c, n = run('pmix', period=period)
    scheduler_span_clean(c)
    assert len(c.preempts) > 50, len(c.preempts)
    assert all(0xd000 <= pc < 0xe000 for pc in c.preempts)
    assert c.m[STACK_FAULT] == 0 and c.m[T.PREEMPT] == 0
    print('pmix period %d: %d instructions, %d ticks, %d dispatches, %d kicks' % (period, n, len(c.irqs), len(c.preempts), c.kicks))

# 4. Forced interrupt at every instruction boundary of the probe.
def forced(name, worker):
    c = machine()
    lead = 'pforce' + worker
    SRC[lead] = (True, COMMON + 'int main(void){int a=spawn("/usr/bin/spin"),b=spawn("/usr/bin/%s");'
                 'if(a<2||b<2||waitpid(b))return 1;if(proc_kill_gen(a,proc_info(a,PROC_GENERATION))||waitpid(a)!=143)return 2;'
                 'gb_puts("%sok");return 0;}\n' % (worker, lead))
    img = compile_all(compiler, names={lead})[lead]
    s = import_file(bytearray(base_sram), lead, img, 117)
    c = IrqCPU(s).boot()
    c.period = 2503   # also ordinary ticks, so the spinner always yields
    start(c, lead)
    hits, seen = set(), set()
    owner = [None]
    def hook(c):
        d = c.m[CURRENT_PID] - 1
        if 0 <= d < T.NDESC and 0xd000 <= c.pc < 0xe000 and c.wbank == c.m[T.BANK + d]:
            if owner[0] is None and d and c.m[T.XLAST + d] - c.m[T.XBASE + d] > 20:
                owner[0] = d    # the probe child (the spinner is tiny; root spans its bank)
            if d == owner[0]:
                seen.add(c.pc)
                if c.ime and c.pc not in hits and expected(c):
                    hits.add(c.pc)
                    c.m[T.QLEFT] = 0
                    c.m[0xff0f] |= 4
    n = 0
    while c.pc != 0xff80:
        hook(c); c.step(); n += 1
        assert n < 80_000_000
    assert c.text() == lead + 'ok', (lead, c.text())
    scheduler_span_clean(c)
    assert owner[0] and len(hits) > 60, (owner[0], len(hits), len(seen))
    print('%s: forced dispatch at %d distinct application PCs (%d executed), every resume verified' % (worker, len(hits), len(seen)))
forced('a', 'preg')
forced('b', 'pdeep')

# 5. Raw SRAM mapper application beside a spinner.
raw = []
def irq_bank(c):
    if 0xd000 <= c.pc < 0xe000:
        raw.append(c.bank)
c, n = run('pdiag', period=797, setup=lambda c: setattr(c, 'on_irq', irq_bank))
assert raw and all(b == 0 for b in raw), raw[:20]
print('pdiag: diagsram passed beside a preempted spinner; %d application ticks, all with SRAM bank 0; %d dispatches'
      % (len(raw), len(c.preempts)))

# 6. Emergency break during preemption.
# Two infinite loops: they are preempted every quantum while the chord is held.
SRC['pbreak'] = (True, COMMON + 'int main(void){int a=spawn("/usr/bin/spin"),b=spawn("/usr/bin/spin");'
                 'if(a<2||b<2)return 1;return waitpid(a);}\n')
s = import_file(bytearray(base_sram), 'pbreak', compile_all(compiler, names={'pbreak'})['pbreak'], 117)
c = IrqCPU(s).boot(); c.period = 1499
start(c, 'pbreak')
n = 0
while not c.preempts or n < 200000:
    c.step(); n += 1
c.buttons = 0xf0   # A, B, Select, Start (harness high nibble)
held = len(c.preempts)
c.until(sym['main'], maxsteps=20_000_000)
assert len(c.preempts) - held >= 16, len(c.preempts) - held   # dispatches during the hold
assert c.m[STACK_FAULT] == 3 and not c.m[GROUP_ACTIVE] and 'User break' in c.text(), (c.m[STACK_FAULT], c.text())
print('emergency break: session abandoned to the ROM prompt while two infinite loops were preempted %d times during the hold' % (len(c.preempts) - held))
print('test_preemption ok in %.0fs' % (time.time() - t0))

# The PyBoy proof (tests/test_preemption_pyboy.py) runs without SDCC, from
# the committed tests/native/spin.gbx. It must be this SDK's build of 'spin'.
from pathlib import Path
assert (Path(__file__).resolve().parent / 'native/spin.gbx').read_bytes() == imgs['spin'], \
    'regenerate tests/native/spin.gbx from tests/preempt_sources.py'
print('tests/native/spin.gbx matches the SDK build of preempt_sources spin')
