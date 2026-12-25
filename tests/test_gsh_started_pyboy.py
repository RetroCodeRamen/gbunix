"""G-Shell prints "PID started" in one console write (C-002 request from the
PC builder, C-017f), typed on the real joypad under both cartridge profiles.

A background job is runnable as soon as spawn returns, so a timer tick
between two writes could put the job's output inside the line. Every
console call PID 1 makes (string gate 3018, character gate 3015) is
recorded per command:
* COMMAND & makes exactly one write, "N started" with its line feed, for
  one-digit and two-digit PIDs, and the screen shows that line;
* jobs, status and the "PID exit STATUS" report, which now share the same
  number printer, still print the same text (0, 1, 137).
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
from pyboy import PyBoy
from tools.capture_screenshots import tiles,type_command,wait,shell_has
from tools.version import VERSION
from kernel.state import CURRENT_PID,INIT_READY
from tests.test import sym

GATE_PUTC,GATE_PUTS=0x3015,0x3018

for suffix in ('','-32k'):
    with TemporaryDirectory() as td:
        f=Path(td)/'started.gbc'
        f.write_bytes(Path('dist/gbunix-'+VERSION+suffix+'.gbc').read_bytes())
        g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
        g.set_emulation_speed(0)
        wait(g,lambda:shell_has(g,'G-Shell ready.') and g.memory[INIT_READY],'G-Shell')
        state={'done':False};writes=[]
        def poll(_):
            if g.memory[CURRENT_PID]==1:state['done']=True
        def on_puts(_):
            if g.memory[CURRENT_PID]!=1:return
            a=g.register_file.HL;b=bytearray()
            while g.memory[a]:b.append(g.memory[a]);a+=1
            writes.append(bytes(b))
        def on_putc(_):
            if g.memory[CURRENT_PID]==1:writes.append(bytes([g.register_file.A]))
        addr=sym['stdin_poll'];g.hook_register(addr//16384,addr,poll,None)
        g.hook_register(0,GATE_PUTS,on_puts,None)
        g.hook_register(0,GATE_PUTC,on_putc,None)
        try:
            def command(cmd):
                """Run cmd; return G-Shell's writes after its "> cmd" echo."""
                # Clear before typing: type_command's final Start tap runs 20
                # frames, long enough for G-Shell to print everything.
                g.tick(20,False);writes.clear();type_command(g,cmd)
                state['done']=False
                wait(g,lambda:state['done'],'return '+cmd,frames=6000)
                g.tick(20,False)
                echo=b'> '+cmd.encode()+b'\n';seen=b''
                w=list(writes)
                while len(seen)<len(echo):seen+=w.pop(0)
                assert seen==echo,(cmd,writes)
                return w
            def background():
                w=command('topworker &')
                m=re.fullmatch(rb'(\d+) started\n',w[-1])
                assert m,w
                assert shell_has(g,m[1].decode()+' started'),tiles(g)
                return int(m[1]),w
            first,w=background()
            assert first<10 and len(w)==1,(first,w)
            assert b''.join(command('jobs'))==b'%d running\n'%first
            assert command('kill %d'%first)==[]
            assert b''.join(command('jobs'))==b'%d done 137\n'%first
            # The next launch reports and collects the finished job first.
            assert b''.join(command('false'))==b'%d exit 137\n'%first
            assert b''.join(command('status'))==b'1\n'
            for _ in range(10-first):command('true')
            assert b''.join(command('status'))==b'0\n'
            second,w=background()
            assert second>=10 and len(w)==1,(second,w)
            assert command('kill %d'%second)==[]
            assert command('wait %d'%second)==[]
            assert b''.join(command('status'))==b'137\n'
        finally:g.stop(save=False)
        print('PASS: G-Shell "PID started" is one console write (PIDs %d and %d); jobs, status and exit reports unchanged'%(first,second),suffix,flush=True)
