"""M1a startup/argument contract: gb_startup_arg (jump slot 312F).

Part 1 calls the kernel service directly in the instruction harness:
selectors, buffer bounds (including kernel WRAM, stack and E000 edges),
length limits, source selection for every PID/slot/mask state, SVBK/ROM
restoration and no writes outside the 38-byte caller buffer.

Part 2 (SDCC) runs real programs built with the new SDK headers against
programs built with the pre-M1a headers, in the same save and contexts:
recovery standalone, persistent-recovery background job and attached
foreground, a group leader's foreground child, a prelinked peer and an
sh script. Outputs must be identical, and the new SDK code must never read
kernel WRAM. Finally a child that yields before reading its arguments
while its parent spawns a sibling: the old header returns the sibling's
text, the new contract the child's own.
"""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from tests.test import CPU, sym
from kernel.state import GROUP_ACTIVE, CURRENT_PID, LAUNCH_ARGS, START_ARGS
from kernel import proctable as T
from kernel.proctable import path, args
from tests.proctable_view import Table
NDESC = T.NDESC


def dyn(c, *descs):
    """Mark exactly these descriptors as dynamically spawned (F_DYN)."""
    for d in range(NDESC):
        c.m[T.FLAGS + d] = (T.F_USED | T.F_DYN) if d in descs else T.F_USED
CMD = 0xc020
FIRST = 0xc6eb
LAUNCH_NAME = 0xc6a8
ENTRY = 0x312f
RET = 0xff80
SENTINEL = 0xa5
assert sym['abi_table'] == 0x3000 and ENTRY == 0x3000 + 3 * 101


def wput(c, bank, addr, data):
    for i, b in enumerate(data):
        c.wram[bank][addr - 0xd000 + i] = b


def wget(c, bank, addr, n):
    return bytes(c.wram[bank][addr - 0xd000:addr - 0xd000 + n])


def call(c, which, buf, bank=1):
    """SDCC call(0): push buf, push which, CALL 312F. Returns (DE, steps, depth)."""
    # These synthetic descriptors represent full-bank legacy images.
    for d in range(NDESC):
        c.m[T.XBASE+d]=0
        c.m[T.XLAST+d]=255
    c.wbank = bank
    c.rombank = 1
    c.sp = 0xcf80
    c.push(buf)
    c.push(which)
    c.push(RET)
    c.pc = ENTRY
    low = c.sp
    for steps in range(1, 20000):
        c.step()
        low = min(low, c.sp)
        if c.pc == RET:
            break
    else:
        raise AssertionError('service did not return')
    assert c.sp == 0xcf7c, hex(c.sp)  # caller pops its own arguments
    assert c.rombank == 1 and c.wbank == bank, (c.rombank, c.wbank)
    de = c.pair(1)
    return (de - 65536 if de & 0x8000 else de), steps, 0xcf7c - low


def fresh():
    c = CPU().boot()
    c.m[GROUP_ACTIVE] = 0
    c.m[CURRENT_PID] = 0
    dyn(c)
    c.m[FIRST] = 0
    return c


def put_root(c, name, text):
    c.m[CMD:CMD + 38] = name.ljust(38, b'\0')[:38]
    c.m[START_ARGS:START_ARGS + 38] = text.ljust(38, b'\0')[:38]


def put_slot(c, slot, name, text):
    wput(c, 6, path(slot), name.ljust(38, b'\0')[:38])
    wput(c, 6, args(slot), text.ljust(38, b'\0')[:38])


def read_both(c, bank=1, buf=0xd400):
    out = []
    for which in (0, 1):
        wput(c, bank, buf, bytes([SENTINEL]) * 40)
        n, steps, depth = call(c, which, buf, bank)
        got = wget(c, bank, buf, 40)
        assert n >= 0, (which, n)
        assert got[n] == 0 and 0 not in got[:n] and got[n + 1:] == bytes([SENTINEL]) * (39 - n), got
        out.append(got[:n])
    return out


