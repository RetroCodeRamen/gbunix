"""CGB timer emergency break in standalone and nested non-yielding GBX."""
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test import rom
from kernel.state import (BREAK_HOLD, STACK_FAULT, GROUP_ACTIVE, CURRENT_PID,
    NATIVE_ACTIVE, TERMINAL_PID)
from kernel import proctable as T
from tests.proctable_view import Table

class Mem:
    def __init__(self,g):self.m=g.memory;self.wram=None
from tools.capture_screenshots import boot_recovery, wait, type_command, shell_has
from tools.save_tool import import_file, inspect
from tests.test import CPU
from c_sdk.app_sdk import App

# Native loop has an open descriptor and a workspace lease. It never
# executes an OS call again, so no cooperative poll can recover it.
a=App();a.address(0x21,'file');a.address(0xcd,0x3000);a.address(0xcd,0x3036)
a.label('spin');a.address(0xc3,'spin');a.text('file','/home/keep')
s=import_file(CPU().boot().sram,'keep',b'untouched')
s=import_file(s,'spin',a.finish(),117)
for nested in (False,True):
    with TemporaryDirectory() as td:
        path=Path(td)/'break.gbc';path.write_bytes(rom)
        save=Path(str(path)+'.ram');save.write_bytes(s)
        g=PyBoy(str(path),window='null',cgb=True,sound_emulated=False)
        try:
            g.set_emulation_speed(0)
            if nested:wait(g,lambda:shell_has(g,'G-Shell ready.'),'G-Shell')
            else:boot_recovery(g)
            g.tick(30,False);type_command(g,'spin')
            wait(g,lambda:g.memory[0xc090]!=0 and g.memory[NATIVE_ACTIVE],'native loop')
            g.tick(120,False)
            t=Table(Mem(g))
            if nested:
                # The spinning child runs from its own descriptor and bank
                # and holds a workspace lease in a different pool bank.
                d=t.current();assert d and t.pid(d)>=2 and t.parent(d)==0
                leases=[b for b,o in t.bank_owners().items() if o==(d,True)]
                assert len(leases)==1 and leases[0]!=t.bank(d),t.bank_owners()
            else:assert g.memory[CURRENT_PID]==0
            assert not g.memory[STACK_FAULT] and not g.memory[BREAK_HOLD]
            buttons=('a','b','select','start')
            for k in buttons:g.button_press(k)
            g.tick(24,False);assert 0<g.memory[BREAK_HOLD]<64
            g.button_release('a');g.tick(8,False);assert not g.memory[BREAK_HOLD]
            g.button_press('a')
            for frames in range(1,100):
                g.tick(1,False)
                if g.memory[STACK_FAULT]:break
            assert 55<=frames<=70 and g.memory[STACK_FAULT]==3,frames
            for k in buttons:g.button_release(k)
            wait(g,lambda:shell_has(g,'User break'),'safe recovery')
            assert not any(g.memory[x] for x in (CURRENT_PID,GROUP_ACTIVE,NATIVE_ACTIVE,
                TERMINAL_PID,0xffff,*range(0xc090,0xc0a0)))
            assert not t.descriptors() and not any(t.bank_owners().values())
            assert g.memory[0xcb19]==1 and g.memory[0xff70]&7==1
            g.tick(30,False);type_command(g,'cat keep')
            wait(g,lambda:shell_has(g,'untouched'),'preserved user data')
        finally:g.stop()
        assert not inspect(save.read_bytes())[2]
        print('PASS: native spin, nested',nested,'frames from renewed hold',frames)
