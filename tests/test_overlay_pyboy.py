"""CGB emulator: install and full reset from the actual UI on both SRAM sizes."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tools.capture_screenshots import tiles,wait,type_command,shell_has
from tools.save_tool import import_file,inspect
from c_sdk.app_sdk import App,PUTS
import shutil
root=Path(__file__).resolve().parents[1]
a=App();a.address(0x21,'msg');a.address(0xcd,PUTS);a.emit(0xaf,0xc9);a.text('msg','NEW APP')
payload=a.finish()
def open_cart(f):
    g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False);g.set_emulation_speed(0);return g
def ready(g):
    wait(g,lambda:g.memory[0xc9de]==1 and tiles(g).startswith(b'G-Shell'),'native shell ready')
def submit(g,cmd,expected):
    g.tick(30,False);type_command(g,cmd)
    wait(g,lambda:shell_has(g,expected),cmd)
with TemporaryDirectory() as temp:
    for profile in ('','-32k'):
        f=Path(temp)/('cart'+profile+'.gbc')
        shutil.copyfile(root/'dist'/('gbunix-'+_TV+profile+'.gbc'),f)
        g=open_cart(f)
        try:ready(g)
        finally:g.stop(save=True)
        ram=Path(str(f)+'.ram')
        ram.write_bytes(import_file(import_file(ram.read_bytes(),'stage',payload),'user',b'user data'*80))
        g=open_cart(f)
        try:
            ready(g)
            submit(g,'install stage /usr/bin/sdhello','Installed')
            submit(g,'sdhello','NEW APP')
            submit(g,'cat /rom/boot/version',_TB)
            g.tick(30,False);type_command(g,'exit')
            wait(g,lambda:g.memory[0xc9da]==7 and tiles(g).startswith(_TB.encode()),'ROM monitor')
            g.tick(30,False);type_command(g,'recovery')
            wait(g,lambda:g.memory[0xcb6e]==1 and tiles(g).startswith(b'Recovery'),'factory recovery')
            submit(g,'reset','ALL files lost.')
            g.tick(30,False);type_command(g,'reset erase')
            ready(g)
            submit(g,'ls /home','(empty)')
            assert not g.memory[0xcb6e] and not g.memory[0xa004]
        finally:g.stop(save=True)
        files,blocks,errors=inspect(ram.read_bytes());assert not files and not blocks and not errors
        print('PASS: PyBoy',profile or '128 KiB','native component install, factory view, confirmed reset and clean auto boot',flush=True)