def part1():
    c = fresh()
    put_root(c, b'sdargs', b'alpha beta')
    # Decoys everywhere a PID/slot-coupled reader might look.
    c.m[LAUNCH_NAME:LAUNCH_NAME + 38] = b'/decoy/launch'.ljust(38, b'\0')
    c.m[LAUNCH_ARGS:LAUNCH_ARGS + 38] = b'decoy args'.ljust(38, b'\0')
    c.m[FIRST] = 1
    c.m[CURRENT_PID] = 3
    dyn(c, *range(1, NDESC))
    for slot in range(NDESC):
        put_slot(c, slot, b'/decoy/slot%d' % slot, b'slot%d args' % slot)
    # Standalone: GROUP_ACTIVE clear selects the launch command regardless.
    assert read_both(c) == [b'sdargs', b'alpha beta']

    # Selector validation: nothing written.
    kernel = bytes(c.m[0xc000:0xcf00]); bank6 = bytes(c.wram[6])  # CF00 page holds the test call frame
    for which in (2, 3, 0x80, 0x100, 0x101, 0x8000, 0xffff):
        wput(c, 1, 0xd400, bytes([SENTINEL]) * 40)
        assert call(c, which, 0xd400)[0] == -1, which
        assert wget(c, 1, 0xd400, 40) == bytes([SENTINEL]) * 40
    # Buffer validation: the whole 38 bytes must be in D000-DFFF.
    for buf in (0x0000, 0x3000, 0x4000, 0x8000, 0xa000, 0xc000, CMD, START_ARGS, 0xc680,
                0xcf00, 0xcf7e, 0xcfda, 0xcfff, 0xdfdb, 0xdfe0, 0xdfff, 0xe000, 0xfe00, 0xff80, 0xffff):
        for which in (0, 1):
            before = [bytes(w) for w in c.wram]
            assert call(c, which, buf)[0] == -1, hex(buf)
            assert [bytes(w) for w in c.wram] == before, hex(buf)
    assert bytes(c.m[0xc000:0xcf00]) == kernel and bytes(c.wram[6]) == bank6
    # Edges that are valid.
    for buf in (0xd000, 0xdf00, 0xdfda):
        wput(c, 1, buf, bytes([SENTINEL]) * min(40, 0xe000 - buf))
        assert call(c, 1, buf)[0] == 10 and wget(c, 1, buf, 11) == b'alpha beta\0'
    # Lengths: empty, exactly 37, and an unterminated over-long source.
    put_root(c, b'', b'')
    assert read_both(c) == [b'', b'']
    put_root(c, b'n' * 37, b'x' * 37)
    assert read_both(c) == [b'n' * 37, b'x' * 37]
    c.m[START_ARGS:START_ARGS + 60] = b'y' * 60
    assert read_both(c)[1] == b'y' * 37
    put_root(c, b'gsh', b'root args')

    # Group states. Every dynamic descriptor (not just the historical
    # four) reads its own saved bank-6 copy, whatever its PID or bank.
    c.m[GROUP_ACTIVE] = 1
    for slot in range(1, NDESC):
        bank = 2 + slot % 4
        c.m[CURRENT_PID] = slot + 1
        put_slot(c, slot, b'/usr/bin/own%d' % slot, b'own args %d' % slot)
        for first in (0, 1):  # first dispatch, and after a yield/sibling spawn
            c.m[FIRST] = first
            dyn(c, slot)
            bank6 = bytes(c.wram[6])
            assert read_both(c, bank=bank) == [b'/usr/bin/own%d' % slot, b'own args %d' % slot]
            assert bytes(c.wram[6]) == bank6  # buffer never lands in bank 6
            dyn(c, *(d for d in range(1, NDESC) if d != slot))  # others dynamic, not this one
            assert read_both(c, bank=bank) == [b'gsh', b'root args'], slot
        # Full 37-byte slot data and a corrupted unterminated slot.
        dyn(c, slot)
        put_slot(c, slot, b'/' + b'p' * 36, b'q' * 37)
        assert read_both(c, bank=bank) == [b'/' + b'p' * 36, b'q' * 37]
        wput(c, 6, path(slot), b'r' * 38)
        wput(c, 6, args(slot), b's' * 38)
        assert read_both(c, bank=bank) == [b'r' * 37, b's' * 37]
    # Root, prelinked peer and impossible descriptors never consult bank 6.
    dyn(c, *range(NDESC))
    for cur in (0, 1):
        c.m[CURRENT_PID] = cur
        assert read_both(c, bank=1) == [b'gsh', b'root args'], cur
    for cur in (NDESC + 1, NDESC + 4, 255):
        c.m[CURRENT_PID] = cur
        assert call(c, 0, 0xd400)[0] == -1
    c.m[CURRENT_PID] = 2
    dyn(c)
    c.m[FIRST] = 0
    assert read_both(c, bank=2) == [b'gsh', b'root args']

    # Old SDK predicate vs the contract in every state the kernel reaches
    # when the old header ran (immediately on entry): dynamic first
    # dispatch has FIRST=1 and C6A8/C9B0 copied from the slot.
    def old(c):
        if c.m[GROUP_ACTIVE] and c.m[CURRENT_PID] > 1 and c.m[FIRST]:
            n, a = LAUNCH_NAME, LAUNCH_ARGS
        else:
            n, a = CMD, START_ARGS
        cut = lambda b: bytes(b).split(b'\0')[0][:37]
        return [cut(c.m[n:n + 38]), cut(c.m[a:a + 38])]
    states = 0
    for group in (0, 1):
        for pid in range(0, 5):
            for dynamic in (0, 1):
                if dynamic and not (group and pid > 1):
                    continue
                c.m[GROUP_ACTIVE] = group
                c.m[CURRENT_PID] = pid
                slot = max(pid - 1, 0)
                dyn(c, slot) if dynamic else dyn(c)
                c.m[FIRST] = dynamic
                put_slot(c, slot, b'/usr/bin/k%d' % pid, b'k args %d' % pid)
                if dynamic:
                    c.m[LAUNCH_NAME:LAUNCH_NAME + 38] = wget(c, 6, path(slot), 38)
                    c.m[LAUNCH_ARGS:LAUNCH_ARGS + 38] = wget(c, 6, args(slot), 38)
                assert read_both(c, bank=max(pid, 1)) == old(c), (group, pid, dynamic)
                states += 1
    # Divergent state: a dynamic child resumed after a sibling's spawn
    # overwrote LAUNCH_ARGS (FIRST still 1). Only the contract stays own.
    c.m[GROUP_ACTIVE] = 1; c.m[CURRENT_PID] = 2; dyn(c, 1, 2); c.m[FIRST] = 1
    put_slot(c, 1, b'/usr/bin/late', b'one')
    c.m[LAUNCH_NAME:LAUNCH_NAME + 38] = b'/usr/bin/late'.ljust(38, b'\0')
    c.m[LAUNCH_ARGS:LAUNCH_ARGS + 38] = b'two two'.ljust(38, b'\0')
    assert old(c)[1] == b'two two' and read_both(c, bank=2)[1] == b'one'

    # Cost of one call (instructions, stack bytes below the caller frame).
    put_root(c, b'/usr/bin/probe', b'alpha beta')
    put_slot(c, 1, b'/usr/bin/probe', b'alpha beta')
    costs = {}
    for label, group, mask in (('launch command', 0, 0), ('dynamic child', 1, 2)):
        c.m[GROUP_ACTIVE] = group; c.m[CURRENT_PID] = 2; dyn(c, *([1] if mask else []))
        costs[label] = [call(c, w, 0xd400, 2)[1:] for w in (0, 1)]
    for label, rows in costs.items():
        # Six saved-register bytes for the extent-aware range check.
        assert all(depth <= 14 for _, depth in rows), costs
    print('service cost (instructions, stack bytes) name/args:', costs)
    return states


