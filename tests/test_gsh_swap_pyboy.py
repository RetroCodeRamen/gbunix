"""V11 M3c: opt-in automatic SRAM backing driven from the real G-Shell, both
real CGB ROM profiles (PyBoy).

Four independently compiled ~3 KiB pattern-checking workers (`swk &`) fill
pool banks 2..5. Every check below is made through the joypad and G-Shell:

* `swap` reports the kernel mode (off by default); `swap on`/`swap off`
  confirm; a bad argument is rejected; a nested (non-root) G-Shell is denied;
* policy off: a foreground program that does not fit fails as before and
  nothing is suspended;
* policy on: the same foreground program runs, one sleeping worker is
  auto-suspended meanwhile, and once the program exits that worker is back at
  its exact bank/address/generation with its pattern intact (workers exit
  with status 50 on any corruption);
* same-range conflict: a long-lived background occupant keeps its victim
  suspended (`jobs` says "swapped") until it exits; then the victim returns;
* manual isolation: GBTop is admitted under pressure (auto victim), START
  suspends another worker manually (origin byte 0); after GBTop exits the auto
  victim returns and the manual one stays suspended across many boundaries;
* `exit` ends every job, suspended or not; the volume is clean (no backing
  block left in the allocation map).

The kernel's SP at each automatic admission (swap_evict) and restore
(swap_restore) is recorded through PyBoy hooks: the stack headroom of the real
G-Shell spawn path.

Usage: python -m tests.test_gsh_swap_pyboy [sdcc]
"""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
import os, re, shutil, sys
from tests.preempt_sources import SRC, COMMON, compile_all
from tests.test_preemption_pyboy import boot, ROOT
from tests.proctable_view import pyboy_table
from tests.test import sym
from tools.capture_screenshots import tiles, wait, type_command, shell_has
from tools.save_tool import import_file, inspect
from kernel import proctable as T
from kernel.state import STACK_FAULT, TERMINAL_PID, INIT_READY

MAP = 0x1c10
BIG = r'''
static unsigned char data[2600];
static int bad(void){unsigned int i;for(i=0;i<2600;++i)if(data[i]!=(unsigned char)(i*13+5))return 1;return 0;}
static void fill(void){unsigned int i;for(i=0;i<2600;++i)data[i]=(unsigned char)(i*13+5);}
'''
SRC['swk'] = (False, COMMON + BIG + r'''
int main(void){fill();for(;;){if(sleep_ticks(6)<0)return 9;if(bad())return 50;}}
''')
SRC['sfg'] = (False, COMMON + BIG + r'''
int main(void){int i;fill();for(i=0;i<40;++i){if(sleep_ticks(2)<0)return 9;if(bad())return 50;}
 gb_puts("sfgok\n");return 0;}
''')
SRC['shold'] = (False, COMMON + BIG + r'''
int main(void){int i;fill();for(i=0;i<12;++i){if(sleep_ticks(250)<0)return 9;if(bad())return 50;}return 0;}
''')
NAMES = ('swk', 'sfg', 'shold')


