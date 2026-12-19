"""Physical CGB emulator integration, persisted overlay and directory bindings."""
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tools.capture_screenshots import tiles,wait,type_command,shell_has
from tools.save_tool import inspect,DIRMAP
import shutil

def open_cart(f):
    g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
    g.set_emulation_speed(0)
    wait(g,lambda:g.memory[0xc9de]==1 and tiles(g).startswith(b'G-Shell'),'native boot')
    return g

def submit(g,cmd,expected=None):
    g.tick(30,False);type_command(g,cmd)
    # All operations are cooperative and bounded; wait for root input to
    # become available again before a subsequent joypad command.
    g.tick(120,False)
    if expected:wait(g,lambda:shell_has(g,expected),cmd)
    assert tiles(g).startswith(b'G-Shell'),cmd

with TemporaryDirectory() as temp:
    for suffix in ('','-32k'):
        f=Path(temp)/('cart'+suffix+'.gbc')
        shutil.copyfile('dist/gbunix-0.7.2.5'+suffix+'.gbc',f)
        g=open_cart(f)
        try:
            submit(g,'echo changed > /boot/version')
            submit(g,'cat /boot/version','changed')
            submit(g,'cat /rom/boot/version','GB/UNIX 0.7.2.5')
            submit(g,'rename /boot startup')
            submit(g,'cat /startup/version','changed')
            submit(g,'rm /startup/version')
            submit(g,'cat /startup/version','open failed')
            submit(g,'restore /startup/version')
            submit(g,'cat /startup/version','GB/UNIX 0.7.2.5')
        finally:g.stop(save=True)
        saved=Path(str(f)+'.ram')
        files,blocks,errors=inspect(saved.read_bytes())
        assert not errors and not blocks and saved.read_bytes()[DIRMAP+1]
        g=open_cart(f)
        try:
            submit(g,'cat /startup/version','GB/UNIX 0.7.2.5')
            submit(g,'restore /boot')
            submit(g,'cat /boot/version','GB/UNIX 0.7.2.5')
            submit(g,'cat /startup/version','open failed')
            submit(g,'mkdir empty')
            submit(g,'rmdir empty')
        finally:g.stop(save=True)
        files,blocks,errors=inspect(saved.read_bytes())
        assert not errors and not blocks and not saved.read_bytes()[DIRMAP+1]
        print('PASS: PyBoy',suffix or '128 KiB','redirect copy-up, rename, deletion, restore and persisted reboot',flush=True)