# ---------------------------------------------------------------- Part 2
OLD_SHELL_ARGS = r'''
static const char *shell_args(void){
    if(*(unsigned char *)0xc680u && *(unsigned char *)0xc681u>1 && *(unsigned char *)0xc6ebu)
        return (const char *)0xc9b0u;
    return (const char *)0xcc40u;
}
'''
OLD_ARGV_START = r'''
static char gb_cmdname[38],gb_argtext[38];
static char *gb_argv[21];
int main(void) {
    unsigned int i,n=1;
    const char *name=(const char *)0xc020u;
    const char *args=(const char *)0xcc40u;
    char *p=gb_argtext;
    if (*(const unsigned char *)0xc680u && *(const unsigned char *)0xc681u>1 && *(const unsigned char *)0xc6ebu) {
        name=(const char *)0xc6a8u;args=(const char *)0xc9b0u;
    }
    for(i=0;i<37 && name[i];++i) gb_cmdname[i]=name[i];
    gb_cmdname[i]=0;
    for(i=0;i<37 && args[i];++i) gb_argtext[i]=args[i];
    gb_argtext[i]=0;
    gb_argv[0]=gb_cmdname;
    while(*p && n<20) {
        while(*p==' ') ++p;
        if(!*p) break;
        gb_argv[n++]=p;
        while(*p && *p!=' ') ++p;
        if(*p) *p++=0;
    }
    gb_argv[n]=0;
    return gb_user_main(n,gb_argv);
}
'''
PROBE = r'''
#include <stdio.h>
int main(int argc,char **argv){
    unsigned char h=argc;int i;const char *p;
    for(i=0;i<argc;++i){
        puts(argv[i]);
        for(p=argv[i];*p;++p)h=(unsigned char)(h*31u+(unsigned char)*p);
        h=(unsigned char)(h*31u+'|');
    }
    return argv[argc]?255:h;
}
'''
LATE = r'''
#include "process.h"
SHELL_ARGS
int main(void){
    const char *s;unsigned char h=0;
    if(yield()||yield())return 254;
    s=shell_args();
    while(*s)h=(unsigned char)(h*31u+(unsigned char)*s++);
    return h;
}
'''
LEADER = r'''
#include <stdio.h>
#include "process.h"
#include "streams.h"
int main(void){
    int a,b,r;
    a=spawn_fg("/usr/bin/probe","alpha  beta");if(a<0)return 1;
    r=waitpid(a);
    a=spawn_writer("/usr/bin/late","one");if(a<0)return 2;
    if(yield())return 3;
    b=spawn_writer("/usr/bin/late","two two");if(b<0)return 4;
    print_uint(r);putchar(' ');
    r=waitpid(a);print_uint(r);putchar(' ');
    r=waitpid(b);print_uint(r);putchar('\n');
    return 0;
}
'''
PAIR_ROOT = r'''
#include <stdio.h>
#include "process.h"
#include "gbunix.h"
static char own[38];
int main(void){
    int v;unsigned char h=0;const char *s=own;
    gb_startup_arg(GB_START_ARGS,own);
    while(*s)h=(unsigned char)(h*31u+(unsigned char)*s++);
    while((v=recv())<0)if(yield())return 1;
    print_uint(h);putchar(' ');print_uint(v);putchar('\n');
    return 0;
}
'''
PAIR_PEER = r'''
#include "process.h"
SHELL_ARGS
int main(void){
    const char *s=shell_args();unsigned char h=0;
    while(*s)h=(unsigned char)(h*31u+(unsigned char)*s++);
    send(1,h);return 0;
}
'''


