"""C-055 GB_REBOOT_CONFIRM and the C-027 welcome line, on the real joypad.

The shared reboot.c takes the confirmation rule from one constant in the SDK
header. Under both cartridge profiles, from the init-started G-Shell:
* the factory `reboot` (GB_REBOOT_CONFIRM 1) still refuses without `yes`;
* the same unchanged source built with GB_REBOOT_CONFIRM 0, as the PC header
  has it, restarts the session on a plain `rb0` and on `rb0 yes`;
* the ROM monitor (B held at power-on) shows `TanuX ready.`.
test_power_pyboy covers the rest of the factory program.
"""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tools.capture_screenshots import tiles,type_command,wait,shell_has,boot_recovery
from tools.save_tool import import_local_bin
from tools.version import VERSION
from kernel.state import CURRENT_PID,INIT_READY
from c_sdk.sdcc_build import build
from tests.test import sym

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'c_sdk'/'sdcc'/'reboot.c'
compiler=sys.argv[1] if len(sys.argv)>1 else 'sdcc'

def variant(value):
    """The shared reboot.c with another edition's GB_REBOOT_CONFIRM."""
    with TemporaryDirectory() as td:
        f=Path(td)/'rb0.c'
        f.write_text('#include "gbunix.h"\n#undef GB_REBOOT_CONFIRM\n'
                     '#define GB_REBOOT_CONFIRM %d\n#include "%s"\n'%(value,SOURCE.as_posix()))
        return build(f,compiler)

RB0=variant(0)
assert b'Type reboot yes' not in RB0 and b'Reboot denied' in RB0

for suffix in ('','-32k'):
    with TemporaryDirectory() as td:
        f=Path(td)/'reboot.gbc'
        f.write_bytes((ROOT/'dist'/('gbunix-'+VERSION+suffix+'.gbc')).read_bytes())
        ram=Path(str(f)+'.ram')
        def cart():
            g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
            g.set_emulation_speed(0)
            return g
        def ready(g):
            wait(g,lambda:shell_has(g,'G-Shell ready.') and g.memory[INIT_READY],'G-Shell')
        g=cart()
        try:ready(g)
        finally:g.stop(save=True)
        ram.write_bytes(import_local_bin(ram.read_bytes(),'rb0',RB0))
        g=cart()
        try:
            ready(g)
            state={'done':False}
            def poll(_):
                if g.memory[CURRENT_PID]==1:state['done']=True
            addr=sym['stdin_poll'];g.hook_register(addr//16384,addr,poll,None)
            def command(cmd):
                g.tick(20,False)
                type_command(g,cmd)
                state['done']=False
                wait(g,lambda:state['done'],'return '+cmd,frames=6000)
                g.tick(20,False)
            # The Game Boy program: no yes, no restart.
            command('echo marker')
            command('reboot')
            assert shell_has(g,'Type reboot yes') and shell_has(g,'marker'),tiles(g)
            # The other edition's value: the word is not needed, and is allowed.
            for cmd in ('rb0','rb0 yes'):
                command('clear');command('echo marker')
                assert shell_has(g,'marker'),tiles(g)
                g.tick(20,False);type_command(g,cmd)
                wait(g,lambda:shell_has(g,'G-Shell ready.') and g.memory[INIT_READY]
                     and not shell_has(g,'marker'),'restart by '+cmd,frames=6000)
                assert not shell_has(g,'Type reboot') and not shell_has(g,'denied'),tiles(g)
                command('echo alive')
                assert shell_has(g,'alive'),tiles(g)
        finally:g.stop(save=True)
        g=cart()
        try:
            boot_recovery(g)
            assert b'TanuX ready.' in tiles(g) and b'GB/UNIX' not in tiles(g),tiles(g)
        finally:g.stop(save=False)
        print('PASS: C-055 factory reboot needs yes; reboot.c with GB_REBOOT_CONFIRM 0 restarts without it and'
              ' with it; the ROM monitor shows TanuX ready.',suffix or '128K',flush=True)
