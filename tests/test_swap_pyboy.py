"""Real CGB GBTop explicit suspension/resumption via the joypad, both profiles."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
import re, tempfile, shutil
from pyboy import PyBoy
from kernel import proctable as T
from tools.capture_screenshots import tiles,wait,type_command,shell_has
from tests.proctable_view import Table
ROOT=Path(__file__).resolve().parents[1]
class Mem:
    def __init__(self,g):self.m=g.memory;self.wram=None

for suffix in ('','-32k'):
    with tempfile.TemporaryDirectory() as td:
        f=Path(td)/'swap.gbc';shutil.copyfile(ROOT/('dist/gbunix-'+_TV+suffix+'.gbc'),f)
        g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False);t=Table(Mem(g))
        try:
            g.set_emulation_speed(0)
            wait(g,lambda:shell_has(g,'G-Shell ready.'),'shell')
            def row(y):return bytes(tiles(g)[20*y:20*y+20])
            def command(s):g.tick(30,False);type_command(g,s)
            def press(k):g.button_press(k);g.tick(80,False);g.button_release(k);g.tick(40,False)
            def visible():return {int(row(y)[1:6]):(chr(row(y)[7]),row(y)[0:1]) for y in range(6,10) if row(y)[1:6].isdigit()}
            def selected():return next(p for p,(_,sel) in visible().items() if sel==b'>')
            command('topworker &');wait(g,lambda:shell_has(g,'started'),'worker')
            pid=int(re.findall(rb'(\d+) started',bytes(tiles(g)))[-1]);d=t.by_pid(pid)
            bank=t.bank(d);extent=t.extent(d);gen=t.gen(d)
            command('gbtop');wait(g,lambda:row(0).startswith(b'GBTOP  PROCESSES') and pid in visible(),'monitor')
            if selected()!=pid:press('up')
            wait(g,lambda:selected()==pid,'select worker')
            press('select');wait(g,lambda:b'Kill? A confirms' in row(13) and b'START swap' in row(14),'arm swap')
            press('start');wait(g,lambda:visible().get(pid,('',''))[0]=='T' and t.bank(d)==0,'suspend')
            assert t.pid(d)==pid and t.gen(d)==gen and t.state(d)&T.S_SUSPENDED
            turns=t.turns(d);ticks=t.ticks(d);g.tick(180,False)
            assert t.turns(d)==turns and t.ticks(d)==ticks
            press('select');wait(g,lambda:b'Kill? A confirms' in row(13),'arm resume')
            press('start');wait(g,lambda:visible().get(pid,('',''))[0]!='T' and t.bank(d)==bank,'resume')
            assert t.extent(d)==extent and t.gen(d)==gen
            g.tick(180,False);assert t.turns(d)>turns
            press('select');press('a');wait(g,lambda:visible().get(pid,('',''))[0]=='Z' and b'Zombie exit 143' in row(10),'kill')
            assert t.bank(d)==0
            print('PASS',suffix or '128k','GBTop suspend, stable identity, released extent, no dispatch, resume and kill',flush=True)
        finally:g.stop(save=False)