def h_text(s):
    h = 0
    for ch in s.encode():
        h = (h * 31 + ch) & 255
    return h


def h_argv(argv):
    h = len(argv) & 255
    for a in argv:
        for ch in a.encode():
            h = (h * 31 + ch) & 255
        h = (h * 31 + ord('|')) & 255
    return h


class Watch(CPU):
    """Counts reads of kernel argument state made by application code."""
    KERNEL = (set(range(CMD, CMD + 38)) | set(range(START_ARGS, START_ARGS + 38)) |
              set(range(LAUNCH_NAME, LAUNCH_NAME + 38)) | set(range(LAUNCH_ARGS, LAUNCH_ARGS + 38)) |
              {GROUP_ACTIVE, CURRENT_PID, FIRST} | set(range(T.FLAGS, T.FLAGS + NDESC)))
    def __init__(self, *a):
        super().__init__(*a)
        self.at = 0
        self.app_reads = 0
    def step(self):
        self.at = self.pc
        super().step()
    def read(self, a):
        if 0xd000 <= self.at < 0xe000 and (a & 0xffff) in self.KERNEL:
            self.app_reads += 1
        return super().read(a)


def part2(compiler):
    from c_sdk.sdcc_build import build
    from c_sdk.process_sdk import pack_leader, pack_group, unpack
    from tools.save_tool import import_file
    images = {}
    with TemporaryDirectory() as td:
        d = Path(td)
        def make(name, text, **kw):
            p = d / (name + '.c'); p.write_text(text); return build(p, compiler, **kw)
        old_argv = PROBE.replace('int main(', 'int gb_user_main(', 1)
        for variant in ('new', 'old'):
            shell = '#include "shell_args.h"' if variant == 'new' else OLD_SHELL_ARGS
            images[variant] = {
                'probe': make('probe', PROBE, argv=True) if variant == 'new'
                         else make('probe_old', old_argv + OLD_ARGV_START),
                'late': make('late_' + variant, LATE.replace('SHELL_ARGS', shell)),
                'pair': pack_group(unpack(make('pairroot', PAIR_ROOT)),
                                   unpack(make('pairpeer_' + variant, PAIR_PEER.replace('SHELL_ARGS', shell)))),
            }
        leader = pack_leader(make('leader', LEADER))
    script = b'probe mu  nu\n/usr/bin/probe\nexit\n'
    results = {}
    for variant, files in images.items():
        s = CPU().boot().sram
        for name, image in [*files.items(), ('leader', leader)]:
            s = import_file(s, name, image, 117)
        s = import_file(s, 'script', script)
        out = results[variant] = {}
        c = Watch(s).boot()
        c.app_reads = 0
        out['standalone'] = c.command('probe rho  sigma')
        out['standalone_status'] = c.m[0xcb6a]
        out['leader'] = c.command('leader').splitlines()[-1]
        out['pair'] = c.command('pair kappa lambda').splitlines()[-1]
        out['script'] = c.command('sh /home/script')
        assert c.command('bg /usr/bin/probe') == 'Started PID 2', c.text()
        for _ in range(4):
            c.runfunc('bg_tick')
        # The finished parentless job keeps its identity and status.
        t = Table(c); d = t.by_pid(2)
        out['bg_job'] = (t.state(d), t.exit(d)) if d is not None else None
        out['attached'] = c.command('probe tau upsilon')
        assert c.command('bgstop') == 'Background stopped.'
        out['kernel_reads_by_app'] = c.app_reads
    new, old = results['new'], results['old']
    print('new:', new)
    print('old:', old)
    for key in ('standalone', 'standalone_status', 'pair', 'script', 'bg_job', 'attached'):
        assert new[key] == old[key], (key, new[key], old[key])
    assert 'rho' in new['standalone'] and 'sigma' in new['standalone']
    assert new['standalone_status'] == h_argv(['probe', 'rho', 'sigma']), new['standalone_status']
    assert 'mu' in new['script'] and 'nu' in new['script']
    assert new['bg_job'] == (0, h_argv(['/usr/bin/probe'])), new['bg_job']
    assert 'tau' in new['attached'] and 'upsilon' in new['attached']
    root, peer = map(int, new['pair'].split())
    assert root == peer == h_text('kappa lambda'), new['pair']
    fg = h_argv(['/usr/bin/probe', 'alpha', 'beta'])
    assert new['leader'] == '%d %d %d' % (fg, h_text('one'), h_text('two two')), new['leader']
    # The pre-M1a header returns the sibling's text to the yielded child.
    assert old['leader'] == '%d %d %d' % (fg, h_text('two two'), h_text('two two')), old['leader']
    assert new['kernel_reads_by_app'] == 0 and old['kernel_reads_by_app'] > 0, (new, old)
    return results


if __name__ == '__main__':
    states = part1()
    print('PASS: gb_startup_arg selectors, D000-DFDA buffer bounds, no stray writes, 0/37/unterminated lengths, '
          'dynamic bank-6 sources for every descriptor, root/peer fallback, out-of-range rejection, SVBK/ROM restore, '
          f'{states} old-predicate states equivalent at entry, divergent resumed child.')
    compiler = sys.argv[1] if len(sys.argv) > 1 else 'sdcc'
    import shutil
    if shutil.which(compiler):
        part2(compiler)
        print('PASS: native new-vs-old startup equivalence (recovery standalone, bg job, attached foreground, '
              'leader foreground child, prelinked peer, sh script), no kernel WRAM reads by new SDK code, '
              'yield-then-sibling-spawn hazard fixed.')
    else:
        print('SKIP: SDCC not found; native startup equivalence not run.')
