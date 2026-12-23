"""Real CGB emulator: boot, native shell, native child, exit to recovery."""
from tools.version import VERSION as _TV, BANNER as _TB
from pathlib import Path
import tempfile,shutil
from pyboy import PyBoy
from tools.capture_screenshots import tiles,wait,type_command,shell_has
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as td:
    f=Path(td)/'gsh.gbc'
    shutil.copyfile(ROOT/('dist/gbunix-'+_TV+'.gbc'),f)
    g=PyBoy(str(f),window='null',cgb=True,sound_emulated=False)
    try:
        g.set_emulation_speed(0)
        wait(g,lambda:tiles(g).startswith(b'G-Shell') and shell_has(g,'G-Shell ready.'),'automatic native prompt')
        assert g.memory[0xc9da]==2 and g.memory[0xc9d8]==0 and g.memory[0xc9d9]==0
        g.tick(30,False)
        type_command(g,'pwd')
        wait(g,lambda:shell_has(g,'/home') and tiles(g)[180]==62,'pwd')
        g.tick(30,False)
        type_command(g,'sdargs alpha beta')
        wait(g,lambda:shell_has(g,'alpha') and shell_has(g,'beta') and tiles(g)[180]==62,'native argv child')
        g.tick(30,False)
        type_command(g,'exit')
        wait(g,lambda:tiles(g).startswith(_TB.encode()) and shell_has(g,'G-Shell closed.'),'recovery return')
    finally:g.stop(save=False)
print('PASS: PyBoy CGB boot, on-screen keyboard, G-Shell, native child args, recovery.')
