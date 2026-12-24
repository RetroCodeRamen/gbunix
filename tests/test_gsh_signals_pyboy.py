"""V11 M4b: userspace supervision through the real G-Shell and GBTop, both
real CGB ROM profiles (PyBoy, real timer, joypad and MBC5).

Independently compiled SDCC workers are imported to /usr/local/bin:
  scat  catches SIGINT and SIGTERM and never polls (sleeps in a loop);
  swt   catches SIGTERM and blocks in sig_wait; exits 42 when woken by it;
  srcv  catches SIGTERM and blocks in recv_wait (no mail ever arrives);
  sspin catches nothing and spins without a system call (preempted).

Every action below is typed into G-Shell, and every check reads the kernel's
own tables as well as the screen:
* catching and escalation: kill -TERM records a pending bit and changes
  nothing else (`jobs` says "pending"); a second -TERM ends it with 143;
* probe: kill -0 is silent with status 0 on a live job, "Already done" on a
  zombie;
* stale identity: after `wait` reaps a job, kill and kill -0 on its PID say
  "No such job"; PIDs are never reissued in a session, so nothing else is
  reached;
* sig_wait: kill -TERM wakes a sig_wait sleeper at once and it exits 42;
* blocked: a caught -TERM leaves a recv_wait task blocked; plain kill
  (SIGKILL) still ends it, 137;
* uncaught -INT ends a preempted spinner with 130;
* refusals change nothing: kill 1 "Not permitted", unknown signal number
  "kill failed", unknown name, PID 0 and missing PID give the usage line,
  unknown PID "No such job";
* authority: a nested (non-root) G-Shell is the terminal-owning direct child
  of root, so the existing rule lets it signal its sibling background job,
  and still refuses PID 1;
* GBTop column 8: '!' for a pending caught signal, 'c' for a catcher, blank
  otherwise; GBTop's forced kill (proc_kill_gen, 143) still ends a catcher;
* swapped: a manually suspended catcher records a caught signal and stays
  suspended (`jobs` "swapped pending"); a repeat ends it (130) and frees its
  SRAM backing;
* `exit` force-stops a remaining catcher; the volume is clean.

Usage: python -m tests.test_gsh_signals_pyboy [sdcc]
"""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
import os, re, shutil, sys
from tests.preempt_sources import SRC, COMMON, compile_all
from tests.test_preemption_pyboy import boot, ROOT
from tests.proctable_view import pyboy_table
from tools.capture_screenshots import tiles, wait, type_command, shell_has
from tools.save_tool import import_file, inspect
from kernel import proctable as T
from kernel.state import STACK_FAULT, TERMINAL_PID, INIT_READY

MAP = 0x1c10
SRC['scat'] = (False, COMMON + r'''
int main(void){if(sig_catch(SIGF_INT|SIGF_TERM)<0)return 9;for(;;)if(sleep_ticks(4)<0)return 9;}
''')
SRC['swt'] = (False, COMMON + r'''
int main(void){int r;if(sig_catch(SIGF_TERM)<0)return 9;
 for(;;){r=sig_wait(200);if(r<0)return 31;if(r)break;}
 return sig_pending()==SIGF_TERM?42:43;}
''')
SRC['srcv'] = (False, COMMON + r'''
int main(void){if(sig_catch(SIGF_TERM)<0)return 9;for(;;)recv_wait();}
''')
SRC['sspin'] = (False, COMMON + r'''
static volatile unsigned int n;
int main(void){for(;;)++n;}
''')
NAMES = ('scat', 'swt', 'srcv', 'sspin')
PEND, CATCH, WAITING = 0x03, 0x30, 0x80


