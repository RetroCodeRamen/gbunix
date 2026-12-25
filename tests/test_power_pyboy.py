"""C-055 / C-026c: the shared reboot and shutdown, typed on the real joypad.

Under both cartridge profiles, from the init-started G-Shell:
* `reboot` and `reboot no` print `Type reboot yes`, status 2, and nothing
  restarts (a background job keeps running);
* `reboot yes` run from a script (`sh FILE`, so reboot is not the shell's
  direct foreground child) prints `Reboot denied`, status 1 (the PC message
  and status, C-055b), and the job survives;
* `reboot yes` typed at the prompt restarts through init like `restart`:
  the background job is gone, only PID 1 is left, the console is fresh
  (`G-Shell ready.` again, the old output is cleared) and the next command
  works;
* `shutdown` clears the screen, shows `It's now safe to` / `turn off.` on
  rows 8 and 9 (the middle of 18 rows) and nothing else, and then holds the
  terminal: A, B, Start, Select and the D-pad change nothing and never
  return to G-Shell. A file written before shutdown is still in SRAM when
  the cartridge is switched off there, and the next boot reads it back.
"""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tools.capture_screenshots import tiles,type_command,wait,shell_has
from tools.save_tool import import_file
from tools.version import VERSION
from tests.proctable_view import pyboy_table
from kernel.state import CURRENT_PID,TERMINAL_PID,INIT_READY
from tests.test import sym

ROOT=Path(__file__).resolve().parents[1]

def rows(g):
    t=tiles(g)
    return [bytes(t[20*y:20*y+20]).rstrip(b' \0') for y in range(18)]

for suffix in ('','-32k'):
    with TemporaryDirectory() as td:
        f=Path(td)/'power.gbc'
        f.write_bytes((ROOT/'dist'/('gbunix-'+VERSION+suffix+'.gbc')).read_bytes())
        ram=Path(str(f)+'.ram')
        def start():
            g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
            g.set_emulation_speed(0)
            wait(g,lambda:shell_has(g,'G-Shell ready.') and g.memory[INIT_READY],'G-Shell')
            return g
        g=start();g.stop(save=True)
        ram.write_bytes(import_file(ram.read_bytes(),'rb',b'reboot yes\n'))
        g=start()
        t=pyboy_table(g)
        state={'done':False}
        polls=[]
        def poll(_):
            if g.memory[CURRENT_PID]==1:state['done']=True
        addr=sym['stdin_poll'];g.hook_register(addr//16384,addr,poll,None)
        g.hook_register(sym['term_poll']//16384,sym['term_poll'],lambda _:polls.append(1),None)
        try:
            def command(cmd):
                g.tick(20,False)
                type_command(g,cmd)
                state['done']=False
                wait(g,lambda:state['done'],'return '+cmd,frames=6000)
                g.tick(20,False)
                assert g.memory[CURRENT_PID]==g.memory[TERMINAL_PID]==1
            def after(cmd):
                """Console output after the last echo of cmd, up to the next prompt
                (rows 11 on hold the on-screen keyboard)."""
                r=rows(g)[:11]
                i=max(k for k,x in enumerate(r) if x==b'> '+cmd.encode())
                out=[]
                for x in r[i+1:]:
                    if x.startswith(b'> '):break
                    if x:out.append(x)
                return out
            def status(expected):
                command('status')
                assert after('status')==[expected],(expected,rows(g))

            # The confirmation word is required.
            command('reboot')
            assert after('reboot')==[b'Type reboot yes'],rows(g)
            status(b'2')
            command('reboot no')
            assert after('reboot no')==[b'Type reboot yes'],rows(g)
            status(b'2')
            # A background job shows whether the session restarted.
            command('topworker &')
            wait(g,lambda:shell_has(g,'started') and len(t.pids())==2,'background job')
            worker=[p for p in t.pids() if p!=1][0]
            # Not the shell's direct foreground child: init refuses.
            command('sh rb')
            assert b'Reboot denied' in rows(g),rows(g)
            status(b'1')
            assert worker in t.pids(),t.pids()
            command('echo marker')
            # The supervised restart: the whole session ends, G-Shell returns.
            command('reboot yes')
            wait(g,lambda:shell_has(g,'G-Shell ready.') and g.memory[INIT_READY] and t.pids()==[1],'restart',frames=6000)
            assert not any(b'marker' in x or b'started' in x for x in rows(g)),rows(g)
            assert rows(g)[0].startswith(b'G-Shell'),rows(g)
            command('echo alive')
            assert after('echo alive')==[b'alive'],rows(g)
            # Shutdown: write a file, then the safe message, then hold.
            command('echo kept > /home/kept')
            polls.clear()
            g.tick(20,False)
            type_command(g,'shutdown')
            safe=[b'']*8+[b"It's now safe to",b'turn off.']+[b'']*8
            wait(g,lambda:rows(g)==safe,'shutdown message',frames=6000)
            wait(g,lambda:bool(polls),'shutdown waiting on the terminal',frames=6000)
            held=bytes(tiles(g))
            state['done']=False  # G-Shell polled stdin while the line was typed
            pid=g.memory[CURRENT_PID]
            assert pid!=1 and g.memory[TERMINAL_PID]==pid,pid
            for name in ('a','b','start','select','up','down','left','right'):
                polls.clear()
                g.button(name,8);g.tick(60,False)
                wait(g,lambda:bool(polls),'shutdown still holding after '+name,frames=6000)
                assert bytes(tiles(g))==held and g.memory[TERMINAL_PID]==pid and not state['done'],(
                    name,rows(g),pid,g.memory[TERMINAL_PID],state)
        finally:g.stop(save=True)
        # Switched off at the message: the file written before it is kept.
        g=start()
        try:
            state['done']=False
            g.hook_register(addr//16384,addr,poll,None)
            command('cat /home/kept')
            assert after('cat /home/kept')==[b'kept'],rows(g)
        finally:g.stop(save=False)
        print('PASS: C-055 reboot needs yes (status 2), refused outside the direct child, reboot yes restarts the'
              ' session through init (job gone, PID 1 only); shutdown shows the safe message, holds the terminal'
              ' against every button, and a file written before it survives power-off',suffix or '128K',flush=True)
