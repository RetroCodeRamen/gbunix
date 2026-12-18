"""Joypad-driven native stack stress and recovery on the PyBoy CGB timer."""
from pathlib import Path
from tempfile import TemporaryDirectory
from pyboy import PyBoy
from tests.test import rom,sym
from tests.test_stack import fixture
from kernel.state import STACK_LOW,STACK_FAULT
from tools.capture_screenshots import boot_recovery,wait,type_command,shell_has
from tools.save_tool import inspect

with TemporaryDirectory() as td:
    path=Path(td)/'stack.gbc';path.write_bytes(rom)
    save=Path(str(path)+'.ram');save.write_bytes(fixture())
    g=PyBoy(str(path),window='null',cgb=True,sound_emulated=False)
    counts={'stack_irq_check':0,'stack_restore':0}
    def count(name):counts[name]+=1
    try:
        g.set_emulation_speed(0);boot_recovery(g)
        for name in counts:
            g.hook_register(int(sym[name]>=0x4000),sym[name],count,name)
        type_command(g,'stacks')
        wait(g,lambda:shell_has(g,'Stack roundtrip OK'),'nested native workload')
        g.tick(30,False)
        peak=256-g.memory[STACK_LOW]
        assert counts['stack_irq_check']>=20 and counts['stack_restore']>=48,counts
        assert 200<peak<=252 and g.memory[STACK_FAULT]==0,peak
        type_command(g,'badret')
        wait(g,lambda:shell_has(g,'Stack fault'),'bad standalone return')
        assert g.memory[STACK_FAULT]==1 and g.memory[0xcb19]==1
        g.tick(30,False);type_command(g,'cat keep')
        wait(g,lambda:shell_has(g,'original'),'read preserved file')
    finally:g.stop()
    assert not inspect(save.read_bytes())[2]
    print('PASS: real CGB timer, native deep/shallow tasks and ROM recovery.',counts,'sampled depth',peak)