def run(rom_name, imgs):
    label = '32K' if '32k' in rom_name else '128K'
    with TemporaryDirectory() as td:
        rom = Path(td) / 'm4b.gbc'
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
        try:
            wait(g, lambda: shell_has(g, 'G-Shell ready.'), 'boot')

            def cmd(s):
                g.tick(30, False); type_command(g, s)

            def text():
                return bytes(tiles(g)[40:180]).decode('ascii', 'replace')

            def fresh(s, want=None, what='', frames=3000):
                cmd('clear'); g.tick(30, False)
                cmd(s)
                if want:
                    wait(g, lambda: shell_has(g, want), what or s, frames)
                else:
                    g.tick(120, False)

            def status():
                # No clear first: clear is a command and would reset the status.
                cmd('status')
                wait(g, lambda: re.search(r'> status +\d+ ', text()), 'status value')
                return int(re.findall(r'> status +(\d+) ', text())[-1])

            def start(name):
                fresh(name + ' &', 'started', name)
                return int(re.findall(r'(\d+) started', text())[-1])

            def d(pid):
                return t.by_pid(pid)

            def sigs(pid):
                return g.memory[6, T.SIGS + d(pid)]

            def alive(pid):
                return t.state(d(pid)) != T.S_FREE

            def silent(s):
                """A command that prints nothing on success; status 0."""
                fresh(s)
                assert not re.search(r'failed|No such|Not perm|Already|kill \[', text()), (s, text())
                assert status() == 0, s

            def refused(s, msg):
                fresh(s, msg, s)
                assert status() == 2, s

            # Catching and escalation, probe, zombie, stale identity.
            a = start('scat')
            wait(g, lambda: sigs(a) == CATCH, 'scat catches INT|TERM', 600)
            fresh('jobs', '%d running' % a, 'jobs before')
            assert 'pending' not in text()
            silent('kill -TERM %d' % a)
            assert alive(a) and sigs(a) == CATCH | 2, hex(sigs(a))
            fresh('jobs', '%d running pending' % a, 'jobs pending')
            silent('kill -0 %d' % a)
            assert alive(a) and sigs(a) == CATCH | 2
            silent('kill -TERM %d' % a)                    # escalation
            assert t.zombie(d(a)) and t.exit(d(a)) == 143, t.exit(d(a))
            fresh('jobs', '%d done 143' % a, 'jobs zombie')
            refused('kill -0 %d' % a, 'Already done')
            refused('kill %d' % a, 'Already done')
            fresh('wait %d' % a)
            assert status() == 143
            assert t.by_pid(a) is None
            refused('kill %d' % a, 'No such job')
            refused('kill -0 %d' % a, 'No such job')

            # sig_wait woken by a caught SIGTERM.
            b = start('swt')
            wait(g, lambda: sigs(b) & WAITING, 'swt in sig_wait', 900)
            silent('kill -TERM %d' % b)
            wait(g, lambda: t.zombie(d(b)), 'sig_wait woken', 600)
            assert t.exit(d(b)) == 42, t.exit(d(b))
            fresh('jobs', '%d done 42' % b, 'jobs swt')

            # Blocked in recv_wait: recorded, stays blocked; SIGKILL ends it.
            c = start('srcv')
            wait(g, lambda: t.state(d(c)) == T.S_RECV, 'srcv blocked', 900)
            silent('kill -TERM %d' % c)
            g.tick(120, False)
            assert t.state(d(c)) == T.S_RECV and sigs(c) == 0x20 | 2, (t.state(d(c)), hex(sigs(c)))
            silent('kill %d' % c)
            assert t.zombie(d(c)) and t.exit(d(c)) == 137

            # Uncaught SIGINT ends a preempted spinner.
            s = start('sspin')
            g.tick(120, False)
            assert alive(s) and not t.zombie(d(s))
            silent('kill -INT %d' % s)
            assert t.zombie(d(s)) and t.exit(d(s)) == 130

            # Refusals change nothing.
            e = start('scat')
            wait(g, lambda: sigs(e) == CATCH, 'scat E', 600)
            refused('kill 1', 'Not permitted')
            refused('kill -5 %d' % e, 'kill failed')
            refused('kill -FOO %d' % e, 'kill [-SIG] PID')
            refused('kill 0', 'kill [-SIG] PID')
            refused('kill', 'kill [-SIG] PID')
            refused('kill -TERM', 'kill [-SIG] PID')
            refused('kill 30000', 'No such job')
            assert alive(e) and not t.zombie(d(e)) and sigs(e) == CATCH

            # Nested, non-root shell: the existing terminal-owner rule.
            cmd('gsh')
            wait(g, lambda: g.memory[TERMINAL_PID] > 1 and shell_has(g, 'G-Shell ready.'), 'nested shell')
            nested = t.pid(t.terminal())
            refused('kill 1', 'Not permitted')
            refused('kill %d' % nested, 'Not permitted')     # self
            silent('kill -TERM %d' % e)
            assert alive(e) and sigs(e) == CATCH | 2
            cmd('exit')
            wait(g, lambda: shell_has(g, 'G-Shell closed.') and g.memory[TERMINAL_PID] == 1, 'nested exit')
            f = start('scat')
            wait(g, lambda: sigs(f) == CATCH, 'scat F', 600)
            h = start('scat')
            wait(g, lambda: sigs(h) == CATCH, 'scat H', 600)

            # GBTop: signal column, forced kill of a catcher, manual suspend.
            cmd('gbtop')
            wait(g, lambda: bytes(tiles(g)[:20]).startswith(b'GBTOP  PROCESSES'), 'GBTop', 6000)

            def row(y):
                return bytes(tiles(g)[20 * y:20 * y + 20])

            def rows():
                out = {}
                for y in range(6, 10):
                    r = row(y)
                    if r[1:6].strip().isdigit():
                        out[int(r[1:6])] = r
                return out

            def press(k):
                g.button_press(k); g.tick(80, False); g.button_release(k); g.tick(40, False)

            def selected():
                return next((p for p, r in rows().items() if r[0:1] == b'>'), None)

            def select(pid):
                for _ in range(16):
                    if selected() == pid:
                        return
                    press('up' if (selected() or 99) > pid else 'down')
                assert selected() == pid, (selected(), pid)

            def column8(pid):
                select(pid)
                return chr(rows()[pid][8])
            assert column8(e) == '!', rows()
            assert column8(f) == 'c', rows()
            assert column8(1) == ' ', rows()
            # The merged text() rows draw exactly the pre-M4b screen.
            assert row(5)[:20] == b'   PID S    %  NAME ', row(5)
            assert row(0)[:16] == b'GBTOP  PROCESSES' and row(1)[:4] == b'Idle', (row(0), row(1))
            assert row(3)[:14] == b'Banks 01234567' and row(4)[:6] == b'Owner ', (row(3), row(4))
            assert [row(y)[:12] for y in (15, 16, 17)] == [b'D-pad move  ', b'START mode  ', b'A run B back'], \
                [row(y) for y in (15, 16, 17)]
            select(f)
            press('select'); wait(g, lambda: b'Kill? A confirms' in row(13), 'arm kill')
            press('a'); wait(g, lambda: t.zombie(d(f)), 'GBTop forced kill of a catcher', 600)
            assert t.exit(d(f)) == 143
            select(e)
            press('select'); wait(g, lambda: b'START swap' in row(14), 'arm swap')
            press('start'); wait(g, lambda: t.state(d(e)) & T.S_SUSPENDED, 'manual suspend', 600)
            press('b')
            wait(g, lambda: shell_has(g, 'Monitor closed.') or g.memory[TERMINAL_PID] == 1, 'GBTop exit', 3000)

            # Swapped catcher: recorded while suspended, then escalated.
            fresh('jobs', '%d swapped pending' % e, 'jobs swapped')
            silent('kill -INT %d' % e)
            assert t.state(d(e)) & T.S_SUSPENDED and sigs(e) == CATCH | 3, hex(sigs(e))
            silent('kill -INT %d' % e)
            assert t.zombie(d(e)) and t.exit(d(e)) == 130
            fresh('jobs', '%d done 130' % e, 'jobs swapped ended')
            assert '%d done 143' % f in text(), text()
            assert g.memory[STACK_FAULT] == 0

            # exit force-stops the remaining catcher.
            assert alive(h) and not t.zombie(d(h))
            cmd('exit'); wait(g, lambda: shell_has(g, 'G-Shell closed.'), 'shell exit', 6000)
            g.tick(120, False)
        finally:
            g.stop(save=True)
        sav = Path(str(rom) + '.ram').read_bytes()
        files, claimed, errors = inspect(sav)
        assert not errors, errors
        assert 2 not in sav[MAP:MAP + 240], 'backing left in the allocation map'
        print(f'PASS {label}: G-Shell kill/probe (catch, escalation, zombie, stale PID, sig_wait wake, '
              f'blocked recv, uncaught INT, refusals unchanged, nested authority), jobs status, GBTop signal '
              f'column and forced kill, swapped catcher recorded then ended, exit cleanup, volume clean',
              flush=True)


if __name__ == '__main__':
    compiler = next((a for a in sys.argv[1:] if not a.startswith('--')), 'sdcc')
    imgs = compile_all(compiler, names=set(NAMES), cache=os.environ.get('GBUNIX_SDCC_CACHE'))
    for n in NAMES:
        print(n, len(imgs[n]), 'bytes', flush=True)
    for rom in ('gbunix-'+_TV+'.gbc', ('gbunix-'+_TV+'-32k.gbc')):
        run(rom, imgs)
    print('PASS: V11 M4b G-Shell and GBTop supervision on both real ROM profiles.')
