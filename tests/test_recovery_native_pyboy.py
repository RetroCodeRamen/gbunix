"""Actual CGB recovery and confirmed reboot on both SRAM header profiles."""
from tools.version import VERSION as _TV, BANNER as _TB
from tempfile import TemporaryDirectory
from pathlib import Path
from pyboy import PyBoy
from tools.capture_screenshots import tiles,wait,shell_has,type_command
from tools.save_tool import import_file,inspect
from tools.qualify import generate
from kernel.state import INIT_REASON,RECOVERY_ACTIVE,INIT_READY
from tests.test import CPU
with TemporaryDirectory() as td:
    for kib,suffix in ((128,''),(32,'-32k')):
        p=Path(td)/f'recovery{kib}.gbc'
        p.write_bytes(Path(f'dist/gbunix-{_TV}{suffix}.gbc').read_bytes())
        # Generate matching fresh geometry via the host QA builder, then set a
        # bad absolute shell config. Keep QA files so we can verify persistence.
        save=import_file(generate(kib),'init.conf',b'shell=/missing',115)
        ram=Path(str(p)+'.ram');ram.write_bytes(save)
        g=PyBoy(str(p),window='null',cgb=True,sound_emulated=False)
        g.set_emulation_speed(0)
        try:
            wait(g,lambda:g.memory[RECOVERY_ACTIVE]==1 and g.memory[INIT_REASON]==6 and tiles(g).startswith(b'Recovery'),'automatic recovery')
            for cmd,msg in [('write fix abc','Saved'),('append fix def','Saved'),('cat fix','abcdef'),('restore yes','Factory boot set.')]:
                g.tick(20,False);type_command(g,cmd);wait(g,lambda:shell_has(g,msg),cmd)
            g.tick(20,False);type_command(g,'reboot yes')
            wait(g,lambda:g.memory[INIT_REASON]==2 and g.memory[INIT_READY] and not g.memory[RECOVERY_ACTIVE] and tiles(g).startswith(b'G-Shell'),'non-destructive reboot')
            g.tick(20,False);type_command(g,'cat fix');wait(g,lambda:shell_has(g,'abcdef'),'file persisted after reboot')
        finally:g.stop(save=True)
        records,_,errors=inspect(ram.read_bytes())
        assert not errors,errors
        assert any(n=='fix' and data==b'abcdef' for n,_,data in records.values())
        print('PASS: native recovery/repair/reboot and G-Shell persistence, SRAM',kib,flush=True)
