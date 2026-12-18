"""Real CGB timer interrupts during banked terminal rendering."""
import json, tempfile
from pathlib import Path
from pyboy import PyBoy
from tools.capture_screenshots import wait, tiles, shell_has, type_command
from tests.test import rom,sym
ROOT=Path(__file__).resolve().parents[1]
layout=json.loads((ROOT/'dist/SERVICE-LAYOUT.json').read_text())
with tempfile.TemporaryDirectory() as td:
    file=Path(td)/'banked.gbc';file.write_bytes(rom)
    g=PyBoy(str(file),window='null',cgb=True,sound_emulated=False)
    g.set_emulation_speed(0)
    state={'active':False,'renders':0,'irq':0}
    def begin(_):
        state['active']=True
        state['renders']+=1
    def end(_):state['active']=False
    def irq(_):
        if state['active']:state['irq']+=1
    try:
        g.hook_register(layout['bank'],layout['symbols']['service_color_render'],begin,None)
        g.hook_register(0,sym['service_return'],end,None)
        g.hook_register(0,sym['clock_irq'],irq,None)
        wait(g,lambda:shell_has(g,'G-Shell ready.'),'G-Shell')
        g.tick(30,False);type_command(g,'gbtop')
        wait(g,lambda:tiles(g).startswith(b'GBTOP  LIVE TASKS'),'GBTop')
        g.tick(300,False)
        assert state['renders']>1 and state['irq']>0,state
        assert b'gsh' in tiles(g) and b'gbtop' in tiles(g)
        g.button_press('b');g.tick(80,False);g.button_release('b')
        wait(g,lambda:shell_has(g,'Monitor closed.'),'return')
        g.tick(30,False);type_command(g,'sdhello')
        wait(g,lambda:shell_has(g,'Hello from SDCC!'),'ROMFS load after service')
    finally:g.stop(save=False)
print('PASS: real PyBoy renders and fixed-bank timer IRQs during mapped service:',state)
