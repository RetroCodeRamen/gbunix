"""Real CGB (PyBoy): five resident native processes -- G-Shell, three
explicitly launched background workers and GBTop itself -- shared extents.

GBTop must page over every identity, show accurate bank owners, refuse a
launch explicitly, reject a stale (generation-changed) kill,
perform a generation-confirmed kill leaving a zombie that holds no bank,
admit a new process with a fresh PID into the freed bank, and hand off
cleanly to a fresh shell. PIDs are read from the screen, never assumed.
"""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
import re,tempfile,shutil
from pyboy import PyBoy
from kernel import proctable as T
from kernel.state import TERMINAL_PID,GROUP_ACTIVE
from tools.capture_screenshots import tiles,wait,tap,type_command,shell_has,capture
from tests.proctable_view import Table
ROOT=Path(__file__).resolve().parents[1]

class Mem:
    """Table() adapter over PyBoy memory (fixed WRAM only)."""
    def __init__(self,g):self.m=g.memory;self.wram=None

with tempfile.TemporaryDirectory() as td:
    f=Path(td)/'gbtop.gbc'
    shutil.copyfile(ROOT/('dist/gbunix-'+_TV+'.gbc'),f)
    g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
    t=Table(Mem(g))
    try:
        g.set_emulation_speed(0)
        wait(g,lambda:shell_has(g,'G-Shell ready.'),'shell')
        def row(y):return bytes(tiles(g)[20*y:20*y+20])
        def screen():return b'\n'.join(row(y) for y in range(18)).decode('ascii','replace')
        def command(s):
            g.tick(30,False);type_command(g,s)
        def press(k):
            g.button_press(k);g.tick(80,False);g.button_release(k);g.tick(40,False)
        def started():
            return int(re.findall(rb'(\d+) started',bytes(tiles(g)))[-1])
        def visible():
            """{pid: (row, state char, name)} for the four process rows."""
            out={}
            for y in range(6,10):
                r=row(y)
                if r[1:6].isdigit():out[int(r[1:6])]=(y,chr(r[7]),r[15:20].rstrip(b' \0').decode())
            return out
        def selected():
            return next(p for p,(y,_,_) in visible().items() if row(y)[0:1]==b'>')
        def in_gbtop():return row(0).startswith(b'GBTOP  PROCESSES')
        def owners():return row(4)[6:14].decode()
        def bank_of(pid):return t.bank(t.by_pid(pid))
        def close():
            press('b')
            wait(g,lambda:row(0).startswith(b'G-Shell') and shell_has(g,'Monitor closed.'),'restore shell')
        def launch(path,msg):
            press('a');wait(g,lambda:row(0).startswith(b'Run path [args]'),'launcher')
            command(path)
            wait(g,lambda:in_gbtop() and msg in row(13),'launch result '+repr(msg))

        # Ordinary GBTop is observational: no automatic synthetic workers.
        baseline=t.pids()
        command('gbtop')
        wait(g,lambda:in_gbtop() and b'gbtop' in row(7),'passive monitor')
        monitor=selected()
        assert t.pids()==sorted(baseline+[monitor]),t.pids()
        g.tick(300,False)
        assert t.pids()==sorted(baseline+[monitor]),t.pids()
        assert b'Proc 02/' in row(1),screen()
        close()
        assert t.pids()==baseline,t.pids()

        # Explicit test workload: three background workers with screen-reported PIDs.
        workers=[]
        for n in range(3):
            command('topworker &');wait(g,lambda:shell_has(g,'started') and (not workers or started()!=workers[-1]),'worker')
            workers.append(started())
        assert len(set(workers))==3 and min(workers)>=2,workers
        # A worker keeps running while the shell idles at its prompt.
        d0=t.by_pid(workers[0]);old=t.turns(d0);g.tick(180,False);assert t.turns(d0)>old
        tap(g,'a');draft=bytes(g.memory[0xc020:0xc046]);assert g.memory[0xc000]==1
        old=t.turns(d0);g.tick(180,False)
        assert t.turns(d0)>old and bytes(g.memory[0xc020:0xc046])==draft and g.memory[0xc000]==1
        tap(g,'b');assert g.memory[0xc000]==0

        command('gbtop')
        wait(g,lambda:in_gbtop() and b'gbtop' in row(9) and row(9)[0:1]==b'>','monitor')
        top=selected()
        live=sorted([1,*workers,top])
        assert len(live)==5 and t.pids()==live,(t.pids(),live)
        # Five real processes, three workers sharing their physical bank.
        assert b'Proc 05/' in row(1),screen()
        assert len({bank_of(p) for p in workers})==1
        spans=sorted(t.extent(t.by_pid(p)) for p in workers)
        assert all(a[1]<=b[0] for a,b in zip(spans,spans[1:])),spans
        own=owners()
        assert own[0]=='R' and own[6:]=='RR' and own[bank_of(top)]=='*',own
        # Page 2 of the cursor shows the four highest PIDs; the shell is off-page.
        assert sorted(visible())==live[1:],visible()
        assert b'/usr/bin/gbtop' in row(11) and b'PPID 00001' in row(10)
        # LEFT pages up to the shell (PID 1) and shows its distinct action.
        press('left');wait(g,lambda:selected()==1,'page to shell')
        assert sorted(visible())==live[:4] and visible()[1][2]=='gsh'
        assert owners()[1]=='*' and b'SELECT restart' in row(14),screen()
        press('right');wait(g,lambda:selected()==top,'page back')
        # Launch is intentional; no background process remains afterwards.
        launch('/usr/bin/true',b'Run exit: 000')
        assert t.pids()==live

        # Stale action: the selected identity is replaced after arming.
        victim=workers[-1]
        press('up');wait(g,lambda:selected()==victim,'select worker')
        assert owners()[bank_of(victim)]=='*' and b'SELECT kill' in row(14)
        press('select');wait(g,lambda:b'Kill? A confirms' in row(13),'arm kill')
        d=t.by_pid(victim);gen=t.gen(d)
        g.memory[T.GEN+2*d]=(gen+1)&255
        wait(g,lambda:b'Target changed' in row(13),'stale confirmation')
        press('a')
        assert t.state(d) and t.pid(d)==victim,'stale kill must not act'
        g.memory[T.GEN+2*d]=gen&255
        # Fresh, generation-confirmed kill: a zombie with status, no bank.
        press('select');wait(g,lambda:b'Kill? A confirms' in row(13),'re-arm kill')
        press('a')
        wait(g,lambda:visible().get(victim,(0,''))[1]=='Z' and b'Zombie exit 143' in row(10),'zombie')
        assert t.zombie(d) and t.bank(d)==0
        assert t.extent_owners(bank_of(workers[0])), 'other co-residents survive'
        # The freed bank admits a new process under a fresh PID.
        launch('/usr/bin/true',b'Run exit: 000')
        assert t.pids()==live and t.zombie(d)
        out=ROOT/'docs/screenshots/v11-m2';out.mkdir(parents=True,exist_ok=True)
        capture(g,out,'gbtop-zombie',lambda:visible().get(victim,(0,''))[1]=='Z')
        close()

        # G-Shell collects the zombie; the next job gets a PID never used.
        command('jobs');wait(g,lambda:shell_has(g,'%d done'%victim),'jobs lists zombie')
        command('wait %d'%victim);command('status');wait(g,lambda:shell_has(g,'143'),'reaped status')
        assert t.by_pid(victim) is None
        command('topworker &');wait(g,lambda:shell_has(g,'started') and started()!=victim,'new worker')
        fresh=started()
        assert fresh>max(live) and fresh not in live,(fresh,live)
        command('gbtop')
        wait(g,lambda:in_gbtop() and row(9)[0:1]==b'>','monitor again')
        now=t.pids()
        assert victim not in now and fresh in now and len(now)==5
        assert any(b-a>1 for a,b in zip(now,now[1:])),now  # nonconsecutive identities
        capture(g,out,'gbtop',lambda:in_gbtop())

        # Root restart from GBTop ends every job and leaves a clean table.
        press('left');wait(g,lambda:selected()==1 and b'SELECT restart' in row(14),'root action')
        press('select');wait(g,lambda:b'Restart?' in row(13),'handoff confirmation')
        press('select');assert b'Restart?' not in row(13) and len(t.pids())==5
        press('select');press('a')
        wait(g,lambda:row(0).startswith(b'G-Shell') and shell_has(g,'G-Shell ready.'),'fresh shell')
        assert t.pids()==[1] and t.terminal()==0 and g.memory[GROUP_ACTIVE]==1
        assert not any(t.bank_owners().values()) and g.memory[0xa004]==0
        command('exit');wait(g,lambda:row(0).startswith(_TB.encode()),'recovery')
        assert not t.group_active() and not t.descriptors()
    finally:g.stop(save=False)
print('PASS: passive GBTop and five resident processes with shared executable banks in PyBoy: '
      'paging over identities, actual bank ownership, explicit launch, stale kill rejected, '
      'generation-confirmed kill to a bankless zombie, fresh PID in the freed bank, '
      'G-Shell reap and nonconsecutive identities, root restart cleanup.')
