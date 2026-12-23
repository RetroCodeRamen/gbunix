"""Actual CGB joypad editor on high-index files under G-Shell."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
from pyboy import PyBoy
from tests.test import CPU,sym
from tools.save_tool import import_file,inspect
from tools.capture_screenshots import tiles,wait,type_command,shell_has
s=CPU().boot().sram
for i in range(1,112):s=import_file(s,'f%03d'%i,b'x'*47 if i==47 else b'abc')
with TemporaryDirectory() as tmp:
    rom=Path(tmp)/'editor.gbc';shutil.copyfile('dist/gbunix-'+_TV+'.gbc',rom)
    save=Path(str(rom)+'.ram');save.write_bytes(s)
    g=PyBoy(str(rom),window='null',cgb=True,sound_emulated=False)
    try:
        g.set_emulation_speed(0)
        # The first row can be visible before the editor has released the
        # launch key. Synchronize input to the actual key polling boundary.
        polls=[]
        g.hook_register(sym['term_poll']//16384,sym['term_poll'],lambda _:polls.append(1),None)
        def insert():
            polls.clear()
            wait(g,lambda:bool(polls),'editor accepting input')
            g.button('a',8)
            g.tick(30,False)
            wait(g,lambda:tiles(g)[40:42] in (b'a\xe1',b'a\xf8'),'insertion visible')
            polls.clear()
            wait(g,lambda:bool(polls),'editor accepting save or cancel')
        wait(g,lambda:tiles(g).startswith(b'G-Shell') and shell_has(g,'G-Shell ready.'),'G-Shell boot')
        g.tick(30,False)
        type_command(g,'edit f111')
        wait(g,lambda:tiles(g).startswith(b'GB/UNIX EDIT'),'high record editor')
        insert()
        g.button_press('b');g.button_press('start');g.tick(12,False)
        g.button_release('b');g.button_release('start')
        wait(g,lambda:shell_has(g,'Cancelled.'),'cancel editor')
        g.tick(30,False)
        type_command(g,'edit f048')
        wait(g,lambda:tiles(g).startswith(b'GB/UNIX EDIT'),'record 48 editor')
        insert()
        g.button('start',8);g.tick(30,False)
        wait(g,lambda:shell_has(g,'Saved.'),'save editor')
        g.tick(30,False)
        type_command(g,'edit f047')
        wait(g,lambda:tiles(g).startswith(b'GB/UNIX EDIT'),'block promotion editor')
        insert()
        g.button('start',8);g.tick(60,False)
        wait(g,lambda:tiles(g).startswith(b'G-Shell') and shell_has(g,'Saved.'),'save promoted file')
    finally:g.stop()
    files,_,errors=inspect(save.read_bytes())
    assert not errors and files[47][2]==b'a'+b'x'*47 and files[111][2]==b'abc' and files[48][2]==b'aabc',(errors,files[111],files[48])
print('PASS: PyBoy G-Shell high-record edit, cancellation, save and persisted SRAM.')