def run(rom_name, imgs):
    label = '32K' if '32k' in rom_name else '128K'
    with TemporaryDirectory() as td:
        rom = Path(td) / 'm3c.gbc'
        shutil.copyfile(ROOT / 'dist' / rom_name, rom)
        g = boot(rom)
        try:
            # Save only once readline has marked init ready (clears the live-app marker).
            wait(g, lambda: shell_has(g, 'G-Shell ready.') and g.memory[INIT_READY], 'format')
            g.tick(30, False)
        finally:
            g.stop(save=True)
        ram = bytearray(Path(str(rom) + '.ram').read_bytes())
        for n in NAMES:
            ram = import_file(ram, n, imgs[n], 117)
        g = boot(rom, bytes(ram))
        t = pyboy_table(g)
        sps = {'evict': [], 'restore': [], 'auto': 0}

        def on_evict(_):
            sps['evict'].append((g.register_file.SP, t.current()))

        def on_auto(_):
            sps['auto'] += 1

        def on_restore(_):
            sps['restore'].append(g.register_file.SP)
        try:
            wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'boot')
            # Hooks patch ROM bytes: install them only after init has verified the factory shell.
            g.hook_register(1, sym['swap_evict'], on_evict, None)
            g.hook_register(0, sym['swap_auto'], on_auto, None)
            g.hook_register(0, sym['swap_restore'], on_restore, None)

            def cmd(s):
                g.tick(30, False); type_command(g, s)

            def fresh(s, want, what, frames=3000):
                cmd('clear'); g.tick(30, False)
                cmd(s); wait(g, lambda: shell_has(g, want), what, frames)

            def text():
                return bytes(tiles(g)[40:180]).decode('ascii', 'replace')

            def suspended():
                return [d for d in t.descriptors() if t.state(d) & T.S_SUSPENDED]

            def origin(d):
                return g.memory[6, T.SWAPS + 16 * d + 15]

            # Control, parsing and root-only authorization.
            fresh('swap', 'Auto swap off', 'default off')
            fresh('swap maybe', 'swap [on|off]', 'bad argument')
            fresh('swap', 'Auto swap off', 'still off')
            cmd('gsh'); wait(g, lambda: g.memory[TERMINAL_PID] > 1 and shell_has(g, 'G-Shell ready.'), 'nested shell')
            fresh('swap on', 'Swap denied', 'nested shell is not the session root')
            cmd('exit'); wait(g, lambda: shell_has(g, 'G-Shell closed.') and g.memory[TERMINAL_PID] == 1, 'nested exit')
            fresh('swap', 'Auto swap off', 'denial changed nothing')

            # Fill banks 2..5 with sleeping pattern workers.
            work = []
            for _ in range(4):
                fresh('swk &', 'started', 'worker')
                work.append(int(re.findall(r'(\d+) started', text())[-1]))
            wait(g, lambda: sorted(t.bank(t.by_pid(p)) for p in work if t.state(t.by_pid(p))) == list(T.POOL_BANKS),
                 'workers resident, one per pool bank', 600)
            home = {p: (t.bank(t.by_pid(p)), t.extent(t.by_pid(p)), t.gen(t.by_pid(p))) for p in work}
            assert sorted(b for b, _, _ in home.values()) == list(T.POOL_BANKS), home

            def resident():
                return all(t.state(t.by_pid(p)) and not t.state(t.by_pid(p)) & T.S_SUSPENDED
                           and (t.bank(t.by_pid(p)), t.extent(t.by_pid(p)), t.gen(t.by_pid(p))) == home[p]
                           for p in work)

            # Policy off: unchanged failure.
            cmd('clear'); g.tick(30, False); cmd('sfg')
            wait(g, lambda: 'Memory fragmented' in text() or 'Out of memory' in text(), 'policy off refusal')
            assert not suspended() and resident() and sps['auto'] == 0

            # Policy on: admission, then exact restore.
            fresh('swap on', 'Auto swap on', 'enable')
            fresh('swap', 'Auto swap on', 'status on')
            cmd('clear'); g.tick(30, False); cmd('sfg')
            seen = []
            wait(g, lambda: seen.extend(suspended()) or 'sfgok' in text(), 'foreground admitted', 6000)
            victims = {t.pid(d) for d in seen}
            assert len(victims) == 1 and victims <= set(work), victims
            wait(g, resident, 'exact restore after the foreground exit', 3000)
            assert sps['auto'] == 1 and len(sps['restore']) >= 1
            cmd('clear'); g.tick(30, False); cmd('status')
            wait(g, lambda: re.search(r'> status +0 ', text()), 'foreground status 0')

            # Same-range conflict: a long-lived occupant holds the victim's range.
            fresh('shold &', 'started', 'occupant')
            hold = int(re.findall(r'(\d+) started', text())[-1])
            wait(g, lambda: len(suspended()) == 1, 'occupant admitted', 600)
            victim = t.pid(suspended()[0])
            assert victim in work and origin(suspended()[0]) == 1
            fresh('jobs', 'swapped', 'jobs lists the victim')
            assert re.search(r'%d swapped' % victim, text()), text()
            assert t.bank(t.by_pid(hold)) == home[victim][0]
            for _ in range(5):
                g.tick(60, False)
                if t.state(t.by_pid(hold)) == 0:
                    break
                assert t.state(t.by_pid(victim)) & T.S_SUSPENDED   # range taken: stays T
            wait(g, lambda: t.state(t.by_pid(hold)) == 0, 'occupant exits', 30000)
            wait(g, resident, 'victim restored after the occupant exit', 3000)
            fresh('true', 'exit 0', 'occupant reaped with status 0')
            assert '%d exit 0' % hold in text(), text()

            # Manual suspension under GBTop is never resumed automatically.
            auto_before = sps['auto']
            cmd('gbtop')
            wait(g, lambda: bytes(tiles(g)[:20]).startswith(b'GBTOP  PROCESSES'), 'GBTop admitted', 6000)
            assert sps['auto'] == auto_before + 1 and len(suspended()) == 1
            auto_victim = t.pid(suspended()[0])

            def row(y):
                return bytes(tiles(g)[20 * y:20 * y + 20])

            def press(k):
                g.button_press(k); g.tick(80, False); g.button_release(k); g.tick(40, False)

            def selected():
                for y in range(6, 10):
                    r = row(y)
                    if r[1:6].strip().isdigit() and r[0:1] == b'>':
                        return int(r[1:6])
                return None
            manual = next(p for p in work if p != auto_victim)
            for _ in range(12):
                if selected() == manual:
                    break
                press('up' if (selected() or 99) > manual else 'down')
            assert selected() == manual, (selected(), manual)
            press('select'); wait(g, lambda: b'START swap' in row(14), 'arm swap')
            press('start'); wait(g, lambda: t.state(t.by_pid(manual)) & T.S_SUSPENDED, 'manual suspend')
            md = t.by_pid(manual)
            assert origin(md) == 0
            press('b')
            wait(g, lambda: shell_has(g, 'Monitor closed.') or g.memory[TERMINAL_PID] == 1, 'GBTop exit', 3000)
            others = [p for p in work if p != manual]
            wait(g, lambda: all(not t.state(t.by_pid(p)) & T.S_SUSPENDED and t.bank(t.by_pid(p)) == home[p][0]
                                for p in others), 'auto victim restored', 3000)
            for _ in range(4):
                fresh('jobs', 'swapped', 'manual stays swapped')
                g.tick(120, False)
                assert t.state(md) & T.S_SUSPENDED and t.bank(md) == 0 and origin(md) == 0
            assert '%d swapped' % manual in text(), text()

            fresh('swap off', 'Auto swap off', 'disable')
            assert g.memory[STACK_FAULT] == 0
            cmd('exit'); wait(g, lambda: shell_has(g, 'G-Shell closed.'), 'shell exit', 6000)
            g.tick(120, False)
            assert not any(t.state(d) for d in t.descriptors() if d != 0) or not t.group_active()
        finally:
            g.stop(save=True)
        s = Path(str(rom) + '.ram').read_bytes()
        files, claimed, errors = inspect(s)
        assert not errors, errors
        assert 2 not in s[MAP:MAP + 240], 'backing left in the allocation map'
        ev = [sp for sp, d in sps['evict']]
        print(f'PASS {label}: G-Shell swap control (default off, on/off/status, bad argument, nested shell '
              f'denied), policy-off refusal, admission + exact restore, same-range hold, GBTop under '
              f'pressure with manual T untouched, exit reclaim, volume clean', flush=True)
        print(f'  admissions {sps["auto"]}, restore passes {len(sps["restore"])}; '
              f'SP at swap_evict {", ".join("%04X" % v for v in ev)} '
              f'(callers {sorted(set(d for _, d in sps["evict"]))}); '
              f'SP at swap_restore min {min(sps["restore"]):04X} max {max(sps["restore"]):04X}', flush=True)


if __name__ == '__main__':
    compiler = next((a for a in sys.argv[1:] if not a.startswith('--')), 'sdcc')
    imgs = compile_all(compiler, names=set(NAMES), cache=os.environ.get('GBUNIX_SDCC_CACHE'))
    for n in NAMES:
        print(n, len(imgs[n]), 'bytes', flush=True)
    for rom in ('gbunix-'+_TV+'.gbc', ('gbunix-'+_TV+'-32k.gbc')):
        run(rom, imgs)
    print('PASS: V11 M3c G-Shell automatic backing on both real ROM profiles.')
