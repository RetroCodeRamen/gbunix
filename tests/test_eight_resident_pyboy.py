"""Real CGB: eight native residents and no synthetic monitor-created jobs."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from kernel import proctable as T
from c_sdk import gbx
from tests.proctable_view import pyboy_table
from tools.capture_screenshots import tiles, wait, type_command, shell_has
from shutil import copyfile

ROOT=Path(__file__).resolve().parents[1]
for suffix in ("", "-32k"):
    with TemporaryDirectory() as td:
        rom=Path(td)/"test.gbc"
        copyfile(ROOT/"dist"/("gbunix-"+_TV+suffix+".gbc"),rom)
        g=PyBoy(str(rom),window="null",cgb=True,sound_emulated=False)
        try:
            g.set_emulation_speed(0)
            t=pyboy_table(g)
            wait(g,lambda:shell_has(g,"G-Shell ready."),"boot")
            assert t.pids()==[1]
            def cmd(s):
                g.tick(30,False)
                type_command(g,s)
            def screen():
                return bytes(tiles(g))
            # Explicitly launch the workload. GBTop itself must not spawn it.
            for n in range(6):
                old=set(t.pids())
                cmd("topworker &")
                wait(g,lambda:len(t.pids())==len(old)+1,"worker "+str(n))
                assert set(t.pids())>old
            workers=t.pids()[1:]
            old=set(t.pids())
            cmd("gbtop")
            wait(g,lambda:screen().startswith(b"GBTOP  PROCESSES"),"GBTop")
            live=t.live()
            assert len(live)==8 and len(t.pids())==8,(t.pids(),live)
            monitor=next(iter(set(t.pids())-old))
            spans={}
            for d in live:
                b=t.bank(d);lo,hi=t.extent(d)
                assert 0<=lo<hi<=4096
                spans.setdefault(b,[]).append((lo,hi,t.pid(d)))
            assert any(len(x)>=2 for x in spans.values()),spans
            # Kernel relocation must match the independent-link-proven host reference
            # for each actual load address, including high/low-byte fixups.
            blob=(ROOT/"apps/topworker").read_bytes()
            img=gbx.parse(blob)
            checked=0
            for pid in workers:
                d=t.by_pid(pid);bank=t.bank(d);offset,_=t.extent(d)
                base=0xd000+offset;ref=gbx.load(blob,base)
                for site,kind,_ in img.relocs:
                    n=2 if kind==gbx.W else 1
                    actual=bytes(g.memory[bank,base+site:base+site+n])
                    assert actual==ref[site:site+n],(pid,bank,base,site,kind,actual,ref[site:site+n])
                    checked+=1
            assert checked==len(workers)*len(img.relocs)>0
            for bank,exts in spans.items():
                exts.sort()
                assert all(a[1]<=b[0] for a,b in zip(exts,exts[1:])),spans
            snapshot={p:t.turns(t.by_pid(p)) for p in workers}
            g.tick(480,False)
            assert set(t.pids())==old|{monitor},t.pids()
            assert all(t.turns(t.by_pid(p))>turns for p,turns in snapshot.items()),snapshot
            assert b"Proc 08/" in screen(),screen()
            g.button_press("b");g.tick(80,False);g.button_release("b")
            wait(g,lambda:shell_has(g,"Monitor closed."),"monitor exit")
            assert t.pids()==sorted(old),t.pids()
            print("PASS",suffix or "128k","eight resident tasks; extents",spans,flush=True)
        finally:
            g.stop(save=False)
